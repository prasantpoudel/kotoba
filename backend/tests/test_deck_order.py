from uuid import uuid4

from fastapi.testclient import TestClient

from database import DB, engine
from main import app


def test_reader_and_new_cards_follow_deck_order():
    name = str(uuid4())
    client = TestClient(app, base_url="http://testserver/api/v1/")
    deck = client.post("decks", json={"name": name, "daily_new_limit": 2}).json()["id"]
    ids = {}
    for char in "fedcba":
        word = client.post(
            "vocabulary",
            json={
                "word": char,
                "reading": name,
                "meanings": ["test"],
                "decks": [name],
                "types": ["Recognition"],
            },
        ).json()
        ids[word["id"]] = char

    def read():
        return "".join(ids[r["id"]] for r in client.get(f"decks/{deck}/reader").json())

    path = f"decks/{deck}/order"
    order = list(reversed(ids))
    assert client.put(path, json={"word_ids": order}).json() == {"ordered": 6}
    for bad in [[order[0], order[0]], [order[1], str(uuid4())]]:
        assert client.put(path, json={"word_ids": bad}).status_code == 422
    assert client.post(
        "imports/add",
        json={
            "deck": name,
            "entries": [{"word": "a", "reading": name, "meanings": ["updated"]}],
        },
    ).is_success
    assert read() == "abcdef"
    preview = client.get(f"due/cards?deck={deck}").json()
    assert [card["word"] for card in preview["preview"]] == ["a", "b"]
    session = client.post(f"sessions?deck={deck}").json()["id"]
    first = client.get(f"due?session={session}").json()
    assert first["word"]["word"] == "a"
    second = client.post(
        "learn?include_due=true",
        json={
            "session": session,
            "card": first["first"],
            "token": first["token"],
            "step": first["batch"]["step"],
            "action": "learned",
        },
    ).json()["due"]
    assert second["word"]["word"] == "b"

    # A due review still leads the queue and keeps its original reader slot.
    with DB(engine) as db, db.begin():
        db.run("UPDATE states SET state = 2 WHERE card_id = :card", card=first["first"])
    assert read() == "abcdef"
    preview = client.get(f"due/cards?deck={deck}").json()
    assert [card["word"] for card in preview["preview"]] == ["a", "b", "c"]

    with DB(engine) as db, db.begin():
        db.run("UPDATE states SET state = 0 WHERE card_id = :card", card=first["first"])

    assert client.put(path, json={"word_ids": []}).json() == {"ordered": 0}
    assert read() == "fedcba"
