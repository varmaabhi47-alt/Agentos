import json
import os
import unittest
from unittest.mock import patch, MagicMock
from engine import free_ai

class GroqProviderTests(unittest.TestCase):
    @patch.dict(os.environ, {"GROQ_MODEL": "openai/gpt-oss-120b"})
    @patch("engine.free_ai.urllib.request.urlopen")
    def test_groq_uses_free_plan_model_and_auth(self, mocked):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"content": "{\"analyses\": []}"}}]
        }).encode()
        mocked.return_value = response
        raw, model = free_ai._groq("test prompt", "test-secret")
        request = mocked.call_args.args[0]
        payload = json.loads(request.data.decode())
        self.assertEqual(request.full_url, "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(model, "openai/gpt-oss-120b")
        self.assertEqual(payload["model"], "openai/gpt-oss-120b")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-secret")
        self.assertIn("analyses", raw)

    @patch.dict(os.environ, {"GROQ_MODEL": "some-paid-model"})
    @patch("engine.free_ai.urllib.request.urlopen")
    def test_unknown_model_is_forced_to_free_allowlist(self, mocked):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"content": "{}"}}]
        }).encode()
        mocked.return_value = response
        _, model = free_ai._groq("test", "key")
        self.assertEqual(model, free_ai.GROQ_FREE_MODELS[0])

if __name__ == "__main__":
    unittest.main()
