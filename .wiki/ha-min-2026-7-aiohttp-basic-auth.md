---
type: decision
title: HA minimum stays at 2026.7.0 because of aiohttp encode_basic_auth
description: "hacs.json's HA minimum must not drop below 2026.7.0: pre-2026.7 HA ships an aiohttp without encode_basic_auth, which the n8n basic auth needs, and hassfest forbids declaring aiohttp to fix it."
tags: [home-assistant, adapters, ci, maintenance]
generated: {by: okf-wiki/pi, at: 2026-12-04T20:45:26Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:40:37Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/unknown, at: 2026-12-04T20:40:46Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/pi, at: 2026-12-04T20:45:03Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/pi, at: 2026-12-04T20:45:26Z, commit: 11fb9b32c7c1}
sources:
  - {id: s1, resource: commit:85c3f7f, title: "Fix HA tool calling on HA 2026.9+: CI runs pytest on the locked HA and the empirically verified floor, 2026.7.0 (older HA ships aiohttp without encode_basic_auth, which the n8n adapter needs); raise hacs.json to it"}
  - {id: s2, resource: custom_components/llm_middleman/backends/n8n.py, title: "basic auth builds the Authorization header with aiohttp.encode_basic_auth, not the deprecated aiohttp.BasicAuth"}
  - {id: s3, resource: CHANGELOG.md, title: v1.1.4 — Minimum Home Assistant is now 2026.7.0; older versions were never verified and the n8n basic-auth path already needed aiohttp (#88)}
  - {id: hassfest-rejects-ha-core-requirements, resource: ./.wiki/hassfest-rejects-ha-core-requirements.md, note: hassfest rejects declaring HA-core packages such as aiohttp in the custom manifest}
---

# HA minimum stays at 2026.7.0 because of aiohttp encode_basic_auth

## Decision

Keep `hacs.json`'s `homeassistant` minimum at 2026.7.0. Do not raise it without
first checking the n8n adapter's dependency on `aiohttp.encode_basic_auth`, and
do not "fix" older-HA compatibility by declaring aiohttp in the manifest.

## Why

The n8n backend builds its basic-auth header with
`aiohttp.encode_basic_auth(username, password)` because `aiohttp.BasicAuth` is
deprecated and removed in 4.0. Commit 85c3f7f established 2026.7.0 as "the
empirically verified floor" and raised hacs.json to it: older HA ships an
aiohttp without `encode_basic_auth`. Declaring aiohttp in the manifest is not
an option — hassfest rejects HA-core packages there
(see [hassfest-rejects-ha-core-requirements]). The reason is recorded in commit 85c3f7f's
message and in CHANGELOG 1.1.4 ("older versions were never verified and the n8n basic-auth
path already needed aiohttp") [^s3] — not in code comments or docs/.
empirical test alone; no code comment or doc in the tree states the reason.

## Rejected alternatives

- Declaring aiohttp in manifest requirements: hassfest rejects HA-core packages.
- Raising the floor further: 2026.7.0 is empirically sufficient.

## Revisit when

HA bundles a newer aiohttp everywhere, or the n8n auth stops needing
`encode_basic_auth`.

## Verify

- `custom_components/llm_middleman/backends/n8n.py` :: `encode_basic_auth`
