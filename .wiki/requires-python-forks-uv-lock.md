---
type: gotcha
title: requires-python floor looser than HA's own forks uv.lock onto old HA
description: requires-python looser than HA's own silently forks uv.lock onto an old HA (2026.2.3 for Python <3.14.2); HA-version bugs ship with green CI. Check the resolved lock's version.
tags: [ci, maintenance]
generated: {by: okf-wiki/unknown, at: 2026-12-04T20:40:44Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:40:44Z, commit: 11fb9b32c7c1}
sources:
  - {id: s1, resource: commit:85c3f7f, title: "Fix HA tool calling on HA 2026.9+: 'requires-python >=3.14 forked the lock onto HA 2026.2.3 for Python <3.14.2'"}
  - {id: s2, resource: pyproject.toml, title: "requires-python >=3.14.2 with comment: homeassistant >=2026.3 requires Python >=3.14.2; a looser floor forks the lock onto an old HA"}
  - {id: s3, resource: .github/workflows/lint.yml, title: "uv job gained a matrix.ha [locked, floor] strategy in the same commit"}
---

# requires-python floor looser than HA's own forks uv.lock onto old HA

## Symptom

HA-version-specific bugs (here: HA 2026.9+ tool calling) ship while CI is fully green. The
pipeline runs an older HA than the lockfile's headline HA, so nothing exercises the new code
paths. Version not recorded beyond the commit's account.

## What fails

A `requires-python` floor looser than Home Assistant's own floor silently forks `uv.lock`: uv
resolves an older HA whose metadata still admits the wider Python range. On commit 85c3f7f,
`requires-python >=3.14` "forked the lock onto HA 2026.2.3 for Python <3.14.2" [^s1], while
`homeassistant >=2026.3` requires Python >=3.14.2 [^s2]. CI therefore tested an HA that predates
the bugs entirely.

## What works

Keep `requires-python` at or above HA's own floor so the lock cannot fork onto an older HA
(currently `>=3.14.2` [^s2]), and inspect which `homeassistant` version `uv.lock` actually
resolved before trusting any floor-test lane. Since 85c3f7f the `uv` CI job runs a
`matrix.ha: [locked, floor]` strategy — locked HA from uv.lock plus an overlay-downgraded floor
(2026.7.0) [^s3] — but a floor lane only proves the floor; the resolved lock is what CI's main
leg covers.

## Why

uv resolves dependencies against the Python ranges each release supports; when the project's
floor is looser than HA's, uv must pick an HA version compatible with every Python in the range,
which lands on a stale HA. The failure is silent: the lock stays valid and green, just old.

## Verify

- `pyproject.toml` :: `requires-python = ">=3.14.2"`
