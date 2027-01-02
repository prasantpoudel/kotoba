import base64
import csv
import io
import json
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from fsrs import Card
from pydantic import BaseModel, Field, ValidationError

import images
import lineage
from scheduler import FSRS
from vocabulary import (
    Conn,
    Name,
    Word,
    assign,
    duplicates,
    fields,
    generate,
    get,
    norm,
    prefs,
    save,
)

router = APIRouter()


class File(BaseModel):
    format: Literal["csv", "json"]
    content: str = Field(max_length=4000000)
    mode: Literal["skip", "merge", "update"] = "merge"
    filename: str | None = Field(None, max_length=500)

    def parse(self) -> list[Word]:
        try:
            content = self.content.lstrip("\ufeff")
            if self.format == "csv":
                rows = list(csv.DictReader(io.StringIO(content), strict=True))
                for r in rows:
                    for k in ("meanings", "tags", "decks", "sources", "types"):
                        if k in r:
                            r[k] = [v for v in r[k].split("|") if v.strip()]
                    if r.get("examples"):
                        r["examples"] = json.loads(r["examples"])
                    else:
                        r.pop("examples", None)
            else:
                rows = json.loads(content)
            if not isinstance(rows, list) or not 1 <= len(rows) <= 5000:
                raise ValueError
            return [Word.model_validate(row) for row in rows]
        except (csv.Error, ValueError, AttributeError, TypeError) as exc:
            detail = (
                exc.errors()[0]["msg"]
                if isinstance(exc, ValidationError)
                else "Check file format and row count (1–5000)"
            )
            raise HTTPException(422, detail) from None


@router.post("/imports/preview")
def preview(db: Conn, file: File):
    result = []
    seen = set()
    for row_number, w in enumerate(file.parse(), start=1):
        key = (norm(w.word), norm(w.reading))
        result.append(
            {
                "row_number": row_number,
                "word": w.word,
                "reading": w.reading,
                "duplicate": key in seen or bool(duplicates(db, w)),
            }
        )
        seen.add(key)
    return result


class AddEntries(BaseModel):
    deck: Name
    entries: list[Word] = Field(min_length=1, max_length=100)


@router.post("/imports/add")
def add_entries(db: Conn, batch: AddEntries):
    if not db.rows(
        """
            SELECT id
            FROM decks
            WHERE name = :name
        """,
        name=batch.deck,
    ):
        raise HTTPException(404, "Unknown deck")
    for entry in batch.entries:
        entry.decks = [batch.deck]
    return import_words(db, batch.entries, "merge", "Agent")


@router.post("/imports/confirm")
def confirm(db: Conn, file: File):
    return import_words(db, file.parse(), file.mode, file.format.upper(), file.filename)


def canonical(field: str, value):
    if field == "meanings":
        return norm(value.strip()).casefold()
    if field == "examples":
        return tuple(value[k].strip() for k in ("japanese", "reading", "english"))
    return value


def merge_values(original: dict, incoming: dict):
    # Keep the original spelling of equivalent values for attribution and replay.
    result = original.copy()
    for field in lineage.LISTS:
        values = list(original.get(field, []))
        existing = {canonical(field, v): v for v in values}
        claimed = {}
        for v in incoming[field]:
            key = canonical(field, v)
            if key not in existing:
                values.append(v)
                existing[key] = v
            claimed[key] = existing[key]
        incoming[field] = list(claimed.values())
        result[field] = values
    for field in lineage.SCALARS:
        if not result.get(field):
            result[field] = incoming[field]
    return result


def import_words(
    db: Conn, words: list[Word], mode: str, source: str, filename: str | None = None
):
    batch = db.one(
        """
            INSERT INTO import_batches (source, filename, mode, actor)
            VALUES (:source, :filename, :mode, :actor)
            RETURNING id
        """,
        source=source,
        filename=filename,
        actor=db.info.get("actor"),
        mode=mode,
    )["id"]
    inserted = updated = linked = skipped = 0
    ambiguous = []
    for row, w in enumerate(words, start=1):
        matches = duplicates(db, w)
        if len(matches) > 1:
            ambiguous.append(row)
            continue
        id = matches[0]["id"] if matches else None
        current = get(db, id) if id else None
        before = lineage.snapshot(current) if current else {}
        supplied = w.model_dump(exclude={"types"})
        links_only = mode == "skip"
        new_types = []
        if mode == "merge":
            merged = merge_values(before, supplied)
            kinds = [c["kind"] for c in current["cards"]] if current else []
            new_types = [k for k in w.types or [] if k not in kinds]
            links_only = all(before[k] == merged[k] for k in before if k != "decks")
            w = Word.model_validate(merged | {"types": w.types or kinds or None})
        if id and links_only:
            added = assign(db, id, "decks", supplied["decks"])
            if new_types:
                generate(db, id, new_types)
                updated += 1
            elif added:
                linked += 1
            else:
                skipped += 1
            claims = supplied if mode == "merge" else {"decks": w.decks}
            lineage.record(
                db,
                id,
                before,
                lineage.snapshot(get(db, id)) if added else before,
                source,
                batch,
                row,
                claims,
            )
            continue
        save(db, w, id, origin=source, batch=batch, row=row, supplied=supplied)
        if id:
            updated += 1
        else:
            inserted += 1
    summary = {
        "batch_id": str(batch),
        "received": len(words),
        "inserted": inserted,
        "updated": updated,
        "linked_to_deck": linked,
        "skipped": skipped,
        "failed": len(ambiguous),
        "ambiguous_rows": ambiguous,
        "saved": inserted + updated,
    }
    db.run(
        """
            UPDATE import_batches
            SET summary = CAST(:summary AS JSONB)
            WHERE id = :id
        """,
        summary=json.dumps(summary),
        id=batch,
    )
    return summary


def download(data: str, name: str):
    return Response(
        data,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="kotoba-{name}.json"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/export")
def export(db: Conn):
    rows = db.rows(fields)
    for row in rows:
        row["types"] = [c["kind"] for c in row["cards"]]
    db.run(
        """
            INSERT INTO vocabulary_exports (actor, word_count)
            VALUES (:actor, :total)
        """,
        actor=db.info.get("actor"),
        total=len(rows),
    )
    return download(
        json.dumps(
            [Word.model_validate(r).model_dump() for r in rows], ensure_ascii=False
        ),
        "words",
    )


tables = [
    "preferences",
    "decks",
    "words",
    "meanings",
    "tags",
    "sources",
    "examples",
    "memberships",
    "word_tags",
    "word_sources",
    "cards",
    "states",
    "sessions",
    "events",
]
lineage_tables = ["import_batches", "word_revisions", "word_contributions"]
tables += lineage_tables + ["vocabulary_exports", "example_flags"]


@router.get("/backup")
def backup(db: Conn):
    db.run("SET TRANSACTION isolation level repeatable read")
    data = {
        t: db.one(f"""
            SELECT
                COALESCE(JSONB_AGG(x), CAST('[]' AS JSONB)) data
            FROM {t} x
        """)["data"]
        for t in tables
    }
    return download(
        json.dumps({"schema_version": 8, "data": data}, ensure_ascii=False), "v8"
    )


class Archive(BaseModel):
    schema_version: Literal[1, 2, 3, 4, 5, 6, 7, 8]
    data: dict[str, list[dict]]


@router.post("/restore")
def restore(db: Conn, a: Archive):
    try:
        if a.schema_version < 8:
            for membership in a.data.get("memberships", []):
                membership["study_position"] = None
        if a.schema_version < 7:
            for word in a.data.get("words", []):
                word.update(reader_due=None, reader_known=False)
        if a.schema_version < 6:
            for session in a.data.get("sessions", []):
                session["learning_batch"] = None
        if a.schema_version < 5:
            if "example_flags" in a.data:
                raise ValueError
            a.data["example_flags"] = []
        if a.schema_version < 3:
            if set(a.data).intersection(lineage_tables):
                raise ValueError
            a.data.update({name: [] for name in lineage_tables})
        if a.schema_version < 4:
            if "vocabulary_exports" in a.data:
                raise ValueError
            a.data["vocabulary_exports"] = []
            for name in ("word_revisions", "import_batches"):
                for row in a.data[name]:
                    row["actor"] = None
        if (
            set(a.data) != set(tables)
            or len(a.data["preferences"]) != 1
            or len(a.data["cards"]) != len(a.data["states"])
        ):
            raise ValueError
        for deck in a.data["decks"]:
            if a.schema_version == 1:
                deck.update(image_key=None, image_data=None)
            if deck["image_key"] or deck["image_data"]:
                payload = base64.b64decode(deck["image_data"], validate=True)
                if (
                    images.digest(payload) != deck["image_key"]
                    or payload[8:12] != b"WEBP"
                ):
                    raise ValueError
        for r in a.data["states"]:
            if r["state"]:
                Card.from_dict(r["snapshot"])
        for t in tables:
            columns = set(
                db.one(
                    """
                        SELECT ARRAY_AGG(attname) names
                        FROM pg_attribute
                        WHERE attrelid = CAST(:name AS regclass)
                            AND attnum > 0
                            AND NOT attisdropped
                    """,
                    name=t,
                )["names"]
            )
            if any(set(row) != columns for row in a.data[t]):
                raise ValueError
        db.run("TRUNCATE " + ",".join(tables))
        for t in tables:
            db.run(
                f"""
                    INSERT INTO {t}
                    OVERRIDING SYSTEM VALUE
                    SELECT *
                    FROM JSONB_POPULATE_RECORDSET(NULL::{t}, CAST(:rows AS JSONB))
                """,
                rows=json.dumps(a.data[t]),
            )
        FSRS(prefs(db))
        db.run("""
            SELECT SETVAL(
                    PG_GET_SERIAL_SEQUENCE('word_revisions', 'seq'),
                    COALESCE(MAX(seq), 0) + 1,
                    FALSE
                )
            FROM word_revisions
        """)
        db.run(
            """
                SELECT
                    SETVAL(PG_GET_SERIAL_SEQUENCE('events', 'seq'), COALESCE(MAX(seq), 0) + 1, FALSE)
                FROM events
            """
        )
    except (KeyError, TypeError, ValueError, IndexError, AssertionError):
        raise HTTPException(422, "Invalid backup") from None
    return {"restored": True}
