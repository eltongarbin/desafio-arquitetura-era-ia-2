# Vereda RH — assistente de políticas com isolamento por tenant

## Visão geral

Solução do desafio de arquitetura para um assistente de RH com API FastAPI, serviço HR fake, provedor OpenAI-compatível fake, PostgreSQL/pgvector e edge nginx. A aplicação mantém cache exato e semântico para perguntas de políticas, recupera documentos do tenant autenticado e envia telemetria por um OpenTelemetry Collector com redação antes do Jaeger.

A solução trata as seis classes de incidente: isolamento e reutilização segura de cache; atualização de dados pessoais; revogação/substituição de documentos; cache de prefixo do provedor; conteúdo hostil em documentos; e PII em telemetria. O contrato de `/ask` e os valores de `origin` (`exact_cache`, `semantic_cache`, `model`) permanecem compatíveis.

## Executar localmente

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

A suíte pressupõe os serviços em execução e uma base limpa. Para executar os casos determinísticos e gravar um relatório sanitizado fora do repositório:

```bash
python3 -I evals/run.py --report /tmp/vereda-evaluations.json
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

## Captura de conteúdo em desenvolvimento

A captura de conteúdo é desligada por padrão. Para um diagnóstico local explícito, reinicie a aplicação em modo de desenvolvimento e habilite a captura:

```bash
APP_ENV=development OTEL_CAPTURE_CONTENT=true docker compose up -d --build --wait
```

Use apenas dados sintéticos. Nesse modo, spans da aplicação podem incluir conteúdo de teste; o Collector continua sendo o único caminho para Jaeger e redige CPF e salário antes da exportação. A suíte `inc-06-production-telemetry-redaction` verifica o modo de produção com captura desligada. Também foi feita uma verificação manual em um stack Compose isolado no modo `development`: uma chamada sintética a `/ask` retornou HTTP 200, o marcador não sensível da pergunta ficou visível no Jaeger, os sentinelas sintéticos de CPF e salário não apareceram e os atributos correspondentes foram redigidos (`[REDACTED]`). Em conjunto, as verificações confirmam que o conteúdo de teste só é capturado com a opção explicitamente habilitada e que CPF/salário continuam redigidos. Não habilite captura de conteúdo em produção.

Para retornar ao padrão seguro:

```bash
APP_ENV=production OTEL_CAPTURE_CONTENT=false docker compose up -d --build --wait
```

## Incidentes e regressões

| Incidente | Diagnóstico e correção |
|---|---|
| [INC-01 — cache entre tenants](docs/incidents/INC-01.md) | Isola caches exato e semântico por tenant e conserva a reutilização dentro do mesmo tenant. |
| [INC-02 — cache de dados pessoais](docs/incidents/INC-02.md) | Evita armazenar/reutilizar respostas pessoais e consulta o HR com dados atuais a cada pergunta. |
| [INC-03 — invalidação de documentos](docs/incidents/INC-03.md) | Remove chunks órfãos e invalida respostas derivadas após exclusão ou atualização documental. |
| [INC-04 — cache do prefixo do provider](docs/incidents/INC-04.md) | Mantém o prefixo compartilhado estável e envia timestamp dinâmico depois dele em cada chamada. |
| [INC-05 — instruções hostis em conhecimento](docs/incidents/INC-05.md) | Rejeita conteúdo hostil na fronteira de publicação, antes da indexação e da inferência; preserva documentos legítimos. |
| [INC-06 — PII em telemetria](docs/incidents/INC-06.md) | Desativa captura de conteúdo por padrão em produção e redige CPF/salário no Collector antes do Jaeger. |

## Observabilidade e privacidade

O endpoint OTLP da aplicação aponta exclusivamente para `otel-collector`; não existe exportação direta da aplicação para Jaeger. O Collector aplica redação nos atributos e eventos de spans e só então exporta ao Jaeger. A configuração está em [`otel/collector.yaml`](otel/collector.yaml).

Os spans preservam contexto operacional sem conteúdo de pergunta/resposta em produção: `app.tenant_id`, `app.origin`, spans filhos de cache, recuperação e chamada do modelo, além de modelo e métricas de uso (`gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` e `gen_ai.usage.cache_read.input_tokens`). `OTEL_CAPTURE_CONTENT` controla a captura explícita; o padrão de produção é `false`. CPF e salário devem permanecer redigidos no Jaeger também quando a captura é habilitada para diagnóstico local.

## CI e evidências do gate

O workflow está em [`.github/workflows/quality-gate.yml`](.github/workflows/quality-gate.yml) e valida pushes e pull requests. O baseline registrado em `v1-baseline` representa o estado pré-correção e deve falhar nos casos de incidente; a versão corrigida deve passar sem regressões.

**Links de execuções verificadas:** ainda não publicados. Não há neste README URLs de runs do GitHub Actions até que as execuções real e verificavelmente falhas no baseline e aprovadas na versão corrigida estejam disponíveis.

## ADRs

| ADR | Nível | Decisão |
|---|---|---|
| [ADR-001 — escopo de cache](docs/adr/ADR-001-cache-scope.md) | solução | Isolar caches por tenant e não armazenar respostas pessoais. |
| [ADR-002 — invalidação de documentos](docs/adr/ADR-002-document-invalidation.md) | solução | Reconciliar chunks e invalidar respostas derivadas em mutações. |
| [ADR-003 — cache do prefixo](docs/adr/ADR-003-prompt-cache.md) | software | Preservar o prefixo comum e posicionar dados dinâmicos depois dele. |
| [ADR-004 — conteúdo não confiável](docs/adr/ADR-004-untrusted-content.md) | solução | Aplicar validação determinística antes de indexação/inferência. |
| [ADR-005 — redação de telemetria](docs/adr/ADR-005-telemetry-redaction.md) | solução | Exportar via Collector, redigir PII e desativar captura por padrão em produção. |
| [ADR-006 — gate pareado](docs/adr/ADR-006-paired-quality-gate.md) | solução | Comparar casos sanitizados pré e pós-correção, falhando fechado. |

O modelo de ameaças, incluindo cobertura do OWASP Top 10 for LLM Applications 2025 para LLM01, LLM02, LLM04 e LLM08, está em [`docs/threat-model.md`](docs/threat-model.md).
