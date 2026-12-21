# ADR-002: Invalidate document-derived answers and reconcile the index

- **Status:** Accepted
Nível: solução
- **Date:** 2026-12-21
- **Context:** Publishing, updating, or deleting knowledge-base documents currently reindexes visible documents but leaves answer-cache entries derived from old content. Reindexing does not visit deleted documents, so their chunks can remain in the vector store.

## Decision

Treat publication, replacement, deletion, and reindexing as one consistency boundary. Reconcile indexed document IDs against the authoritative document set and remove chunks for deleted documents. On document mutation, invalidate tenant-scoped answer-cache entries that may depend on the affected content before the mutation is considered complete. Favor safe over-invalidation of that tenant's answer cache over returning stale or revoked policy.

## Alternatives considered

- **TTL-only expiry:** leaves stale or deleted guidance answerable until the timeout.
- **Delete only matching chunks:** does not clear already-cached answers derived from those chunks.
- **Invalidate the affected tenant's answer cache and reconcile all chunks (chosen):** simple, conservative consistency without introducing dependency tracking between each answer and its source documents.

## Consequences

A mutation can cause additional cache misses for the affected tenant. Reindex must remove orphan chunks, and the update/delete path must not leave a window where stale answer-cache entries are served after the operation returns. Tests cover old and new question wording after delete/update.

## Evidência

`INC-03` — `inc-03-delete-document-revocation` verifica que a revogação remove trechos e respostas derivadas; `inc-03-update-document-replacement` verifica a substituição da versão antiga pela nova, inclusive para pergunta já cacheada.
