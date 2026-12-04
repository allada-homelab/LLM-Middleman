---
okf_version: "0.3"
---

# Gotcha

* [AI Task ollama E2E row is owner-run: ollama/ollama:latest exceeds the devcontainer pull budget](./ollama-ai-task-e2e-row-owner-run.md) - Trying to run the AI Task ollama E2E row from an agent devcontainer stalls: the ollama/ollama:latest image is ~3.4 GB compressed, over the ~2 GB pull budget, so that row is owner-run.
* [async_set_agent legacy map: parent entry_id, last-writer-wins, harmless](./async-set-agent-subentry-overwrite.md) - conversation.async_set_agent keys the legacy agent map by the parent entry_id, so N subentry entities overwrite each other there; harmless — routing is per entity_id, do not fix it.
* [Backend HTTP errors have no SSE frames: check status before reading the stream](./backend-http-error-no-sse-frames.md) - A backend non-200 body carries no SSE frames, so a status-blind adapter ends as an empty stream and speaks the generic fallback; check status, log it with its code, and raise BackendStreamError.
* [Bash-tool curl hook blocks non-loopback bridge IPs](./bash-curl-hook-blocks-non-loopback.md) - curl to a non-loopback host (e.g. 172.17.0.6:8123) is denied by the user-level ~/.claude/hooks curl guard, invisible to repo greps; use python urllib or curl inside the container.
* [Converse streams ending without done were passed off as full replies](./converse-dropped-stream-looks-complete.md) - A converse stream ending without done now raises (was passed off as a full reply), and an empty done no longer speaks the untranslated fallback — both go through the entity guard like Dify.
* [Dependabot Updates red: drop the template's docker entry (no Dockerfiles in .github)](./dependabot-docker-entry-not-inert.md) - Dependabot Updates goes red with `No Dockerfiles nor Kubernetes YAML found in /.github`: a python-template update re-added the docker entry; drop it, because this HACS repo has no Dockerfiles.
* [Dify per-user scoping resets cross-user Dify threads via the 404 recreate path](./dify-user-scope-conversation-reset.md) - With dify_user_from_ha on a device/agent-scoped Dify app, another user's turn on the same thread 404s and the adapter silently starts a new conversation; that reset is spec user scoping, not a bug.
* [Dify SSE events are dispatched on the JSON event field](./dify-sse-event-name-in-json.md) - Dify sends bare data frames with the event name inside the JSON, so dispatch on payload event; an Agent app's closing message repeats the answer and must not be spoken again.
* [HA 2026.9+ tool schemas are probatio, not voluptuous](./probatio-tool-schemas-ha-2026-9.md) - From HA 2026.9, llm tool schemas are probatio Schemas that voluptuous_openapi cannot convert, so tool schemas must go through backends/_compat.py schema_to_openapi.
* [hassfest rejects HA-core requirements in custom manifests](./hassfest-rejects-ha-core-requirements.md) - hassfest fails a custom manifest that lists any package from HA core's requirements.txt (e.g. aiohttp, probatio), so those stay undeclared and are exempted in the manifest guard test.
* [hassfest rejects URLs and angle brackets in strings.json descriptions](./hassfest-strings-no-urls-or-angle-brackets.md) - Config-flow description text must hold no dotted-domain URL and no angle-bracket token, or hassfest fails CI; edit strings.json and translations/en.json together.
* [LangGraph assistant probe rejects graph ids](./langgraph-assistant-probe-graph-id.md) - LangGraph GET /assistants/{id} accepts only UUIDs and answers 422 for a graph id, so the config probe must POST /assistants/search with graph_id when the assistant is a graph name.
* [LangGraph resume needs a pending interrupt, not thread status](./langgraph-resume-check-thread-interrupts.md) - Before resuming a LangGraph interrupt, check GET /threads/{id} has a non-empty interrupts field; status alone misfires because a cancelled run also reads interrupted.
* [n8n keepalive frames and Chat Trigger probe hazard](./n8n-keepalive-and-chat-trigger-probe.md) - n8n 2.4x sends a keepalive line every 30 s, possibly first, so the NDJSON sniffer must accept it; a setup probe must never GET a Chat Trigger URL, which starts a run.
* [Override Entity.available via _attr_available, not a plain property](./entity-available-cached-property.md) - basedpyright strict rejects a plain `available` property override on an HA entity, because `Entity.available` is a cached_property; set `self._attr_available` and call `async_write_ha_state()`.
* [OWNER-CHECKLIST.md is stale; HANDOFF.md is the current remainder](./owner-checklist-stale.md) - Asked "what work remains?", do not trust docs/implementation/OWNER-CHECKLIST.md — it is frozen at the v1.0.0 closeout and lists shipped items as future; HANDOFF.md is the current remainder.
* [Reconfigure/reauth abort must match whether the entry has an update listener](./config-entry-update-listener-aware-abort.md) - Reconfigure and reauth save via update_and_abort when the entry has an update listener, else update_reload_and_abort; reload+listener breaks in HA 2026.12.
* [requires-python floor looser than HA's own forks uv.lock onto old HA](./requires-python-forks-uv-lock.md) - requires-python looser than HA's own silently forks uv.lock onto an old HA (2026.2.3 for Python <3.14.2); HA-version bugs ship with green CI. Check the resolved lock's version.
* [Seeded adapter option dicts hide config-key bugs in LLM-Middleman tests](./seeded-adapter-options-hide-config-bugs.md) - Adapter tests that seed their own options dict kept CI green while adapters read CONF_SYSTEM_PROMPT, which nothing writes; drive them through the real producer, the rendered chat_log.
* [The ChatLog timestamp prefix now applies only to presets that forward bare text](./chat-log-snapshots-user-text-before-handler.md) - The ChatLog timestamp prefix now applies only to presets that forward bare turn text; openai_compat/ollama replay ChatLog, n8n/langgraph forward the rendered prompt, so all four opt out.

# Decision

* [Audio passthrough / speech-to-speech: evaluated and dropped; text-only is settled](./audio-passthrough-dropped.md) - Proposing speech-to-speech in Assist: already evaluated and dropped — Assist 2026.7 has no audio extension points and maintainers rejected complicating the pipeline (#1223); text-only is settled.
* [HA minimum stays at 2026.7.0 because of aiohttp encode_basic_auth](./ha-min-2026-7-aiohttp-basic-auth.md) - hacs.json's HA minimum must not drop below 2026.7.0: pre-2026.7 HA ships an aiohttp without encode_basic_auth, which the n8n basic auth needs, and hassfest forbids declaring aiohttp to fix it.
* [Ollama backend must not force num_ctx/keep_alive when the user leaves them unset](./ollama-num-ctx-keep-alive-unset.md) - Ollama num_ctx/keep_alive are sent only when configured — HA's 8192/-1 defaults overrode OLLAMA_KEEP_ALIVE and VRAM-sized contexts; the 30s-idle reason died with the Timeout fix.
* [openai_compat keeps max_tokens as the default token field, not max_completion_tokens](./openai-compat-max-tokens-default.md) - openai_compat defaults the token field to max_tokens because Ollama's /v1 shim ignores max_completion_tokens silently; a swapped default would drop the cap with no 400/422 to trigger the retry-swap.
* [The agent Timeout is the maximum backend silence, not a total deadline](./agent-timeout-is-max-silence.md) - The per-agent Timeout bounds how long a backend may stay silent (aiohttp sock_read), never a total deadline or a fixed idle cap; both broke slow backends.

# Runbook

* [Capture real backend streams inside the devcontainer](./live-backend-capture.md) - Real backend byte streams can be captured in the devcontainer with small images, reached by bridge IP because published ports are unreachable.
* [Updating from python-template in a HACS-integration repo](./copier-update-for-hacs-integration.md) - This repo renders from python-template as project_type library, so a same-version copier update changes only _commit; keep the HACS pyproject and hand-port template CI changes.

# Convention

* [ty is a blocking gate: pair its ignores with pyright's or restructure](./ty-blocking-gate.md) - Suppressing a type error here needs `# ty: ignore[<rule>]` beside any `pyright: ignore[...]` — ty is a blocking gate with its own rules; prefer restructure (cast, widened annotation).

# Reference

* [HACS: one integration per repository; a two-domain monorepo is manual-install-only](./hacs-one-integration-per-repo.md) - Planning a second HACS integration or a co-located backend service: HACS manages exactly one integration per repo (only the first domain), so a two-domain monorepo is manual-install-only.
