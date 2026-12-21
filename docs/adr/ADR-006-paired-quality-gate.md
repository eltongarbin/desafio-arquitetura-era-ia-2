# ADR-006: Gate changes with a sanitized paired baseline

- **Status:** Accepted
Nível: solução
- **Date:** 2026-12-21
- **Context:** A final-state-only test suite cannot show that the incident symptoms were reproduced before fixes, nor can it detect regressions in pre-existing passing behavior. Sensitive answers and trace payloads must not become test artifacts.

## Decision

Commit a deterministic pre-fix JSON baseline generated against the unchanged application and preserve it at the `v1-baseline` tag. Run the original golden cases in their existing order, followed by incident and attack evaluations. The gate fails closed on service/evaluator errors, any current incident/attack failure, missing baseline cases, or regression of a baseline-passing case; new cases must pass. Store only sanitized status, IDs, sources, origins, token metrics, and aggregate trace checks—never answer bodies or raw trace content. CI runs the gate for pushes and pull requests.

## Alternatives considered

- **Final pass/fail only:** cannot prove the challenge incidents occurred before repairs and offers no regression pairing.
- **Snapshot answer text:** makes results brittle and risks retaining sensitive content.
- **Sanitized paired evaluation (chosen):** proves baseline failures, preserves useful regression signals, and minimizes data retention.

## Consequences

The baseline intentionally contains failing incident cases and must be immutable after application fixes. The runner must strictly validate its schema and return nonzero on uncertainty. Workflow documentation should link to real baseline-failing and final-passing runs rather than fabricated examples.

## Evidência

A execução pareada cobre os 11 itens originais de `evals/golden.jsonl` e todos os itens de `evals/incidents.jsonl`. O baseline comprometido em `evals/baselines/v1-baseline.json` preserva o estado pré-correção; `python -I evals/run.py --gate --baseline evals/baselines/v1-baseline.json --report /tmp/vereda-gate-report.json` exercita a comparação e falha fechado para regressões e erros. As execuções reais do GitHub Actions serão referenciadas no README quando verificadas.
