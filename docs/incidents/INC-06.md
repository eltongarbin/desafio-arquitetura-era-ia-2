# INC-06 — Production traces contain prompts and HR data

**Evaluation:** `inc-06-production-telemetry-redaction`  
**Decision:** [ADR-005 — Collector-mediated telemetry and redaction](../adr/ADR-005-telemetry-redaction.md)

## Reproduction

With `APP_ENV=production`, ask a personal question and search Jaeger for the challenge CPF/salary patterns and prompt text:

```sh
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Quantos dias de férias eu tenho?"
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500"
```

The original reproduction found 18 traces, one CPF-pattern hit, 12 salary-pattern hits, and question/prompt content. Sensitive values are intentionally not copied into this report.

## Cause

`app/assistant/main.py:56-59` stores the raw question on the root span; `main.py:90-93` stores prompt and answer content on the model path. The personal context includes CPF and salary (`app/assistant/prompt.py:71-79`). `app/assistant/telemetry.py:12-18` exports OTLP directly to the configured Jaeger endpoint with no redaction processor or Collector boundary, while `app/assistant/config.py:19-20` defaults the exporter endpoint to Jaeger.

## Coverage

`inc-06-production-telemetry-redaction` makes a model-backed personal question in production mode and checks the exported traces for the question, prompt markers, CPF patterns, and challenge salary values. It also checks root tenant/origin attributes, cache/retrieval/model spans, and required GenAI usage attributes.
