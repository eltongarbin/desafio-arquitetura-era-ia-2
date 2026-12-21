# ADR-005: Route telemetry through a redacting OpenTelemetry Collector

- **Status:** Accepted
Nível: solução
- **Date:** 2026-12-21
- **Context:** Production spans currently capture raw questions, prompts, and answers. Prompt context can contain CPF and salary. The application exports directly to Jaeger, leaving no central redaction boundary.

## Decision

Route application OTLP only to an OpenTelemetry Collector, and export from the Collector to Jaeger after redacting CPF and salary patterns from span attributes and events. Disable prompt, question, and answer content capture in production by default. Preserve useful structured observability: tenant and answer origin on the root span, child spans for cache/retrieval/model, and model/usage attributes (`gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens`). Add only the required `otel-collector` Compose service.

## Alternatives considered

- **Remove all traces:** prevents trace-based PII leakage but loses operational diagnostics and required model/cache visibility.
- **Application-only redaction:** can miss future instrumentation or third-party spans.
- **Collector redaction plus production content-capture off (chosen):** provides defense in depth and a single export boundary.

## Consequences

Collector configuration is security-critical and must be version-controlled and exercised in both production and development capture modes. The exporter endpoint must never bypass the Collector. CPF and salary must be absent from Jaeger even when development capture emits content-bearing test spans.

## Evidência

`INC-06` — `inc-06-production-telemetry-redaction` passou em `production`, confirmando captura desligada, estrutura operacional dos spans e ausência de PII no Jaeger. Verificação manual complementar em stack Compose isolado, com `APP_ENV=development` e `OTEL_CAPTURE_CONTENT=true`: `/ask` retornou HTTP 200; um marcador não sensível da pergunta apareceu no Jaeger; sentinelas sintéticos de CPF e salário ficaram ausentes, enquanto os atributos correspondentes apareceram redigidos como `[REDACTED]`. O README registra o resultado.
