---
type: gotcha
title: LangGraph resume needs a pending interrupt, not thread status
description: Resume a LangGraph interrupt only if GET /threads/{id} has a non-empty interrupts field (not status), and only once; after a resumed run started, a second resume can replay the first answer.
tags: [adapters, home-assistant]
generated: {by: okf-wiki/unknown, at: 2026-12-23T17:04:02Z}
verified:
  - {by: okf-wiki/haiku, at: 2026-10-24T23:52:01Z, commit: ad14312f1a7c}
  - {by: okf-wiki/haiku, at: 2026-10-25T04:37:58Z, commit: e8e485b79821}
  - {by: okf-wiki/unknown, at: 2026-12-23T17:04:02Z, commit: 637ad9e75e11}
sources:
  - {id: s1, resource: https://github.com/allada-homelab/LLM-Middleman/pull/99, title: PR 99 adds the LangGraph tier-1 adapter and the resume check}
  - {id: s2, resource: custom_components/llm_middleman/backends/langgraph.py, title: _take_pending_resume confirms the interrupt on the thread}
  - {id: s3, resource: custom_components/llm_middleman/backends/base.py, title: build_client_timeout sets sock_read to the agent Timeout; the fixed 30 s IDLE_TIMEOUT is removed (commit f8c27bf)}
  - {id: s4, resource: https://github.com/allada-homelab/LLM-Middleman/pull/159, title: "PR 159, and direct probes of langgraph-api 0.20.7 on 2026-12-23"}
---

# LangGraph resume needs a pending interrupt, not thread status

## Symptom

After Home Assistant cancelled a LangGraph run, the next user turn was swallowed and never reached the model[^s1].

## What fails

Sending `{"command": {"resume": ...}}` when the thread status is `interrupted` is not enough. A cancelled run also leaves the status `interrupted`, and the server silently ignores a resume sent to a thread with no pending interrupt[^s1].

A non-empty `interrupts` field does not make a second resume safe. Once a resumed run has started, the server can answer the next resume with the first value. On langgraph-api 0.20.7, "kitchen" was sent and the run was cut off, "bedroom" was sent as a new resume, and the graph answered for the kitchen. The same happened after the resumed run ended in `event: error`. It depends on timing: a run cut off right at its `metadata` event used the second value[^s4].

## What works

Confirm `GET /threads/{id}` returns a non-empty `interrupts` field before sending the resume. Only resume when that field is set; otherwise send a normal input[^s2].

Resume an interrupt once. Keep the pending mark only while no resumed run has started (the lookup failed, or the run was refused). After that, send a normal input: the graph asks its question again, which is safe[^s4]. Keeping the mark after a cut-off run was tried and reverted for this reason.

## Why

The adapter sends `on_disconnect: cancel` and a best-effort `runs/{run_id}/cancel`, so a cancelled run leaves the thread looking interrupted. Interrupts are detected in the stream from the `updates` stream mode's `__interrupt__` key[^s1]. The server sends a `: heartbeat` SSE comment about every 5 s, so a long silent tool step stays alive as long as each gap is under the agent `Timeout` (which is the `sock_read` bound)[^s1][^s3].

## Verify

- `custom_components/llm_middleman/backends/langgraph.py` :: `_take_pending_resume`
- `custom_components/llm_middleman/backends/langgraph.py` :: `unsent = resume and state.run_id is None`
- `tests/backends/test_langgraph.py` :: `test_started_resume_run_is_not_resumed_again`
