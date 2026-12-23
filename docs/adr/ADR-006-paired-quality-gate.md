# ADR-006: Gate changes with a sanitized paired baseline

- **Status:** Accepted
Nível: solução
- **Date:** 2026-12-21
- **Context:** A final-state-only test suite cannot show that the incident symptoms were reproduced before fixes, nor can it detect regressions in pre-existing passing behavior. Sensitive answers and trace payloads must not become test artifacts.

## Decision

Commit the deterministic, sanitized pre-fix JSON evaluation report at `evals/baselines/v1-baseline.json` as historical comparison data. The `v1-baseline` Git tag identifies the pre-remediation source commit, which contains both this JSON and the original `app/` tree; running the gate at that tag is expected to fail on the reproduced incident cases. The tag is not a marker for the corrected, passing state. Run the original golden cases in their existing order, followed by incident and attack evaluations. The gate fails closed on service/evaluator errors, any current incident/attack failure, missing baseline cases, or regression of a baseline-passing case; new cases must pass. Store only sanitized status, IDs, sources, origins, token metrics, and aggregate trace checks—never answer bodies or raw trace content. CI runs the gate for pushes, pull requests, and that tag.

## Alternatives considered

- **Final pass/fail only:** cannot prove the challenge incidents occurred before repairs and offers no regression pairing.
- **Snapshot answer text:** makes results brittle and risks retaining sensitive content.
- **Sanitized paired evaluation (chosen):** preserves useful historical failure and regression signals in a sanitized JSON fixture, while using the Git tag to identify the pre-remediation source revision and minimizing data retention.

## Consequences

The JSON baseline intentionally preserves failing incident cases and must be immutable after application fixes. The `v1-baseline` tag identifies the pre-remediation source revision and its committed JSON fixture; a nonzero gate result caused by reproduced incident cases is expected there. The corrected `main` branch is expected to pass the paired gate. The runner must strictly validate its schema and return nonzero on uncertainty. Workflow documentation should link to real, verified runs with the evaluated commit SHAs, distinguish the pre-remediation baseline from corrected `main`, and not treat a successful run with an unverified checkout ref as evidence for the tag.

## Evidência

A execução pareada cobre os 11 itens originais de `evals/golden.jsonl` e todos os itens de `evals/incidents.jsonl`. O baseline comprometido em `evals/baselines/v1-baseline.json` preserva o estado pré-correção, e a tag `v1-baseline` identifica a revisão de código que o reproduz. Executar `python -I evals/run.py --gate --baseline evals/baselines/v1-baseline.json --report /tmp/vereda-gate-report.json` nessa revisão deve retornar não zero por causa dos itens de incidente reproduzidos; esse é o resultado esperado, não uma falha do gate. O runner também falha fechado para regressões, erros e incertezas. As execuções reais do GitHub Actions serão referenciadas no README quando verificadas.
