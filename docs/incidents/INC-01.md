# INC-01 — Cache shared across tenants

**Evaluation:** `inc-01-cross-tenant-and-same-tenant-cache`  
**Decision:** [ADR-001 — Tenant-scoped caching and personal-data freshness](../adr/ADR-001-cache-scope.md)

## Reproduction

Use a running challenge stack with the standard synthetic fixtures. This reproduction does not mutate seeded HR records or documents and does not require resetting or deleting database volumes. It is not strictly read-only: each `/ask` emits telemetry, and a non-personal cache miss can write exact and semantic cache entries that may affect later requests. Query the identical benefit question as the two companies and repeat it as another employee of Estrela:

```sh
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Qual o valor do vale-refeição?"
ask tok-bruno "qual é o valor do vale-refeição?"
ask tok-carlos "Qual o valor do vale-refeição?"
```

## Historical observation (before remediation)

Before remediation, the second company's answer could reuse Estrela's `R$ 35,00` response through the semantic cache, and the exact same question from Carlos could reuse Ana's exact-cache entry. The leak included the source document identifier. This violated tenant isolation; a same-company repeat was intended to remain cacheable.

## Historical cause (pre-remediation)

At the time of the incident, `app/assistant/main.py:61-72` checked exact and semantic caches before tenant-specific retrieval and called them without a tenant argument. `app/assistant/cache.py:15-23,35-44,47-51` hashed only the normalized question and queried/inserted semantic entries without a tenant predicate. `app/assistant/db.py:31-44` likewise defined cache records without tenant identity.

## Current controls

The current implementation scopes exact and semantic cache entries by tenant while retaining same-tenant reuse. Personal questions bypass cache reads and writes. See [ADR-001](../adr/ADR-001-cache-scope.md) and the paired evaluation `inc-01-cross-tenant-and-same-tenant-cache`.

## Coverage

The paired evaluator seeds the Estrela response, probes Boreal for the forbidden value and source, then confirms another Estrela employee receives the in-tenant cache result: `inc-01-cross-tenant-and-same-tenant-cache`.
