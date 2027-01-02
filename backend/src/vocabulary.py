from typing import Annotated
from unicodedata import normalize
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field, StringConstraints

import images
import lineage
from chapters import chapter_options, chapters
from database import DB, transaction
from scheduler import Kind, Preferences

router = APIRouter()
Conn = Annotated[DB, Depends(transaction, scope="function")]
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class Example(BaseModel):
    japanese: Name
    english: str = ""
    reading: str = ""


class Word(BaseModel):
    word: Name
    reading: Name
    meanings: list[Name] = Field(min_length=1)
    part_of_speech: str | None = None
    jlpt_level: str | None = None
    notes: str | None = None
    decks: list[Name] = []
    tags: list[Name] = []
    sources: list[Name] = []
    examples: list[Example] = []
    types: list[Kind] | None = Field(None, min_length=1)


class Deck(BaseModel):
    image: str | None = Field(None, max_length=7000000, exclude=True)

    def values(self):
        artwork = (
            images.store(images.normalize(self.image))
            if self.image
            else {"image_key": None, "image_data": None}
        )
        return self.model_dump() | artwork

    name: Name
    description: str = ""
    color: str = Field("#697d70", pattern="^#[a-fA-F0-9]{6}$")
    srs_enabled: bool = True
    daily_new_limit: int | None = Field(None, ge=0)
    daily_review_limit: int | None = Field(None, ge=0)


def prefs(db: DB) -> Preferences:
    return Preferences(
        **db.one("""
            SELECT data
            FROM preferences
        """)["data"]
    )


def norm(s: str) -> str:
    return normalize("NFKC", s).lower()


def duplicates(db: DB, w: Word):
    return db.rows(
        """
            SELECT id
            FROM words
            WHERE NOT deleted
                AND normalized_word = :a
                AND normalized_reading = :b
        """,
        a=norm(w.word),
        b=norm(w.reading),
    )


links = {
    "decks": ("memberships", "deck_id", "name"),
    "tags": ("word_tags", "tag_id", "name"),
    "sources": ("word_sources", "source_id", "title"),
}


def assign(db: DB, id: UUID, key: str, names: list[str], replace: bool = False):
    table, col, label = links[key]
    if replace:
        db.run(
            f"""
                DELETE FROM {table}
                WHERE word_id = :id
                    AND {col} NOT IN (
                        SELECT id
                        FROM {key}
                        WHERE {label} = ANY(CAST(:keep AS TEXT[]))
                    )
            """,
            id=id,
            keep=names,
        )
    added = 0
    for name in set(names):
        db.run(
            f"""
                INSERT INTO {key} ({label})
                VALUES (:n)
                ON CONFLICT DO NOTHING
            """,
            n=name,
        )
        added += len(
            db.rows(
                f"""
                    INSERT INTO {table} (word_id, {col})
                    SELECT
                        :id,
                        id
                    FROM {key}
                    WHERE {label} = :n
                    ON CONFLICT DO NOTHING
                    RETURNING word_id
                """,
                id=id,
                n=name,
            )
        )
    return added


def generate(db: DB, id: UUID, kinds: list[Kind]):
    for k in kinds:
        db.run(
            """
                WITH
                    added AS (
                        INSERT INTO cards (word_id, kind)
                        VALUES (:id, :k)
                        ON CONFLICT DO NOTHING
                        RETURNING id
                    )
                INSERT INTO states (card_id)
                SELECT id
                FROM added
            """,
            id=id,
            k=k,
        )


def save(
    db: DB,
    w: Word,
    id: UUID | None = None,
    *,
    origin: str = "Manual",
    batch: UUID | None = None,
    row: int | None = None,
    supplied: dict | None = None,
    undo: list[str] | None = None,
):
    before = lineage.snapshot(get(db, id)) if id else {}
    data = w.model_dump() | {"a": norm(w.word), "b": norm(w.reading)}
    if id is None:
        id = db.one(
            """
                INSERT INTO words (word, reading, normalized_word, normalized_reading)
                VALUES (:word, :reading, :a, :b)
                RETURNING id
            """,
            **data,
        )["id"]
    db.one(
        """
            UPDATE words
            SET word = :word,
                reading = :reading,
                normalized_word = :a,
                normalized_reading = :b,
                part_of_speech = :part_of_speech,
                jlpt_level = :jlpt_level,
                notes = :notes,
                updated_at = NOW()
            WHERE id = :id
                AND NOT deleted
            RETURNING id
        """,
        id=id,
        **data,
    )
    for table in ["meanings", "examples"]:
        db.run(
            f"""
                DELETE FROM {table}
                WHERE word_id = :id
            """,
            id=id,
        )
    for i, m in enumerate(w.meanings):
        db.run(
            """
                INSERT INTO meanings (word_id, definition, display_order)
                VALUES (:id, :m, :i)
            """,
            id=id,
            m=m,
            i=i,
        )
    for e in w.examples:
        db.run(
            """
                INSERT INTO examples (word_id, japanese, english, reading)
                VALUES (:id, :japanese, :english, :reading)
            """,
            id=id,
            **e.model_dump(),
        )
    for key in links:
        assign(db, id, key, getattr(w, key), True)
    if not undo:
        generate(db, id, w.types or prefs(db).types)
    lineage.record(
        db,
        id,
        before,
        lineage.snapshot(get(db, id)),
        origin,
        batch,
        row,
        supplied,
        undo,
    )
    return id


def contribution_origin(db: DB) -> str:
    """Use the request actor to distinguish UI edits from agent writes."""
    if db.info.get("origin", "").casefold() == "agent":
        return "Agent"
    actor = db.info.get("actor")
    if actor is None or str(actor).casefold() in {"agent", "mcp client"}:
        return "Agent"
    return "Manual"


fields = """
    SELECT
        w.*,
        ARRAY(
            SELECT definition
            FROM meanings
            WHERE word_id = w.id
            ORDER BY display_order
        ) meanings,
        ARRAY(
            SELECT
                JSONB_BUILD_OBJECT('id', id, 'japanese', japanese, 'english', english, 'reading', reading)
            FROM examples
            WHERE word_id = w.id
            ORDER BY created_at,
                id
        ) examples,
        ARRAY(
            SELECT JSONB_BUILD_OBJECT(
                    'id',
                    c.id,
                    'kind',
                    kind,
                    'suspended',
                    suspended,
                    'state',
                    state,
                    'due',
                    COALESCE(w.reader_due, due_at)
                )
            FROM cards c
                JOIN states s ON card_id = c.id
            WHERE word_id = w.id
            ORDER BY kind
        ) cards
"""
for key, (table, col, label) in links.items():
    fields += f"""
        ,
        ARRAY(
            SELECT {label}
            FROM {table}
                JOIN {key} ON {col} = {key}.id
            WHERE word_id = w.id
            ORDER BY 1
        ) {key}
    """
fields += """
    FROM words w
    WHERE NOT deleted
"""


@router.get("/vocabulary/{id}")
def get(db: Conn, id: UUID):
    return db.one(fields + "AND w.id = :id", id=id)


@router.get("/vocabulary")
def listing(
    db: Conn,
    q: str = "",
    deck: UUID | None = None,
    tag: str = "",
    level: str = "",
    state: int | None = None,
    page: int = Query(0, ge=0),
):
    sql = fields
    if q:
        sql += """
            AND w.id IN (
                SELECT id
                FROM words
                WHERE normalized_word LIKE :q
                    OR normalized_reading LIKE :q
                UNION ALL
                SELECT word_id
                FROM meanings
                WHERE LOWER(definition) LIKE :q
            )
        """
    if deck:
        sql += """
            AND EXISTS (
                SELECT 1
                FROM memberships
                WHERE word_id = w.id
                    AND deck_id = :deck
            )
        """
    if tag:
        sql += """
            AND EXISTS (
                SELECT 1
                FROM word_tags
                    JOIN tags ON tags.id = tag_id
                WHERE word_id = w.id
                    AND name = :tag
            )
        """
    if level:
        sql += "AND jlpt_level = :level "
    if state is not None:
        sql += """
            AND EXISTS (
                SELECT 1
                FROM cards
                    JOIN states ON card_id = cards.id
                WHERE word_id = w.id
                    AND state = :state
            )
        """
    return db.rows(
        sql
        + """
            ORDER BY created_at DESC,
                w.id
            LIMIT 30
            OFFSET :offset
        """,
        q="%" + norm(q) + "%",
        deck=deck,
        tag=tag,
        level=level,
        state=state,
        offset=page * 30,
    )


@router.post("/vocabulary")
def create(db: Conn, w: Word, separate: bool = False):
    if not separate and duplicates(db, w):
        raise HTTPException(409, "Same spelling and reading already exist")
    return get(db, save(db, w, origin=contribution_origin(db)))


class WordPatch(BaseModel, extra="forbid"):
    word: Name | None = None
    reading: Name | None = None
    meanings: list[Name] | None = Field(None, min_length=1)
    examples: list[Example] | None = None
    tags: list[Name] | None = None
    part_of_speech: str | None = None
    jlpt_level: str | None = None
    notes: str | None = None


@router.patch("/vocabulary/{id}")
def patch_word(db: Conn, id: UUID, changes: WordPatch):
    values = changes.model_dump(exclude_none=True)
    if not values:
        raise HTTPException(422, "Supply at least one vocabulary field")
    current = get(db, id)
    # Merge inside the writer transaction and retain the original card kinds.
    updated = Word.model_validate(
        current | values | {"types": [c["kind"] for c in current["cards"]]}
    )
    if (norm(updated.word), norm(updated.reading)) != (
        current["normalized_word"],
        current["normalized_reading"],
    ) and duplicates(db, updated):
        raise HTTPException(409, "Same spelling and reading already exist")
    return get(db, save(db, updated, id, origin=contribution_origin(db)))


@router.put("/vocabulary/{id}")
def edit(db: Conn, id: UUID, w: Word):
    return get(db, save(db, w, id, origin=contribution_origin(db)))


@router.delete("/vocabulary/{id}")
def remove(db: Conn, id: UUID):
    current = lineage.snapshot(get(db, id))
    lineage.record(db, id, current, current, "Archive")
    return db.one(
        """
            UPDATE words
            SET deleted = TRUE
            WHERE id = :id
            RETURNING id
        """,
        id=id,
    )


class Bulk(BaseModel):
    ids: list[UUID]
    decks: list[Name] = []
    tags: list[Name] = []


@router.post("/bulk")
def bulk(db: Conn, b: Bulk):
    for id in b.ids:
        before = lineage.snapshot(get(db, id))
        assign(db, id, "decks", b.decks)
        assign(db, id, "tags", b.tags)
        lineage.record(db, id, before, lineage.snapshot(get(db, id)), "Bulk edit")


class DeckOrder(BaseModel):
    word_ids: list[UUID]


@router.put("/decks/{deck}/order")
def set_deck_order(db: Conn, deck: UUID, order: DeckOrder):
    """Replace this deck's sequence. Unlisted members follow the ordered words."""
    ids = order.word_ids
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "Duplicate word in deck order")
    db.one(
        """
            SELECT id
            FROM decks
            WHERE id = :deck
            FOR UPDATE
        """,
        deck=deck,
    )
    db.run(
        """
            UPDATE memberships
            SET study_position = NULL
            WHERE deck_id = :deck
                AND study_position IS NOT NULL
        """,
        deck=deck,
    )
    changed = db.rows(
        """
            UPDATE memberships AS m
            SET study_position = requested.ordinal
            FROM UNNEST(CAST(:ids AS UUID[])) WITH ORDINALITY AS requested (word_id, ordinal)
            WHERE m.deck_id = :deck
                AND m.word_id = requested.word_id
            RETURNING m.word_id
        """,
        deck=deck,
        ids=ids,
    )
    if len(changed) != len(ids):
        raise HTTPException(422, "Order contains words outside this deck")
    return {"ordered": len(ids)}


@router.get("/decks/{deck}/reader")
def reader(db: Conn, deck: UUID, part: int = 0, unit: int | None = None):
    # Reading is independent of daily limits, chapter locks and card suspension.
    selected = None
    if unit is not None:
        book = chapters(db, prefs(db).types, deck).get(deck)
        if not book or (part, unit) not in book.units:
            return []
        selected = list(book.units[part, unit])
    return db.rows(
        """
            SELECT
                w.id,
                NOT EXISTS (
                    SELECT 1
                    FROM cards c
                        JOIN states s ON s.card_id = c.id
                    WHERE c.word_id = w.id
                        AND s.state <> 0
                ) AS unseen
            FROM memberships m
                JOIN words w ON w.id = m.word_id
            WHERE m.deck_id = :deck
                AND NOT w.deleted
                AND (
                    CAST(:selected AS UUID[]) IS NULL
                    OR w.id = ANY(CAST(:selected AS UUID[]))
                )
            ORDER BY m.study_position,
                unseen DESC,
                w.created_at,
                w.id
        """,
        deck=deck,
        selected=selected,
    )


@router.get("/decks")
def decks(db: Conn):
    types = prefs(db).types
    # A membership joins at most one card when only one kind is enabled.
    count_words = "COUNT(w.id)" if len(types) == 1 else "COUNT(DISTINCT w.id)"
    rows = db.rows(
        f"""
            SELECT
                d.id,
                d.name,
                d.description,
                d.image_key,
                d.color,
                d.srs_enabled,
                d.daily_new_limit,
                d.daily_review_limit,
                d.created_at,
                d.updated_at,
                {count_words} AS total,
                {count_words} FILTER (WHERE s.state = 2) AS learned,
                COUNT(*) FILTER (WHERE s.state = 0) AS fresh,
                COUNT(*) FILTER (WHERE s.state IN (1, 3)) AS learning,
                COUNT(*) FILTER (
                    WHERE (
                            s.state <> 0
                            OR w.reader_due IS NOT NULL
                        )
                        AND COALESCE(w.reader_due, GREATEST(s.due_at, c.buried_until)) <= NOW()
                ) AS due
            FROM decks d
                LEFT JOIN memberships m ON d.id = m.deck_id
                LEFT JOIN words w ON w.id = m.word_id
                AND NOT w.deleted
                LEFT JOIN cards c ON c.word_id = w.id
                AND NOT c.suspended
                AND c.kind = ANY(:types)
                LEFT JOIN states s ON s.card_id = c.id
            GROUP BY d.id
            ORDER BY d.name
        """,
        types=types,
    )
    books = chapters(db, types)
    for row in rows:
        if row["id"] in books:
            row["chapters"] = chapter_options(books[row["id"]])
            row["locked_words"] = len(books[row["id"]].blocked())
    return rows


@router.get("/deck-images/{key}")
def deck_image(db: Conn, key: str):
    row = db.one(
        """
            SELECT image_data
            FROM decks
            WHERE image_key = :key
            LIMIT 1
        """,
        key=key,
    )
    return Response(
        images.read(key, row["image_data"]),
        media_type="image/webp",
        headers={
            "Cache-Control": "private, max-age=86400",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/decks")
def add_deck(db: Conn, d: Deck):
    return db.one(
        """
            INSERT INTO decks (
                    name,
                    description,
                    color,
                    srs_enabled,
                    daily_new_limit,
                    daily_review_limit,
                    image_key,
                    image_data
                )
            VALUES (
                    :name,
                    :description,
                    :color,
                    :srs_enabled,
                    :daily_new_limit,
                    :daily_review_limit,
                    :image_key,
                    :image_data
                )
            RETURNING id,
                name,
                description,
                color,
                srs_enabled,
                daily_new_limit,
                daily_review_limit,
                image_key,
                created_at,
                updated_at
        """,
        **d.values(),
    )


@router.put("/decks/{id}")
def update(db: Conn, id: UUID, d: Deck):
    return db.one(
        """
            UPDATE decks
            SET name = :name,
                description = :description,
                color = :color,
                srs_enabled = CASE
                    WHEN :change_srs_enabled THEN :srs_enabled
                    ELSE srs_enabled
                END,
                daily_new_limit = :daily_new_limit,
                daily_review_limit = :daily_review_limit,
                image_key = CASE
                    WHEN :change_image THEN :image_key
                    ELSE image_key
                END,
                image_data = CASE
                    WHEN :change_image THEN :image_data
                    ELSE image_data
                END,
                updated_at = NOW()
            WHERE id = :id
            RETURNING id,
                name,
                description,
                color,
                srs_enabled,
                daily_new_limit,
                daily_review_limit,
                image_key,
                created_at,
                updated_at
        """,
        id=id,
        change_srs_enabled="srs_enabled" in d.model_fields_set,
        change_image="image" in d.model_fields_set,
        **d.values(),
    )


@router.delete("/decks/{id}")
def delete(db: Conn, id: UUID):
    return db.one(
        """
            DELETE FROM decks
            WHERE id = :id
            RETURNING id
        """,
        id=id,
    )


@router.get("/vocabulary/{id}/history")
def word_history(db: Conn, id: UUID):
    current = lineage.snapshot(get(db, id))
    rows = lineage.history(db, id)
    return {"baseline": rows[0]["prior"] if rows else current, "revisions": rows[::-1]}


class Revert(BaseModel):
    revision: UUID
    contribution: UUID | None = None
    latest: UUID
    confirm: bool = False


@router.post("/vocabulary/{id}/revert")
def revert(db: Conn, id: UUID, request: Revert):
    current = lineage.snapshot(get(db, id))
    rows = lineage.history(db, id)
    if not rows or rows[-1]["id"] != request.latest:
        raise HTTPException(409, "History changed. Reopen history and preview again.")
    targets, result = lineage.plan(
        rows, current, request.revision, request.contribution
    )
    if not result["meanings"]:
        raise HTTPException(409, "Keep at least one meaning. Edit this word directly.")
    word = Word.model_validate(result)
    if (word.word, word.reading) != (current["word"], current["reading"]) and any(
        match["id"] != id for match in duplicates(db, word)
    ):
        raise HTTPException(
            409, "The previous spelling and reading now match another word."
        )
    for deck in set(word.decks) - set(current["decks"]):
        if not db.rows(
            """
                SELECT id
                FROM decks
                WHERE name = :name
            """,
            name=deck,
        ):
            raise HTTPException(
                409, "A previous deck no longer exists. Edit this word directly."
            )
    if request.confirm:
        if result == current:
            lineage.record(db, id, current, result, "Revert", undo=targets)
        else:
            save(db, word, id, origin="Revert", undo=targets)
    return {"changes": lineage.changes(current, result)}
