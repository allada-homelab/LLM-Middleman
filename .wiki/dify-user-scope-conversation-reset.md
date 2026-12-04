---
type: gotcha
title: Dify per-user scoping resets cross-user Dify threads via the 404 recreate path
description: With dify_user_from_ha on a device/agent-scoped Dify app, another user's turn on the same thread 404s and the adapter silently starts a new conversation; that reset is spec user scoping, not a bug.
tags: [adapters, conversation]
generated: {by: okf-wiki/unknown, at: 2026-12-04T20:41:52Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:41:52Z, commit: 11fb9b32c7c1}
sources:
  - {resource: docs/implementation/tickets/LLMM-021-dify-tier1.md, note: "Risks: dify_user_from_ha with device/agent scope — 404 recreate path, 'Documented, not \"fixed\"'"}
  - {resource: custom_components/llm_middleman/backends/dify.py, note: _is_stale_conversation and _on_error_status implement the recreate}
  - {resource: custom_components/llm_middleman/strings.json, note: "dify_user_from_ha described as 'attributed per person', without the cross-user caveat"}
---

# Dify per-user scoping resets cross-user Dify threads via the 404 recreate path

## Symptom

An agent debugging "my per-satellite Dify thread keeps resetting" may read the reset as a
persistence bug. Dify version not recorded.

## What fails

With `dify_user_from_ha` enabled and a `device`/`agent`-scoped Dify app, a conversation
created under one HA user is invisible to another (spec `user` scoping), so a different user
on the same key 404s and starts a new Dify conversation via the 404 recreate path. LLMM-021
records this under Risks: "Documented, not 'fixed'". The setting's own description in
`strings.json` ("attributed per person") omits the caveat, and `_is_stale_conversation`
carries no comment about the cross-user consequence.

## What works

Treat the memory reset as expected behaviour when HA users differ on a shared entry: each
user gets their own Dify conversation. To share one thread, keep the default shared
`home-assistant` identity (leave `dify_user_from_ha` off) or use a non-scoped Dify app.
Voice-satellite turns carry no HA user and keep the shared identity regardless.

## Why

Dify scopes conversations per end-user (`user` field); the adapter's recreate path
(`_ConversationGone` on 404 `not_found`/`conversation_not_exists`) then silently omits the
stale `conversation_id` and starts a new conversation. Cause unconfirmed for any observed
reset: this documents the one spec-backed mechanism, so check whether HA users actually
differ before hunting a persistence bug.

## Verify

- `custom_components/llm_middleman/backends/dify.py` :: `_is_stale_conversation`
