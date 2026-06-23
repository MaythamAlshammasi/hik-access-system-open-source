import json

import httpx

from app.services.ai_providers.base import AIProvider, AIResponse, Message, ToolDef


def _format_message(m: Message) -> dict:
    if m.role == "tool":
        return {"role": "tool", "content": m.content, "tool_call_id": m.tool_call_id}

    if m.role == "assistant":
        if m.tool_calls:
            return {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": {
                            "name": tc["name"],
                            "arguments": tc["arguments"],
                        },
                    }
                    for tc in m.tool_calls
                ],
            }
        return {"role": "assistant", "content": m.content}

    return {"role": m.role, "content": m.content}


class OpenAICompatibleProvider(AIProvider):
    def __init__(self, api_key: str, model: str, base_url: str | None = None):
        super().__init__(api_key, model, base_url)
        if not self.base_url:
            self.base_url = "https://openrouter.ai/api/v1"
        self.base_url = self.base_url.rstrip("/")

    async def chat(
        self,
        messages: list[Message],
        tools: list[ToolDef],
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> AIResponse:
        body = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [_format_message(m) for m in messages],
        }
        if tools:
            body["tools"] = [t.to_openai_tool() for t in tools]

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(f"{self.base_url}/chat/completions", json=body, headers=headers)
            data = resp.json()

        if resp.status_code != 200:
            raise RuntimeError(f"OpenAI-compatible API error {resp.status_code}: {data}")

        choice = data["choices"][0]
        msg = choice["message"]
        usage = data.get("usage", {})

        content = msg.get("content") or ""
        raw_calls = msg.get("tool_calls") or []

        result = AIResponse(
            content=content,
            tokens_in=usage.get("prompt_tokens", 0),
            tokens_out=usage.get("completion_tokens", 0),
            finish_reason=choice.get("finish_reason", ""),
        )
        for tc in raw_calls:
            result.tool_calls.append({
                "id": tc["id"],
                "name": tc["function"]["name"],
                "arguments": tc["function"]["arguments"],
            })
        return result
