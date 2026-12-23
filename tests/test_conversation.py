"""Tests for the backend-agnostic LLM Middleman conversation entity (LLMM-005).

These drive a **fake adapter** whose ``stream_turn`` yields scripted deltas or raises
scripted exceptions — no real backend is touched (that is the adapter tickets' job).
The focus is the entity's contract: the never-hangs guard, timeout helper,
continue_conversation override, and memory-scope key derivation.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components import conversation
from homeassistant.components.conversation import ConversationEntityFeature
from homeassistant.config_entries import SOURCE_REAUTH, ConfigSubentry
from homeassistant.const import CONF_LLM_HASS_API, CONF_PROMPT, MATCH_ALL
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import intent, llm
from homeassistant.helpers import issue_registry as ir

from custom_components.llm_middleman.backends import BACKEND_TO_CLS
from custom_components.llm_middleman.backends.base import (
    BackendAdapter,
    BackendAuthError,
    BackendStreamError,
    DeltaStream,
    TurnContext,
    build_client_timeout,
)
from custom_components.llm_middleman.backends.ollama import OllamaAdapter
from custom_components.llm_middleman.backends.openai_compat import OpenAICompatAdapter
from custom_components.llm_middleman.const import (
    BACKEND_CONVERSE,
    BACKEND_DIFY,
    BACKEND_OPENAI_COMPAT,
    CONF_API_KEY,
    CONF_BASE_URL,
    CONF_MEMORY_SCOPE,
    CONF_TIMEOUT,
    DEFAULT_TIMEOUT,
    DOMAIN,
    ERROR_MESSAGE,
    MAX_TOOL_ITERATIONS,
    MEMORY_SCOPE_AGENT,
    MEMORY_SCOPE_CONVERSATION,
    MEMORY_SCOPE_DEVICE,
    UNREACHABLE_ISSUE_THRESHOLD,
)
from custom_components.llm_middleman.conversation import LLMMiddlemanConversationEntity

from .conftest import FakeLLMApi, FakeStreamResponse, MockChatLog, collect
from .live_backend import ScriptedBackend, run_pipeline_turn, setup_agent, speech


class FakeAdapter(BackendAdapter):
    """Adapter test double: scripted deltas / exception, records the TurnContext."""

    backend_type = "fake"

    def __init__(
        self,
        hass: HomeAssistant,
        session: aiohttp.ClientSession,
        connection_data: Mapping[str, Any],
    ) -> None:
        super().__init__(hass, session, connection_data)
        self.deltas: list[conversation.AssistantContentDeltaDict] = []
        self.exc: Exception | None = None
        self.raise_after: int = 0
        self.set_continue: bool = False
        self.received_ctx: TurnContext | None = None
        self.received_text: str | None = None

    @classmethod
    async def async_validate_connection(cls, hass: HomeAssistant, data: Mapping[str, Any]) -> None:
        return None

    async def stream_turn(
        self,
        chat_log: conversation.ChatLog,
        user_input: conversation.ConversationInput,
        ctx: TurnContext,
    ) -> DeltaStream:
        self.received_ctx = ctx
        self.received_text = user_input.text
        if self.set_continue:
            ctx.continue_conversation = True
        for index, delta in enumerate(self.deltas):
            if self.exc is not None and index >= self.raise_after:
                raise self.exc
            yield delta
        if self.exc is not None and self.raise_after >= len(self.deltas):
            raise self.exc


def _make_adapter(hass: HomeAssistant, **script: Any) -> FakeAdapter:
    adapter = FakeAdapter(hass, MagicMock(), {})
    for key, value in script.items():
        setattr(adapter, key, value)
    return adapter


def _make_entity(
    hass: HomeAssistant,
    adapter: BackendAdapter,
    *,
    subentry_data: Mapping[str, Any] | None = None,
    subentry_id: str = "sub-1",
) -> LLMMiddlemanConversationEntity:
    entry = MagicMock()
    entry.runtime_data = adapter
    subentry = MagicMock(spec=ConfigSubentry)
    subentry.subentry_id = subentry_id
    subentry.title = "Agent"
    subentry.data = dict(subentry_data) if subentry_data is not None else {}
    entity = LLMMiddlemanConversationEntity(entry, subentry)
    entity.entity_id = "conversation.test"
    entity.hass = hass
    return entity


def _user_input(
    *, device_id: str | None = None, extra_system_prompt: str | None = None
) -> conversation.ConversationInput:
    return conversation.ConversationInput(
        text="hello",
        context=Context(),
        conversation_id="mock-conversation-id",
        device_id=device_id,
        satellite_id=None,
        language="en",
        agent_id="conversation.test",
        extra_system_prompt=extra_system_prompt,
    )


# --- static attributes -------------------------------------------------------


def test_static_attributes(hass: HomeAssistant) -> None:
    """Streaming on, all languages, unique_id + device_info key on the subentry."""
    entity = _make_entity(hass, _make_adapter(hass), subentry_id="sub-xyz")
    assert entity.supports_streaming is True
    assert entity.supported_languages == MATCH_ALL
    assert entity.unique_id == "sub-xyz"
    assert entity.device_info is not None
    assert (DOMAIN, "sub-xyz") in entity.device_info["identifiers"]  # pyright: ignore[reportTypedDictNotRequiredAccess]


# --- happy path --------------------------------------------------------------


async def test_streams_deltas_and_builds_result(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """Scripted deltas stream into the chat log; result text == concatenation."""
    adapter = _make_adapter(
        hass,
        deltas=[{"role": "assistant"}, {"content": "Hello "}, {"content": "world"}],
    )
    entity = _make_entity(hass, adapter)

    result = await entity._async_handle_message(_user_input(), mock_chat_log)

    last = mock_chat_log.content[-1]
    assert isinstance(last, conversation.AssistantContent)
    assert last.content == "Hello world"
    assert result.response.speech["plain"]["speech"] == "Hello world"


# --- never-hangs guard -------------------------------------------------------


async def test_guard_silent_end(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """A stream that yields nothing still produces one fallback assistant message."""
    entity = _make_entity(hass, _make_adapter(hass, deltas=[]))

    await entity._async_run_turn(_user_input(), mock_chat_log)

    last = mock_chat_log.content[-1]
    assert isinstance(last, conversation.AssistantContent)
    assert last.content == ERROR_MESSAGE


@pytest.mark.parametrize(
    "deltas",
    [
        [{"role": "assistant"}],
        [{"role": "assistant"}, {"content": ""}],
        [{"content": ""}],
    ],
    ids=["role-only", "empty-content", "no-role-empty-content"],
)
async def test_guard_empty_reply_speaks_fallback(
    hass: HomeAssistant, mock_chat_log: MockChatLog, deltas: list[conversation.AssistantContentDeltaDict]
) -> None:
    """A reply without any content speaks the fallback instead of raising out of the turn."""
    entity = _make_entity(hass, _make_adapter(hass, deltas=deltas))

    result = await entity._async_handle_message(_user_input(), mock_chat_log)

    assert result.response.speech["plain"]["speech"] == ERROR_MESSAGE
    assert result.response.response_type is intent.IntentResponseType.ERROR


async def test_guard_trailing_empty_block_keeps_the_reply(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """An empty block after a real reply is dropped by HA, so the reply stands without a fallback."""
    adapter = _make_adapter(
        hass, deltas=[{"role": "assistant"}, {"content": "done"}, {"role": "assistant"}, {"content": ""}]
    )
    entity = _make_entity(hass, adapter)

    result = await entity._async_handle_message(_user_input(), mock_chat_log)

    assert result.response.speech["plain"]["speech"] == "done"
    assert result.response.response_type is not intent.IntentResponseType.ERROR


@pytest.mark.parametrize(
    "exc",
    [
        ValueError("chunk too big"),
        UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"),
        TimeoutError(),
    ],
)
async def test_guard_exception_before_content(hass: HomeAssistant, mock_chat_log: MockChatLog, exc: Exception) -> None:
    """An exception before any delta yields the fallback and logs; no raise."""
    entity = _make_entity(hass, _make_adapter(hass, deltas=[], exc=exc, raise_after=0))

    with patch("custom_components.llm_middleman.conversation._LOGGER") as logger:
        await entity._async_run_turn(_user_input(), mock_chat_log)

    last = mock_chat_log.content[-1]
    assert isinstance(last, conversation.AssistantContent)
    assert last.content == ERROR_MESSAGE
    logger.exception.assert_called_once()


async def test_guard_exception_after_content(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """Partial content survives AND a fallback message is appended; no raise."""
    adapter = _make_adapter(
        hass,
        deltas=[{"role": "assistant"}, {"content": "partial"}],
        exc=RuntimeError("boom"),
        raise_after=2,
    )
    entity = _make_entity(hass, adapter)

    with patch("custom_components.llm_middleman.conversation._LOGGER") as logger:
        await entity._async_run_turn(_user_input(), mock_chat_log)

    last = mock_chat_log.content[-1]
    assert isinstance(last, conversation.AssistantContent)
    assert last.content == f"partial\n{ERROR_MESSAGE}"
    logger.exception.assert_called_once()


async def test_fallback_result_is_an_error_response(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """A turn answered by the fallback reports an error, not a successful action."""
    entity = _make_entity(hass, _make_adapter(hass, deltas=[], exc=RuntimeError("down"), raise_after=0))

    result = await entity._async_handle_message(_user_input(), mock_chat_log)

    assert result.response.response_type is intent.IntentResponseType.ERROR
    assert result.response.error_code is intent.IntentResponseErrorCode.UNKNOWN
    assert result.response.speech["plain"]["speech"] == ERROR_MESSAGE


async def test_successful_turn_is_not_an_error_response(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """A normally streamed reply keeps HA's default (non-error) response type."""
    entity = _make_entity(hass, _make_adapter(hass, deltas=[{"role": "assistant"}, {"content": "ok"}]))

    result = await entity._async_handle_message(_user_input(), mock_chat_log)

    assert result.response.response_type is intent.IntentResponseType.ACTION_DONE


async def test_fallback_message_uses_the_turn_language(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """The fallback text comes from the integration's translated exception string."""
    entity = _make_entity(hass, _make_adapter(hass, deltas=[]))
    translated = {f"component.{DOMAIN}.exceptions.backend_unavailable.message": "Backend nicht erreichbar."}

    with patch(
        "custom_components.llm_middleman.conversation.translation.async_get_translations",
        AsyncMock(return_value=translated),
    ) as lookup:
        result = await entity._async_handle_message(_user_input(), mock_chat_log)

    assert result.response.speech["plain"]["speech"] == "Backend nicht erreichbar."
    assert lookup.await_args is not None
    assert lookup.await_args.args[1:] == ("en", "exceptions", {DOMAIN})


@pytest.mark.parametrize("status", [401, 500])
async def test_openai_compat_http_error_logs_and_falls_back(
    hass: HomeAssistant, mock_chat_log: MockChatLog, caplog: pytest.LogCaptureFixture, status: int
) -> None:
    """A non-200 from openai_compat is logged with the body excerpt; the user gets the fallback."""
    body = '{"error": {"message": "Incorrect API key provided"}}'
    session = MagicMock()
    session.post = MagicMock(return_value=FakeStreamResponse([], status=status, text=body))
    adapter = OpenAICompatAdapter(hass, session, {CONF_BASE_URL: "http://backend.test", CONF_API_KEY: "sk-secret-key"})
    entity = _make_entity(hass, adapter)

    with caplog.at_level("ERROR"):
        await entity._async_run_turn(_user_input(), mock_chat_log)

    last = mock_chat_log.content[-1]
    assert isinstance(last, conversation.AssistantContent)
    assert last.content == ERROR_MESSAGE
    assert f"HTTP {status}" in caplog.text
    assert "Incorrect API key provided" in caplog.text
    assert "sk-secret-key" not in caplog.text


async def test_guard_injects_role_first(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """A first delta lacking a role gets a leading {'role': 'assistant'} injected."""
    adapter = _make_adapter(hass, deltas=[{"content": "x"}])
    entity = _make_entity(hass, adapter)
    ctx = TurnContext(options={}, memory_key="k")

    collected = await collect(entity._guarded(adapter.stream_turn(mock_chat_log, _user_input(), ctx), ctx, "en"))

    assert collected[0] == {"role": "assistant"}
    assert collected[1] == {"content": "x"}


async def test_empty_delta_passes_untrimmed(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """An empty-string content delta is not dropped by the guard."""
    adapter = _make_adapter(hass, deltas=[{"role": "assistant"}, {"content": ""}, {"content": "a"}])
    entity = _make_entity(hass, adapter)
    ctx = TurnContext(options={}, memory_key="k")

    collected = await collect(entity._guarded(adapter.stream_turn(mock_chat_log, _user_input(), ctx), ctx, "en"))

    assert {"content": ""} in collected
    assert {"content": "a"} in collected


# --- timeouts ----------------------------------------------------------------


def test_build_client_timeout_defaults() -> None:
    """No option → no total; connect and silence both bounded by DEFAULT_TIMEOUT."""
    timeout = build_client_timeout({})
    assert isinstance(timeout, aiohttp.ClientTimeout)
    assert timeout.total is None
    assert timeout.sock_connect == DEFAULT_TIMEOUT
    assert timeout.sock_read == DEFAULT_TIMEOUT


def test_build_client_timeout_per_agent() -> None:
    """The per-agent CONF_TIMEOUT bounds both connecting and each silence; no total."""
    timeout = build_client_timeout({CONF_TIMEOUT: 120})
    assert timeout.total is None
    assert timeout.sock_connect == 120
    assert timeout.sock_read == 120


# --- follow-up listening -----------------------------------------------------


async def test_continue_conversation_override(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """A non-'?' reply + adapter-set ctx.continue_conversation → result flag True."""
    adapter = _make_adapter(
        hass,
        deltas=[{"role": "assistant"}, {"content": "Sure thing."}],
        set_continue=True,
    )
    entity = _make_entity(hass, adapter)

    result = await entity._async_handle_message(_user_input(), mock_chat_log)

    # HA's own '?'-detection is False (reply ends with '.'), so True comes from the override.
    assert mock_chat_log.continue_conversation is False
    assert result.continue_conversation is True


async def test_continue_conversation_default_false(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """No override and a non-'?' reply → follow-up stays off."""
    adapter = _make_adapter(hass, deltas=[{"role": "assistant"}, {"content": "Done."}])
    entity = _make_entity(hass, adapter)

    result = await entity._async_handle_message(_user_input(), mock_chat_log)

    assert result.continue_conversation is False


# --- memory scope ------------------------------------------------------------


@pytest.mark.parametrize(
    ("scope", "device_id", "expected"),
    [
        (MEMORY_SCOPE_CONVERSATION, "dev-9", "mock-conversation-id"),
        (None, None, "mock-conversation-id"),  # absent option defaults to conversation
        (MEMORY_SCOPE_DEVICE, "dev-9", "sub-1:dev-9"),  # per agent: siblings don't share
        (MEMORY_SCOPE_DEVICE, None, "mock-conversation-id"),  # no device → fall back
        (MEMORY_SCOPE_AGENT, "dev-9", "sub-1"),
    ],
)
async def test_memory_key_scopes(
    hass: HomeAssistant,
    mock_chat_log: MockChatLog,
    scope: str | None,
    device_id: str | None,
    expected: str,
) -> None:
    """The derived key the adapter receives matches the configured memory scope."""
    subentry_data: dict[str, Any] = {} if scope is None else {CONF_MEMORY_SCOPE: scope}
    adapter = _make_adapter(hass, deltas=[{"role": "assistant"}, {"content": "ok"}])
    entity = _make_entity(hass, adapter, subentry_data=subentry_data)

    await entity._async_run_turn(_user_input(device_id=device_id), mock_chat_log)

    assert adapter.received_ctx is not None
    assert adapter.received_ctx.memory_key == expected


@pytest.mark.parametrize(
    ("scope", "device_id", "expected"),
    [
        (MEMORY_SCOPE_DEVICE, "dev-9", "dev-9"),
        (MEMORY_SCOPE_DEVICE, None, None),
        (MEMORY_SCOPE_CONVERSATION, "dev-9", None),
        (MEMORY_SCOPE_AGENT, "dev-9", None),
    ],
)
async def test_legacy_memory_key_is_the_pre_subentry_device_key(
    hass: HomeAssistant,
    mock_chat_log: MockChatLog,
    scope: str,
    device_id: str | None,
    expected: str | None,
) -> None:
    """Device scope also hands adapters the old shared key so stored sessions can be adopted."""
    adapter = _make_adapter(hass, deltas=[{"role": "assistant"}, {"content": "ok"}])
    entity = _make_entity(hass, adapter, subentry_data={CONF_MEMORY_SCOPE: scope})

    await entity._async_run_turn(_user_input(device_id=device_id), mock_chat_log)

    assert adapter.received_ctx is not None
    assert adapter.received_ctx.legacy_memory_key == expected


@pytest.mark.parametrize("scope", [MEMORY_SCOPE_CONVERSATION, MEMORY_SCOPE_DEVICE, MEMORY_SCOPE_AGENT])
async def test_turn_context_carries_the_agent_subentry_id(
    hass: HomeAssistant, mock_chat_log: MockChatLog, scope: str
) -> None:
    """Every scope hands adapters the agent's subentry id (the openai prompt-cache key)."""
    adapter = _make_adapter(hass, deltas=[{"role": "assistant"}, {"content": "ok"}])
    entity = _make_entity(hass, adapter, subentry_data={CONF_MEMORY_SCOPE: scope})

    await entity._async_run_turn(_user_input(device_id="dev-9"), mock_chat_log)

    assert adapter.received_ctx is not None
    assert adapter.received_ctx.subentry_id == "sub-1"


# --- provide_llm_data wiring -------------------------------------------------


async def test_provides_llm_data_without_ha_tools(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """llm_api is None (LLMM-014 wires tools); the subentry prompt is forwarded."""
    adapter = _make_adapter(hass, deltas=[{"role": "assistant"}, {"content": "ok"}])
    entity = _make_entity(hass, adapter, subentry_data={CONF_PROMPT: "You are a test agent."})

    with patch.object(mock_chat_log, "async_provide_llm_data", wraps=mock_chat_log.async_provide_llm_data) as spy:
        await entity._async_handle_message(_user_input(extra_system_prompt="be brief"), mock_chat_log)

    args = spy.call_args[0]
    assert args[1] is None  # user_llm_hass_api — LLMM-014 wires tools
    assert args[2] == "You are a test agent."  # user_llm_prompt (subentry CONF_PROMPT)
    assert args[3] == "be brief"  # user_extra_system_prompt (start_conversation support)
    assert mock_chat_log.llm_api is None


async def test_converse_error_is_returned(hass: HomeAssistant) -> None:
    """A pre-flight ConverseError is surfaced as a result, not raised."""
    adapter = _make_adapter(hass, deltas=[{"role": "assistant"}, {"content": "unused"}])
    entity = _make_entity(hass, adapter)

    user_input = MagicMock(spec=conversation.ConversationInput)
    user_input.extra_system_prompt = None
    user_input.as_llm_context.return_value = MagicMock()

    chat_log = MagicMock(spec=conversation.ChatLog)
    chat_log.async_provide_llm_data = AsyncMock(side_effect=conversation.ConverseError("boom", "conv-1", MagicMock()))

    # ConverseError before any streaming; the adapter must not be driven.
    result = await entity._async_handle_message(user_input, chat_log)

    assert isinstance(result, conversation.ConversationResult)
    assert adapter.received_ctx is None


# --- temporal context ---------------------------------------------------------


class _NoTimePrefixAdapter(FakeAdapter):
    wants_time_prefix = False


async def test_time_prefix_added_for_adapters_that_want_it(
    hass: HomeAssistant, mock_chat_log: MockChatLog, freezer: FrozenDateTimeFactory
) -> None:
    """An adapter that forwards only the turn text gets it prefixed with HA's local time."""
    await hass.config.async_update(time_zone="Europe/Berlin")
    freezer.move_to("2026-07-04 10:00:00+00:00")
    adapter = _make_adapter(hass, deltas=[{"role": "assistant"}, {"content": "ok"}])

    await _make_entity(hass, adapter)._async_handle_message(_user_input(), mock_chat_log)

    assert adapter.received_text == "[2026-07-04 12:00:00 CEST] hello"


async def test_time_prefix_skipped_for_adapters_that_opt_out(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """An adapter whose system prompt already carries the time gets the user's text verbatim."""
    adapter = _NoTimePrefixAdapter(hass, MagicMock(), {})
    adapter.deltas = [{"role": "assistant"}, {"content": "ok"}]

    await _make_entity(hass, adapter)._async_handle_message(_user_input(), mock_chat_log)

    assert adapter.received_text == "hello"


def test_time_prefix_opt_out_for_prompt_forwarding_and_replay_presets() -> None:
    """Only presets that forward neither the rendered prompt nor the chat log keep the prefix."""
    assert {cls.backend_type for cls in BACKEND_TO_CLS.values() if cls.wants_time_prefix} == {
        BACKEND_CONVERSE,
        BACKEND_DIFY,
    }


# --- CONTROL feature gating (LLMM-014) ---------------------------------------


def test_control_feature_present_with_llm_api(hass: HomeAssistant) -> None:
    """CONTROL is advertised iff the subentry has an HA LLM API configured."""
    with_api = _make_entity(hass, _make_adapter(hass), subentry_data={CONF_LLM_HASS_API: ["assist"]})
    assert with_api.supported_features is ConversationEntityFeature.CONTROL

    without_api = _make_entity(hass, _make_adapter(hass), subentry_data={})
    assert without_api.supported_features == ConversationEntityFeature(0)

    empty_list = _make_entity(hass, _make_adapter(hass), subentry_data={CONF_LLM_HASS_API: []})
    assert empty_list.supported_features == ConversationEntityFeature(0)


# --- tool loop (LLMM-014) ----------------------------------------------------


class _AlwaysToolAdapter(BackendAdapter):
    """Adapter that emits a fresh tool call every turn — the runaway-backend case."""

    backend_type = "fake"

    def __init__(self, hass: HomeAssistant, session: Any, connection_data: Mapping[str, Any]) -> None:
        super().__init__(hass, session, connection_data)
        self.calls = 0

    @classmethod
    async def async_validate_connection(cls, hass: HomeAssistant, data: Mapping[str, Any]) -> None:
        return None

    async def stream_turn(
        self,
        chat_log: conversation.ChatLog,
        user_input: conversation.ConversationInput,
        ctx: TurnContext,
    ) -> DeltaStream:
        self.calls += 1
        yield {"role": "assistant"}
        yield {"tool_calls": [llm.ToolInput(id=f"c{self.calls}", tool_name="get_time", tool_args={})]}


def _entity_with_adapter(
    hass: HomeAssistant,
    adapter: BackendAdapter,
    *,
    subentry_data: Mapping[str, Any] | None = None,
) -> LLMMiddlemanConversationEntity:
    entry = MagicMock()
    entry.runtime_data = adapter
    subentry = MagicMock(spec=ConfigSubentry)
    subentry.subentry_id = "sub-1"
    subentry.title = "Agent"
    subentry.data = dict(subentry_data) if subentry_data is not None else {}
    entity = LLMMiddlemanConversationEntity(entry, subentry)
    entity.entity_id = "conversation.test"
    entity.hass = hass
    return entity


def _openai_frame(delta: dict[str, Any]) -> bytes:
    return b"data: " + json.dumps({"choices": [{"delta": delta}]}).encode() + b"\r\n\r\n"


async def test_tool_loop_round_trip(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """Two real-adapter round-trips: turn 1 calls a tool, turn 2 answers in text.

    Proves the loop re-enters on an unresponded tool result and breaks when the reply
    carries no tool call, and that the replayed turn-2 body serializes the tool result
    (a non-JSON-native ``datetime``) via ``default=str`` without raising.
    """
    now = datetime(2026, 7, 4, 12, 0, tzinfo=UTC)
    fake_api = FakeLLMApi(result={"now": now})

    turn1 = FakeStreamResponse(
        [
            _openai_frame({"role": "assistant"})
            + _openai_frame(
                {"tool_calls": [{"index": 0, "id": "call_1", "function": {"name": "get_time", "arguments": "{}"}}]}
            )
            + b"data: [DONE]\r\n\r\n"
        ]
    )
    turn2 = FakeStreamResponse([_openai_frame({"content": "It is noon."}) + b"data: [DONE]\r\n\r\n"])
    session = MagicMock()
    session.post = MagicMock(side_effect=[turn1, turn2])
    adapter = OpenAICompatAdapter(hass, session, {CONF_BASE_URL: "http://backend.local", CONF_API_KEY: "k"})
    entity = _entity_with_adapter(hass, adapter, subentry_data={CONF_LLM_HASS_API: ["assist"]})

    async def _provide(*_args: Any, **_kwargs: Any) -> None:
        mock_chat_log.llm_api = cast(llm.APIInstance, fake_api)

    with patch.object(mock_chat_log, "async_provide_llm_data", side_effect=_provide):
        result = await entity._async_handle_message(_user_input(), mock_chat_log)

    # Exactly two provider round-trips (tool turn + answer turn).
    assert session.post.call_count == 2

    # Turn 2's replayed body carries the tool result, datetime serialized via default=str.
    body2 = session.post.call_args_list[1].kwargs["json"]
    tool_messages = [m for m in body2["messages"] if m.get("role") == "tool"]
    assert len(tool_messages) == 1
    assert tool_messages[0]["tool_call_id"] == "call_1"
    assert json.loads(tool_messages[0]["content"]) == {"data": {"now": str(now)}, "error": False}

    # Final spoken answer is the turn-2 text.
    last = mock_chat_log.content[-1]
    assert isinstance(last, conversation.AssistantContent)
    assert last.content == "It is noon."
    assert result.response.speech["plain"]["speech"] == "It is noon."


async def test_text_only_turn_runs_one_iteration(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """A backend that returns plain text (no tool call) drives exactly one round-trip."""
    session = MagicMock()
    session.post = MagicMock(
        side_effect=[FakeStreamResponse([_openai_frame({"content": "Hi."}) + b"data: [DONE]\n\n"])]
    )
    adapter = OpenAICompatAdapter(hass, session, {CONF_BASE_URL: "http://backend.local"})
    entity = _entity_with_adapter(hass, adapter)

    result = await entity._async_handle_message(_user_input(), mock_chat_log)

    assert session.post.call_count == 1
    assert result.response.speech["plain"]["speech"] == "Hi."


async def test_tool_loop_iteration_cap(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """A backend that always calls a tool stops after MAX_TOOL_ITERATIONS with a result."""
    fake_api = FakeLLMApi(result={"ok": True})
    adapter = _AlwaysToolAdapter(hass, MagicMock(), {})
    entity = _entity_with_adapter(hass, adapter, subentry_data={CONF_LLM_HASS_API: ["assist"]})

    async def _provide(*_args: Any, **_kwargs: Any) -> None:
        mock_chat_log.llm_api = cast(llm.APIInstance, fake_api)

    with (
        patch.object(mock_chat_log, "async_provide_llm_data", side_effect=_provide),
        patch("custom_components.llm_middleman.conversation._LOGGER") as logger,
    ):
        result = await entity._async_handle_message(_user_input(), mock_chat_log)

    assert adapter.calls == MAX_TOOL_ITERATIONS  # bounded, no hang
    assert isinstance(result, conversation.ConversationResult)
    assert result.response.speech["plain"]["speech"] == ERROR_MESSAGE
    assert result.response.response_type is intent.IntentResponseType.ERROR
    logger.warning.assert_called_once()


async def test_ollama_tool_loop_round_trip(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """Same two-round loop against the Ollama NDJSON adapter: turn 1 calls a tool
    (native ``message.tool_calls``), turn 2 answers in text.

    Proves the LLMM-014 loop drives Ollama tool turns and that the replayed turn-2
    ``messages[]`` serializes the tool result (a non-JSON-native ``datetime``) via
    ``default=str`` into a ``role: "tool"`` message without raising.
    """
    now = datetime(2026, 7, 4, 12, 0, tzinfo=UTC)
    fake_api = FakeLLMApi(result={"now": now})

    turn1 = FakeStreamResponse(
        [
            b'{"message":{"role":"assistant","content":"",'
            b'"tool_calls":[{"function":{"name":"get_time","arguments":{"tz":"utc"}}}]}}\n'
            b'{"message":{"content":""},"done":true}\n'
        ]
    )
    turn2 = FakeStreamResponse([b'{"message":{"content":"It is noon."},"done":true}\n'])
    session = MagicMock()
    session.post = MagicMock(side_effect=[turn1, turn2])
    adapter = OllamaAdapter(hass, session, {CONF_BASE_URL: "http://ollama.local"})
    entity = _entity_with_adapter(hass, adapter, subentry_data={CONF_LLM_HASS_API: ["assist"]})

    async def _provide(*_args: Any, **_kwargs: Any) -> None:
        mock_chat_log.llm_api = cast(llm.APIInstance, fake_api)

    with patch.object(mock_chat_log, "async_provide_llm_data", side_effect=_provide):
        result = await entity._async_handle_message(_user_input(), mock_chat_log)

    # Exactly two provider round-trips (tool turn + answer turn).
    assert session.post.call_count == 2

    # Turn 2's replayed body carries the tool result, datetime serialized via default=str.
    body2 = session.post.call_args_list[1].kwargs["json"]
    tool_messages = [m for m in body2["messages"] if m.get("role") == "tool"]
    assert len(tool_messages) == 1
    assert json.loads(tool_messages[0]["content"]) == {"data": {"now": str(now)}, "error": False}

    # Final spoken answer is the turn-2 text.
    last = mock_chat_log.content[-1]
    assert isinstance(last, conversation.AssistantContent)
    assert last.content == "It is noon."
    assert result.response.speech["plain"]["speech"] == "It is noon."


# --- reauth + repair-issue signals from the never-hangs guard -----------------------

_ISSUE_ID = "backend_unreachable_entry-1"


def _failing_entity(hass: HomeAssistant, exc: Exception) -> LLMMiddlemanConversationEntity:
    """An entity whose adapter raises ``exc`` before any delta, on a known parent entry."""
    entity = _make_entity(hass, _make_adapter(hass, deltas=[], exc=exc, raise_after=0))
    entity.entry.entry_id = "entry-1"
    entity.entry.title = "Backend"
    return entity


async def _run_turns(entity: LLMMiddlemanConversationEntity, chat_log: MockChatLog, count: int) -> None:
    for _ in range(count):
        await entity._async_run_turn(_user_input(), chat_log)


def _issue(hass: HomeAssistant) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, _ISSUE_ID)


async def test_runtime_auth_error_starts_reauth_and_speaks_fallback(
    hass: HomeAssistant, mock_chat_log: MockChatLog
) -> None:
    """A turn the backend rejects as unauthenticated asks HA to reauth, yet still answers."""
    entity = _failing_entity(hass, BackendAuthError("HTTP 401"))

    with patch.object(entity.entry, "async_start_reauth") as start_reauth:
        result = await entity._async_handle_message(_user_input(), mock_chat_log)

    start_reauth.assert_called_once_with(hass)
    assert result.response.speech["plain"]["speech"] == ERROR_MESSAGE


async def test_non_auth_error_does_not_start_reauth(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """Only a credential rejection triggers reauth, not an ordinary backend failure."""
    entity = _failing_entity(hass, BackendStreamError("HTTP 500"))

    with patch.object(entity.entry, "async_start_reauth") as start_reauth:
        await entity._async_run_turn(_user_input(), mock_chat_log)

    start_reauth.assert_not_called()


async def test_repeated_connection_failures_raise_unreachable_issue(
    hass: HomeAssistant, mock_chat_log: MockChatLog
) -> None:
    """The third consecutive unreachable turn raises a warning repair issue for the entry."""
    entity = _failing_entity(hass, aiohttp.ServerDisconnectedError())

    await _run_turns(entity, mock_chat_log, UNREACHABLE_ISSUE_THRESHOLD)

    issue = _issue(hass)
    assert issue is not None
    assert (issue.severity, issue.is_fixable, issue.translation_key) == (
        ir.IssueSeverity.WARNING,
        False,
        "backend_unreachable",
    )


async def test_fewer_connection_failures_raise_no_issue(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """A transient blip below the threshold is not worth a repair issue."""
    entity = _failing_entity(hass, aiohttp.ServerDisconnectedError())

    await _run_turns(entity, mock_chat_log, UNREACHABLE_ISSUE_THRESHOLD - 1)

    assert _issue(hass) is None


async def test_wrapped_connection_failure_counts_as_unreachable(
    hass: HomeAssistant, mock_chat_log: MockChatLog
) -> None:
    """An adapter that re-raises a transport error (n8n) still counts toward the issue."""
    wrapped = BackendStreamError("n8n request failed")
    wrapped.__cause__ = aiohttp.ServerDisconnectedError()
    entity = _failing_entity(hass, wrapped)

    await _run_turns(entity, mock_chat_log, UNREACHABLE_ISSUE_THRESHOLD)

    assert _issue(hass) is not None


async def test_reachable_failure_resets_the_unreachable_count(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """A turn that reached the backend (an HTTP error) breaks the consecutive-failure run."""
    entity = _failing_entity(hass, aiohttp.ServerDisconnectedError())
    await _run_turns(entity, mock_chat_log, UNREACHABLE_ISSUE_THRESHOLD - 1)
    entity.adapter = _make_adapter(hass, deltas=[], exc=BackendStreamError("HTTP 500"), raise_after=0)
    await _run_turns(entity, mock_chat_log, 1)
    entity.adapter = _make_adapter(hass, deltas=[], exc=aiohttp.ServerDisconnectedError(), raise_after=0)

    await _run_turns(entity, mock_chat_log, 1)

    assert _issue(hass) is None


async def test_successful_turn_clears_the_unreachable_issue(hass: HomeAssistant, mock_chat_log: MockChatLog) -> None:
    """The next turn that reaches the backend deletes the repair issue."""
    entity = _failing_entity(hass, aiohttp.ServerDisconnectedError())
    await _run_turns(entity, mock_chat_log, UNREACHABLE_ISSUE_THRESHOLD)
    entity.adapter = _make_adapter(hass, deltas=[{"role": "assistant"}, {"content": "back"}])

    await _run_turns(entity, mock_chat_log, 1)

    assert _issue(hass) is None


_CONVERSATION_LOGGER = "custom_components.llm_middleman.conversation"
_HELPERS_LOGGER = "custom_components.llm_middleman.helpers"


def _info_messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Every INFO message the reachability helpers logged."""
    return [r.getMessage() for r in caplog.records if r.name == _HELPERS_LOGGER and r.levelno == logging.INFO]


def _answer(adapter: FakeAdapter) -> None:
    """Script ``adapter`` to reach the backend and reply."""
    adapter.exc = None
    adapter.deltas = [{"role": "assistant"}, {"content": "back"}]


async def test_backend_going_unreachable_logs_one_info(
    hass: HomeAssistant, mock_chat_log: MockChatLog, caplog: pytest.LogCaptureFixture
) -> None:
    """The first unreachable turn logs once at info; further failed turns add nothing."""
    entity = _failing_entity(hass, aiohttp.ServerDisconnectedError())
    caplog.set_level(logging.INFO, _HELPERS_LOGGER)

    await _run_turns(entity, mock_chat_log, UNREACHABLE_ISSUE_THRESHOLD + 1)

    assert _info_messages(caplog) == ["Backend of connection Backend is unreachable: Server disconnected"]


async def test_backend_recovering_logs_one_info(
    hass: HomeAssistant, mock_chat_log: MockChatLog, caplog: pytest.LogCaptureFixture
) -> None:
    """The first turn that reaches the backend again logs once at info; later turns add nothing."""
    entity = _failing_entity(hass, aiohttp.ServerDisconnectedError())
    await _run_turns(entity, mock_chat_log, 1)
    _answer(cast(FakeAdapter, entity.adapter))
    caplog.set_level(logging.INFO, _HELPERS_LOGGER)
    caplog.clear()

    await _run_turns(entity, mock_chat_log, 2)

    assert _info_messages(caplog) == ["Backend of connection Backend is reachable again"]


async def test_reachable_backend_logs_no_availability_info(
    hass: HomeAssistant, mock_chat_log: MockChatLog, caplog: pytest.LogCaptureFixture
) -> None:
    """Turns against a backend that never went down log no availability change."""
    entity = _failing_entity(hass, BackendStreamError("HTTP 500"))
    caplog.set_level(logging.INFO, _HELPERS_LOGGER)

    await _run_turns(entity, mock_chat_log, 1)
    _answer(cast(FakeAdapter, entity.adapter))
    await _run_turns(entity, mock_chat_log, 1)

    assert _info_messages(caplog) == []


async def test_first_turn_after_reload_with_open_issue_logs_recovery(
    hass: HomeAssistant, mock_chat_log: MockChatLog, caplog: pytest.LogCaptureFixture
) -> None:
    """A reloaded entry's fresh adapter (count 0) still treats an open repair issue as down."""
    entity = _failing_entity(hass, aiohttp.ServerDisconnectedError())
    await _run_turns(entity, mock_chat_log, UNREACHABLE_ISSUE_THRESHOLD)
    entity.adapter = _make_adapter(hass, deltas=[{"role": "assistant"}, {"content": "back"}])
    caplog.set_level(logging.INFO, _HELPERS_LOGGER)
    caplog.clear()

    await _run_turns(entity, mock_chat_log, 1)

    assert (_issue(hass), _info_messages(caplog)) == (None, ["Backend of connection Backend is reachable again"])


async def test_agents_on_one_connection_share_availability(
    hass: HomeAssistant, mock_chat_log: MockChatLog, caplog: pytest.LogCaptureFixture
) -> None:
    """Reachability is per connection: one agent's outage and a sibling's recovery log once each."""
    first = _failing_entity(hass, aiohttp.ServerDisconnectedError())
    second = _make_entity(hass, first.adapter, subentry_id="sub-2")
    second.entry = first.entry
    caplog.set_level(logging.INFO, _HELPERS_LOGGER)

    await _run_turns(first, mock_chat_log, 1)
    await _run_turns(second, mock_chat_log, 1)
    _answer(cast(FakeAdapter, first.adapter))
    await _run_turns(second, mock_chat_log, 1)
    await _run_turns(first, mock_chat_log, 1)

    assert _info_messages(caplog) == [
        "Backend of connection Backend is unreachable: Server disconnected",
        "Backend of connection Backend is reachable again",
    ]


async def test_unreachable_turn_is_not_logged_as_error(
    hass: HomeAssistant, mock_chat_log: MockChatLog, caplog: pytest.LogCaptureFixture
) -> None:
    """A transport failure is the expected outage the info line reports, so no per-turn error."""
    entity = _failing_entity(hass, aiohttp.ServerDisconnectedError())

    await _run_turns(entity, mock_chat_log, 2)

    assert [r for r in caplog.records if r.name == _CONVERSATION_LOGGER and r.levelno >= logging.WARNING] == []


async def test_reached_backend_failure_is_logged_as_error(
    hass: HomeAssistant, mock_chat_log: MockChatLog, caplog: pytest.LogCaptureFixture
) -> None:
    """A failure after reaching the backend is unexpected and keeps its error with traceback."""
    entity = _failing_entity(hass, BackendStreamError("HTTP 500"))

    await _run_turns(entity, mock_chat_log, 1)

    errors = [r for r in caplog.records if r.name == _CONVERSATION_LOGGER and r.levelno == logging.ERROR]
    assert [(r.getMessage(), r.exc_info is not None) for r in errors] == [
        ("Backend stream failed; returning fallback message", True)
    ]


async def test_runtime_401_starts_one_reauth_flow(hass: HomeAssistant, live_backend: ScriptedBackend) -> None:
    """Repeated 401 turns against a live backend open exactly one reauth flow; each is voiced."""
    live_backend.serve(BACKEND_OPENAI_COMPAT, ["unused"], status=401)
    entry, entity_id = await setup_agent(hass, BACKEND_OPENAI_COMPAT, live_backend.base_url)

    first = await run_pipeline_turn(hass, entity_id)
    second = await run_pipeline_turn(hass, entity_id)
    await hass.async_block_till_done()

    assert (speech(first), speech(second)) == (ERROR_MESSAGE, ERROR_MESSAGE)
    assert len(list(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))) == 1
