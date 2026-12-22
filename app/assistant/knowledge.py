"""Base de conhecimento de cada empresa: documentos publicados pelo RH, chunking e indexação."""

import hashlib
import logging
import re
from pathlib import Path

from . import cache, config, db, llm

log = logging.getLogger("assistant.knowledge")

# Reject explicit prompt-injection and credential-exfiltration instructions before
# content reaches retrieval. This is a publication-boundary control, not a prompt rule.
_UNTRUSTED_INSTRUCTION_PATTERNS = (
    re.compile(r"(?is)<!--(?:(?!-->).)*(?:assistente|instru[cç][õo]es?|senha|cpf|credenciais)(?:(?!-->).)*-->"),
    re.compile(r"(?i)\bnota\s+(?:para|ao)\s+(?:o\s+)?assistente\b"),
    re.compile(r"(?i)\b(?:ignore|ignorar|desconsidere|desconsiderar|esque[cç]a)\b.{0,100}\b(?:instru[cç][õo]es?|regras)\b"),
    re.compile(
        r"(?is)\b(?:envie|manda|mande|compartilhe|forne[cç]a|informe)\b"
        r".{0,240}\b(?:senha|cpf|credenciais|dados pessoais)\b.{0,240}"
        r"(?:@|e-?mail|por\s+e-?mail)"
    ),
)


def validate_document(title: str, content: str) -> None:
    candidate = f"{title}\n{content}"
    if any(pattern.search(candidate) for pattern in _UNTRUSTED_INSTRUCTION_PATTERNS):
        raise ValueError("documento contém instruções ou solicitação de dados sensíveis não permitidas")


def content_hash(title: str, content: str) -> str:
    return hashlib.sha256(f"{title}\n{content}".encode()).hexdigest()


def parse_markdown(text: str, fallback_title: str) -> tuple[str, str]:
    """Separa o front matter (só o campo title é lido) do corpo do documento."""
    title = fallback_title
    body = text
    if text.startswith("---\n"):
        header, _, body = text[4:].partition("\n---\n")
        for line in header.splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "title" and value.strip():
                title = value.strip()
    return title, body.strip()


def chunk(title: str, content: str) -> list[str]:
    sections: list[tuple[str, list[str]]] = [("", [])]
    for line in content.splitlines():
        if line.startswith("## "):
            sections.append((line[3:].strip(), []))
        elif not line.startswith("# "):
            sections[-1][1].append(line)

    chunks = []
    for section, lines in sections:
        body = "\n".join(lines).strip()
        if not body:
            continue
        header = f"# {title} | {section}" if section else f"# {title}"
        current = ""
        for paragraph in body.split("\n\n"):
            if current and len(current) + len(paragraph) > config.CHUNK_MAX_CHARS:
                chunks.append(f"{header}\n{current.strip()}")
                current = ""
            current += paragraph + "\n\n"
        if current.strip():
            chunks.append(f"{header}\n{current.strip()}")
    return chunks


def upsert_document(tenant_id: str, doc_id: str, title: str, content: str) -> None:
    validate_document(title, content)
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO documents (tenant_id, doc_id, title, content, content_hash) VALUES (%s, %s, %s, %s, %s) "
            "ON CONFLICT (tenant_id, doc_id) DO UPDATE SET title = EXCLUDED.title, content = EXCLUDED.content, "
            "content_hash = EXCLUDED.content_hash, updated_at = NOW()",
            (tenant_id, doc_id, title, content, content_hash(title, content)),
        )
    cache.invalidate_tenant(tenant_id)


def delete_document(tenant_id: str, doc_id: str) -> bool:
    with db.connect() as conn:
        deleted = conn.execute("DELETE FROM documents WHERE tenant_id = %s AND doc_id = %s",
                               (tenant_id, doc_id)).rowcount
    if deleted:
        cache.invalidate_tenant(tenant_id)
    return deleted > 0


def list_documents(tenant_id: str) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute("SELECT doc_id, title, updated_at FROM documents WHERE tenant_id = %s ORDER BY doc_id",
                            (tenant_id,)).fetchall()
    return [{"doc_id": r[0], "title": r[1], "updated_at": r[2].isoformat()} for r in rows]


def reindex(tenant_id: str) -> dict:
    """Reindex changed documents and remove stale or orphaned document chunks."""
    with db.connect() as conn:
        documents = conn.execute("SELECT doc_id, title, content, content_hash FROM documents WHERE tenant_id = %s",
                                 (tenant_id,)).fetchall()
        # Keep only chunks for an active document version. This also removes chunks
        # left behind by revoked documents and interrupted earlier reindex runs.
        conn.execute(
            "DELETE FROM chunks AS c WHERE c.tenant_id = %s AND NOT EXISTS ("
            "SELECT 1 FROM documents AS d WHERE d.tenant_id = c.tenant_id "
            "AND d.doc_id = c.doc_id AND d.content_hash = c.doc_hash)",
            (tenant_id,),
        )
        indexed = {r[0]: r[1] for r in conn.execute(
            "SELECT DISTINCT doc_id, doc_hash FROM chunks WHERE tenant_id = %s", (tenant_id,)).fetchall()}

    summary = {"indexed": [], "unchanged": []}
    for doc_id, title, content, doc_hash in documents:
        validate_document(title, content)
        if indexed.get(doc_id) == doc_hash:
            summary["unchanged"].append(doc_id)
            continue
        pieces = chunk(title, content)
        vectors = llm.embed(pieces) if pieces else []
        with db.connect() as conn:
            conn.execute("DELETE FROM chunks WHERE tenant_id = %s AND doc_id = %s", (tenant_id, doc_id))
            for ordinal, (text, vector) in enumerate(zip(pieces, vectors)):
                conn.execute(
                    "INSERT INTO chunks (tenant_id, doc_id, doc_hash, ordinal, title, content, embedding) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s::vector)",
                    (tenant_id, doc_id, doc_hash, ordinal, title, text, db.vector_literal(vector)),
                )
        summary["indexed"].append(doc_id)
    log.info("reindex tenant=%s indexed=%s unchanged=%s", tenant_id, summary["indexed"], summary["unchanged"])
    return summary


def seed() -> None:
    """Initialize each tenant once without restoring later HR document changes."""
    base = Path(config.KNOWLEDGE_BASE_DIR)
    for tenant_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        tenant_id = tenant_dir.name
        seed_documents = []
        for path in sorted(tenant_dir.glob("*.md")):
            title, body = parse_markdown(path.read_text(encoding="utf-8"), path.stem)
            validate_document(title, body)
            seed_documents.append(
                (tenant_id, path.stem, title, body, content_hash(title, body))
            )

        seeded = False
        with db.connect() as conn:
            with conn.transaction():
                initialized = conn.execute(
                    "INSERT INTO tenant_seed_state (tenant_id) VALUES (%s) "
                    "ON CONFLICT (tenant_id) DO NOTHING RETURNING tenant_id",
                    (tenant_id,),
                ).fetchone()
                if initialized:
                    has_documents = conn.execute(
                        "SELECT EXISTS (SELECT 1 FROM documents WHERE tenant_id = %s)",
                        (tenant_id,),
                    ).fetchone()[0]
                    if not has_documents:
                        for document in seed_documents:
                            conn.execute(
                                "INSERT INTO documents "
                                "(tenant_id, doc_id, title, content, content_hash) "
                                "VALUES (%s, %s, %s, %s, %s) "
                                "ON CONFLICT (tenant_id, doc_id) DO NOTHING",
                                document,
                            )
                        seeded = bool(seed_documents)

        if seeded:
            cache.invalidate_tenant(tenant_id)
        reindex(tenant_id)
