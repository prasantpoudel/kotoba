from uuid import uuid4

from fastapi.testclient import TestClient

from main import app

client = TestClient(app, base_url="http://testserver/api/v1/")


def test_word():
    w = {
        "word": str(uuid4()),
        "reading": "あ",
        "meanings": ["A"],
        "decks": ["FE", "SG"],
    }
    r = client.post("vocabulary", json=w)
    assert r.status_code == 200, r.text
    assert client.post("vocabulary", json=w).status_code == 409
    path = "vocabulary/" + r.json()["id"]
    assert (
        client.put(path, json=w | {"types": ["Recognition", "Reading"]}).json()["decks"]
        == w["decks"]
    )
    assert len(client.get(path).json()["cards"]) == 2
    assert client.delete(path).is_success
    assert client.get(path).status_code == 404


def test_review():
    from concurrent.futures import ThreadPoolExecutor

    deck = client.post("decks", json={"name": str(uuid4())}).json()
    client.post(
        "vocabulary",
        json={
            "word": str(uuid4()),
            "reading": "あ",
            "meanings": ["first meaning", "another meaning"],
            "decks": [deck["name"]],
            "types": ["Recognition", "Reading"],
        },
    )
    s = client.post("sessions?deck=" + deck["id"]).json()["id"]

    def due():
        return client.get("due?session=" + s).json()

    d = due()
    assert d["new"] == 1
    payload = {
        "card": d["first"],
        "session": s,
        "token": d["token"],
        "rating": 1,
        "version": 0,
        "duration": 300,
        "interval": d["intervals"][0],
        "key": str(uuid4()),
    }

    def send(k):
        return client.post("reviews", json=payload | {"key": k})

    keys = [payload["key"], str(uuid4())]
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(send, keys))
    assert sorted(r.status_code for r in results) == [200, 409]
    winner = next(i for i, r in enumerate(results) if r.status_code == 200)
    retry = payload | {"key": keys[winner]}
    combined = client.post("reviews?include_due=true", json=retry).json()
    assert combined.pop("due") == due()
    assert combined == results[winner].json()
    assert due()["done"] == 1
    assert due()["remaining"] == 0
    hard = client.get("statistics", params={"deck": deck["id"]}).json()["hard"]
    assert hard[0]["card_id"] == d["first"]
    assert hard[0]["meanings"] == ["first meaning", "another meaning"]
    assert client.post("undo?session=" + s).is_success
    assert due()["card"]["version"] == 2
    assert due()["done"] == 0


def test_import_stats():
    data = {
        "format": "csv",
        "content": "word,reading,meanings,decks\n検査,けんさ,Test,FE|SG",
    }
    assert client.post("imports/preview", json=data).is_success
    assert client.post("imports/confirm", json=data).is_success
    assert client.post("imports/preview", json=data).json()[0]["duplicate"]
    assert (
        client.post("imports/confirm", json=data | {"content": "bad"}).status_code
        == 422
    )
    assert client.get("statistics").json()["total"] >= 0
    assert client.get("export").json()
    assert client.get("due").is_success


def test_restore():
    import os

    if os.getenv("KOTOBA_TEST_RESTORE") != "1":
        import pytest

        pytest.skip("requires disposable database")
    archive = client.get("backup").json()
    assert archive["schema_version"] == 8
    assert client.post("restore", json=archive).is_success
    v7 = dict(archive["data"])
    v7["memberships"] = [
        {k: v for k, v in row.items() if k != "study_position"}
        for row in v7["memberships"]
    ]
    assert client.post("restore", json={"schema_version": 7, "data": v7}).is_success
    v5 = dict(archive["data"])
    v5["sessions"] = [
        {k: v for k, v in row.items() if k != "learning_batch"}
        for row in v5["sessions"]
    ]
    assert client.post("restore", json={"schema_version": 5, "data": v5}).is_success
    assert client.post("restore", json={}).status_code == 422
    added = {
        "word_contributions",
        "word_revisions",
        "import_batches",
        "vocabulary_exports",
        "example_flags",
    }
    v4 = {k: v for k, v in archive["data"].items() if k != "example_flags"}
    assert client.post("restore", json={"schema_version": 4, "data": v4}).is_success
    assert client.get("flags").json() == []
    old = {k: v for k, v in archive["data"].items() if k not in added}
    assert client.post("restore", json={"schema_version": 2, "data": old}).is_success
    assert not client.get("backup").json()["data"]["word_revisions"]
    v3 = {**old, "word_contributions": archive["data"]["word_contributions"]}
    for table in ("word_revisions", "import_batches"):
        v3[table] = [
            {k: v for k, v in row.items() if k != "actor"}
            for row in archive["data"][table]
        ]
    assert client.post("restore", json={"schema_version": 3, "data": v3}).is_success
    assert all(
        r["actor"] is None
        for r in client.get("backup").json()["data"]["word_revisions"]
    )
    r = client.post("restore", json=archive)
    assert r.is_success, r.text
    restored = client.get("backup").json()["data"]
    for table in added | {"events"}:
        assert restored[table] == archive["data"][table]


def test_clock():
    from datetime import UTC, datetime, timedelta

    from scheduler import FSRS, Preferences

    p = Preferences()
    now = datetime(2026, 1, 1, 18, 59, tzinfo=UTC)
    assert p.bounds(now)[1] == now + timedelta(minutes=1)
    engine = FSRS(p)
    state = {
        "snapshot": None,
        "state": 0,
        "card_id": uuid4(),
        "repetitions": 0,
        "lapses": 0,
    }
    learned = engine.grade(state, 4, now)
    assert learned["state"] == 2
    failed = engine.grade(learned, 1, learned["due_at"] + timedelta(days=3))
    assert failed["state"] == 3 and failed["lapses"] == 1


def test_limits_siblings_idempotency(monkeypatch):
    from datetime import UTC, datetime, timedelta

    import reviews

    before = client.get("settings").json()
    try:
        settings = before | {"types": ["Recognition", "Reading"], "new": 1}
        assert client.put("settings", json=settings).is_success
        now = datetime.now(UTC) + timedelta(days=2)
        monkeypatch.setattr(reviews, "clock", lambda: now)
        deck = client.post("decks", json={"name": str(uuid4())}).json()
        for _ in range(2):
            assert client.post(
                "vocabulary",
                json={
                    "word": str(uuid4()),
                    "reading": "あ",
                    "meanings": ["A"],
                    "decks": [deck["name"]],
                },
            ).is_success
        s = client.post("sessions?deck=" + deck["id"]).json()["id"]

        def due():
            return client.get("due?session=" + s).json()

        d = due()
        assert d["new"] == d["remaining"] == 1
        body = {
            "session": s,
            "card": d["first"],
            "rating": 1,
            "duration": 600,
            "interval": d["intervals"][0],
            "token": d["token"],
            "version": 0,
            "key": str(uuid4()),
        }
        r = client.post("reviews", json=body)
        assert r.is_success, r.text
        assert client.post("reviews", json=body).json() == r.json()
        assert due()["done"] == 1
        assert due()["remaining"] == 0
        assert datetime.fromisoformat(r.json()["due_at"]) == now + timedelta(
            seconds=body["interval"]
        )
        now += timedelta(minutes=2)
        assert due()["first"] == d["first"]
        assert due()["learning"] == 1
        assert client.post("undo?session=" + s).is_success
    finally:
        assert client.put("settings", json=before).is_success


def test_cross_origin():
    assert (
        client.post("sessions", headers={"Origin": "https://example.org"}).status_code
        == 403
    )


def test_per_deck_stats():
    deck = client.post("decks", json={"name": str(uuid4())}).json()
    assert client.get("statistics?deck=" + deck["id"]).json()["total"] == 0


def test_deck_image():
    import base64
    from io import BytesIO

    from PIL import Image

    name = str(uuid4())
    data = BytesIO()
    Image.new("RGB", (30, 30), "blue").save(data, "PNG")
    payload = {"name": name, "image": base64.b64encode(data.getvalue()).decode()}
    assert (
        client.post("decks", json={"name": name, "image": "broken"}).status_code == 422
    )
    deck = client.post("decks", json=payload).json()
    path = "decks/" + deck["id"]
    key = deck["image_key"]
    assert "image_data" not in deck
    assert client.get("deck-images/" + key).content[8:12] == b"WEBP"
    assert client.put(path, json={"name": name}).json()["image_key"] == key
    assert (
        client.put(path, json={"name": name, "image": None}).json()["image_key"] is None
    )


def test_patch_and_preview():
    deck = client.post("decks", json={"name": str(uuid4())}).json()
    word = {
        "word": str(uuid4()),
        "reading": "あ",
        "meanings": ["A"],
        "decks": [deck["name"]],
        "tags": ["one"],
        "sources": ["book"],
        "examples": [{"japanese": "あ"}],
        "types": ["Recognition"],
    }
    first = client.post("vocabulary", json=word).json()
    path = "vocabulary/" + first["id"]
    second = str(uuid4())
    client.post("vocabulary", json=word | {"word": second}).raise_for_status()
    assert client.patch(path, json={"word": second}).status_code == 409
    assert client.patch(path, json={"decks": []}).status_code == 422
    assert client.patch(path, json={}).status_code == 422
    changed = client.patch(path, json={"notes": "updated", "tags": []}).json()
    assert changed["tags"] == [] and changed["notes"] == "updated"
    for field in ["word", "reading", "meanings", "decks", "sources", "cards"]:
        assert changed[field] == first[field]
    assert changed["examples"][0]["japanese"] == "あ"
    params = {"deck": deck["id"], "limit": 1}
    preview = client.get("due/cards", params=params).json()
    assert preview["remaining"] == 2
    assert len(preview["preview"]) == 1
    assert preview["preview"][0]["card_id"] == preview["first"]
    session = client.post("sessions", params={"deck": deck["id"]}).json()
    due = client.get("due", params={"session": session["id"]}).json()
    assert "preview" not in due
    assert due["first"] == preview["first"]
    assert due["done"] == 0


def test_duplicate_imports_link_once_and_preserve_existing_cards():
    import json

    original, target, other = (str(uuid4()) for _ in range(3))
    client.post("decks", json={"name": target}).raise_for_status()
    word = {
        "word": str(uuid4()),
        "reading": "にんき",
        "meanings": ["popular"],
        "decks": [original],
        "tags": ["keep"],
        "notes": "original",
    }
    first = client.post("vocabulary", json=word).json()
    entry = word | {
        "meanings": [" Popular "],
        "tags": [],
        "notes": "changed",
        "decks": [other],
    }
    batch = {"deck": target, "entries": [entry, entry, entry | {"reading": "ひとけ"}]}
    assert client.post("imports/add", json=batch | {"deck": other}).status_code == 404
    report = client.post("imports/add", json=batch).json()
    assert report.pop("batch_id")
    assert report == {
        "received": 3,
        "saved": 1,
        "inserted": 1,
        "updated": 0,
        "linked_to_deck": 1,
        "skipped": 1,
        "failed": 0,
        "ambiguous_rows": [],
    }
    assert client.post("imports/add", json=batch).json()["skipped"] == 3
    path = "vocabulary/" + first["id"]
    assert client.get(path).json() == first | {"decks": sorted([original, target])}
    csv = "word,reading,meanings,decks\n" + word["word"] + ",にんき,changed," + other
    assert (
        client.post(
            "imports/confirm", json={"format": "csv", "content": csv, "mode": "skip"}
        ).json()["linked_to_deck"]
        == 1
    )
    assert client.get(path).json() == first | {
        "decks": sorted([original, target, other])
    }
    client.post("vocabulary?separate=true", json=word).raise_for_status()
    rows = [entry | {"decks": ["ambiguous"]}, entry | {"word": str(uuid4())}]
    result = client.post(
        "imports/confirm", json={"format": "json", "content": json.dumps(rows)}
    ).json()
    assert result["failed"] == 1 and result["ambiguous_rows"] == [1]
    assert result["inserted"] == 1
    assert "ambiguous" not in client.get(path).json()["decks"]


def test_lineage_replay_shared_contributions_and_stale_preview():
    import json

    w = {
        "word": str(uuid4()),
        "reading": "あげる",
        "meanings": ["Raise"],
        "examples": [{"japanese": "手を上げる。"}],
    }
    first = client.post("vocabulary", json=w).json()
    path = "vocabulary/" + first["id"]

    def upload(filename, entry):
        return client.post(
            "imports/confirm",
            json={
                "filename": filename,
                "format": "json",
                "content": json.dumps([entry]),
            },
        ).json()

    def history():
        return client.get(path + "/history").json()["revisions"]

    def undo(req, confirm=True):
        return client.post(path + "/revert", json=req | {"confirm": confirm})

    extra = w | {
        "meanings": [" raise ", "Increase", "increase", "Bad"],
        "examples": w["examples"] + [{"japanese": "値段を上げる。"}],
        "notes": "imported",
    }
    a = upload("a.json", extra)
    assert a["updated"] == 1
    assert client.get(path).json()["meanings"] == ["Raise", "Increase", "Bad"]
    source = history()[0]
    assert source["filename"] == "a.json" and source["batch_id"] == a["batch_id"]
    req = {"revision": source["id"], "latest": source["id"]}
    assert undo(req, False).is_success
    upload("b.json", w | {"meanings": ["increase"]})
    client.patch(path, json={"notes": "manual correction"}).raise_for_status()
    assert undo(req).status_code == 409
    req["latest"] = history()[0]["id"]
    preview = undo(req, False).json()["changes"]
    assert {c["field"] for c in preview} == {"meanings", "examples"}
    assert undo(req).is_success
    word = client.get(path).json()
    assert word["notes"] == "manual correction"
    assert word["cards"] == first["cards"]
    assert len(word["examples"]) == 1
    assert word["meanings"] == ["Raise", "Increase"]
    rev = history()[0]
    assert undo({"latest": rev["id"], "revision": rev["id"]}).is_success
    assert "Bad" in client.get(path).json()["meanings"]
    bad = next(c for c in source["changes"] if c.get("value") == "Bad")
    assert undo(
        req | {"latest": history()[0]["id"], "contribution": bad["id"]}
    ).is_success
    word = client.get(path).json()
    assert "Bad" not in word["meanings"] and len(word["examples"]) == 2
    assert word["notes"] == "manual correction"


def test_csv_batch_reverts_only_one_word():
    a, b = str(uuid4()), str(uuid4())
    first = client.post(
        "vocabulary", json={"word": a, "reading": "あ", "meanings": ["one"]}
    ).json()
    path = "vocabulary/" + first["id"]
    csv = f"word,reading,meanings\n{a},あ,two\n{a},あ,three\n{b},あ,four"
    result = client.post(
        "imports/confirm",
        json={"format": "csv", "content": csv, "filename": "test.csv"},
    ).json()
    assert result["inserted"] == 1 and result["updated"] == 2
    latest = client.get(path + "/history").json()["revisions"][0]["id"]
    assert client.post(
        path + "/revert", json={"latest": latest, "revision": latest, "confirm": True}
    ).is_success
    assert client.get(path).json()["meanings"] == ["one"]
    assert client.get("vocabulary", params={"q": b}).json()[0]["meanings"] == ["four"]


def test_mcp_import_source_and_last_meaning_protection():
    deck = str(uuid4())
    client.post("decks", json={"name": deck}).raise_for_status()
    entry = {"word": str(uuid4()), "reading": "そら", "meanings": ["Sky"]}
    first = client.post("vocabulary", json=entry).json()
    path = "vocabulary/" + first["id"]
    initial = client.get(path + "/history").json()["revisions"][0]["id"]
    assert (
        client.post(
            path + "/revert",
            json={"latest": initial, "revision": initial, "confirm": True},
        ).status_code
        == 409
    )
    enriched = entry | {
        "meanings": ["sky", "air"],
        "examples": [{"japanese": "青い空"}],
    }
    report = client.post(
        "imports/add", json={"deck": deck, "entries": [enriched]}
    ).json()
    assert report["updated"] == 1
    revision = client.get(path + "/history").json()["revisions"][0]
    assert revision["origin"] == "Agent" and revision["batch_id"] == report["batch_id"]
    assert client.get(path).json()["meanings"] == ["Sky", "air"]
    assert client.post(
        path + "/revert",
        json={"latest": revision["id"], "revision": revision["id"], "confirm": True},
    ).is_success
    restored = client.get(path).json()
    for field in ("meanings", "examples", "cards", "decks"):
        assert restored[field] == first[field]


def test_lineage_activity():
    from urllib.parse import quote

    actor = "テスト" + str(uuid4())
    headers = {"X-Kotoba-Actor": quote(actor)}
    w = {"word": str(uuid4()), "reading": "あ", "meanings": ["first"]}
    created = client.post("vocabulary", json=w, headers=headers).json()
    upload = client.post(
        "imports/confirm",
        json={
            "format": "csv",
            "filename": "test.csv",
            "content": "word,reading,meanings\n" + w["word"] + ",あ,second",
        },
        headers=headers,
    ).json()
    result = client.get("lineage", params={"q": w["word"]}).json()["items"]
    assert [e["kind"] for e in result] == ["Import", "Added"]
    assert result[0]["actor"] == actor and result[0]["id"] == upload["batch_id"]
    assert result[0]["word"] == w["word"] and result[0]["reading"] == w["reading"]
    changes = client.get("lineage/" + upload["batch_id"]).json()["items"][0]["changes"]
    assert {"field": "meanings", "value": "second", "action": "add"} in changes
    file = client.get("export", headers=headers).json()
    exports = client.get("lineage", params={"q": actor, "kind": "Export"}).json()[
        "items"
    ]
    assert exports[0]["summary"]["exported"] == len(file)
    assert client.delete("vocabulary/" + created["id"], headers=headers).is_success
    assert (
        client.get("lineage", params={"q": actor}).json()["items"][0]["kind"]
        == "Archive"
    )


def test_flagged_word():
    deck = client.post("decks", json={"name": str(uuid4())}).json()
    word = {
        "word": str(uuid4()),
        "reading": "あ",
        "meanings": ["A"],
        "decks": [deck["name"]],
        "examples": [{"japanese": "本を探した。", "english": "I looked for a book."}],
    }
    w = client.post("vocabulary", json=word).json()
    session = client.post("sessions?deck=" + deck["id"]).json()["id"]
    flag = {
        "session": session,
        "example_id": w["examples"][0]["id"],
        "selection": "探した",
    }
    assert client.post("flags", json=flag | {"selection": "無"}).status_code == 422
    saved = client.post("flags", json=flag).json()
    assert saved["deck"] == deck["name"]
    assert client.post("flags", json=flag).json()["id"] == saved["id"]
    url = "flags/" + saved["id"] + "/resolve"
    query = "flags?example_id=" + flag["example_id"]
    entry = {
        "word": "探す",
        "reading": "さがす",
        "meanings": ["to look for"],
        "examples": [
            {
                "japanese": "鍵を探す。",
                "reading": "かぎをさがす。",
                "english": "I look for the key.",
            }
        ],
    }
    body = {"deck": deck["name"], "entry": entry}
    assert client.post(url, json=body | {"deck": str(uuid4())}).status_code == 404
    assert (
        client.post(url, json=body | {"entry": entry | {"examples": []}}).status_code
        == 422
    )
    assert client.get(query).json() == [saved]
    assert client.post(url, json=body).json()["saved"] == 1
    assert client.get(query).json() == []
    assert client.post(url, json=body).status_code == 404
    again = client.post("flags", json=flag).json()
    assert (
        client.post("flags/" + again["id"] + "/resolve", json=body).json()["skipped"]
        == 1
    )
    assert client.get(query).json() == []


def test_hard_card_returns_while_answering_next_card(monkeypatch):
    from datetime import UTC, datetime, timedelta

    import reviews

    now = (datetime.now(UTC) + timedelta(days=5)).replace(hour=3, minute=0)
    monkeypatch.setattr(reviews, "clock", lambda: now)
    deck = client.post("decks", json={"name": str(uuid4())}).json()
    for _ in range(2):
        assert client.post(
            "vocabulary",
            json={
                "word": str(uuid4()),
                "reading": "あ",
                "meanings": ["A"],
                "decks": [deck["name"]],
                "types": ["Recognition"],
            },
        ).is_success
    session = client.post("sessions?deck=" + deck["id"]).json()["id"]

    def due():
        return client.get("due?session=" + session).json()

    def rate(d, rating):
        return client.post(
            "reviews?include_due=true",
            json={
                "session": session,
                "card": d["first"],
                "rating": rating,
                "duration": 500,
                "interval": d["intervals"][rating - 1],
                "token": d["token"],
                "version": d["card"]["version"],
                "key": str(uuid4()),
            },
        )

    first = due()
    assert rate(first, 2).is_success
    second = due()
    assert second["first"] != first["first"]
    now += timedelta(seconds=first["intervals"][1] + 1)
    assert due()["first"] == first["first"]
    returned = rate(second, 3).json()["due"]
    assert returned == due()
    assert returned["first"] == first["first"]
    assert rate(first, 2).status_code == 409
    assert rate(returned, 3).is_success
    assert due()["done"] == 3


def test_learning_batch(monkeypatch):
    from datetime import UTC, datetime, timedelta

    import reviews

    before = client.get("settings").json()
    now = (datetime.now(UTC) + timedelta(days=10)).replace(hour=3, minute=0)
    monkeypatch.setattr(reviews, "clock", lambda: now)
    deck = client.post("decks", json={"name": str(uuid4())}).json()
    for _ in range(4):
        assert client.post(
            "vocabulary",
            json={
                "word": str(uuid4()),
                "reading": "あ",
                "meanings": ["A"],
                "decks": [deck["name"]],
            },
        ).is_success
    path = "sessions?deck=" + deck["id"]
    session = client.post(path).json()["id"]

    def due():
        return client.get("due?session=" + session).json()

    def move(d, action):
        return client.post(
            "learn?include_due=true",
            json={
                "session": session,
                "card": d["first"],
                "step": d["batch"]["step"],
                "token": d["token"],
                "action": action,
            },
        )

    def rate(d):
        return client.post(
            "reviews",
            json={
                "session": session,
                "card": d["first"],
                "key": str(uuid4()),
                "version": d["card"]["version"],
                "token": d["token"],
                "rating": 3,
                "duration": 600,
                "interval": d["intervals"][2],
            },
        )

    try:
        assert before["introduce"] and before["practice"] and before["batch_size"] == 5
        config = before | {"batch_size": 2, "new": 3}
        assert client.put("settings", json=config).is_success
        first = due()
        assert first["phase"] == "learn" and first["new"] == 3
        assert move(first, "later").json()["due"] == due()
        assert move(first, "later").status_code == 409
        second = due()
        assert second["first"] != first["first"]
        assert move(second, "learned").is_success
        assert client.post(path).json()["id"] == session
        assert due()["first"] == first["first"]
        assert move(due(), "learned").is_success
        assert due()["phase"] == "practice" and due()["first"] == second["first"]
        assert move(due(), "almost").is_success
        assert due()["first"] == first["first"]
        assert move(due(), "forgot").is_success
        assert due()["phase"] == "learn"
        assert move(due(), "learned").is_success
        d = due()
        assert d["done"] == 0 and d["new"] == 3 and d["card"]["version"] == 0
        assert rate(d).is_success
        assert due()["phase"] == "practice" and due()["done"] == 1
        practice = due()
        now += timedelta(seconds=d["intervals"][2] + 1)
        assert move(practice, "almost").is_success
        review = due()
        assert "phase" not in review and review["first"] == d["first"]
        assert rate(review).is_success
        assert due()["phase"] == "practice" and due()["first"] == first["first"]
        assert rate(due()).is_success
        assert due()["batch"]["size"] == 1 and due()["new"] == 1
        assert move(due(), "known").is_success
        assert due()["phase"] == "review"
        assert rate(due()).is_success
        assert due()["remaining"] == 0
        assert client.put(
            "settings",
            json=config | {"new": 4, "practice": False, "show_examples": False},
        ).is_success
        assert not due()["show_examples"]
        assert move(due(), "learned").is_success
        assert due()["phase"] == "review"
        assert client.put(
            "settings", json=config | {"new": 4, "introduce": False}
        ).is_success
        assert "phase" not in due()
    finally:
        assert client.put("settings", json=before).is_success


def test_queue_jit_scope(monkeypatch):
    from database import DB, engine
    from reviews import clock, queue
    from vocabulary import prefs

    with DB(engine) as db, db.begin():
        now = clock()
        settings = prefs(db)
        one = db.one
        observed = []

        def record(sql, **params):
            if "AS still_due" in sql:
                observed.append(one("SHOW jit")["jit"])
            return one(sql, **params)

        monkeypatch.setattr(db, "one", record)
        db.run("SET LOCAL jit = on")
        enabled = queue(db, settings, None, now, study=True)
        assert db.one("SHOW jit")["jit"] == "on"
        db.run("SET LOCAL jit = off")
        assert queue(db, settings, None, now, study=True) == enabled
        assert db.one("SHOW jit")["jit"] == "off"
        assert observed == ["off", "off"]


def test_fresh_limit_keeps_all_kinds_and_resets():
    from uuid import UUID

    from database import DB, engine
    from reviews import clock, queue
    from scheduler import Preferences

    name = str(uuid4())
    deck = client.post("decks", json={"name": name, "daily_new_limit": 2}).json()
    kinds = ["Recognition", "Production", "Reading"]
    for i in range(6):
        term = f"{name}-{i}"
        assert client.post(
            "vocabulary",
            json={
                "word": term,
                "reading": "ご",
                "meanings": [term, term + " more"],
                "decks": [name],
                "types": kinds,
            },
        ).is_success
    # Matching spelling and multiple definitions must still return one entry.
    assert len(client.get("vocabulary", params={"q": term}).json()) == 1
    with DB(engine) as db:
        p = Preferences(types=kinds, new=10000, bury=False)
        now = clock()
        data = queue(db, p, UUID(deck["id"]), now, preview=10, study=True)
        assert data["remaining"] == 6 and data["new"] == 2
        assert len(data["fresh_cards"]) == 2
        assert len({item["word_id"] for item in data["preview"]}) == 2
        assert data["next"] == p.bounds(now)[1]
        p.bury = True
        assert queue(db, p, UUID(deck["id"]), now)["remaining"] == 2
