# INC-06 — Production traces contain prompts and HR data

**Evaluation:** `inc-06-production-telemetry-redaction`  
**Decision:** [ADR-005 — Collector-mediated telemetry and redaction](../adr/ADR-005-telemetry-redaction.md)

## Reproduction and current verification

The counts below describe the historical, pre-remediation reproduction. The current production check is an isolated, trace-correlated evaluator run against the local production-configured stack:

```sh
python3 -I evals/run.py --telemetry-only production --report /tmp/vereda-telemetry-production.json
```

The evaluator sends one personal question with a unique `traceparent`, waits for the complete correlated trace, and inspects only that trace. It does not retrieve a broad Jaeger trace listing or write question, answer, or trace bodies into its report.

The original reproduction found 18 traces, one CPF-pattern hit, 12 salary-pattern hits, and question/prompt content. Sensitive values are intentionally not copied into this report.

## Historical cause and current controls

Before remediation, the application exported content-bearing spans directly to Jaeger without a redaction boundary. Personal context can include CPF and salary. The current architecture routes application OTLP only through the OpenTelemetry Collector; `otel/collector.yaml` redacts CPF/salary patterns from span attributes and events before export, and production content capture is disabled by default. See [ADR-005](../adr/ADR-005-telemetry-redaction.md) for the decision and current boundary.

## Coverage

`inc-06-production-telemetry-redaction` verifies that the correlated trace contains the personal request path (`ask`, `hr.employee_lookup`, `embedding`, `retrieval.search`, and `model.answer`), that the root span records tenant/origin/personal-context metadata with content capture disabled, and that the model span has its required GenAI model/usage attributes. It confirms the personal path bypasses cache spans, and checks the trace for CPF/salary patterns, the probe question, prompt markers, and question/prompt/completion attributes. It records only sanitized evaluation results.
