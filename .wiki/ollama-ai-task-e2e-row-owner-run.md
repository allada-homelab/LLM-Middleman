---
type: gotcha
title: "AI Task ollama E2E row is owner-run: ollama/ollama:latest exceeds the devcontainer pull budget"
description: "Trying to run the AI Task ollama E2E row from an agent devcontainer stalls: the ollama/ollama:latest image is ~3.4 GB compressed, over the ~2 GB pull budget, so that row is owner-run."
tags: [e2e, adapters, maintenance]
generated: {by: okf-wiki/pi, at: 2026-12-04T20:45:03Z}
verified:
  - {by: okf-wiki/unknown, at: 2026-12-04T20:42:21Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/unknown, at: 2026-12-04T20:42:23Z, commit: 11fb9b32c7c1}
  - {by: okf-wiki/pi, at: 2026-12-04T20:45:03Z, commit: 11fb9b32c7c1}
sources:
  - {id: aitask, resource: docs/implementation/e2e-results/ai-task.md}
  - {id: llmm023, resource: docs/implementation/tickets/LLMM-023-ai-task-generate-data.md, title: "Live rows are owner-run: the ollama/ollama image is ~3.4 GB compressed, over the devcontainer's pull budget"}
  - {id: ollama, resource: ollama/ollama:latest (version not recorded)}
---

# AI Task ollama E2E row is owner-run: ollama/ollama:latest exceeds the devcontainer pull budget

## Symptom

The AI Task `generate_data` live rows are recorded as "all rows NOT RUN (owner-run)" in
`docs/implementation/e2e-results/ai-task.md` [^aitask]. An agent trying to run the ollama row
from a devcontainer session cannot get the image pulled.

## What fails

Pulling `ollama/ollama:latest` in an agent session blows the budget: the amd64 image is
~3.4 GB compressed, over the ~2 GB pull budget for agent sessions, and no other live backend
was available [^aitask]. Observed on `ollama/ollama:latest`, version not recorded.

## What works

The owner runs the row against a throwaway HA following the recipe in the same document
[^aitask]. Unit coverage for every acceptance criterion already runs on both CI legs
(`tests/test_ai_task.py`, `tests/test_config_flow_ai_task.py`), so the unrun row does not
leave the component unverified.

## Why

The pull budget (~2 GB per agent session) is smaller than the compressed image (~3.4 GB), and
no alternative live backend exists to substitute [^aitask]. The restriction is recorded in
docs/implementation/e2e-results/ai-task.md and the LLMM-023 ticket [^llmm023] — it is not restated in `scripts/e2e/README.md`,
`scripts/e2e/E2E-ENABLEMENT-GUIDE.md` (which mentions only the ~1 GB model pull for Tier 0), or
`AGENTS.md`. The ~3.4 GB figure is not confirmed durable: image size may change with future
ollama releases, so re-check before treating it as fixed.

[^aitask]: docs/implementation/e2e-results/ai-task.md — "the `ollama/ollama:latest` amd64 image is ~3.4 GB compressed, over the ~2 GB pull budget for agent sessions. No other live backend was available."
[^llmm023]: docs/implementation/tickets/LLMM-023-ai-task-generate-data.md — "Live rows (Verification below) are **owner-run**: the `ollama/ollama` image is ~3.4 GB compressed, over the devcontainer's pull budget."

## Verify

- `docs/implementation/e2e-results/ai-task.md` :: `3.4 GB`
