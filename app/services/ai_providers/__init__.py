from app.services.ai_providers.base import AIProvider, AIResponse, Message, ToolDef
from app.services.ai_providers.openai_compat import OpenAICompatibleProvider
from app.services.ai_providers.anthropic_provider import AnthropicProvider
from app.services.ai_providers.gemini_provider import GeminiProvider
from app.services.ai_providers.azure_openai_provider import AzureOpenAIProvider

__all__ = [
    "AIProvider", "AIResponse", "Message", "ToolDef",
    "OpenAICompatibleProvider", "AnthropicProvider", "GeminiProvider", "AzureOpenAIProvider",
]


def get_provider(provider_name: str) -> type[AIProvider]:
    match provider_name:
        case "openrouter":
            return OpenAICompatibleProvider
        case "openai":
            return OpenAICompatibleProvider
        case "anthropic":
            return AnthropicProvider
        case "gemini":
            return GeminiProvider
        case "deepseek":
            return OpenAICompatibleProvider
        case "local":
            return OpenAICompatibleProvider
        case "azure_openai":
            return AzureOpenAIProvider
        case _:
            raise ValueError(f"Unknown AI provider: {provider_name}")
