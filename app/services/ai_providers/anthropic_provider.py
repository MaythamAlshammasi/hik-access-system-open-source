import json

import httpx

from app.services.ai_providers.base import AIProvider, AIResponse, Message, ToolDef


class AnthropicProvider(AIProvider):
    def __init__(self, api_key: str, model: str, base_url: str | None = None):
        super().__init__(api_key, model, base_url)
        if not self.base_url:
            self.base_url = "https://api.anthropic.com/v1"

    async def chat(
        self,
        messages: list[Message],
        tools: list[ToolDef],
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> AIResponse:
        system_prompt = ""
        msgs = []
        for m in messages:
            if m.role == "system":
                system_prompt = m.content
            elif m.role == "tool":
                msgs.append({
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": m.tool_call_id,
                            "content": m.content,
                        }
                    ],
                })
            else:
                entry = {"role": m.role, "content": m.content}
                if m.tool_calls:
                    entry["content"] = [
                        {
                            "type": "tool_use",
                            "id": tc["id"],
                            "name": tc["name"],
                            "input": json.loads(tc["arguments"]) if tc.get("arguments") else {},
                        }
                        for tc in m.tool_calls
                    ]
                msgs.append(entry)

        body = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": msgs,
        }
        if system_prompt:
            body["system"] = system_prompt
        if tools:
            body["tools"] = [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.parameters,
                }
                for t in tools
            ]

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(f"{self.base_url}/messages", json=body, headers=headers)
            data = resp.json()

        if resp.status_code != 200:
            raise RuntimeError(f"Anthropic API error {resp.status_code}: {data}")

        usage = data.get("usage", {})
        content_blocks = data.get("content", [])

        result = AIResponse(
            content="",
            tokens_in=usage.get("input_tokens", 0),
            tokens_out=usage.get("output_tokens", 0),
            finish_reason=data.get("stop_reason", ""),
        )
        for block in content_blocks:
            if block.get("type") == "text":
                result.content = block.get("text", "")
            elif block.get("type") == "tool_use":
                result.tool_calls.append({
                    "id": block["id"],
                    "name": block["name"],
                    "arguments": json.dumps(block.get("input", {})),
                })
        return result
