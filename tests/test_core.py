import unittest
from aegis.config import Settings
from aegis.llm.openai_provider import AnthropicProvider
from aegis.services.conversation import ConversationService

# Mock provider
class FakeProvider:
    def generate_response(self, messages, system_prompt=None, temperature=0.0, max_tokens=4096):
        return f"Received: {messages[-1]['content']}"

    def generate_structured(self, messages, system_prompt=None, schema=None, temperature=0.0, max_tokens=4096):
        return {"result": "ok"}

class TestAegisCore(unittest.TestCase):
    def test_conversation_service_delegation(self):
        service = ConversationService(FakeProvider())
        self.assertEqual(service.respond("Hi"), "Received: Hi")

    def test_settings_load(self):
        # Ensure it doesn't crash
        s = Settings.from_environment()
        # Validate the credential corresponding to the selected provider
        if s.llm_provider == "gemini":
            self.assertTrue(s.gemini_api_key)
        else:
            self.assertTrue(s.api_key)

if __name__ == "__main__":
    unittest.main()
