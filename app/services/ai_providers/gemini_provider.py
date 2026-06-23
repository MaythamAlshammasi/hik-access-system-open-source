import json

import httpx

from app.services.ai_providers.base import AIProvider, AIResponse, Message, ToolDef


class GeminiProvider(AIProvider):
    def __init__(self, api_key: str, model: str, base_url: str | None = None):
        super().__init__(api_key, model, base_url)
        if not self.base_url:
            self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    async def chat(
        self,
        messages: list[Message],
        tools: list[ToolDef],
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> AIResponse:
        system_prompt = ""
        contents = []
        for m in messages:
            if m.role == "system":
                system_prompt = m.content
                continue
            role = "model" if m.role == "assistant" else m.role
            if m.tool_calls:
                parts = []
                for tc in m.tool_calls:
                    parts.append({
                        "functionCall": {
                            "name": tc["name"],
                            "args": json.loads(tc["arguments"]) if tc.get("arguments") else {},
                        }
                    })
                entry = {"role": role, "parts": parts}
            else:
                entry = {"role": role, "parts": [{"text": m.content}]}
            contents.append(entry)

        body: dict = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_prompt:
            body["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        if tools:
            body["tools"] = [
                {
                    "functionDeclarations": [
                        {
                            "name": t.name,
                            "description": t.description,
                            "parameters": t.parameters,
                        }
                        for t in tools
                    ]
                }
            ]

        url = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, json=body)
            data = resp.json()

        if resp.status_code != 200:
            raise RuntimeError(f"Gemini API error {resp.status_code}: {data}")

        usage = data.get("usageMetadata", {})

        result = AIResponse(
            content="",
            tokens_in=usage.get("promptTokenCount", 0),
            tokens_out=usage.get("candidatesTokenCount", 0),
        )
        candidates = data.get("candidates", [])
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            for part in parts:
                if "text" in part:
                    result.content = part["text"]
                if "functionCall" in part:
                    fc = part["functionCall"]
                    result.tool_calls.append({
                        "id": fc["name"],
                        "name": fc["name"],
                        "arguments": json.dumps(fc.get("args", {})),
                    })
        return result
