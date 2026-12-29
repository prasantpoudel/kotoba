from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from transfer import AddEntries, add_entries
from vocabulary import Conn, Example, Name, Word

router = APIRouter(prefix="/flags")


class Selection(BaseModel):
    example_id: UUID
    selection: Name
    session: UUID


@router.post("")
def flag(db: Conn, item: Selection):
    source = db.one(
        """
            SELECT
                w.word AS source_word,
                e.japanese,
                e.reading,
                e.english,
                COALESCE(
                    d.name,
                    (
                        SELECT MIN(decks.name)
                        FROM memberships AS m
                            JOIN decks ON decks.id = m.deck_id
                        WHERE m.word_id = w.id
                        HAVING
                            COUNT(*) = 1
                    )
                ) AS deck
            FROM examples AS e
                JOIN words AS w ON w.id = e.word_id
                JOIN sessions AS s ON s.id = :session
                LEFT JOIN decks AS d ON d.id = s.deck_id
            WHERE e.id = :example_id
                AND NOT w.deleted
                AND (
                    s.deck_id IS NULL
                    OR EXISTS (
                        SELECT 1
                        FROM memberships
                        WHERE word_id = w.id
                            AND deck_id = s.deck_id
                    )
                )
        """,
        session=item.session,
        example_id=item.example_id,
    )
    if item.selection not in source["japanese"]:
        raise HTTPException(422, "Choose text from the Japanese example.")
    return db.one(
        """
            INSERT INTO example_flags (example_id, selection, source_word, japanese, reading, english, deck)
            VALUES (:example_id, :selection, :source_word, :japanese, :reading, :english, :deck)
            ON CONFLICT (example_id, selection, COALESCE(deck, '')) DO UPDATE
            SET selection = EXCLUDED.selection
            RETURNING *
        """,
        example_id=item.example_id,
        selection=item.selection,
        **source,
    )


@router.get("")
def pending(db: Conn, page: int = Query(0, ge=0), example_id: UUID | None = None):
    return db.rows(
        """
            SELECT *
            FROM example_flags
            WHERE CAST(:example AS UUID) IS NULL
                OR example_id = :example
            ORDER BY created_at,
                id
            LIMIT 50
            OFFSET :offset
        """,
        example=example_id,
        offset=page * 50,
    )


@router.delete("/{flag_id}")
def dismiss(db: Conn, flag_id: UUID):
    return db.one(
        """
            DELETE FROM example_flags
            WHERE id = :id
            RETURNING id
        """,
        id=flag_id,
    )


class TranslatedExample(Example):
    reading: Name
    english: Name


class EnrichedWord(Word):
    examples: list[TranslatedExample] = Field(min_length=1)


class Resolution(BaseModel):
    deck: Name
    entry: EnrichedWord


@router.post("/{flag_id}/resolve")
def resolve(db: Conn, flag_id: UUID, body: Resolution):
    db.one(
        """
            SELECT id
            FROM example_flags
            WHERE id = :id
            FOR UPDATE
        """,
        id=flag_id,
    )
    report = add_entries(db, AddEntries(deck=body.deck, entries=[body.entry]))
    if not report["failed"]:
        dismiss(db, flag_id)
    return report
