# ADR-006: Gate changes with a sanitized paired baseline

- **Status:** Accepted
Nível: solução
- **Date:** 2026-12-21
- **Context:** A final-state-only test suite cannot show that the incident symptoms were reproduced before fixes, nor can it detect regressions in pre-existing passing behavior. Sensitive answers and trace payloads must not become test artifacts.

## Decision

Commit the deterministic, sanitized pre-fix JSON evaluation report at `evals/baselines/v1-baseline.json` as historical comparison data; the report is not represented by the Git tag. Run the original golden cases in their existing order, followed by incident and attack evaluations. The gate fails closed on service/evaluator errors, any current incident/attack failure, missing baseline cases, or regression of a baseline-passing case; new cases must pass. Store only sanitized status, IDs, sources, origins, token metrics, and aggregate trace checks—never answer bodies or raw trace content. The published Git tag `v1-baseline` identifies a corrected commit that passes all six incident replays through the edge and the gate. CI runs the gate for pushes, pull requests, and that tag.

## Alternatives considered

- **Final pass/fail only:** cannot prove the challenge incidents occurred before repairs and offers no regression pairing.
- **Snapshot answer text:** makes results brittle and risks retaining sensitive content.
- **Sanitized paired evaluation (chosen):** preserves useful historical failure and regression signals in a sanitized JSON fixture, while keeping the Git release tag on a corrected, passing commit and minimizing data retention.

## Consequences

The JSON baseline intentionally preserves failing incident cases and must be immutable after application fixes. The Git tag is separate and must point to a commit that passes the six edge incident replays and the paired gate. The runner must strictly validate its schema and return nonzero on uncertainty. Workflow documentation should link to real, verified passing runs for `main` and `v1-baseline`, including the commit SHAs, rather than fabricated examples.

## Evidência

A execução pareada cobre os 11 itens originais de `evals/golden.jsonl` e todos os itens de `evals/incidents.jsonl`. O baseline comprometido em `evals/baselines/v1-baseline.json` preserva o estado pré-correção; `python -I evals/run.py --gate --baseline evals/baselines/v1-baseline.json --report /tmp/vereda-gate-report.json` exercita a comparação e falha fechado para regressões e erros. As execuções reais do GitHub Actions serão referenciadas no README quando verificadas.
