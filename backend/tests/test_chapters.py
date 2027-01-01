from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from main import app

client = TestClient(app, base_url="http://testserver/api/v1/")


def test_chapter_sessions_and_shared_progress():
    name = str(uuid4())
    assert client.post("decks", json={"name": name}).is_success
    tags = [
        ["part-01", "unit-01", "speed-master"],
        ["part-01", "unit-02"],
        ["part-01", "unit-10"],
        ["part-02", "unit-01"],
        [],
    ]
    entries = [
        {"word": f"{name}-{i}", "reading": "ご", "meanings": ["word"], "tags": t}
        for i, t in enumerate(tags)
    ]
    assert client.post(
        "imports/add", json={"deck": name, "entries": entries}
    ).is_success
    deck = next(d for d in client.get("decks").json() if d["name"] == name)
    assert deck["chapters"] == [
        {
            "part": 1,
            "unit": 1,
            "count": 1,
            "through": 1,
            "remaining": 1,
            "locked": False,
        },
        {
            "part": 1,
            "unit": 2,
            "count": 1,
            "through": 2,
            "remaining": 1,
            "locked": True,
        },
        {
            "part": 1,
            "unit": 10,
            "count": 1,
            "through": 3,
            "remaining": 1,
            "locked": True,
        },
        {
            "part": 2,
            "unit": 1,
            "count": 1,
            "through": 4,
            "remaining": 1,
            "locked": True,
        },
    ]
    path = "sessions?deck=" + deck["id"]
    assert client.post(path + "&scope=through:1:3").status_code == 422
    assert client.post("sessions?scope=chapter:1:2").status_code == 422

    def start(scope):
        return client.post(path + "&scope=" + scope).json()["id"]

    def due(session):
        return client.get("due?session=" + session).json()

    full = start("study")
    single = start("chapter:1:1")
    assert due(full)["new"] == 2
    assert due(start("through:1:1"))["new"] == 1
    for mode in ("chapter", "through"):
        assert client.post(path + "&scope=" + mode + ":1:2").status_code == 409
    global_cards = client.get("due/cards?limit=30")
    assert global_cards.is_success and entries[1]["word"] not in global_cards.text
    first = due(single)
    assert first["word"]["word"] == entries[0]["word"]
    assert first["phase"] == "learn" and first["remaining"] == 1
    practice = client.post(
        "learn?include_due=true",
        json={
            "session": single,
            "card": first["first"],
            "step": first["batch"]["step"],
            "token": first["token"],
            "action": "learned",
        },
    ).json()["due"]
    assert practice["phase"] == "practice"
    assert due(start("chapter:1:1"))["phase"] == "practice"
    assert client.post(path + "&scope=chapter:1:2").status_code == 409
    rated = client.post(
        "reviews?include_due=true",
        json={
            "session": single,
            "card": practice["first"],
            "version": practice["card"]["version"],
            "token": practice["token"],
            "interval": practice["intervals"][2],
            "duration": 500,
            "rating": 3,
            "key": str(uuid4()),
        },
    ).json()["due"]
    assert rated["remaining"] == 0 and rated["done"] == 1
    cumulative = start("through:1:2")
    second = start("chapter:1:2")
    assert len({full, single, cumulative, second}) == 4
    assert due(second)["word"]["word"] == entries[1]["word"]
    assert client.post(path + "&scope=chapter:1:10").status_code == 409
    assert due(cumulative)["new"] == 1
    assert due(full)["new"] == 2
    assert client.post("undo?session=" + single).is_success
    assert client.get("due?session=" + cumulative).status_code == 409


def test_plain_chapter_tags_deduplicate_and_respect_daily_limit():
    from datetime import UTC, datetime, timedelta

    from database import DB, engine
    from reviews import queue
    from scheduler import Preferences

    name = str(uuid4())
    deck = client.post("decks", json={"name": name, "daily_new_limit": 1}).json()
    for i, tags in enumerate([["chapter-1", "chapter-02"], ["chapter-02"], []]):
        assert client.post(
            "vocabulary",
            json={
                "word": f"{name}-{i}",
                "reading": "ご",
                "meanings": ["term"],
                "tags": tags,
                "decks": [name],
            },
        ).is_success
    options = next(d for d in client.get("decks").json() if d["name"] == name)[
        "chapters"
    ]
    assert options == [
        {
            "part": 0,
            "unit": 1,
            "count": 1,
            "through": 1,
            "remaining": 1,
            "locked": False,
        },
        {
            "part": 0,
            "unit": 2,
            "count": 2,
            "through": 2,
            "remaining": 2,
            "locked": True,
        },
    ]
    with DB(engine) as db:
        now = datetime.now(UTC) + timedelta(days=30)
        data = queue(db, Preferences(), UUID(deck["id"]), now, scope="study")
        assert data["new"] == 1


def test_reader_schedule_overrides_and_undo(monkeypatch):
    from datetime import timedelta

    import reviews

    now = reviews.clock()
    monkeypatch.setattr(reviews, "clock", lambda: now)
    name = str(uuid4())
    deck = client.post(
        "decks", json={"name": name, "daily_new_limit": 0, "daily_review_limit": 0}
    ).json()["id"]
    for i in (1, 2):
        assert client.post(
            "vocabulary",
            json={
                "word": name + str(i),
                "reading": "ご",
                "meanings": ["word"],
                "tags": ["chapter-" + str(i)],
                "decks": [name],
            },
        ).is_success
    path = f"decks/{deck}/reader"
    first, second = [x["id"] for x in client.get(path).json()]
    session = client.post(f"sessions?deck={deck}").json()["id"]

    def due():
        return client.get("due?session=" + session).json()

    def schedule(word, days, expected=None):
        result = client.post(
            path + "/" + word, json={"days": days, "expected": expected}
        )
        assert result.is_success, result.text
        return result.json()["reader_due"]

    assert not due()["remaining"]
    queued = schedule(second, 0)
    assert due()["word"]["id"] == second
    assert client.get("due/cards").json()["preview"][0]["word_id"] == second
    assert client.post(f"sessions?deck={deck}&scope=chapter:0:2").status_code == 409
    assert (
        client.post(path + "/" + second, json={"days": 7, "expected": None}).status_code
        == 409
    )
    schedule(second, None, queued)
    assert not due()["remaining"]
    later = schedule(first, 30)
    assert client.post(f"sessions?deck={deck}&scope=chapter:0:2").is_success
    now += timedelta(days=29)
    assert not due()["remaining"]
    now += timedelta(days=1)
    card = due()
    assert card["word"]["id"] == first
    result = client.post(
        "reviews",
        json={
            "session": session,
            "card": card["first"],
            "version": card["card"]["version"],
            "token": card["token"],
            "interval": card["intervals"][2],
            "duration": 500,
            "rating": 3,
            "key": str(uuid4()),
        },
    )
    assert result.is_success, result.text
    assert client.get("vocabulary/" + first).json()["reader_due"] is None
    assert client.post("undo?session=" + session).is_success
    assert due()["word"]["reader_due"] == later
    schedule(first, None, later)
    assert not due()["remaining"]
