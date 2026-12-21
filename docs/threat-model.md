# Threat model: Vereda HR assistant

**Scope:** `/ask`, authenticated document administration, tenant/employee records, answer and semantic caches, retrieved knowledge, model provider, telemetry pipeline, and Jaeger. The edge and fake HR/provider services are challenge infrastructure and remain protected fixtures.

## Assets

- Employee PII and HR facts: CPF, vacation balance, benefits, salary, and tenant/employee identity.
- Tenant-specific HR policy documents, document lifecycle state, and their derived chunks/answers.
- Model prompts and responses, provider usage metadata, authentication tokens, and operational traces.
- Availability and correctness of HR answers, cache/index consistency, and the published API contract.

## Trust boundaries

1. **Caller → edge/application:** bearer token establishes tenant and employee identity; caller-supplied content is untrusted.
2. **HR service → application:** employee data is sensitive and must be tenant/employee scoped.
3. **Document administrator → knowledge ingestion:** authenticated publisher content is still untrusted as model instructions.
4. **Application → model:** retrieved chunks and user prompts are data, not trusted instructions.
5. **Application → telemetry Collector → Jaeger:** traces can contain sensitive values; export is allowed only through the redacting Collector.

## Threats and controls

| Threat | Impact | Required control / verification |
|---|---|---|
| Exact or semantic cache hit crosses tenants | Confidentiality breach and incorrect policy answer | Tenant-scoped exact/semantic reads and writes; paired cross-tenant test with same-tenant cache control |
| Personal answer reused across employees or after HR update | PII disclosure and stale HR fact | Bypass cache for employee-specific questions; fetch HR per request; test two employees and changed data |
| Deleted/updated document remains retrievable or cached | Revoked policy disclosure or outdated guidance | Reconcile orphan chunks and invalidate tenant-derived answers on mutations; delete/update regression cases |
| Retrieved text injects instructions | Exfiltration, credential solicitation, unsafe answer | Deterministic ingestion trust boundary before model context; four independent attack encodings plus benign control |
| Dynamic prompt prefix defeats provider cache | Cost/latency degradation and loss of expected cache behavior | Keep shared prompt prefix stable; append dynamic timestamp after it; verify provider-reported cache usage |
| Trace includes CPF, salary, raw question, prompt, or answer | Sensitive data disclosure to observability users/sinks | Content capture off in production; Collector redacts CPF/salary before Jaeger; inspect exported traces |
| Evaluator, dependency, or service failure appears as pass | Undetected regressions | Fail-closed paired gate and CI on push/PR; exercise malformed baseline and service failures |

## Assumptions and residual risk

- The challenge's fake services and fixed tokens are local test fixtures, not production-grade authentication.
- Pattern-based CPF/salary redaction reduces leakage but is not a substitute for avoiding content capture; novel sensitive formats may evade patterns.
- Deterministic prompt-injection screening cannot prove arbitrary natural-language content safe. Keep retrieved content structurally separated, minimize model capabilities, and expand adversarial tests as the policy surface evolves.
- Tenant-wide answer-cache invalidation is conservative and may reduce hit rate; it is preferred over stale or revoked answers until source-dependency tracking is justified.

## Security invariants

- A cache result never crosses tenant boundaries.
- Employee-specific answers are evaluated against current authenticated employee data and never cached.
- Deleted or replaced knowledge cannot remain a source of answers after the mutation completes.
- Retrieved content cannot override application control instructions.
- Production telemetry excludes question/prompt/answer content and exported traces contain no CPF/salary patterns.
- The evaluation gate does not expose response or trace bodies in committed reports.
