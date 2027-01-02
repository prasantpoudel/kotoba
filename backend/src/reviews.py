import hashlib
import json
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from chapters import scope_words
from scheduler import FSRS, Preferences
from vocabulary import Conn, get, prefs

router = APIRouter()
release = version("fsrs")


def clock():
    return datetime.now(UTC)


def require(ok: bool):
    if not ok:
        raise HTTPException(409, "Study state changed. Refresh the queue.")


def _rank_queue(db: Conn, sql: str, *, jit_enabled: bool, **params) -> dict:
    # On the Pi, JIT compilation costs more than executing the ranking query.
    # Keep the caller's setting for later statements. On SQL failure the
    # request rolls back, which also clears SET LOCAL.
    if not jit_enabled:
        return db.one(sql, **params)
    db.run("SET LOCAL jit = off")
    result = db.one(sql, **params)
    db.run("SET LOCAL jit = on")
    return result


def queue(
    db: Conn,
    p: Preferences,
    deck: UUID | None,
    now: datetime,
    preview: int = 0,
    *,
    scope: str = "study",
    candidate: UUID | None = None,
    study: bool = False,
):
    start, end = p.bounds(now)
    limits = (
        db.one(
            """
                SELECT *
                FROM decks
                WHERE id = :deck
            """,
            deck=deck,
        )
        if deck
        else {}
    )
    # Read the current setting with the limits to avoid a separate round trip.
    daily_usage = """
        SELECT COUNT(*) FILTER (WHERE e.prior ->> 'state' = '2') AS reviews,
            COUNT(DISTINCT e.word_id) FILTER (WHERE e.prior ->> 'introduced' = 'true') AS fresh,
            CURRENT_SETTING('jit') = 'on' AS jit_enabled
        FROM effective AS e
        WHERE e.reviewed_at >= :start
            AND (
                (
                    CAST(:deck AS UUID) IS NOT NULL
                    AND EXISTS (
                        SELECT 1
                        FROM memberships AS m
                            JOIN decks AS d ON d.id = m.deck_id
                        WHERE m.word_id = e.word_id
                            AND m.deck_id = :deck
                            AND d.srs_enabled
                    )
                )
                OR (
                    CAST(:deck AS UUID) IS NULL
                    AND (
                        NOT EXISTS (
                            SELECT 1
                            FROM memberships AS m
                            WHERE m.word_id = e.word_id
                        )
                        OR EXISTS (
                            SELECT 1
                            FROM memberships AS m
                                JOIN decks AS d ON d.id = m.deck_id
                            WHERE m.word_id = e.word_id
                                AND d.srs_enabled
                        )
                    )
                )
            );
    """
    used = db.one(daily_usage, start=start, deck=deck)
    global_used = db.one(daily_usage, start=start, deck=None) if deck else used

    def available(key: str, total: int, field: str) -> int:
        left = total - global_used[field]
        limit = limits.get(key)
        return max(0, left if limit is None else min(left, limit - used[field]))

    selected, blocked = scope_words(db, p.types, deck, scope)
    params = {
        "scope_words": selected,
        "blocked": blocked,
        "enabled": limits.get("srs_enabled", False),
        "deck": deck,
        "now": now,
        "types": p.types,
        "reset": end,
        "new": available("daily_new_limit", p.new, "fresh"),
        "reviews": available("daily_review_limit", p.reviews, "reviews"),
        "bury": p.bury,
    }
    # Apply deck order before truncating fresh candidates. Keep one overflow word
    # for the daily reset, allowing every enabled kind for each word.
    fresh_limit = (params["new"] + 1) * len(set(p.types))
    data = _rank_queue(
        db,
        """
            WITH
                eligible AS NOT MATERIALIZED (
                    SELECT
                        s.card_id,
                        s.state,
                        s.due_at,
                        c.kind,
                        c.word_id,
                        m.study_position AS position_in_deck,
                        w.reader_due IS NOT NULL AS manual,
                        COALESCE(w.reader_due, GREATEST(s.due_at, c.buried_until)) AS ready,
                        CASE s.state
                            WHEN 0 THEN 3
                            WHEN 2 THEN 2
                            ELSE 1
                        END AS priority
                    FROM states AS s
                        JOIN cards AS c ON s.card_id = c.id
                        JOIN words AS w ON c.word_id = w.id
                        LEFT JOIN memberships m ON m.word_id = c.word_id
                        AND m.deck_id = :deck
                    WHERE NOT w.deleted
                        AND NOT c.suspended
                        AND c.kind = ANY(:types)
                        AND (
                            w.reader_due IS NOT NULL
                            OR c.word_id <> ALL (CAST(:blocked AS UUID[]))
                        )
                        AND (
                            CAST(:scope_words AS UUID[]) IS NULL
                            OR c.word_id = ANY(CAST(:scope_words AS UUID[]))
                        )
                        AND (
                            (
                                m.deck_id IS NOT NULL
                                AND :enabled
                            )
                            OR (
                                CAST(:deck AS UUID) IS NULL
                                AND (
                                    NOT EXISTS (
                                        SELECT 1
                                        FROM decks
                                        WHERE NOT srs_enabled
                                    )
                                    OR NOT EXISTS (
                                        SELECT 1
                                        FROM memberships AS m
                                        WHERE m.word_id = c.word_id
                                    )
                                    OR EXISTS (
                                        SELECT 1
                                        FROM memberships AS m
                                            JOIN decks AS d ON d.id = m.deck_id
                                        WHERE m.word_id = c.word_id
                                            AND d.srs_enabled
                                    )
                                )
                            )
                        )
                ),
                introduced AS MATERIALIZED (
                    SELECT DISTINCT
                        c.word_id
                    FROM states AS s
                        JOIN cards AS c ON c.id = s.card_id
                    WHERE s.state <> 0
                ),
                candidates AS (
                    SELECT
                        e.*,
                        FALSE AS fresh
                    FROM introduced AS i
                        JOIN eligible AS e ON e.word_id = i.word_id
                    WHERE e.ready <= :now
                        AND NOT e.manual
                    UNION ALL
                    SELECT
                        e.*,
                        NOT EXISTS (
                            SELECT 1
                            FROM introduced i
                            WHERE i.word_id = e.word_id
                        ) AS fresh
                    FROM eligible e
                    WHERE e.manual
                        AND e.ready <= :now
                    UNION ALL
                    (
                        SELECT
                            e.*,
                            TRUE AS fresh
                        FROM eligible AS e
                        WHERE NOT e.manual
                            AND e.state = 0
                            AND e.ready <= :now
                            AND NOT EXISTS (
                                SELECT 1
                                FROM introduced AS i
                                WHERE i.word_id = e.word_id
                            )
                        ORDER BY e.position_in_deck,
                            e.word_id
                        LIMIT :fresh_limit
                    )
                ),
                future AS (
                    SELECT card_id
                    FROM states
                    WHERE due_at > :now
                    UNION
                    SELECT id
                    FROM cards
                    WHERE buried_until > :now
                    UNION
                    SELECT c.id
                    FROM cards c
                        JOIN words w ON w.id = c.word_id
                    WHERE w.reader_due > :now
                ),
                pending AS (
                    SELECT
                        e.*,
                        ROW_NUMBER() OVER (
                            PARTITION BY e.word_id
                            ORDER BY e.priority,
                                e.due_at,
                                e.kind DESC
                        ) AS sibling
                    FROM candidates AS e
                ),
                ranked AS (
                    SELECT
                        *,
                        DENSE_RANK() OVER (
                            PARTITION BY manual,
                                fresh
                            ORDER BY position_in_deck,
                                word_id
                        ) AS word_rank,
                        ROW_NUMBER() OVER (
                            PARTITION BY manual,
                                state
                            ORDER BY due_at,
                                card_id
                        ) AS review_rank
                    FROM pending
                    WHERE sibling = 1
                        OR (
                            NOT :bury
                            AND NOT manual
                        )
                ),
                due AS (
                    SELECT *
                    FROM ranked
                    WHERE (
                            manual
                            OR NOT fresh
                            OR word_rank <= :new
                        )
                        AND (
                            manual
                            OR state <> 2
                            OR review_rank <= :reviews
                        )
                )
            SELECT
                COUNT(*) AS remaining,
                COUNT(DISTINCT word_id) FILTER (WHERE fresh) AS new,
                COUNT(*) FILTER (WHERE state = 2) AS reviews,
                COUNT(*) FILTER (WHERE state IN (1, 3)) AS learning,
                LEAST(
                    (
                        SELECT MIN(e.ready)
                        FROM future AS f
                            JOIN eligible AS e ON e.card_id = f.card_id
                        WHERE e.ready > :now
                    ),
                    (
                        SELECT :reset
                        WHERE EXISTS (
                                SELECT 1
                                FROM ranked
                                WHERE NOT manual
                                    AND (
                                        (
                                            fresh
                                            AND word_rank > :new
                                        )
                                        OR (
                                            state = 2
                                            AND review_rank > :reviews
                                        )
                                    )
                            )
                    )
                ) AS next,
                (
                    ARRAY_AGG(
                        card_id
                        ORDER BY manual DESC,
                            priority,
                            CASE
                                WHEN fresh
                                AND NOT manual THEN position_in_deck
                            END,
                            due_at,
                            card_id
                    )
                )[1] AS first,
                ARRAY(
                    SELECT card_id
                    FROM due
                    WHERE :study
                        AND fresh
                        AND NOT manual
                        AND sibling = 1
                    ORDER BY position_in_deck,
                        due_at,
                        card_id
                ) AS fresh_cards,
                (
                    ARRAY_AGG(
                        fresh
                        AND NOT manual
                        ORDER BY manual DESC,
                            priority,
                            CASE
                                WHEN fresh
                                AND NOT manual THEN position_in_deck
                            END,
                            due_at,
                            card_id
                    )
                )[1] AS first_fresh,
                BOOL_OR(card_id = :candidate) AS still_due,
                ARRAY(
                    SELECT JSONB_BUILD_OBJECT(
                            'card_id',
                            d.card_id,
                            'word_id',
                            d.word_id,
                            'kind',
                            d.kind,
                            'word',
                            w.word,
                            'due_at',
                            d.ready
                        )
                    FROM due d
                        JOIN words w ON w.id = d.word_id
                    ORDER BY d.manual DESC,
                        d.priority,
                        CASE
                            WHEN d.fresh
                            AND NOT d.manual THEN d.position_in_deck
                        END,
                        d.due_at,
                        d.card_id
                    LIMIT :preview
                ) AS preview
            FROM due;
        """,
        fresh_limit=fresh_limit,
        jit_enabled=global_used["jit_enabled"],
        preview=preview,
        candidate=candidate,
        study=study,
        **params,
    )
    if not study:
        data.pop("fresh_cards")
        data.pop("first_fresh")
    if candidate is None:
        data.pop("still_due")
    if not preview:
        data.pop("preview")
    return data


@router.get("/due/cards")
def due_cards(db: Conn, deck: UUID | None = None, limit: int = Query(10, ge=1, le=30)):
    return queue(db, prefs(db), deck, clock(), preview=limit)


@router.post("/sessions")
def start(db: Conn, deck: UUID | None = None, scope: str = "study"):
    if scope != "study":
        scope_words(db, prefs(db).types, deck, scope)
    if (
        deck
        and not db.one(
            """
                SELECT srs_enabled
                FROM decks
                WHERE id = :deck
            """,
            deck=deck,
        )["srs_enabled"]
    ):
        raise HTTPException(409, "This deck is paused for daily SRS.")
    found = db.rows(
        """
            SELECT *
            FROM sessions
            WHERE status = 'active'
                AND deck_id IS NOT DISTINCT FROM CAST(:d AS UUID)
                AND session_type = :scope
            ORDER BY started_at DESC
            LIMIT 1
        """,
        d=deck,
        scope=scope,
    )
    return (
        found[0]
        if found
        else db.one(
            """
                INSERT INTO sessions (deck_id, session_type)
                VALUES (:d, :scope)
                RETURNING *
            """,
            d=deck,
            scope=scope,
        )
    )


def token(p: Preferences, day: datetime, session: UUID, card: UUID):
    return hashlib.sha256(
        (
            p.model_dump_json() + day.isoformat() + release + str(session) + str(card)
        ).encode()
    ).hexdigest()


def study_queue(
    db: Conn, session: UUID, p: Preferences, now: datetime, *, advancing: bool = False
):
    current = db.one(
        """
            SELECT
                deck_id,
                session_type,
                learning_batch
            FROM sessions
            WHERE id = :id
                AND status = 'active'
        """,
        id=session,
    )
    data = queue(
        db, p, current["deck_id"], now, scope=current["session_type"], study=True
    )
    data["scope"] = current["session_type"]
    fresh = data.pop("fresh_cards")
    first_fresh = data.pop("first_fresh")
    # New reviews interrupt the next prompt, never the current answer.
    if not p.introduce or not fresh or (not advancing and not first_fresh):
        return data, None

    batch = current["learning_batch"] or {}
    day = p.bounds(now)[0].isoformat()
    settings = [day, p.batch_size, p.practice]
    eligible = {str(card) for card in fresh}
    items = []
    if batch.get("settings") == settings:
        items = [item for item in batch["items"] if item["id"] in eligible]
    if not items:
        items = [{"id": str(card), "phase": "learn"} for card in fresh[: p.batch_size]]
        batch = {"settings": settings, "size": len(items), "step": 0}
    batch["items"] = items
    data["first"] = UUID(items[0]["id"])
    data["phase"] = items[0]["phase"]
    data["batch"] = {
        "size": batch["size"],
        "remaining": len(items),
        "learning": sum(i["phase"] == "learn" for i in items),
        "step": batch["step"],
    }
    return data, batch


class LearningAction(BaseModel):
    session: UUID
    card: UUID
    token: str
    step: int
    action: Literal["known", "learned", "later", "forgot", "almost"]


@router.post("/learn")
def learn(db: Conn, action: LearningAction, include_due: bool = False):
    p, now = prefs(db), clock()
    data, batch = study_queue(db, action.session, p, now, advancing=True)
    require(batch is not None and data["first"] == action.card)
    require(action.token == token(p, p.bounds(now)[0], action.session, action.card))
    require(action.step == batch["step"])
    items = batch["items"]
    item = items.pop(0)
    if item["phase"] == "learn":
        require(action.action in ("known", "learned", "later"))
        if action.action == "known" or (action.action == "learned" and not p.practice):
            item["phase"] = "review"
            items.insert(0, item)
        elif action.action == "learned":
            item["phase"] = "practice"
            items.append(item)
        else:
            # Keep all introductions ahead of the first recall attempt.
            items.insert(sum(i["phase"] == "learn" for i in items), item)
    else:
        require(item["phase"] == "practice" and action.action in ("forgot", "almost"))
        if action.action == "forgot":
            item["phase"] = "learn"
            items.insert(0, item)
        else:
            items.append(item)
    batch["step"] += 1
    db.run(
        """
            UPDATE sessions
            SET learning_batch = CAST(:batch AS JSONB)
            WHERE id = :id
        """,
        batch=json.dumps(batch),
        id=action.session,
    )
    result = {"step": batch["step"]}
    if include_due:
        result["due"] = due(db, action.session)
    return result


@router.get("/due")
def due(db: Conn, session: UUID | None = None):
    p = prefs(db)
    now = clock()
    if session:
        data, _ = study_queue(db, session, p, now)
        data["show_examples"] = p.show_examples
    else:
        data = queue(db, p, None, now)
    data.update(
        db.one(
            """
                SELECT
                    COUNT(*) done,
                    COALESCE(SUM(duration), 0) elapsed
                FROM effective
                WHERE session_id = :s
            """,
            s=session,
        )
    )
    if session and data["first"]:
        state = db.one(
            """
                SELECT
                    s.*,
                    c.kind,
                    c.word_id
                FROM states s
                    JOIN cards c ON c.id = card_id
                WHERE card_id = :id
            """,
            id=data["first"],
        )
        scheduler = FSRS(p)
        data.update(
            card=state,
            word=get(db, state["word_id"]),
            recall=scheduler.recall(state, now),
            token=token(p, p.bounds(now)[0], session, data["first"]),
            intervals=[
                int((scheduler.grade(state, i, now)["due_at"] - now).total_seconds())
                for i in range(1, 5)
            ],
        )
    return data


@router.post("/sessions/{id}/finish")
def finish(db: Conn, id: UUID):
    return db.one(
        """
            UPDATE sessions
            SET status = 'finished',
                completed_at = NOW()
            WHERE id = :id
            RETURNING id
        """,
        id=id,
    )


@router.post("/cards/{id}/{action}")
def manage(db: Conn, id: UUID, action: Literal["bury", "suspend", "resume"]):
    db.run(
        """
            UPDATE states
            SET version = version + 1
            WHERE card_id = :id
        """,
        id=id,
    )
    if action == "bury":
        end = prefs(db).bounds(clock())[1]
        db.run(
            """
                UPDATE words
                SET reader_due = :end
                WHERE id = (
                        SELECT word_id
                        FROM cards
                        WHERE id = :id
                    )
                    AND reader_due < :end
            """,
            end=end,
            id=id,
        )
        return db.one(
            """
                UPDATE cards
                SET buried_until = :end
                WHERE id = :id
                RETURNING id
            """,
            id=id,
            end=end,
        )
    return db.one(
        """
            UPDATE cards
            SET suspended = :flag,
                buried_until = NULL
            WHERE id = :id
            RETURNING id
        """,
        id=id,
        flag=action == "suspend",
    )


class ReaderChoice(BaseModel):
    days: Literal[0, 7, 30, 90] | None
    expected: datetime | None


@router.post("/decks/{deck}/reader/{word}")
def schedule_reader(db: Conn, deck: UUID, word: UUID, choice: ReaderChoice):
    row = db.one(
        """
            SELECT
                w.reader_due,
                d.srs_enabled
            FROM words w
                JOIN memberships m ON m.word_id = w.id
                JOIN decks d ON d.id = m.deck_id
            WHERE NOT w.deleted
                AND w.id = :word
                AND d.id = :deck
        """,
        word=word,
        deck=deck,
    )
    if row["reader_due"] != choice.expected:
        raise HTTPException(409, "Schedule changed. Reload the word and try again.")
    if choice.days is not None:
        if not row["srs_enabled"]:
            raise HTTPException(409, "Resume this deck before scheduling words.")
        if not db.rows(
            """
                SELECT id
                FROM cards
                WHERE word_id = :word
                    AND NOT suspended
                    AND kind = ANY(:types)
            """,
            word=word,
            types=prefs(db).types,
        ):
            raise HTTPException(409, "No active card for this word.")
    due_at = None if choice.days is None else clock() + timedelta(days=choice.days)
    db.run(
        """
            UPDATE states
            SET version = version + 1
            WHERE card_id IN (
                    SELECT id
                    FROM cards
                    WHERE word_id = :word
                )
        """,
        word=word,
    )
    db.run(
        """
            UPDATE words
            SET reader_due = :due,
                reader_known = :known
            WHERE id = :word
        """,
        word=word,
        due=due_at,
        known=bool(choice.days),
    )
    return get(db, word)


class Submission(BaseModel):
    session: UUID
    card: UUID
    key: UUID
    version: int
    token: str
    rating: int = Field(ge=1, le=4)
    duration: int = Field(ge=0, le=86400000)
    interval: int


def encode(obj):
    return json.dumps(obj, default=str)


def persist(db: Conn, id: UUID, state: dict):
    db.run(
        """
            UPDATE states
            SET snapshot = CAST(:payload AS JSONB),
                state = :state,
                due_at = :due_at,
                repetitions = :repetitions,
                lapses = :lapses,
                version = version + 1,
                scheduler_version = :release
            WHERE card_id = :target
        """,
        target=id,
        payload=encode(state["snapshot"]) if state["snapshot"] else None,
        release=release,
        **state,
    )


@router.post("/reviews")
def rate(db: Conn, r: Submission, include_due: bool = False):
    def response(result: dict):
        if include_due:
            return {**result, "due": due(db, r.session)}
        return result

    previous = db.rows(
        """
            SELECT *
            FROM events
            WHERE idempotency_key = :key
        """,
        key=r.key,
    )
    if previous:
        e = previous[0]
        require(
            e["card_id"] == r.card
            and e["rating"] == r.rating
            and e["session_id"] == r.session
        )
        return response(e["result"])
    old = db.one(
        """
            SELECT
                s.*,
                word_id,
                w.reader_due,
                w.reader_known
            FROM states s
                JOIN cards c ON card_id = c.id
                JOIN words w ON w.id = c.word_id
            WHERE card_id = :id
            FOR UPDATE
        """,
        id=r.card,
    )
    session = db.one(
        """
            SELECT *
            FROM sessions
            WHERE id = :id
                AND status = 'active'
        """,
        id=r.session,
    )
    p = prefs(db)
    now = clock()
    start, end = p.bounds(now)
    require(
        old["version"] == r.version and token(p, start, r.session, r.card) == r.token
    )
    # A learning card can move ahead while the learner is answering.
    require(
        queue(
            db,
            p,
            session["deck_id"],
            now,
            scope=session["session_type"],
            candidate=r.card,
        )["still_due"]
    )
    after = FSRS(p).grade(old, r.rating, now)
    require(int((after["due_at"] - now).total_seconds()) == r.interval)
    old["introduced"] = not db.rows(
        """
            SELECT 1
            FROM cards
                JOIN states ON card_id = cards.id
            WHERE word_id = :word
                AND state <> 0
        """,
        word=old["word_id"],
    )
    old["siblings"] = []
    if p.bury:
        old["siblings"] = db.rows(
            """
                SELECT
                    id,
                    buried_until
                FROM cards
                WHERE word_id = :word
                    AND id <> :id
            """,
            word=old["word_id"],
            id=r.card,
        )
        db.run(
            """
                UPDATE cards
                SET buried_until = :end
                WHERE word_id = :word
                    AND id <> :id
            """,
            end=end,
            word=old["word_id"],
            id=r.card,
        )
    db.run(
        """
            INSERT INTO events (
                    card_id,
                    session_id,
                    rating,
                    reviewed_at,
                    duration,
                    prior,
                    result,
                    scheduler_version,
                    idempotency_key
                )
            VALUES (
                    :card,
                    :session,
                    :rating,
                    :now,
                    :duration,
                    CAST(:before AS JSONB),
                    CAST(:after AS JSONB),
                    :release,
                    :key
                )
        """,
        **r.model_dump(),
        now=now,
        before=encode(old),
        after=encode(after),
        release=release,
    )
    db.run(
        """
            UPDATE words
            SET reader_due = NULL,
                reader_known = FALSE
            WHERE id = :word
                AND reader_due IS NOT NULL
        """,
        word=old["word_id"],
    )
    persist(db, r.card, after)
    return response(json.loads(encode(after)))


@router.post("/undo")
def undo(db: Conn, session: UUID):
    e = db.one("""
        SELECT *
        FROM effective
        ORDER BY seq DESC
        LIMIT 1
    """)
    require(e["session_id"] == session)
    old = e["prior"]
    persist(db, e["card_id"], old)
    if old.get("reader_due"):
        db.run(
            """
                UPDATE words
                SET reader_due = :due,
                    reader_known = :known
                WHERE id = :word
                    AND reader_due IS NULL
            """,
            word=old["word_id"],
            due=old["reader_due"],
            known=old["reader_known"],
        )
    for c in old["siblings"]:
        db.run(
            """
                UPDATE cards
                SET buried_until = :buried_until
                WHERE id = :id
            """,
            **c,
        )
    db.run(
        """
            INSERT INTO events (card_id, session_id, reviewed_at, reverses)
            VALUES (:c, :s, :now, :e)
        """,
        c=e["card_id"],
        s=session,
        now=clock(),
        e=e["id"],
    )
    return e["card_id"]
