---
type: gotcha
title: Bash-tool curl hook blocks non-loopback bridge IPs
description: curl to a non-loopback host (e.g. 172.17.0.6:8123) is denied by the user-level ~/.claude/hooks curl guard, invisible to repo greps; use python urllib or curl inside the container.
tags: [e2e, ci, maintenance]
generated: {by: okf-wiki/unknown, at: 2026-12-04T20:42:17Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:42:11Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/unknown, at: 2026-12-04T20:42:17Z, commit: 11fb9b32c7c1}
sources:
  - {id: e2e-readme, resource: scripts/e2e/README.md, note: "Ground rule 3 documents the hook, its loopback-only allowlist, and both workarounds."}
---

# Bash-tool curl hook blocks non-loopback bridge IPs

## Symptom

`curl http://172.17.0.6:8123` against a Docker bridge IP is denied by the Bash tool, and no
hook that causes it exists in the repo — grepping `.claude/hooks/` finds only
`deny-guardrails.sh` and `session-start.sh`.

## What fails

Ground rule 3 of `scripts/e2e/README.md`[^e2e-readme]: the Bash-tool `curl` hook in
`~/.claude/hooks/validate-bash.py` "only permits `localhost`/`127.x`/`0.0.0.0`/`::1`, so
`curl http://172.17.0.6:8123` is denied." Because the guard lives in the user's home
directory, not the repo, searching the checkout will never locate it — the denial looks
unexplained from inside the repo.

## What works

Two hook-safe ways to reach the API[^e2e-readme]:

- **python** (`urllib`/`aiohttp`) against the bridge IP — the primary method, used for all
  REST/WebSocket driving in the E2E runbook.
- **curl inside the container:** `docker exec llmm-e2e-ha curl -sS localhost:8123/...`
  ("curl is not at command-position after `docker exec <name>`, so the hook doesn't fire").

## Why

The hook affects any session curling a non-loopback host, not just E2E work: every container
on the docker bridge network gets a non-loopback `172.17.x.x` address, and the guard is
user-level and repo-independent. Version not recorded (third-party: the Claude Code Bash-tool
hook). Cause of the allowlist's existence is not documented; the README states the behaviour
without rationale.

[^e2e-readme]: scripts/e2e/README.md, ground rule 3 ("The Bash-tool `curl` hook blocks
non-loopback hosts"), including the `docker exec llmm-e2e-ha curl -sS localhost:8123/...`
workaround and the python/urllib alternative.

## Verify

- `scripts/e2e/README.md` :: `blocks non-loopback hosts`
