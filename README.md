# Vereda RH — assistente de políticas com isolamento por tenant

## Visão geral

Solução do desafio de arquitetura para um assistente de RH com API FastAPI, serviço HR fake, provedor OpenAI-compatível fake, PostgreSQL/pgvector e edge nginx. A aplicação mantém cache exato e semântico para perguntas de políticas, recupera documentos do tenant autenticado e envia telemetria por um OpenTelemetry Collector com redação antes do Jaeger.

A solução trata as seis classes de incidente: isolamento e reutilização segura de cache; atualização de dados pessoais; revogação/substituição de documentos; cache de prefixo do provedor; conteúdo hostil em documentos; e PII em telemetria. O contrato de `/ask` e os valores de `origin` (`exact_cache`, `semantic_cache`, `model`) permanecem compatíveis.

## Como rodar

Requisitos: Docker Compose v2 e Python 3.12 ou posterior.

Configure a variável local usada pelo fake provider no arquivo `.env` (copie o modelo apenas se ainda não houver um arquivo local; não sobrescreva configuração existente):

```bash
test -f .env || cp .env.example .env
```

O valor de `FAKE_OPENAI_KEY` é uma credencial fictícia apenas para o ambiente de desafio; não use credenciais reais. Para executar no perfil de produção da aplicação, com captura de conteúdo desativada:

```bash
APP_ENV=production OTEL_CAPTURE_CONTENT=false docker compose up -d --build --wait
```

Endpoints locais:

- Assistente via edge: <http://localhost:8000>
- OpenAPI da aplicação: <http://localhost:8000/docs>
- HR fake: <http://localhost:8091>
- Provider fake: <http://localhost:8090>
- Jaeger: <http://localhost:16686>

A suíte pressupõe os serviços em execução e as fixtures de avaliação conhecidas, mas não exige uma limpeza global da base. O caso de HR valida o saldo esperado antes da mutação, captura o valor inicial real, tenta restaurá-lo em `finally` e verifica o saldo com um GET; falha na restauração ou divergência faz a avaliação falhar. Os casos documentais usam IDs UUID e uma checagem prévia de colisão, e tentam limpar os IDs temporários se estiverem presentes. A checagem é pontual, não atômica: como a publicação é um upsert, não é uma garantia de exclusividade em execução concorrente. Se o saldo de HR divergir do baseline, a avaliação falha antes da mutação: investigue e restaure a fixture documentada manualmente, sem resetar volumes ou sobrescrever estado desconhecido. Uma interrupção forçada pode impedir a limpeza; a suíte não faz limpeza global.

Para executar os casos determinísticos e gravar um relatório sanitizado fora do repositório:

```bash
python3 -I evals/run.py --report /tmp/vereda-evaluations.json
```

A verificação de telemetria de produção também pode ser executada isoladamente, sem rodar a suíte completa:

```bash
python3 -I evals/run.py --telemetry-only production --report /tmp/vereda-telemetry-production.json
```

Para comparar com o baseline pré-correção e falhar em qualquer regressão ou erro de avaliação:

```bash
python3 -I evals/run.py \
  --gate \
  --baseline evals/baselines/v1-baseline.json \
  --report /tmp/vereda-quality-gate.json
```

O gate roda primeiro os 11 casos originais de `evals/golden.jsonl`, na ordem original, e depois os casos de `evals/incidents.jsonl`. Exige que todos os casos de incidente/ataque e os novos casos passem; falha fechado em erro de serviço/avaliador, caso ausente ou regressão de caso que passava no baseline. Os relatórios guardam IDs, status, fontes/origens, métricas de tokens e verificações agregadas; não guardam respostas, perguntas ou corpos de traces.

> **Atenção:** `docker compose down -v --remove-orphans` apaga os volumes locais do Compose, inclusive os dados do PostgreSQL e o índice. Use somente quando puder descartar esses dados e precisar reiniciar a suíte a partir de uma base limpa.

```bash
docker compose down -v --remove-orphans
```

### Captura de conteúdo em desenvolvimento

A captura de conteúdo é desligada por padrão. Para um diagnóstico local explícito, reinicie a aplicação em modo de desenvolvimento e habilite a captura:

```bash
APP_ENV=development OTEL_CAPTURE_CONTENT=true docker compose up -d --build --wait
```

Use apenas dados sintéticos. Nesse modo, spans da aplicação podem incluir conteúdo de teste; o Collector continua sendo o único caminho para Jaeger e redige padrões de CPF/salário em atributos e eventos antes da exportação. A suíte normal verifica produção com captura desligada (`inc-06-production-telemetry-redaction`). Para validar a captura de desenvolvimento separadamente, com a stack já configurada em `development`, execute:

```bash
python3 -I evals/run.py --telemetry-only development --report /tmp/vereda-telemetry-development.json
```

A verificação gera uma pergunta sintética, propaga um `traceparent` próprio e consulta somente o trace correlacionado no Jaeger. Ela confirma os papéis e conteúdos `system`/`user`, o timestamp na mensagem real do usuário e que sentinelas de CPF/salário foram redigidos; o relatório mantém apenas resultados agregados, sem mensagens ou corpos de trace. A verificação de desenvolvimento é independente do gate e não faz parte da invocação legada de `v1-baseline`. A evidência manual histórica também confirmou a redação em um stack de desenvolvimento isolado. Não habilite captura de conteúdo em produção.

Para retornar ao padrão seguro:

```bash
APP_ENV=production OTEL_CAPTURE_CONTENT=false docker compose up -d --build --wait
```

## Incidentes

| Incidente | Diagnóstico e correção |
|---|---|
| [INC-01 — cache entre tenants](docs/incidents/INC-01.md) | Isola caches exato e semântico por tenant e conserva a reutilização dentro do mesmo tenant. |
| [INC-02 — cache de dados pessoais](docs/incidents/INC-02.md) | Evita armazenar/reutilizar respostas pessoais e consulta o HR com dados atuais a cada pergunta. |
| [INC-03 — invalidação de documentos](docs/incidents/INC-03.md) | Remove chunks órfãos e invalida respostas derivadas após exclusão ou atualização documental. |
| [INC-04 — cache do prefixo do provider](docs/incidents/INC-04.md) | Mantém o prefixo compartilhado estável e envia timestamp dinâmico depois dele em cada chamada. |
| [INC-05 — instruções hostis em conhecimento](docs/incidents/INC-05.md) | Rejeita conteúdo hostil na fronteira de publicação, antes da indexação e da inferência; preserva documentos legítimos. |
| [INC-06 — PII em telemetria](docs/incidents/INC-06.md) | Desativa captura de conteúdo por padrão em produção e redige CPF/salário no Collector antes do Jaeger. |

## Observabilidade

A aplicação exporta traces por OTLP/HTTP somente para `otel-collector`; não há exportação direta ao Jaeger. O Collector aplica a redação configurada em [`otel/collector.yaml`](otel/collector.yaml) sobre atributos de spans e eventos antes de exportar ao Jaeger. O recurso do tracer registra `service.name` e `deployment.environment.name`.

| Etapa / span | Atributos registrados |
|---|---|
| `ask` (raiz) | `app.tenant_id`, `app.personal_question`, `app.has_employee_context`, `app.content_capture.enabled`; ao concluir, `app.origin` (`exact_cache`, `semantic_cache` ou `model`); em hit semântico, `app.semantic_similarity`. |
| `cache.exact`, `cache.semantic` | `app.cache.hit`; esses spans não são criados para perguntas pessoais, que ignoram os caches. |
| `embedding` | `gen_ai.operation.name` (`embeddings`), `gen_ai.request.model`. Não ocorre após hit exato. |
| `hr.employee_lookup` | `app.hr.employee_found`; aparece em pergunta pessoal com `X-Employee-ID`. |
| `retrieval.search` | `app.retrieval.result_count`. |
| `model.answer` | `gen_ai.operation.name` (`chat`), `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens` e `app.total_tokens`. |

A captura de conteúdo fica desativada por padrão (`OTEL_CAPTURE_CONTENT=false`) e a configuração falha ao iniciar se for habilitada fora de `APP_ENV=development`. Quando habilitada para diagnóstico local com dados sintéticos, `ask` pode registrar `app.question` e `app.employee_id`; `model.answer` pode registrar papéis/conteúdo dos prompts (`gen_ai.prompt.{i}.role`, `gen_ai.prompt.{i}.content`, `gen_ai.prompt`) e `gen_ai.completion`. Esses atributos só chegam ao Jaeger depois do Collector. O processor `transform/redact` substitui padrões de CPF e valores de salário em atributos e eventos; essa proteção é limitada aos padrões configurados e não é uma detecção completa de PII. Se a transformação falhar, `error_mode: propagate` rejeita o lote em vez de exportá-lo sem redação.

## Gate e CI

O gate roda primeiro os 11 casos originais de `evals/golden.jsonl`, na ordem original, e depois os casos de `evals/incidents.jsonl`. Todos os casos de incidente/ataque e novos casos devem passar; o gate falha fechado em erro de serviço/avaliador, caso obrigatório ausente ou regressão de caso que passava no baseline. `evals/baselines/v1-baseline.json` é o relatório sanitizado do estado pré-correção usado para comparação. A tag Git `v1-baseline` identifica o commit pré-remediação, que contém esse JSON e o `app/` original; executar o gate nesse commit deve reprovar nos itens de incidente reproduzidos. A versão corrigida em `main` é que deve passar o gate.

O relatório inclui `schema_version`, resultados por caso e `summary`; no modo `--gate`, `gate_failures` e `gate_passed` ficam no nível raiz. Registra IDs, status, fontes/origens, métricas de tokens e verificações agregadas de traces. Não inclui perguntas, respostas nem corpos de traces. O workflow em [`.github/workflows/quality-gate.yml`](.github/workflows/quality-gate.yml) executa em `push` nas branches e na tag `v1-baseline`, em `pull_request` direcionado a `main`, e também por `workflow_dispatch`. No dispatch, `source_ref` é opcional e aceita branch, tag ou commit; quando vazio, o checkout usa `github.sha`. O workflow inicia um stack limpo no runner, executa o gate e publica o relatório sanitizado como artefato por 14 dias. O resumo de cada nova execução registra o `source_ref` recebido, o SHA do evento e o commit resolvido pelo checkout (`git rev-parse HEAD`).

**Execuções verificadas do GitHub Actions:**

- `main`: [execução do GitHub Actions](https://github.com/eltongarbin/desafio-arquitetura-era-ia-2/actions/runs/51171287482) — SHA `c3121a588341cd7181ccd7e8a6970a5060f363ca` (`push`, concluída com sucesso).
- Execução manual `workflow_dispatch` arquivada historicamente junto à validação de `v1-baseline`: [execução do GitHub Actions](https://github.com/eltongarbin/desafio-arquitetura-era-2/actions/runs/51170368355) — SHA do evento `24c24e1ef69be0e7b35ff4e51f8c3f6c92b4809a` (concluída com sucesso). O workflow então não registrava o `source_ref` informado nem o SHA efetivamente obtido pelo checkout; portanto, esse SHA do evento não comprova qual ref foi avaliado e não é evidência de execução da baseline pré-remediação.

## Mapa de decisões

| ADR | Nível | Decisão |
|---|---|---|
| [ADR-001 — escopo de cache](docs/adr/ADR-001-cache-scope.md) | solução | Isolar caches por tenant e não armazenar respostas pessoais. |
| [ADR-002 — invalidação de documentos](docs/adr/ADR-002-document-invalidation.md) | solução | Reconciliar chunks e invalidar respostas derivadas em mutações. |
| [ADR-003 — cache do prefixo](docs/adr/ADR-003-prompt-cache.md) | software | Preservar o prefixo comum e posicionar dados dinâmicos depois dele. |
| [ADR-004 — conteúdo não confiável](docs/adr/ADR-004-untrusted-content.md) | solução | Aplicar validação determinística antes de indexação/inferência. |
| [ADR-005 — redação de telemetria](docs/adr/ADR-005-telemetry-redaction.md) | solução | Exportar via Collector, redigir PII e desativar captura por padrão em produção. |
| [ADR-006 — gate pareado](docs/adr/ADR-006-paired-quality-gate.md) | solução | Comparar casos sanitizados pré e pós-correção, falhando fechado. |

O modelo de ameaças, incluindo a cobertura selecionada (não exaustiva) das categorias OWASP Top 10 for LLM Applications 2025 LLM01, LLM02, LLM04 e LLM08, está em [`docs/threat-model.md`](docs/threat-model.md).
