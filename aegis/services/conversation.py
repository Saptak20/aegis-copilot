"""Conversational application service.

This is the natural seam where a future orchestrator can decide whether to call
an LLM directly or use knowledge, data, and tools.
"""

from aegis.llm.provider import LLMProvider, Message


class ConversationService:
    """Coordinate a conversational request through the configured LLM."""

    def __init__(self, llm_provider: LLMProvider) -> None:
        self._llm_provider = llm_provider

    def respond(self, user_message: str) -> str:
        """Validate a user message and obtain the LLM response."""
        if not user_message.strip():
            raise ValueError("A message is required.")
        messages: list[Message] = [{"role": "user", "content": user_message}]
        return self._llm_provider.generate_response(messages)

    def respond_with_history(self, messages: list[Message]) -> str:
        """Obtain the LLM response given full conversation history."""
        if not messages or not any(m.get("content", "").strip() for m in messages):
            raise ValueError("At least one non-empty message is required.")
        return self._llm_provider.generate_response(messages)

    def structured_response(
        self,
        messages: list[Message],
        schema: dict,
        system_prompt: str | None = None,
    ) -> dict:
        """Obtain a structured JSON response from the LLM."""
        if not messages:
            raise ValueError("At least one message is required.")
        return self._llm_provider.generate_structured(messages, system_prompt, schema)