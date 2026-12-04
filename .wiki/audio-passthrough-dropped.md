---
type: decision
title: "Audio passthrough / speech-to-speech: evaluated and dropped; text-only is settled"
description: "Proposing speech-to-speech in Assist: already evaluated and dropped — Assist 2026.7 has no audio extension points and maintainers rejected complicating the pipeline (#1223); text-only is settled."
tags: [home-assistant, conversation, maintenance]
generated: {by: okf-wiki/unknown, at: 2026-12-04T20:42:10Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:42:04Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/unknown, at: 2026-12-04T20:42:10Z, commit: 11fb9b32c7c1}
sources:
  - {id: decision-log, resource: docs/knowledge/05-architecture-decisions-and-tradeoffs.md, note: "Decision 0 records the rationale and cites arch discussion #1223 (closed Nov 2025)."}
  - {id: handoff-brief, resource: docs/external-agent-handoff/implementation-brief.md, note: "Restates only the conclusion (\"evaluated and dropped — unsupported in Assist 2026.7\") without the #1223 citation."}
  - {id: agents-md, resource: AGENTS.md, note: States the integration is "text-only" but gives no reason.}
---

# Audio passthrough / speech-to-speech: evaluated and dropped; text-only is settled

## Decision

The shim is text-only: HA does STT and TTS, and the shim forwards *text* to the external agent and
streams *text* back. An audio-passthrough / speech-to-speech mode (Mode A) was evaluated and
dropped; do not propose it again. Real-world speech-to-speech projects run entirely outside
Assist, per the decision log.[^decision-log]

## Why

Speech-to-speech is not supported in Assist 2026.7: the staged pipeline
(`wake → stt → conversation → tts`) has no audio-in/audio-out extension point, and the maintainers
explicitly rejected complicating it (architecture discussion #1223, closed Nov 2025).[^decision-log]
Text-only keeps the integration in the blessed shape, and streaming TTS (Decision 5) still yields
~0.5 s time-to-first-audio.[^decision-log] AGENTS.md and the handoff brief both restate the
conclusion but not the reason; this concept preserves the rationale and citation.[^agents-md]
[^handoff-brief]

Caveat: the content of HA discussion #1223 was not re-verified live; the citation comes from the
decision log. Cause of the drop unconfirmed beyond what the log records.

## Rejected alternatives

Audio passthrough / speech-to-speech inside the integration.[^decision-log]

## Revisit when

HA Assist gains an audio-in/out extension point.

[^decision-log]: docs/knowledge/05-architecture-decisions-and-tradeoffs.md — Decision 0.
[^handoff-brief]: docs/external-agent-handoff/implementation-brief.md — contract summary.
[^agents-md]: AGENTS.md — "streaming text-only `ConversationEntity`".

## Verify

- `docs/knowledge/05-architecture-decisions-and-tradeoffs.md` :: `Decision 0 — Text-only scope (audio passthrough dropped)`
- `docs/external-agent-handoff/implementation-brief.md` :: `Audio never reaches you`
