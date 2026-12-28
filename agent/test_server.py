import unittest
from unittest.mock import patch

import httpx
import server


class Tools(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.responses = []

        def respond(request):
            self.calls.append(request)
            return self.responses.pop(0)

        mock = patch(
            "server.httpx.HTTPTransport", return_value=httpx.MockTransport(respond)
        )
        mock.start()
        self.addCleanup(mock.stop)
        env = patch.dict("os.environ", {"KOTOBA_LOCAL": "1", "KOTOBA_SSH": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_missing_deck_never_posts(self):
        self.responses.append(httpx.Response(200, json=[]))
        with self.assertRaisesRegex(ValueError, "Unknown deck"):
            server.add_vocabulary("Missing", "空", "そら", ["sky"])
        self.assertEqual([c.method for c in self.calls], ["GET"])

    def test_duplicate_is_not_retried(self):
        self.responses.extend(
            [httpx.Response(200, json=[{"name": "Study"}]), httpx.Response(409)]
        )
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            server.add_vocabulary("Study", "空", "そら", ["sky"])
        self.assertEqual([c.method for c in self.calls], ["GET", "POST"])
        self.assertFalse(self.calls[-1].url.query)

    def test_redirect_is_not_followed(self):
        self.responses.append(
            httpx.Response(307, headers={"location": "https://example.com"})
        )
        with self.assertRaisesRegex(ValueError, "307"):
            server.create_deck("Study")
        self.assertEqual(len(self.calls), 1)

    def test_no_implicit_destination(self):
        with (
            patch.dict("os.environ", {"KOTOBA_LOCAL": ""}),
            self.assertRaises(ValueError),
        ):
            server.list_decks()
