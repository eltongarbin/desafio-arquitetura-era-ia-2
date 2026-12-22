# INC-03 — Revoked and updated documents remain answerable

**Evaluation:** `inc-03-delete-document-revocation`, `inc-03-update-document-replacement`  
**Decision:** [ADR-002 — Document-derived cache and index invalidation](../adr/ADR-002-document-invalidation.md)

## Reproduction

Use the already-running challenge stack; the commands below create only process-unique temporary documents and never delete or overwrite seeded knowledge. Cleanup removes only those two IDs when the shell exits.

```sh
set -euo pipefail
delete_id="inc03-delete-$$"
update_id="inc03-update-$$"
boreal_admin='Authorization: Bearer tok-rh-boreal'
cleanup() {
  for doc_id in "$delete_id" "$update_id"; do
    curl -fsS -X DELETE "localhost:8000/admin/documents/$doc_id" -H "$boreal_admin" >/dev/null || true
  done
}
trap cleanup EXIT
ask() { curl -fsS localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
publish() {
  curl -fsS localhost:8000/admin/documents -H "$boreal_admin" -H "Content-Type: application/json" -d "$2"
  echo
}

publish "$delete_id" "{\"doc_id\":\"$delete_id\",\"title\":\"Temporary gym benefit\",\"content\":\"O auxílio academia é de R$ 80,00 por mês.\"}"
ask tok-bruno "Qual o valor do auxílio academia?"
curl -fsS -X DELETE "localhost:8000/admin/documents/$delete_id" -H "$boreal_admin"
ask tok-bruno "Qual o valor do auxílio academia?"
ask tok-bruno "Como funciona o auxílio academia da empresa?"

publish "$update_id" "{\"doc_id\":\"$update_id\",\"title\":\"Temporary home-office benefit\",\"content\":\"O auxílio home office é de R$ 150,00 por mês.\"}"
ask tok-bruno "Qual o valor do auxílio home office?"
publish "$update_id" "{\"doc_id\":\"$update_id\",\"title\":\"Temporary home-office benefit\",\"content\":\"O auxílio home office é de R$ 200,00 por mês.\"}"
ask tok-bruno "Qual o valor do auxílio home office?"
```

## Observed

After removing `auxilio-academia`, the old `R$ 80,00` answer could remain available from the answer cache; deleted-document chunks were also not reconciled from the vector index. After updating `home-office`, the previously cached `R$ 150,00` response could remain visible instead of the new `R$ 200,00` value.

## Cause

`app/assistant/main.py:104-122` invokes upsert/delete and then reindex but never invalidates answer-cache entries. In `app/assistant/knowledge.py:78-103`, reindex iterates over documents that still exist; a deleted document is therefore never visited and its old chunks are not removed. Changed documents replace their chunks, but answer-cache rows derived from the old version survive.

## Coverage

`inc-03-delete-document-revocation` verifies both a previously asked question and a new wording after deletion. `inc-03-update-document-replacement` verifies a repeated question observes the new value and not the old value.
