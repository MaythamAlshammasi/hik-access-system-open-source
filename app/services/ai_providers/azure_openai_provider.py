from openai import AsyncAzureOpenAI

from app.core.config import settings
from app.services.ai_providers.base import AIProvider, AIResponse, Message, ToolDef
from app.services.ai_providers.openai_compat import _format_message


class AzureOpenAIProvider(AIProvider):
    def __init__(self, api_key: str, model: str, base_url: str | None = None):
        super().__init__(api_key, model, base_url)
        self.azure_endpoint = base_url or settings.azure_openai_endpoint
        self.api_version = settings.azure_openai_api_version
        self.deployment_name = settings.azure_openai_deployment_name or model
        self.client = AsyncAzureOpenAI(
            api_key=self.api_key,
            azure_endpoint=self.azure_endpoint,
            api_version=self.api_version,
        )

    async def chat(
        self,
        messages: list[Message],
        tools: list[ToolDef],
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> AIResponse:
        kwargs = {
            "model": self.deployment_name,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [_format_message(m) for m in messages],
        }
        if tools:
            kwargs["tools"] = [t.to_openai_tool() for t in tools]

        try:
            resp = await self.client.chat.completions.create(**kwargs)
        except Exception as e:
            raise RuntimeError(f"Azure OpenAI API error: {e}")

        choice = resp.choices[0]
        msg = choice.message
        usage = resp.usage

        content = msg.content or ""
        raw_calls = msg.tool_calls or []

        result = AIResponse(
            content=content,
            tokens_in=usage.prompt_tokens if usage else 0,
            tokens_out=usage.completion_tokens if usage else 0,
            finish_reason=choice.finish_reason or "",
        )
        for tc in raw_calls:
            result.tool_calls.append({
                "id": tc.id,
                "name": tc.function.name,
                "arguments": tc.function.arguments,
            })
        return result
