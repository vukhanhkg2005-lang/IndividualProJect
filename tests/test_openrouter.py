import json
import unittest
from unittest.mock import patch

from src.openrouter import MODEL, OpenRouter


class OpenRouterTest(unittest.TestCase):
    @patch("src.openrouter.http.client.HTTPSConnection")
    def test_request_only_sends_cues_and_allows_free_nvidia(self, connection):
        router = OpenRouter("synthetic-test-secret")
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"choices":[{"finish_reason":"stop","message":{"content":"energy"}}]}'
        self.assertIsNone(router(("arbitrary text",), ("energy",)))
        connection.assert_not_called()
        self.assertEqual(router(("weather", "battery"), ("weather", "energy")), "energy")
        method, path, raw, headers = connection.return_value.request.call_args.args
        self.assertEqual((method, path), ("POST", "/api/v1/chat/completions"))
        body = json.loads(raw)
        self.assertEqual(body["model"], MODEL)
        self.assertEqual(body["provider"]["only"], ["nvidia"])
        self.assertFalse(body["provider"]["allow_fallbacks"])
        self.assertEqual(body["provider"]["max_price"], {"prompt": 0, "completion": 0})
        self.assertEqual(json.loads(body["messages"][1]["content"]),
                         {"cues": ["weather", "battery"], "allowed": ["weather", "energy"]})
        self.assertEqual(headers["Authorization"], "Bearer synthetic-test-secret")
        self.assertNotIn("synthetic-test-secret", raw)

    @patch("src.openrouter.http.client.HTTPSConnection")
    def test_rate_limit_and_malformed_output_fall_back(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 429
        router = OpenRouter("synthetic-test-secret")
        self.assertIsNone(router(("battery",), ("energy",)))
        self.assertIsNone(router(("battery",), ("energy",)))
        connection.assert_called_once()
        response.status = 200
        response.read.return_value = b'{"choices":[{"finish_reason":"stop","message":{"content":"Go with 3% battery."}}]}'
        self.assertIsNone(OpenRouter("synthetic-test-secret")(("battery",), ("energy",)))
        connection.return_value.request.side_effect = TimeoutError()
        self.assertIsNone(OpenRouter("synthetic-test-secret")(("battery",), ("energy",)))
