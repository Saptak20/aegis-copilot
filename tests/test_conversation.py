"""Tests for the provider-independent conversational service."""

import unittest

from aegis.services.conversation import ConversationService


class FakeProvider:
    def generate_response(self, messages, system_prompt=None, temperature=0.0, max_tokens=4096):
        # Return the last message's content to match legacy test behavior
        return f"Received: {messages[-1]['content']}"

    def generate_structured(self, messages, system_prompt=None, schema=None, temperature=0.0, max_tokens=4096):
        return {"result": "ok"}


class ConversationServiceTests(unittest.TestCase):
    def test_delegates_a_message_to_the_provider(self) -> None:
        service = ConversationService(FakeProvider())

        self.assertEqual(
            service.respond("What can you help me with?"),
            "Received: What can you help me with?"
        )

    def test_rejects_an_empty_message(self) -> None:
        service = ConversationService(FakeProvider())

        with self.assertRaises(ValueError):
            service.respond("   ")


if __name__ == "__main__":
    unittest.main()
