from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_settings import AISettings
from app.models.conversation import Conversation
from app.services.ai_service import (
    _append_message,
    _build_system_message,
    _execute_tool,
    _get_db_settings,
    _load_history,
    _truncate,
    build_provider,
    clear_conversation,
    get_conversation_list,
)
from app.services.ai_providers.base import AIProvider, AIResponse, Message, ToolDef


class DummyProvider(AIProvider):
    def __init__(self, api_key="k", model="m", base_url=None):
        super().__init__(api_key, model, base_url)

    async def chat(self, messages, tools, temperature=0.7, max_tokens=1024):
        return AIResponse(content="dummy response", tokens_in=5, tokens_out=3)


class TestAIService:
    @pytest.mark.asyncio
    async def test_ensure_db_settings_returns_empty_when_no_row(self, db: AsyncSession):
        result = await _get_db_settings(db)
        assert result == {}

    @pytest.mark.asyncio
    async def test_ensure_db_settings_returns_row_when_enabled(self, db: AsyncSession):
        s = AISettings(provider="openai", model="gpt-4", enabled=True, system_prompt="Be helpful")
        db.add(s)
        await db.flush()
        result = await _get_db_settings(db)
        assert result["provider"] == "openai"
        assert result["model"] == "gpt-4"
        assert result["enabled"] is True
        assert "system_prompt" in result

    @pytest.mark.asyncio
    async def test_ensure_db_settings_returns_empty_when_disabled(self, db: AsyncSession):
        s = AISettings(provider="openai", model="gpt-4", enabled=False)
        db.add(s)
        await db.flush()
        result = await _get_db_settings(db)
        assert result == {}

    def test_build_system_message_default(self):
        msg = _build_system_message({})
        assert "Riyadh" in msg
        assert "tool" in msg.lower() or "MCP" in msg

    def test_build_system_message_custom(self):
        msg = _build_system_message({"system_prompt": "You are a bot"})
        assert "You are a bot" in msg

    @pytest.mark.asyncio
    async def test_build_provider_none_when_disabled(self):
        with patch("app.services.ai_service.settings.ai_enabled", False):
            result = await build_provider(AsyncMock())
            assert result is None

    @pytest.mark.asyncio
    async def test_execute_tool_unknown(self):
        result = await _execute_tool("nonexistent", {}, AsyncMock())
        assert "error" in result

    @pytest.mark.asyncio
    async def test_execute_tool_known(self):
        result = await _execute_tool("health", {}, AsyncMock())
        assert result is not None

    def test_truncate_short(self):
        assert _truncate("hello") == "hello"

    def test_truncate_long(self):
        long_str = "x" * 5000
        result = _truncate(long_str, limit=100)
        assert len(result) < 200
        assert "truncated" in result
        assert "5000" in result


class TestDBConversationStore:
    @pytest.mark.asyncio
    async def test_append_and_load(self, db: AsyncSession):
        await _append_message(db, "test_conv", "user", "hello", user_id=1)
        await _append_message(db, "test_conv", "assistant", "hi", user_id=1)
        await db.flush()
        history = await _load_history(db, "test_conv", user_id=1)
        assert len(history) == 2
        assert history[0]["role"] == "user"
        assert history[0]["content"] == "hello"
        assert history[1]["role"] == "assistant"
        assert history[1]["content"] == "hi"

    @pytest.mark.asyncio
    async def test_append_with_tool_calls(self, db: AsyncSession):
        await _append_message(db, "tc_conv", "assistant", "", tool_calls=[{"id": "c1", "name": "ping", "arguments": "{}"}])
        await _append_message(db, "tc_conv", "tool", '{"ok":true}', tool_call_id="c1", tool_name="ping", tool_arguments="{}")
        await db.flush()
        history = await _load_history(db, "tc_conv")
        assert len(history) == 2
        assert history[0]["tool_calls"] == [{"id": "c1", "name": "ping", "arguments": "{}"}]
        assert history[1]["tool_call_id"] == "c1"

    @pytest.mark.asyncio
    async def test_clear_conversation(self, db: AsyncSession):
        await _append_message(db, "clear_conv", "user", "hello")
        await db.flush()
        await clear_conversation(db, "clear_conv")
        history = await _load_history(db, "clear_conv")
        assert len(history) == 0

    @pytest.mark.asyncio
    async def test_multiple_conversations(self, db: AsyncSession):
        await _append_message(db, "conv_a", "user", "msg1")
        await _append_message(db, "conv_b", "user", "msg2")
        await db.flush()
        hist_a = await _load_history(db, "conv_a")
        hist_b = await _load_history(db, "conv_b")
        assert len(hist_a) == 1
        assert hist_a[0]["content"] == "msg1"
        assert len(hist_b) == 1
        assert hist_b[0]["content"] == "msg2"
        await clear_conversation(db, "conv_a")
        assert len(await _load_history(db, "conv_a")) == 0
        assert len(await _load_history(db, "conv_b")) == 1

    @pytest.mark.asyncio
    async def test_get_conversation_list(self, db: AsyncSession):
        await _append_message(db, "list_a", "user", "first query here")
        await _append_message(db, "list_a", "assistant", "answer")
        await _append_message(db, "list_b", "user", "second query")
        await db.flush()
        convos = await get_conversation_list(db)
        assert len(convos) >= 2
        queries = [c["last_query"] for c in convos]
        assert any("first query" in q for q in queries)
        assert any("second query" in q for q in queries)
