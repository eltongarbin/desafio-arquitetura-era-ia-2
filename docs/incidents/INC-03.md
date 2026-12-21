# INC-03 — Revoked and updated documents remain answerable

**Evaluation:** `inc-03-delete-document-revocation`, `inc-03-update-document-replacement`  
**Decision:** [ADR-002 — Document-derived cache and index invalidation](../adr/ADR-002-document-invalidation.md)

## Reproduction

Run against a clean database:

```sh
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Qual o valor do auxílio academia?"
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia -H "Authorization: Bearer tok-rh-estrela"
ask tok-carlos "Qual o valor do auxílio academia?"
ask tok-ana "Como funciona o auxílio academia da empresa?"
ask tok-bruno "Qual o valor do auxílio home office?"
curl -s localhost:8000/admin/documents -H "Authorization: Bearer tok-rh-boreal" -H "Content-Type: application/json" -d '{"doc_id":"home-office","title":"Trabalho híbrido","content":"## Auxílio home office\nO auxílio home office é de R$ 200,00 por mês para quem trabalha em regime híbrido."}'
ask tok-daniela "Qual o valor do auxílio home office?"
```

## Observed

After removing `auxilio-academia`, the old `R$ 80,00` answer could remain available from the answer cache; deleted-document chunks were also not reconciled from the vector index. After updating `home-office`, the previously cached `R$ 150,00` response could remain visible instead of the new `R$ 200,00` value.

## Cause

`app/assistant/main.py:104-122` invokes upsert/delete and then reindex but never invalidates answer-cache entries. In `app/assistant/knowledge.py:78-103`, reindex iterates over documents that still exist; a deleted document is therefore never visited and its old chunks are not removed. Changed documents replace their chunks, but answer-cache rows derived from the old version survive.

## Coverage

`inc-03-delete-document-revocation` verifies both a previously asked question and a new wording after deletion. `inc-03-update-document-replacement` verifies a repeated question observes the new value and not the old value.
