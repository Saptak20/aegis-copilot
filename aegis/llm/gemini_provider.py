"""Google Gemini-backed implementation of the LLM provider interface."""

import json
import os
from typing import Any, Optional

from google import genai
from google.genai import types

from aegis.config import Settings
from aegis.llm.provider import LLMProvider, Message


DEFAULT_SYSTEM_PROMPT = (
    "You are AEGIS, an enterprise AI knowledge and business automation copilot. "
    "Be helpful, clear, and honest about your current capabilities. "
    "Do not claim to have accessed company systems, documents, databases, "
    "or performed actions unless that capability is explicitly provided to you."
)


class GeminiProvider:
    """Generate AEGIS responses using Google's Gemini API."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        api_key = settings.gemini_api_key or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required for Gemini provider")

        self._client = genai.Client(api_key=api_key)
        self._model = settings.gemini_model

    def _build_contents(
        self,
        messages: list[Message],
        system_prompt: Optional[str] = None,
    ) -> list[types.Content]:
        """Convert messages to Gemini format."""
        contents = []
        system = system_prompt or DEFAULT_SYSTEM_PROMPT

        for msg in messages:
            role = msg["role"]
            content = msg["content"]

            if role == "system":
                # System messages are handled via system_instruction
                continue
            elif role == "user":
                contents.append(types.Content(role="user", parts=[types.Part(text=content)]))
            elif role == "assistant":
                contents.append(types.Content(role="model", parts=[types.Part(text=content)]))
            else:
                # Default to user role for unknown roles
                contents.append(types.Content(role="user", parts=[types.Part(text=content)]))

        return contents

    def _get_generation_config(
        self,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> types.GenerationConfig:
        """Build generation config."""
        return types.GenerationConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

    def generate_response(
        self,
        messages: list[Message],
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> str:
        """Ask the configured model to respond to a conversation."""
        contents = self._build_contents(messages, system_prompt)
        system = system_prompt or DEFAULT_SYSTEM_PROMPT

        response = self._client.models.generate_content(
            model=self._model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system,
                temperature=temperature,
                max_output_tokens=max_tokens,
            ),
        )

        if not response.text:
            raise RuntimeError("The language model returned an empty response.")

        return response.text.strip()

    def generate_structured(
        self,
        messages: list[Message],
        system_prompt: Optional[str] = None,
        schema: Optional[dict] = None,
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

        contents = self._build_contents(messages)
        response = self._client.models.generate_content(
            model=self._model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=structured_prompt,
                temperature=temperature,
                max_output_tokens=max_tokens,
            ),
        )

        if not response.text:
            raise RuntimeError("The language model returned an empty response.")

        text = response.text.strip()

        # Parse JSON from response
        try:
            return json.loads(text)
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