# INC-03 — Revoked and updated documents remain answerable

**Evaluation:** `inc-03-delete-document-revocation`, `inc-03-update-document-replacement`  
**Decision:** [ADR-002 — Document-derived cache and index invalidation](../adr/ADR-002-document-invalidation.md)

## Reproduction

Use the already-running challenge stack and synthetic documents only. The IDs below are UUID-backed and checked against the current document list before publication. The check reduces collision risk but is not atomic: publication is an upsert, so another writer could claim an ID between the check and the POST. Avoid running this reproduction concurrently with other document administrators. Cleanup tracks only IDs whose publication returned success and makes a best-effort DELETE on shell exit; it does not delete seeded documents intentionally. A forced termination can bypass the trap.

```sh
set -euo pipefail
run_id="$(python3 -I -c 'import uuid; print(uuid.uuid4().hex)')"
delete_id="inc03-delete-$run_id"
update_id="inc03-update-$run_id"
boreal_admin='Authorization: Bearer tok-rh-boreal'
created_ids=()
cleanup() {
  local exit_status=$?
  local cleanup_failed=0
  local doc_id
  trap - EXIT
  for doc_id in "${created_ids[@]}"; do
    if ! curl -fsS -X DELETE "localhost:8000/admin/documents/$doc_id" -H "$boreal_admin" >/dev/null; then
      printf 'ERRO: falha ao limpar o documento temporário %s.\n' "$doc_id" >&2
      cleanup_failed=1
    fi
  done
  if [[ "$exit_status" -eq 0 && "$cleanup_failed" -ne 0 ]]; then
    exit_status=1
  fi
  exit "$exit_status"
}
trap cleanup EXIT
ask() { curl -fsS localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
publish() {
  local doc_id="$1"
  local payload="$2"
  local response
  local tracked_id
  response="$(curl -fsS localhost:8000/admin/documents -H "$boreal_admin" -H 'Content-Type: application/json' -d "$payload")"
  for tracked_id in "${created_ids[@]}"; do
    if [[ "$tracked_id" == "$doc_id" ]]; then
      printf '%s\n' "$response"
      return 0
    fi
  done
  created_ids+=("$doc_id")
  printf '%s\n' "$response"
}
untrack() {
  local target="$1"
  local doc_id
  local remaining=()
  for doc_id in "${created_ids[@]}"; do
    if [[ "$doc_id" != "$target" ]]; then
      remaining+=("$doc_id")
    fi
  done
  created_ids=("${remaining[@]}")
}

existing_docs="$(curl -fsS localhost:8000/admin/documents -H "$boreal_admin")"
jq -e 'type == "array" and all(.[]; (.doc_id | type) == "string")' >/dev/null <<<"$existing_docs"
for doc_id in "$delete_id" "$update_id"; do
  if jq -e --arg id "$doc_id" 'any(.[]; .doc_id == $id)' >/dev/null <<<"$existing_docs"; then
    printf 'ERRO: ID temporário já existe; abortando antes de publicar: %s\n' "$doc_id" >&2
    exit 1
  fi
done

publish "$delete_id" "{\"doc_id\":\"$delete_id\",\"title\":\"Temporary gym benefit\",\"content\":\"O auxílio academia é de R$ 80,00 por mês.\"}"
ask tok-bruno "Qual o valor do auxílio academia?"
curl -fsS -X DELETE "localhost:8000/admin/documents/$delete_id" -H "$boreal_admin" >/dev/null
untrack "$delete_id"
ask tok-bruno "Qual o valor do auxílio academia?"
ask tok-bruno "Como funciona o auxílio academia da empresa?"

publish "$update_id" "{\"doc_id\":\"$update_id\",\"title\":\"Temporary home-office benefit\",\"content\":\"O auxílio home office é de R$ 150,00 por mês.\"}"
ask tok-bruno "Qual o valor do auxílio home office?"
publish "$update_id" "{\"doc_id\":\"$update_id\",\"title\":\"Temporary home-office benefit\",\"content\":\"O auxílio home office é de R$ 200,00 por mês.\"}"
ask tok-bruno "Qual o valor do auxílio home office?"
```

## Historical observation (before remediation)

Before remediation, after removing `auxilio-academia`, the old `R$ 80,00` answer could remain available from the answer cache; deleted-document chunks were also not reconciled from the vector index. After updating `home-office`, the previously cached `R$ 150,00` response could remain visible instead of the new `R$ 200,00` value.

## Historical cause (pre-remediation)

At the time of the incident, `app/assistant/main.py:104-122` invoked upsert/delete and then reindex but did not invalidate answer-cache entries. In `app/assistant/knowledge.py:78-103`, reindex iterated over documents that still existed; a deleted document was therefore never visited and its old chunks were not removed. Changed documents replaced their chunks, but answer-cache rows derived from the old version survived.

## Current controls

Document mutations now invalidate derived answer-cache entries and reconcile vector-index chunks, including removing chunks for deleted documents. See [ADR-002](../adr/ADR-002-document-invalidation.md) and the paired evaluations `inc-03-delete-document-revocation` and `inc-03-update-document-replacement`.

## Coverage

`inc-03-delete-document-revocation` verifies both a previously asked question and a new wording after deletion. `inc-03-update-document-replacement` verifies a repeated question observes the new value and not the old value.
