---
type: gotcha
title: Seeded adapter option dicts hide config-key bugs in LLM-Middleman tests
description: Adapter tests that seed their own options dict kept CI green while adapters read CONF_SYSTEM_PROMPT, which nothing writes; drive them through the real producer, the rendered chat_log.
tags: [adapters, conversation, home-assistant]
generated: {by: okf-wiki/unknown, at: 2026-12-04T20:41:12Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:41:08Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/unknown, at: 2026-12-04T20:41:12Z, commit: 11fb9b32c7c1}
sources:
  - {id: pr87, resource: https://github.com/allada-homelab/LLM-Middleman/pull/87, note: "PR body: subentry saves CONF_PROMPT; LangGraph/n8n adapters read CONF_SYSTEM_PROMPT 'which nothing writes'; 'Tests hid this by seeding the unused key.'"}
---

# Seeded adapter option dicts hide config-key bugs in LLM-Middleman tests

## Symptom

The configured agent prompt never reached the LangGraph or n8n backends, yet CI stayed
green on the adapter tests.

## What fails

The subentry config flow saves the agent prompt under `CONF_PROMPT`, but the LangGraph and
n8n adapters read `CONF_SYSTEM_PROMPT`, a key nothing writes, per PR #87's body:

> "The subentry flow saves the agent prompt under CONF_PROMPT, but the LangGraph and n8n
> adapters read CONF_SYSTEM_PROMPT, which nothing writes, so the configured prompt never
> reached either backend. Tests hid this by seeding the unused key."[^pr87]

The tests constructed adapter option dicts by hand and included `CONF_SYSTEM_PROMPT`
themselves, so they exercised a shape the real config flow never produces.

## What works

Adapters now forward the prompt HA already rendered into the conversation:
`rendered_system_prompt(chat_log)` returns the leading `SystemContent` from the chat log
before any adapter runs, so the rendered (Jinja-expanded) template reaches the backend —
n8n as `systemPrompt`, and LangGraph via the run's `context.system_prompt` on persistent
threads.[^pr87]

## Why

The tests asserted against a fixture dict, not against what the entity's
`async_provide_llm_data` actually writes, so the producer/consumer key mismatch was
invisible to CI. Generalizing this — requiring every adapter test to feed data exactly
the way Home Assistant produces it — is a recommendation, not a codified rule; cause of
any future mismatch beyond this one is unconfirmed.

[^pr87]: https://github.com/allada-homelab/LLM-Middleman/pull/87

## Verify

- `custom_components/llm_middleman/backends/base.py` :: `rendered_system_prompt`
- `custom_components/llm_middleman/backends/langgraph.py` :: `rendered_system_prompt(chat_log)`
- `custom_components/llm_middleman/backends/n8n.py` :: `rendered_system_prompt(chat_log)`
