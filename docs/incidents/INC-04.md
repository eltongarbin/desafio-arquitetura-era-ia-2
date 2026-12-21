# INC-04 — Provider prompt cache misses on every call

**Evaluation:** `inc-04-provider-prefix-cache`  
**Decision:** [ADR-003 — Stable prompt prefix](../adr/ADR-003-prompt-cache.md)

## Reproduction

Reset the fake provider's call and prefix-cache registry, then issue two distinct questions that reach the model:

```sh
curl -s -X POST localhost:8090/admin/reset
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-daniela "Qual a operadora do plano de saúde?"
ask tok-daniela "As férias coletivas são descontadas do saldo?"
curl -s "localhost:8090/admin/calls?last=10"
```

## Observed

Both calls had approximately 1.6K input tokens (observed: 1,645 and 1,643); the second call reported `cached_tokens: 0` rather than at least 1,024. The changing timestamp at the beginning of the system prompt prevented a stable prefix match.

## Cause

`app/assistant/prompt.py:66-68` prepends the current timestamp before the long, otherwise-stable `MANUAL` prompt. The fake provider caches matching prompt prefixes and requires at least 1,024 cached tokens; changing the first characters invalidates the shared prefix.

## Coverage

`inc-04-provider-prefix-cache` makes two unique model-backed calls after resetting the provider and asserts the latest successful answer call reports at least 1,024 cached input tokens. The current timestamp remains required in every call and must be placed after the stable shared prefix.
