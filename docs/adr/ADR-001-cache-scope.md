# ADR-001: Tenant-scoped caching and personal-data freshness

- **Status:** Accepted
Nível: solução
- **Date:** 2026-12-21
- **Context:** Exact and semantic answer caches are checked before tenant retrieval and currently key only on question content. This allows cross-tenant answer/source leakage. Employee-specific answers can also be shared between employees and remain stale after HR updates.

## Decision

Scope exact and semantic cache records and lookups by tenant. Do not serve or store cache entries for questions recognized as employee-specific; resolve those from the authenticated tenant and employee record on every request. Keep the existing `/ask` response shape and the `exact_cache`, `semantic_cache`, and `model` origin values.

## Alternatives considered

- **Disable all caching:** avoids leakage but discards safe same-tenant reuse and existing observable origins.
- **Include employee ID in all keys:** reduces employee crossover but still permits stale personal answers and unnecessary personal-data retention.
- **Tenant scope plus personal-query bypass (chosen):** preserves safe shared-content cache value while fetching personal facts fresh.

## Consequences

Cache schemas and query predicates must include tenant identity; cache key uniqueness must allow the same question in different tenants. Personal questions incur HR/model work each time and do not create cache entries. Regression coverage must assert both cross-tenant isolation and same-tenant reuse.

## Evidência

`INC-01` — `inc-01-cross-tenant-and-same-tenant-cache` comprova isolamento entre empresas e reaproveitamento seguro dentro da mesma empresa. `INC-02` — `inc-02-personal-cache-freshness` comprova que dados pessoais são buscados novamente para cada colaborador e após atualização no HR.
