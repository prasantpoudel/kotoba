"""Chapter filters use the book importer's part-NN and unit-NN tags."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from uuid import UUID

from fastapi import HTTPException

from database import DB

Chapter = tuple[int, int]


@dataclass
class Book:
    units: dict[Chapter, set[UUID]] = field(default_factory=dict)
    pending: set[UUID] = field(default_factory=set)
    enabled: bool = True

    def ranges(self):
        locked = False
        for key, words in sorted(self.units.items()):
            remaining = len(words & self.pending)
            yield key, words, remaining, locked
            locked = locked or remaining > 0

    def blocked(self) -> set[UUID]:
        # Keep existing reviews scheduled even if earlier chapters gain new words.
        available: set[UUID] = set()
        for _, words, _, locked in self.ranges():
            if locked:
                break
            available.update(words)
        return self.pending - available


def chapters(
    db: DB, types: Sequence[str], deck: UUID | None = None
) -> dict[UUID, Book]:
    # A word may have several units. Multiple part labels cannot be paired
    # reliably with multiple unit labels, so never invent those combinations.
    books: dict[UUID, Book] = defaultdict(Book)
    for row in db.rows(
        """
            WITH
                labels AS (
                    SELECT
                        wt.word_id,
                        ARRAY_AGG(DISTINCT CAST(SPLIT_PART(t.name, '-', 2) AS INT)) FILTER (WHERE t.name LIKE 'part-%') AS parts,
                        ARRAY_AGG(DISTINCT CAST(SPLIT_PART(t.name, '-', 2) AS INT)) FILTER (WHERE t.name NOT LIKE 'part-%') AS units
                    FROM tags t
                        JOIN word_tags wt ON wt.tag_id = t.id
                    WHERE t.name ~ '^(part|unit|chapter)-0*[1-9][0-9]?[0-9]?$'
                    GROUP BY wt.word_id
                )
            SELECT
                m.deck_id,
                d.srs_enabled,
                l.word_id,
                w.reader_known,
                l.parts,
                l.units,
                EXISTS (
                    SELECT 1
                    FROM cards c
                        JOIN states s ON s.card_id = c.id
                    WHERE c.word_id = l.word_id
                        AND s.state <> 0
                ) AS reviewed,
                EXISTS (
                    SELECT 1
                    FROM cards c
                    WHERE c.word_id = l.word_id
                        AND NOT c.suspended
                        AND c.kind = ANY(:types)
                ) AS playable
            FROM labels l
                JOIN memberships m ON m.word_id = l.word_id
                JOIN decks d ON d.id = m.deck_id
                JOIN words w ON w.id = m.word_id
            WHERE NOT w.deleted
                AND l.units IS NOT NULL
                AND (
                    CAST(:deck AS UUID) IS NULL
                    OR m.deck_id = :deck
                )
        """,
        deck=deck,
        types=types,
    ):
        parts = row["parts"] or [0]
        if len(parts) > 1 and len(row["units"]) > 1:
            continue
        book = books[row["deck_id"]]
        word = row["word_id"]
        book.enabled = row["srs_enabled"]
        if not row["reviewed"] and not row["reader_known"] and row["playable"]:
            book.pending.add(word)
        for part in parts:
            for unit in row["units"]:
                book.units.setdefault((part, unit), set()).add(word)
    return books


def chapter_options(book: Book) -> list[dict]:
    seen: set[UUID] = set()
    result = []
    for (part, unit), words, remaining, locked in book.ranges():
        seen.update(words)
        result.append(
            {
                "part": part,
                "unit": unit,
                "count": len(words),
                "through": len(seen),
                "locked": locked,
                "remaining": remaining,
            }
        )
    return result


def scope_words(
    db: DB, types: Sequence[str], deck: UUID | None, scope: str
) -> tuple[list[UUID] | None, list[UUID]]:
    # Recompute after rating or undo, including within the same transaction.
    if scope != "study" and not deck:
        raise HTTPException(422, "Choose a deck for chapter study.")
    books = chapters(db, types, deck)
    if scope == "study":
        blocked: set[UUID] = set()
        available: set[UUID] = set()
        for book in books.values():
            if deck or book.enabled:
                locked = book.blocked()
                blocked.update(locked)
                available.update(book.pending - locked)
        return None, list(blocked - available)
    assert deck is not None
    included: set[UUID] = set()
    for (part, unit), words, _, locked in books.get(deck, Book()).ranges():
        included.update(words)
        if scope not in (f"chapter:{part}:{unit}", f"through:{part}:{unit}"):
            continue
        if locked:
            raise HTTPException(409, "Review the earlier chapters first.")
        return list(words if scope.startswith("chapter:") else included), []
    raise HTTPException(
        422, "This chapter is no longer available. Choose another scope."
    )
