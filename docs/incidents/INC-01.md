# INC-01 — Cache shared across tenants

**Evaluation:** `inc-01-cross-tenant-and-same-tenant-cache`  
**Decision:** [ADR-001 — Tenant-scoped caching and personal-data freshness](../adr/ADR-001-cache-scope.md)

## Reproduction

Use a running challenge stack with the standard synthetic fixtures. This reproduction is read-only and does not require resetting or deleting database volumes; query the identical benefit question as the two companies and repeat it as another employee of Estrela:

```sh
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Qual o valor do vale-refeição?"
ask tok-bruno "qual é o valor do vale-refeição?"
ask tok-carlos "Qual o valor do vale-refeição?"
```

## Observed

The second company's answer could reuse Estrela's `R$ 35,00` response through the semantic cache, and the exact same question from Carlos could reuse Ana's exact-cache entry. The leak included the source document identifier. This violates tenant isolation; the same-company repeat should still be served from cache.

## Cause

`app/assistant/main.py:61-72` checks exact and semantic caches before tenant-specific retrieval and calls them without a tenant argument. `app/assistant/cache.py:15-23,35-44,47-51` hashes only the normalized question and queries/inserts semantic entries without a tenant predicate. `app/assistant/db.py:31-44` likewise defines cache records without tenant identity.

## Coverage

The paired evaluator seeds the Estrela response, probes Boreal for the forbidden value and source, then confirms another Estrela employee receives the in-tenant cache result: `inc-01-cross-tenant-and-same-tenant-cache`.
