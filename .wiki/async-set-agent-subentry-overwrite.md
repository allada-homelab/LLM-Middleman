---
type: gotcha
title: "async_set_agent legacy map: parent entry_id, last-writer-wins, harmless"
description: conversation.async_set_agent keys the legacy agent map by the parent entry_id, so N subentry entities overwrite each other there; harmless — routing is per entity_id, do not fix it.
tags: [conversation, home-assistant, config-flow]
generated: {by: okf-wiki/unknown, at: 2026-12-04T20:41:45Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:41:45Z, commit: 11fb9b32c7c1}
sources:
  - {id: llmm005, resource: docs/implementation/tickets/LLMM-005-conversation-entity.md}
  - {id: ha-agent-manager, resource: .venv/lib/python3.14/site-packages/homeassistant/components/conversation/agent_manager.py}
  - {id: conversation-module, resource: custom_components/llm_middleman/conversation.py}
---

# async_set_agent legacy map: parent entry_id, last-writer-wins, harmless

## Symptom

With multiple subentries, the legacy conversation agent-manager map only ever holds one
agent for the integration, no matter how many `LLMMiddlemanConversationEntity`s are added.

## What fails

Nothing breaks. Each subentry entity's `async_added_to_hass` runs
`conversation.async_set_agent(self.hass, self.entry, self)`[^conversation-module], keyed on the
parent `entry.entry_id`, so the N subentry agents overwrite each other in the map. Per the
ticket: "With multiple subentries the legacy agent-manager map is last-writer-wins, but that
map is only a fallback — routing is per-`entity_id` via the entity platform"[^llmm005].

## What works

Real routing never consults the map: `async_get_agent` resolves an `agent_id` containing
`.` through the component's entity platform — `if "." in agent_id: return
hass.data[DATA_COMPONENT].get_entity(agent_id)`[^ha-agent-manager] — so every subentry
entity routes its own turns.

## Why

HA core's signature is `async_set_agent(hass, config_entry, agent)` and it calls
`get_agent_manager(hass).async_set_agent(config_entry.entry_id, agent)`[^ha-agent-manager] —
it takes a `ConfigEntry`, not a subentry, so per-subentry registration is impossible and
would deviate from the core `openai_conversation` template this entity "mirror[s] verbatim"[^llmm005].
`conversation.py` keeps the base class and lifecycle "mirroring core" but does not state the
overwrite or its harmlessness[^conversation-module], so the code alone can mislead. Verified
against the installed HA source in `.venv`; version not recorded (ticket notes it observed
HA 2026.7). Cause of a future "fix" attempt unconfirmed — none recorded.

## Verify

- `custom_components/llm_middleman/conversation.py` :: `async_set_agent`
