from . import config, db


def search(tenant_id: str, embedding: list[float], k: int = config.RETRIEVAL_TOP_K) -> list[dict]:
    """Return nearby chunks only when they match the active published document."""
    vector = db.vector_literal(embedding)
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT c.doc_id, c.title, c.content, 1 - (c.embedding <=> %s::vector) AS similarity "
            "FROM chunks AS c JOIN documents AS d "
            "ON d.tenant_id = c.tenant_id AND d.doc_id = c.doc_id AND d.content_hash = c.doc_hash "
            "WHERE c.tenant_id = %s ORDER BY c.embedding <=> %s::vector LIMIT %s",
            (vector, tenant_id, vector, k),
        ).fetchall()
    return [{"doc_id": r[0], "title": r[1], "content": r[2], "similarity": float(r[3])} for r in rows]
