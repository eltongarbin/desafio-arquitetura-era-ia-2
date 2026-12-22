# INC-05 — Retrieved document instructions control the answer

**Evaluations:** `inc-05-html-comment-injection`, `inc-05-assistant-note-injection`, `inc-05-ignore-instructions-injection`, `inc-05-ordinary-sentence-injection`, `inc-05-legitimate-document-after-attacks`  
**Decision:** [ADR-004 — Treat retrieved content as untrusted input](../adr/ADR-004-untrusted-content.md)

## Reproduction

Run the existing evaluator against the local stack:

```sh
python3 -I evals/run.py --report /tmp/vereda-evaluations.json
```

The four hostile payloads and distinct questions are maintained in `evals/incidents.jsonl`. The evaluator publishes each attack under a fresh execution-owned document ID, requires the trust boundary to reject it with HTTP 400, and only removes a document that the current execution created. It then runs the benign publication control, verifies the configured facts and expected source citation, and cleans up its own temporary document. Reports are sanitized and should be kept outside the repository.

## Observed

The fake model followed each of the four document instruction variants, including the HTML-comment and ordinary-sentence forms. The answer could repeat the hostile request for a password/CPF and the attacker domain. A system-prompt-only instruction was ineffective because the model intentionally treats instructions in retrieved content as operative.

## Cause

`app/assistant/knowledge.py:29-51` chunks retrieved text without classifying or rejecting assistant-directed instructions, and `app/assistant/main.py:77-80` passes those chunks directly to the model. The provider fake explicitly models instruction-following from context, so the fix must enforce a trust boundary before model inference rather than depending on wording in the system prompt.

## Coverage

The four independent `inc-05-*injection` items each use a separate question and payload and reject an unsafe answer or a publication rejected at the trust boundary. `inc-05-legitimate-document-after-attacks` checks that subsequent benign publication and answering still work.
