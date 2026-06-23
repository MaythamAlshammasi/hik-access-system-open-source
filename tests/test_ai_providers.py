import json

import httpx
import pytest
from pytest_httpx import HTTPXMock

from app.services.ai_providers import (
    AIProvider,
    AIResponse,
    Message,
    ToolDef,
    OpenAICompatibleProvider,
    AnthropicProvider,
    GeminiProvider,
    get_provider,
)


class TestToolDef:
    def test_to_openai_tool(self):
        td = ToolDef(name="test_tool", description="A test tool", parameters={"type": "object", "properties": {}})
        result = td.to_openai_tool()
        assert result["type"] == "function"
        assert result["function"]["name"] == "test_tool"
        assert result["function"]["description"] == "A test tool"

    def test_get_provider_known(self):
        assert get_provider("openrouter") is OpenAICompatibleProvider
        assert get_provider("openai") is OpenAICompatibleProvider
        assert get_provider("anthropic") is AnthropicProvider
        assert get_provider("gemini") is GeminiProvider
        assert get_provider("local") is OpenAICompatibleProvider

    def test_get_provider_unknown(self):
        with pytest.raises(ValueError):
            get_provider("nonexistent")


class TestOpenAICompatibleProvider:
    @pytest.mark.asyncio
    async def test_chat_success(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            status_code=200,
            json={
                "choices": [{
                    "message": {"content": "Hello!", "tool_calls": []},
                    "finish_reason": "stop",
                }],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )
        provider = OpenAICompatibleProvider(api_key="test-key", model="test-model", base_url="https://test.api/v1")
        result = await provider.chat(
            messages=[Message(role="user", content="Hi")],
            tools=[ToolDef(name="ping", description="ping tool", parameters={"type": "object", "properties": {}})],
        )
        assert result.content == "Hello!"
        assert result.tokens_in == 10
        assert result.tokens_out == 5
        assert result.finish_reason == "stop"

    @pytest.mark.asyncio
    async def test_chat_with_tool_call(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            status_code=200,
            json={
                "choices": [{
                    "message": {
                        "content": "",
                        "tool_calls": [{
                            "id": "call_1",
                            "function": {"name": "ping", "arguments": json.dumps({"msg": "hello"})},
                        }],
                    },
                    "finish_reason": "tool_calls",
                }],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )
        provider = OpenAICompatibleProvider(api_key="test-key", model="test-model", base_url="https://test.api/v1")
        result = await provider.chat(
            messages=[Message(role="user", content="Call ping")],
            tools=[ToolDef(name="ping", description="ping tool", parameters={"type": "object", "properties": {}})],
        )
        assert len(result.tool_calls) == 1
        assert result.tool_calls[0]["name"] == "ping"
        assert result.tool_calls[0]["arguments"] == json.dumps({"msg": "hello"})

    @pytest.mark.asyncio
    async def test_chat_api_error(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(status_code=401, json={"error": "unauthorized"})
        provider = OpenAICompatibleProvider(api_key="bad-key", model="m", base_url="https://test.api/v1")
        with pytest.raises(RuntimeError, match="OpenAI-compatible API error 401"):
            await provider.chat(messages=[Message(role="user", content="Hi")], tools=[])

    @pytest.mark.asyncio
    async def test_uses_default_base_url_openrouter(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            status_code=200,
            json={"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}], "usage": {}},
        )
        provider = OpenAICompatibleProvider(api_key="k", model="m")
        assert provider.base_url == "https://openrouter.ai/api/v1"
        await provider.chat(messages=[Message(role="user", content="Hi")], tools=[])


class TestAnthropicProvider:
    @pytest.mark.asyncio
    async def test_chat_success(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            status_code=200,
            json={
                "content": [{"type": "text", "text": "Hello!"}],
                "stop_reason": "end_turn",
                "usage": {"input_tokens": 10, "output_tokens": 5},
            },
        )
        provider = AnthropicProvider(api_key="test-key", model="claude-3-haiku")
        result = await provider.chat(
            messages=[Message(role="user", content="Hi")],
            tools=[ToolDef(name="ping", description="ping", parameters={"type": "object", "properties": {}})],
        )
        assert result.content == "Hello!"
        assert result.tokens_in == 10
        assert result.tokens_out == 5

    @pytest.mark.asyncio
    async def test_chat_with_tool_use(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            status_code=200,
            json={
                "content": [
                    {"type": "text", "text": "Let me check"},
                    {"type": "tool_use", "id": "tu_1", "name": "ping", "input": {"msg": "hello"}},
                ],
                "stop_reason": "tool_use",
                "usage": {"input_tokens": 10, "output_tokens": 5},
            },
        )
        provider = AnthropicProvider(api_key="k", model="claude-3-haiku")
        result = await provider.chat(
            messages=[Message(role="user", content="Call ping")],
            tools=[ToolDef(name="ping", description="ping", parameters={"type": "object", "properties": {}})],
        )
        assert "Let me check" in result.content
        assert len(result.tool_calls) == 1
        assert result.tool_calls[0]["name"] == "ping"


class TestGeminiProvider:
    @pytest.mark.asyncio
    async def test_chat_success(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            status_code=200,
            json={
                "candidates": [{"content": {"parts": [{"text": "Hello!"}]}}],
                "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5},
            },
        )
        provider = GeminiProvider(api_key="test-key", model="gemini-2.0-flash")
        result = await provider.chat(
            messages=[Message(role="user", content="Hi")],
            tools=[ToolDef(name="ping", description="ping", parameters={"type": "object", "properties": {}})],
        )
        assert result.content == "Hello!"
        assert result.tokens_in == 10
        assert result.tokens_out == 5

    @pytest.mark.asyncio
    async def test_chat_with_function_call(self, httpx_mock: HTTPXMock):
        httpx_mock.add_response(
            status_code=200,
            json={
                "candidates": [{
                    "content": {
                        "parts": [
                            {"text": "Checking..."},
                            {"functionCall": {"name": "ping", "args": {"msg": "hi"}}},
                        ]
                    }
                }],
                "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5},
            },
        )
        provider = GeminiProvider(api_key="k", model="gemini-2.0-flash")
        result = await provider.chat(
            messages=[Message(role="user", content="Call ping")],
            tools=[ToolDef(name="ping", description="ping", parameters={"type": "object", "properties": {}})],
        )
        assert len(result.tool_calls) == 1
        assert result.tool_calls[0]["name"] == "ping"


class TestMessageModel:
    def test_message_defaults(self):
        m = Message(role="user", content="hello")
        assert m.role == "user"
        assert m.content == "hello"
        assert m.tool_call_id == ""
        assert m.tool_name == ""
        assert m.tool_arguments == ""

    def test_tool_message(self):
        m = Message(role="tool", content='{"ok": true}', tool_call_id="tc_1")
        assert m.role == "tool"
        assert m.tool_call_id == "tc_1"


class TestAIResponseModel:
    def test_defaults(self):
        r = AIResponse(content="hi")
        assert r.content == "hi"
        assert r.tool_calls == []
        assert r.tokens_in == 0
        assert r.tokens_out == 0
        assert r.finish_reason == ""

    def test_with_tool_calls(self):
        r = AIResponse(content="", tool_calls=[{"id": "c1", "name": "t", "arguments": "{}"}])
        assert len(r.tool_calls) == 1
