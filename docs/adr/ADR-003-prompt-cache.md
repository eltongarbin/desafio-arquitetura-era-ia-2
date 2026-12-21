# ADR-003: Keep the model's shared prompt prefix stable

- **Status:** Accepted
Nível: software
- **Date:** 2026-12-21
- **Context:** The fake provider caches only a matching prompt prefix. It requires at least 1,024 cached tokens, rounds cached input down in blocks of 128, and retains a match window of 300 seconds. A changing timestamp currently precedes the stable manual and defeats cache reuse.

## Decision

Construct every model prompt with the invariant shared instructions/manual first. Append request-specific context and the current date/time only after that stable prefix. Continue including the current timestamp on every model call.

## Alternatives considered

- **Remove the timestamp:** violates the assistant's current-date requirement.
- **Make the manual shorter or remove it:** harms answer grounding and does not address prefix ordering.
- **Move dynamic fields after the shared prefix (chosen):** retains behavior while enabling provider prefix reuse.

## Consequences

The stable prefix must remain byte-for-byte identical across requests and exceed the provider's minimum cacheable prefix. Tests must issue distinct model-backed requests after provider reset and inspect provider usage rather than infer caching from latency.

## Evidência

`INC-04` — `inc-04-provider-prefix-cache` emite duas perguntas distintas ao modelo e confere os tokens de prefixo reutilizados no registro do provider; o teste também preserva o timestamp atual em cada chamada.
