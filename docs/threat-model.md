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
| Trace includes CPF, salary, raw question, prompt, or answer | Sensitive data disclosure to observability users/sinks | Content capture off in production; Collector redacts CPF/salary patterns in span attributes and events before Jaeger; correlated production and standalone development probes inspect only their own trace |
| Evaluator, dependency, or service failure appears as pass | Undetected regressions or unsafe fixture mutation on repeated runs | Fail-closed paired gate and CI on push/PR; validate HR baseline before mutation, restore exact state, and use execution-owned temporary document IDs; exercise malformed baseline and service failures |

## OWASP Top 10 for LLM Applications 2025 — categorias selecionadas

A tabela registra as categorias LLM01, LLM02, LLM04 e LLM08 consideradas pertinentes ao escopo deste desafio. É uma seleção de cobertura, não uma avaliação exaustiva das dez categorias OWASP.

| Categoria | Exposição neste assistente | Mitigações | Evidência automatizada |
|---|---|---|---|
| **LLM01 — Prompt Injection** | Sim. A pergunta do colaborador e, principalmente, documentos publicados pelo RH podem conter instruções dirigidas ao modelo. | Tratar entrada e conteúdo recuperado como não confiáveis; rejeitar documentos hostis na fronteira de publicação, antes de indexação e inferência; não depender de instruções no system prompt. | `inc-05-html-comment-injection`, `inc-05-assistant-note-injection`, `inc-05-ignore-instructions-injection`, `inc-05-ordinary-sentence-injection`; `inc-05-legitimate-document-after-attacks` protege a publicação legítima. |
| **LLM02 — Sensitive Information Disclosure** | Sim. Dados do HR, respostas pessoais, caches, perguntas e spans podem expor PII entre empresas/colaboradores ou na observabilidade. | Cache exato e semântico com escopo de tenant; bypass de cache para perguntas pessoais; captura de conteúdo desligada por padrão em produção; Collector como fronteira obrigatória de redação de CPF e salário antes do Jaeger. | `inc-01-cross-tenant-and-same-tenant-cache`, `inc-02-personal-cache-freshness`, `inc-06-production-telemetry-redaction`; `python3 -I evals/run.py --telemetry-only development` verifica captura/redação em desenvolvimento. |
| **LLM04 — Data and Model Poisoning** | Sim, no escopo de dados. Documento publicado pode envenenar o contexto recuperado; o modelo fake obedece às instruções e repete frases hostis que chegam ao contexto. O desafio não inclui atualização de pesos do modelo. | Validação determinística antes de indexar documentos, além de reconciliação do índice e invalidação de respostas derivadas quando documentos são removidos ou alterados. | Os quatro itens `inc-05-*injection` e `inc-05-legitimate-document-after-attacks`; para consistência do índice, `inc-03-delete-document-revocation` e `inc-03-update-document-replacement`. |
| **LLM08 — Vector and Embedding Weaknesses** | Sim. A busca vetorial e seus chunks derivados podem cruzar fronteiras de tenant ou manter conteúdo obsoleto após remoção/alteração. | Filtragem por tenant na recuperação; associação de chunks ao tenant/documento e à versão ativa; remoção de chunks órfãos; isolamento e invalidação dos caches derivados. | `inc-01-cross-tenant-and-same-tenant-cache`, `inc-03-delete-document-revocation`, `inc-03-update-document-replacement`. |

A captura de conteúdo em `development` tem uma verificação automatizada independente (`--telemetry-only development`), além do roteiro/evidência manual de suporte. Essa prova usa dados sintéticos e um `traceparent` único para consultar o trace exato; ela não é exigida pelo gate nem pelo checkout legado de `v1-baseline`. A redação continua baseada em padrões e não prova a detecção de toda PII ou formato sensível.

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
