from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from collections.abc import Callable


@dataclass
class ToolDef:
    name: str
    description: str
    parameters: dict  # JSON Schema

    def to_openai_tool(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


ToolHandler = Callable[[str, dict], str]


@dataclass
class Message:
    role: str  # system, user, assistant, tool
    content: str
    tool_call_id: str = ""
    tool_name: str = ""
    tool_arguments: str = ""
    tool_calls: list[dict] | None = None  # list of {"id", "name", "arguments"} for assistant


@dataclass
class AIResponse:
    content: str
    tool_calls: list[dict] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    finish_reason: str = ""


class AIProvider(ABC):
    def __init__(self, api_key: str, model: str, base_url: str | None = None):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url

    @abstractmethod
    async def chat(
        self,
        messages: list[Message],
        tools: list[ToolDef],
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> AIResponse: ...
