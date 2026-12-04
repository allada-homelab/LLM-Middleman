---
type: gotcha
title: Override Entity.available via _attr_available, not a plain property
description: basedpyright strict rejects a plain `available` property override on an HA entity, because `Entity.available` is a cached_property; set `self._attr_available` and call `async_write_ha_state()`.
tags: [home-assistant, conversation, ci]
generated: {by: okf-wiki/sonnet, at: 2026-12-04T21:41:27Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:41:00Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/unknown, at: 2026-12-04T20:41:05Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/sonnet, at: 2026-12-04T21:41:27Z, commit: a4bba55f3eeb}
sources:
  - {id: pr-119, resource: https://github.com/allada-homelab/LLM-Middleman/pull/119}
---

# Override Entity.available via _attr_available, not a plain property

## Symptom

Defining `available` as a plain `@property` on a Home Assistant entity class makes
basedpyright strict fail: the override conflicts with `Entity.available`, which Home
Assistant defines as a `cached_property`.

## What fails

A plain property override such as:

```python
@property
def available(self) -> bool:
    ...
```

fails basedpyright strict against `Entity.available`'s `cached_property`. PR #119
records this: "a plain `available` override fails basedpyright strict against
`Entity.available`'s `cached_property`" [^pr-119].

## What works

Set the documented backing attribute and push state explicitly, as shipped in
`custom_components/llm_middleman/conversation.py` and `ai_task.py`:

```python
self._attr_available = self.adapter.unreachable_turns == 0
self.async_write_ha_state()
```

## Why

`Entity.available` is a `cached_property` in Home Assistant, so a subclass property
override clashes with it under strict type checking. `_attr_available` is the
supported override point. The shipped code carries no comment explaining the
constraint, and neither docs/ nor source comments mention it; the rationale is only
in PR #119 [^pr-119].

[^pr-119]: PR #119, "Mark entities unavailable while their backend is unreachable".

## Verify

- `custom_components/llm_middleman/conversation.py` :: `_attr_available`
