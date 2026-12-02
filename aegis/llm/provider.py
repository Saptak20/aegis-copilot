"""Provider-independent interface for language-model interactions."""

from typing import Protocol
from typing import TypedDict


class Message(TypedDict):
    """A single message in a conversation."""

    role: str
    content: str


class LLMProvider(Protocol):
    """The minimal capability AEGIS needs from an LLM provider."""

    def generate_response(
        self,
        messages: list[Message],
        system_prompt: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> str:
        """Return a text response to a conversation."""
        ...

    def generate_structured(
        self,
        messages: list[Message],
        system_prompt: str | None = None,
        schema: dict | None = None,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> dict:
        """Return a structured (JSON) response matching the schema."""
        ...