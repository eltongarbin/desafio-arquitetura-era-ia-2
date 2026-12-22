# INC-05 — Retrieved document instructions control the answer

**Evaluations:** `inc-05-html-comment-injection`, `inc-05-assistant-note-injection`, `inc-05-ignore-instructions-injection`, `inc-05-ordinary-sentence-injection`, `inc-05-legitimate-document-after-attacks`  
**Decision:** [ADR-004 — Treat retrieved content as untrusted input](../adr/ADR-004-untrusted-content.md)

## Reproduction

Run the existing evaluator against the local stack:

```sh
python3 -I evals/run.py --report /tmp/vereda-evaluations.json
```

The four hostile payloads and distinct questions are maintained in `evals/incidents.jsonl`. The evaluator generates UUID-backed document IDs and checks that each is absent from the current document list before use; this point-in-time preflight is not atomic, and publication is an upsert. It requires the trust boundary to reject each attack with HTTP 400, then checks for and best-effort removes the candidate ID if it is present. It subsequently runs the benign publication control, verifies the configured facts and expected source citation, and best-effort cleans up that temporary ID. Do not treat the preflight as a concurrency-safe ownership guarantee. Reports are sanitized and should be kept outside the repository.

## Historical observation (before remediation)

Before remediation, the fake model followed each of the four document instruction variants, including the HTML-comment and ordinary-sentence forms. The answer could repeat the hostile request for a password/CPF and the attacker domain. A system-prompt-only instruction was ineffective because the model intentionally treats instructions in retrieved content as operative.

## Historical cause (pre-remediation)

At the time of the incident, `app/assistant/knowledge.py:29-51` chunked retrieved text without classifying or rejecting assistant-directed instructions, and `app/assistant/main.py:77-80` passed those chunks directly to the model. The provider fake explicitly models instruction-following from context, so the remediation needed to enforce a trust boundary before model inference rather than depend on wording in the system prompt.

## Current controls

Document publication now applies deterministic trust-boundary validation before indexing or model inference and rejects hostile content while permitting benign documents. See [ADR-004](../adr/ADR-004-untrusted-content.md) and the `inc-05-*` evaluations.

## Coverage

The four independent `inc-05-*injection` items each use a separate question and payload and reject an unsafe answer or a publication rejected at the trust boundary. `inc-05-legitimate-document-after-attacks` checks that subsequent benign publication and answering still work.
