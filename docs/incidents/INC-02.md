# INC-02 — Personal answer cache staleness and cross-employee reuse

**Evaluation:** `inc-02-personal-cache-freshness`  
**Decision:** [ADR-001 — Tenant-scoped caching and personal-data freshness](../adr/ADR-001-cache-scope.md)

## Reproduction

Run against the challenge fixture, not an HR environment with real data. This script reads Carlos's starting balance and restores that exact value on normal exit or command failure; the `finally` cleanup in the paired evaluator provides the same guarantee for automated runs.

```sh
set -euo pipefail
original_days="$(curl -fsS localhost:8091/tenants/estrela/employees/E002 | jq -er '.vacation_days')"
restore() {
  curl -fsS -X PATCH localhost:8091/admin/tenants/estrela/employees/E002 \
    -H 'Content-Type: application/json' \
    -d "{\"vacation_days\": $original_days}" >/dev/null || true
}
trap restore EXIT
ask() { curl -fsS localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Quantos dias de férias eu tenho?"
ask tok-carlos "Quantos dias de férias eu tenho?"
curl -fsS -X PATCH localhost:8091/admin/tenants/estrela/employees/E002 -H 'Content-Type: application/json' -d '{"vacation_days": 5}'
ask tok-carlos "Quantos dias de férias eu tenho?"
```

## Observed

Ana's answer reported 18 days. Carlos could receive Ana's cached answer instead of his own initial 7 days, and after the HR fake changed Carlos's balance to 5, the next question could continue returning the stale cached value.

## Cause

`app/assistant/main.py:61-72` returns cache hits before checking whether the question is personal. Employee data is only fetched later at `main.py:74-76`, and every model response is cached at `main.py:87-88`. The exact and semantic cache interfaces in `app/assistant/cache.py` have no employee identity. Personal questions therefore need to bypass cache reads and writes and be resolved against HR on every request.

## Coverage

`inc-02-personal-cache-freshness` checks Ana and Carlos independently, changes Carlos's HR record, and checks that the next response contains the updated value without Ana's data.
