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

    def test_missing_deck_is_rejected_by_server(self):
        self.responses.append(httpx.Response(404, json={"detail": "Unknown deck"}))
        with self.assertRaisesRegex(ValueError, "Unknown deck"):
            server.add_vocabulary("Missing", "空", "そら", ["sky"])
        self.assertEqual([c.method for c in self.calls], ["POST"])

    def test_duplicate_is_a_successful_single_request(self):
        self.responses.append(httpx.Response(200, json={"inserted": 0, "skipped": 1}))
        result = server.add_vocabulary("Study", "空", "そら", ["sky"])
        self.assertEqual(result["skipped"], 1)
        self.assertEqual([c.method for c in self.calls], ["POST"])
        self.assertEqual(self.calls[0].url.path, "/api/v1/imports/add")
        self.assertEqual(json.loads(self.calls[0].content)["entries"][0]["word"], "空")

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

    def test_batch_uses_one_request(self):
        entry = server.Entry(word="空", reading="そら", meanings=["sky"])
        self.responses.extend(
            [
                httpx.Response(200, json={"saved": 1, "skipped": 1}),
            ]
        )
        self.assertEqual(
            server.bulk_add_vocabulary("Study", [entry, entry]),
            {"saved": 1, "skipped": 1},
        )
        payload = json.loads(self.calls[-1].content)
        self.assertEqual([c.method for c in self.calls], ["POST"])
        self.assertEqual(payload["deck"], "Study")
        self.assertEqual(len(payload["entries"]), 2)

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

    def test_flags(self):
        flag = uuid4()
        self.responses.extend(
            [
                httpx.Response(200, json=[{"selection": "探した"}]),
                httpx.Response(200, json={"inserted": 1}),
            ]
        )
        self.assertEqual(server.list_flagged_words()[0]["selection"], "探した")
        server.resolve_flagged_word(
            flag,
            "Study",
            "探す",
            "さがす",
            ["look for"],
            [
                server.TranslatedExample(
                    japanese="鍵を探す。",
                    reading="かぎをさがす。",
                    english="I look for the key.",
                )
            ],
        )
        self.assertEqual(self.calls[1].url.path, f"/api/v1/flags/{flag}/resolve")
        self.assertEqual(json.loads(self.calls[1].content)["entry"]["word"], "探す")
