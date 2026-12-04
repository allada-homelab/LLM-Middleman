---
type: decision
title: openai_compat keeps max_tokens as the default token field, not max_completion_tokens
description: openai_compat defaults the token field to max_tokens because Ollama's /v1 shim ignores max_completion_tokens silently; a swapped default would drop the cap with no 400/422 to trigger the retry-swap.
tags: [adapters]
generated: {by: okf-wiki/unknown, at: 2026-12-04T20:41:46Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:41:46Z, commit: 11fb9b32c7c1}
sources:
  - {id: s1, resource: docs/implementation/tickets/LLMM-024-openai-ollama-tier1.md, title: "LLMM-024: the default stays max_tokens; Ollama's /v1 shim ignores max_completion_tokens (captured)"}
  - {id: s2, resource: tests/backends/fixtures/openai_compat/ollama_v1_max_completion_tokens.json, title: "Captured on Ollama 0.40.6 (alpine/ollama:0.40.6): max_completion_tokens is ignored by the /v1 shim (full-length reply)"}
  - {id: s3, resource: tests/backends/fixtures/openai_compat/llamacpp_max_completion_tokens.json, title: "Contrast capture on llama.cpp server b11854: max_completion_tokens honoured (finish_reason length)"}
  - {id: s4, resource: custom_components/llm_middleman/backends/openai_compat.py, title: _rejected_fields drives the rejection-only 400/422 swap to max_completion_tokens}
---

# openai_compat keeps max_tokens as the default token field, not max_completion_tokens

## Decision

`openai_compat` always sends `max_tokens` as the token cap and swaps to `max_completion_tokens` per model only when a 400/422 error body names `max_tokens` alongside "support"[^s4]. The default is not switched to the newer OpenAI field name, even though reasoning models reject `max_tokens`.

## Why

Ollama's `/v1` shim silently ignores `max_completion_tokens`: a captured request with `max_completion_tokens=8` returned a full-length reply (73 completion tokens, no length cut)[^s2], while llama.cpp server b11854 honoured the same request and stopped with `finish_reason: "length"`[^s3]. The retry-swap only fires on a server rejection, so if the default were `max_completion_tokens`, Ollama `/v1` users would quietly lose their token cap — nothing errors, nothing triggers the swap back to `max_tokens`. The ticket records this explicitly: "The default stays `max_tokens`: Ollama's `/v1` shim ignores `max_completion_tokens` (captured)"[^s1]. Version seen: Ollama 0.40.6 (alpine/ollama:0.40.6), llama.cpp server b11854.

Note: `_rejected_fields` documents the rejection-driven swap but not why the default was kept; a future "modernization" to `max_completion_tokens` would silently break the cap for Ollama `/v1` users. This concept is the record of that rationale.

## Rejected alternatives

- Switching the default to `max_completion_tokens`: silently drops the cap on Ollama `/v1` users with no error to trigger the existing retry-swap back to `max_tokens`.

## Revisit when

Ollama's `/v1` shim honours `max_completion_tokens`, or the retry logic gains a proactive per-model probe (rather than waiting for a 400/422).

## Verify

- `custom_components/llm_middleman/backends/openai_compat.py` :: `_rejected_fields`
