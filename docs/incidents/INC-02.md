# INC-02 — Personal answer cache staleness and cross-employee reuse

**Evaluation:** `inc-02-personal-cache-freshness`  
**Decision:** [ADR-001 — Tenant-scoped caching and personal-data freshness](../adr/ADR-001-cache-scope.md)

## Reproduction

Run against the synthetic challenge fixture, not an HR environment with real data. This shell example records Carlos's starting balance, attempts to restore it on exit, and verifies the value with a follow-up GET. The automated evaluator is separate: `evals/run.py` captures the starting value, attempts restoration in `finally`, then reads it back; a failed restore or mismatch fails that evaluation. Neither mechanism can guarantee cleanup after forced termination such as `SIGKILL` or runner/host loss.

```sh
set -euo pipefail
original_days="$(curl -fsS localhost:8091/tenants/estrela/employees/E002 | jq -er '.vacation_days')"
printf 'Saldo inicial registrado para recuperação: %s dias\n' "$original_days"
restore() {
  local command_status=$?
  local restored_days
  trap - EXIT
  if ! curl -fsS -X PATCH localhost:8091/admin/tenants/estrela/employees/E002 \
    -H 'Content-Type: application/json' \
    -d "{\"vacation_days\": $original_days}" >/dev/null; then
    printf 'ERRO: não foi possível tentar restaurar o saldo inicial de %s dias.\n' "$original_days" >&2
    exit 1
  fi
  if ! restored_days="$(curl -fsS localhost:8091/tenants/estrela/employees/E002 | jq -er '.vacation_days')"; then
    printf 'ERRO: não foi possível ler o saldo de HR após a restauração.\n' >&2
    exit 1
  fi
  if [[ "$restored_days" != "$original_days" ]]; then
    printf 'ERRO: saldo após restauração é %s; esperado %s.\n' "$restored_days" "$original_days" >&2
    exit 1
  fi
  exit "$command_status"
}
trap restore EXIT
ask() { curl -fsS localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Quantos dias de férias eu tenho?"
ask tok-carlos "Quantos dias de férias eu tenho?"
curl -fsS -X PATCH localhost:8091/admin/tenants/estrela/employees/E002 -H 'Content-Type: application/json' -d '{"vacation_days": 5}'
ask tok-carlos "Quantos dias de férias eu tenho?"
```

If the process is forcibly interrupted before cleanup runs, restore the recorded starting value manually with the HR admin PATCH endpoint, then GET the employee and confirm the returned `vacation_days` equals that same value. The clean standard fixture starts at 7 days, but use the value printed by this run rather than assuming the fixture is unchanged. Do not reset volumes to recover this record.

## Historical observation (before remediation)

Before remediation, Ana's answer reported 18 days. Carlos could receive Ana's cached answer instead of his own initial 7 days, and after the HR fake changed Carlos's balance to 5, the next question could continue returning the stale cached value.

## Historical cause (pre-remediation)

At the time of the incident, `app/assistant/main.py:61-72` returned cache hits before checking whether the question was personal. Employee data was only fetched later at `main.py:74-76`, and every model response was cached at `main.py:87-88`. The exact and semantic cache interfaces in `app/assistant/cache.py` had no employee identity, so personal questions needed to bypass cache reads and writes and be resolved against HR on every request.

## Current controls

Personal questions now bypass cache reads and writes and are resolved against HR for each request, preventing cross-employee reuse and stale answers. The evaluator also verifies restoration of the exact starting balance. See [ADR-001](../adr/ADR-001-cache-scope.md) and `inc-02-personal-cache-freshness`.

## Coverage

`inc-02-personal-cache-freshness` checks Ana and Carlos independently, changes Carlos's HR record, and checks that the next response contains the updated value without Ana's data.
