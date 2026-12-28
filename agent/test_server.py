import json
import unittest
from unittest.mock import patch
from uuid import uuid4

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

    def test_batch_uses_skip_and_checks_deck(self):
        entry = server.Entry(word="空", reading="そら", meanings=["sky"])
        self.responses.extend(
            [
                httpx.Response(200, json=[{"name": "Study"}]),
                httpx.Response(200, json={"saved": 1}),
            ]
        )
        self.assertEqual(
            server.bulk_add_vocabulary("Study", [entry, entry]),
            {"saved": 1, "skipped": 1},
        )
        payload = json.loads(self.calls[-1].content)
        self.assertEqual(payload["mode"], "skip")
        self.assertEqual(json.loads(payload["content"])[0]["decks"], ["Study"])

    def test_read_and_edit(self):
        word_id = uuid4()
        self.responses.extend(
            [
                httpx.Response(200, json={"notes": "old"}),
                httpx.Response(200, json={"notes": "new"}),
            ]
        )
        self.assertEqual(server.get_vocabulary(word_id)["notes"], "old")
        server.update_vocabulary(word_id, server.Changes(notes="new"))
        self.assertEqual(self.calls[-1].method, "PATCH")
        self.assertEqual(json.loads(self.calls[-1].content), {"notes": "new"})
        with self.assertRaises(ValueError):
            server.update_vocabulary(word_id, server.Changes())

    def test_queue_and_statistics_are_read_only(self):
        deck = uuid4()
        self.responses.extend(
            [
                httpx.Response(200, json={"hard": [{"word": "空"}, {"word": "人"}]}),
                httpx.Response(200, json={"remaining": 0}),
            ]
        )
        self.assertEqual(server.get_weak_words(deck, 1), [{"word": "空"}])
        self.assertEqual(server.get_due_cards(deck)["remaining"], 0)
        for call in self.calls:
            self.assertEqual(call.method, "GET")
            self.assertEqual(call.url.params["deck"], str(deck))
