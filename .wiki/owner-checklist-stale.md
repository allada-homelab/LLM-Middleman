---
type: gotcha
title: OWNER-CHECKLIST.md is stale; HANDOFF.md is the current remainder
description: Asked "what work remains?", do not trust docs/implementation/OWNER-CHECKLIST.md — it is frozen at the v1.0.0 closeout and lists shipped items as future; HANDOFF.md is the current remainder.
tags: [maintenance, home-assistant]
generated: {by: okf-wiki/unknown, at: 2026-12-04T20:41:29Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:41:26Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/unknown, at: 2026-12-04T20:41:29Z, commit: 11fb9b32c7c1}
sources:
  - {id: s1, resource: docs/implementation/OWNER-CHECKLIST.md, title: "Frozen at v1.0.0 closeout: fast-follow roadmap still lists Dify presets, AI Task, token stats as future"}
  - {id: s2, resource: docs/implementation/HANDOFF.md, title: Tracks the owner-run remainder against the latest release (v1.5.0)}
  - {id: s3, resource: docs/implementation/README.md, title: Records Dify tier-1 LLMM-021 (#101) and AI Task generate_data LLMM-023 (#106) shipped; Anthropic/Responses presets dropped (HA core ships them)}
  - {id: s4, resource: AGENTS.md, title: Points at HANDOFF.md as the current owner-run remainder; never flags OWNER-CHECKLIST.md's staleness}
---

# OWNER-CHECKLIST.md is stale; HANDOFF.md is the current remainder

## Symptom

Asked "what work remains?", `docs/implementation/OWNER-CHECKLIST.md` reads as the
authoritative answer — "Everything agent-runnable is done and merged" [^s1] — but it was
written at the v1.0.0 closeout and never updated since.

## What fails

Trusting the checklist's "Fast-follow roadmap" as future work [^s1]. `docs/implementation/README.md`
records several of those items as done or decided against: token stats via the conversation
trace, Dify tier-1 LLMM-021 (#101, in review waiting on owner rows), and AI Task
`generate_data` LLMM-023 (#106, same) all shipped [^s2][^s3]; the Anthropic and
OpenAI Responses-API presets were dropped because HA core ships `anthropic` and
`openai_conversation` [^s3]. Planning from the checklist would re-build shipped features
or resurrect dropped ones.

## What works

`docs/implementation/HANDOFF.md` is the live remainder list: it tracks the owner-run rows
against the latest release (v1.5.0 at time of writing) and the standing orchestration rules
[^s2]. `AGENTS.md` points there ("HANDOFF.md (current owner-run remainder)") [^s4].

## Why

The checklist is a v1.0.0 closeout artifact — its body still describes the brands PR and
three-check plan from that era. Nothing in `AGENTS.md` warns that it is superseded [^s4],
so the trap is silent. Version context: repo at v1.5.0.

## Verify

- `docs/implementation/OWNER-CHECKLIST.md` :: `Everything agent-runnable is done`
