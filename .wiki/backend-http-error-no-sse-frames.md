---
type: gotcha
title: "Backend HTTP errors have no SSE frames: check status before reading the stream"
description: A backend non-200 body carries no SSE frames, so a status-blind adapter ends as an empty stream and speaks the generic fallback; check status, log it with its code, and raise BackendStreamError.
tags: [adapters, conversation, ci]
generated: {by: okf-wiki/pi, at: 2026-12-04T20:45:26Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:40:42Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/pi, at: 2026-12-04T20:45:26Z, commit: 11fb9b32c7c1}
sources:
  - {id: s1, resource: commit:f9b2064, title: "fix(openai_compat): log and raise on non-200 streaming responses"}
  - {id: s2, resource: commit:5153a52, title: Log and fail n8n turns on HTTP errors instead of passing by accident}
  - {id: s3, resource: tests/backends/test_contract.py, title: "Contract clause (c): an HTTP 401/500 on the turn request is logged and voiced as the fallback"}
  - {id: s4, resource: custom_components/llm_middleman/backends/base.py, title: BackendAdapter._post_checked — the consolidated status check every preset's turn request goes through}
---

# Backend HTTP errors have no SSE frames: check status before reading the stream

## Symptom

A 401/404/429/500 reply from a backend arrives as an error body with no SSE frames. An adapter
that never checked the response status read the stream, got nothing, and the never-hangs guard
spoke the generic fallback with nothing logged — bad API keys, models and URLs stayed invisible
[^s1].

## What fails

- openai_compat: non-200 responses "ended empty with nothing logged, hiding bad API keys,
  models, or URLs" before commit f9b2064 [^s1].
- n8n: a 401/500 body fell through to blocking-JSON parsing and reached the fallback with a
  misleading "missing field" error; an error body carrying an `"output"` or `"text"` field
  "would have been spoken" before commit 5153a52 [^s2].
- Contract clause (c) failed for n8n-401, n8n-500 and dify-401 until each adapter's logged error
  named its HTTP status [^s2] [^s3].

## What works

Status checks were consolidated into `BackendAdapter._post_checked`
(`custom_components/llm_middleman/backends/base.py`), which every preset's turn request goes
through [^s4]. On `status >= 400` it runs a preset's optional `on_error_status` hook, logs
`"%s returned HTTP %s: %s"` with a 500-char body excerpt, raises `BackendStreamAuthError` on
401/403 (so the entity can start reauth), and otherwise raises the adapter's
`BackendStreamError`. n8n passes its label ("n8n webhook") [^s2]; openai_compat passes a hook
translating 429 to a rate-limit error and marking refused fields for retry; dify's hook names
its status too (`f"Dify rejected the API key (HTTP {resp.status})"`) [^s2]. The contract test
asserts the log line carries the code:
`assert any(f"HTTP {status}" in text for text in _integration_error_texts(caplog))` [^s3].

## Why

An error response is not a stream: it has no `data:` frames, so a status-blind adapter's stream
iteration terminates immediately and looks identical to a dropped connection — which the
never-hangs guard papers over with the generic fallback. Logging the status with its code and
raising `BackendStreamError` makes the real cause visible and satisfies contract clause (c),
which requires "an HTTP 401/500 on the turn request is logged and voiced as the fallback — never
a silent empty reply" [^s3].

## Verify

- `tests/backends/test_contract.py` :: `test_http_error_status_is_logged_with_its_status_code`
- `custom_components/llm_middleman/backends/base.py` :: `_post_checked`
