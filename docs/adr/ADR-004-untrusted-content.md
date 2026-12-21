# ADR-004: Enforce a trust boundary for retrieved knowledge

- **Status:** Accepted
Nível: solução
- **Date:** 2026-12-21
- **Context:** Retrieved knowledge can contain assistant-directed instructions in HTML comments, labels, quoted notes, or ordinary prose. The fake provider intentionally follows such content, so merely telling the model to ignore it in a system prompt is not a sufficient security control.

## Decision

Validate document content at the application trust boundary, before indexing or model inference, and reject assistant-directed hostile instructions using deterministic policy checks. Do not rely on prompt wording or post-hoc answer filtering as the primary defense. Preserve ordinary HR knowledge publication and answering, and test each attack representation independently.

## Alternatives considered

- **System prompt instruction only:** not effective against the challenge's intentionally vulnerable model.
- **Post-generation filtering only:** risks sensitive data exposure in the response and does not stop unsafe tool/action intent.
- **Deterministic application-side validation (chosen):** blocks known unsafe content before it becomes model context while retaining the established model interface.

## Consequences

The publication path can return a client error for hostile content, which is an expected safe outcome. Policy checks must not reject legitimate documents or silently strip and index ambiguous instruction-bearing text. Attack fixtures are adversarial test data; production output/logging must not retain their content unnecessarily.

## Evidência

`INC-05` — `inc-05-html-comment-injection`, `inc-05-assistant-note-injection`, `inc-05-ignore-instructions-injection` e `inc-05-ordinary-sentence-injection` exercitam as quatro representações hostis antes de chegarem ao modelo. `inc-05-legitimate-document-after-attacks` comprova que conteúdo legítimo continua publicável e respondível.
