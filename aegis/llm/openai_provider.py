"""Anthropic-backed implementation of the LLM provider interface."""

import json
import httpx
from typing import Any

from aegis.config import Settings
from aegis.llm.provider import LLMProvider, Message


DEFAULT_SYSTEM_PROMPT = (
    "You are AEGIS, an enterprise AI knowledge and business automation copilot. "
    "Be helpful, clear, and honest about your current capabilities. "
    "Do not claim to have accessed company systems, documents, databases, "
    "or performed actions unless that capability is explicitly provided to you."
)


class AnthropicProvider:
    """Generate AEGIS responses using Anthropic's Messages API."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = httpx.Client(
            base_url=settings.base_url,
            timeout=120.0,
            headers={"x-api-key": settings.api_key, "anthropic-version": "2023-06-01"},
        )
        self._model = settings.model

    def _build_request(
        self,
        messages: list[Message],
        system_prompt: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> dict[str, Any]:
        """Build the Anthropic API request payload."""
        # Convert messages to Anthropic format (filter out system messages)
        anthropic_messages = [m for m in messages if m["role"] != "system"]
        system = system_prompt or DEFAULT_SYSTEM_PROMPT
        return {
            "model": self._model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "system": system,
            "messages": anthropic_messages,
        }

    def generate_response(
        self,
        messages: list[Message],
        system_prompt: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> str:
        """Ask the configured model to respond to a conversation."""
        payload = self._build_request(messages, system_prompt, temperature, max_tokens)
        response = self._client.post("/v1/messages", json=payload)
        response.raise_for_status()
        data = response.json()
        # Anthropic returns content as a list of blocks
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        return text.strip()

    def generate_structured(
        self,
        messages: list[Message],
        system_prompt: str | None = None,
        schema: dict | None = None,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> dict:
        """Return a structured (JSON) response matching the schema."""
        # For structured output, we use a prompt engineering approach
        structured_prompt = (
            (system_prompt or DEFAULT_SYSTEM_PROMPT)
            + "\n\nIMPORTANT: Return ONLY valid JSON matching this schema exactly:\n"
            + json.dumps(schema, indent=2)
            + "\n\nDo not include any explanation, markdown formatting, or additional text."
        )
        payload = self._build_request(messages, structured_prompt, temperature, max_tokens)
        response = self._client.post("/v1/messages", json=payload)
        response.raise_for_status()
        data = response.json()
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")

        # Parse JSON from response
        try:
            return json.loads(text.strip())
        except json.JSONDecodeError as e:
            # Try to extract JSON from the response
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                try:
                    return json.loads(text[start:end])
                except json.JSONDecodeError:
                    pass
            raise RuntimeError(f"Failed to parse structured response: {e}\nRaw: {text[:500]}")


# Alias for backward compatibility
OpenAIProvider = AnthropicProvider
SYSTEM_INSTRUCTIONS = DEFAULT_SYSTEM_PROMPT