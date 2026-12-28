"""Append-only vocabulary history. Card and scheduler state never enter a snapshot."""

import json
from uuid import UUID

from fastapi import HTTPException

from database import DB

LISTS = ("meanings", "examples", "tags", "sources", "decks")
SCALARS = ("word", "reading", "notes", "part_of_speech", "jlpt_level")


def snapshot(word: dict) -> dict:
    data = {k: word[k] for k in LISTS + SCALARS}
    data["examples"] = [
        {k: e[k] for k in ("japanese", "english", "reading")} for e in data["examples"]
    ]
    return data


def changes(before: dict, after: dict, supplied: dict | None = None) -> list[dict]:
    # A repeated value still belongs to its second source, even on a no-op import.
    supplied = supplied or {}
    result = []
    for field in LISTS:
        old, new = before.get(field, []), after.get(field, [])
        for value in old:
            if value not in new:
                result.append({"field": field, "action": "remove", "value": value})
        for value in new:
            if value not in old:
                result.append({"field": field, "action": "add", "value": value})
            elif value in supplied.get(field, []):
                result.append({"field": field, "action": "shared", "value": value})
    for field in SCALARS:
        value = after[field]
        if before.get(field) != value:
            result.append(
                {
                    "field": field,
                    "action": "set",
                    "previous": before.get(field),
                    "value": value,
                }
            )
        elif (
            field not in ("word", "reading") and value and supplied.get(field) == value
        ):
            result.append({"field": field, "action": "shared", "value": value})
    return result


def record(
    db: DB,
    word_id: UUID,
    before: dict,
    after: dict,
    origin: str,
    batch: UUID | None = None,
    row: int | None = None,
    supplied: dict | None = None,
    undo: list[str] | None = None,
):
    items = (
        [{"action": "undo", "targets": undo}]
        if undo
        else changes(before, after, supplied)
    )
    if not items and not batch and origin != "Archive":
        return
    rev = db.one(
        """
            INSERT INTO word_revisions (word_id, batch_id, origin, row_number, prior, result, actor)
            VALUES (
                    :word,
                    :batch,
                    :origin,
                    :row,
                    CAST(:prior AS JSONB),
                    CAST(:result AS JSONB),
                    :actor
                )
            RETURNING id
        """,
        word=word_id,
        batch=batch,
        origin=origin,
        row=row,
        prior=json.dumps(before),
        result=json.dumps(after),
        actor=db.info.get("actor"),
    )
    db.run(
        """
            INSERT INTO word_contributions (revision_id, position, change)
            SELECT
                :rev,
                position,
                item
            FROM JSONB_ARRAY_ELEMENTS(CAST(:items AS JSONB)) WITH ORDINALITY AS t (item, position)
        """,
        rev=rev["id"],
        items=json.dumps(items),
    )


def history(db: DB, word_id: UUID):
    rows = db.rows(
        """
            SELECT
                r.id,
                r.origin,
                r.actor,
                r.created_at,
                r.batch_id,
                r.row_number,
                b.filename,
                b.mode,
                r.prior,
                r.result,
                ARRAY(
                    SELECT
                        c.change || JSONB_BUILD_OBJECT('id', c.id)
                    FROM word_contributions c
                    WHERE c.revision_id = r.id
                    ORDER BY c.position
                ) AS changes
            FROM word_revisions r
                LEFT JOIN import_batches b ON b.id = r.batch_id
            WHERE r.word_id = :word
            ORDER BY r.seq
        """,
        word=word_id,
    )
    # Walking backwards allows reverting a reversion without rewriting old records.
    disabled: set[str] = set()
    for revision in reversed(rows):
        for change in revision["changes"]:
            change["active"] = change["id"] not in disabled
            if change["active"] and change["action"] == "undo":
                disabled.update(change["targets"])
    return rows


def replay(rows: list[dict], targets: list[str]) -> dict:
    """Exclude selected contributions and replay later independent edits in order."""
    disabled = set(targets)
    for rev in reversed(rows):
        for change in rev["changes"]:
            if change["id"] not in disabled and change["action"] == "undo":
                disabled.update(change["targets"])
    data = {**rows[0]["prior"]}
    for field in LISTS:
        data[field] = list(data.get(field, []))
    for rev in rows:
        for change in rev["changes"]:
            if change["id"] in disabled or change["action"] == "undo":
                continue
            field, value = change["field"], change["value"]
            if field in SCALARS:
                data[field] = value
            elif change["action"] == "remove":
                if value in data[field]:
                    data[field].remove(value)
            elif value not in data[field]:
                data[field].append(value)
    for field in SCALARS:
        data.setdefault(field, None)
    if not data["meanings"] or not data["word"] or not data["reading"]:
        raise HTTPException(
            409,
            "A word needs a spelling, reading and meaning. Edit it directly instead.",
        )
    return data


def plan(rows: list[dict], current: dict, revision: UUID, item: UUID | None):
    selected = next((r for r in rows if r["id"] == revision), None)
    if not selected:
        raise HTTPException(404, "Revision unavailable")
    group = [
        r
        for r in rows
        if r is selected
        or (not item and selected["batch_id"] and r["batch_id"] == selected["batch_id"])
    ]
    targets = [
        c["id"]
        for r in group
        for c in r["changes"]
        if c["active"]
        and (not item or c["id"] == str(item))
        and (r["prior"] or c.get("field") not in ("word", "reading"))
    ]
    if not targets:
        raise HTTPException(409, "This contribution is no longer active.")
    old, new = replay(rows, []), replay(rows, targets)
    # Apply only the difference to the current data. Keep unrelated ordering and
    # external changes (for example, a renamed deck) intact.
    result = current.copy()
    for field in LISTS:
        removed = [v for v in old[field] if v not in new[field]]
        added = [
            v for v in new[field] if v not in old[field] and v not in current[field]
        ]
        result[field] = [v for v in current[field] if v not in removed] + added
    for field in SCALARS:
        if old[field] != new[field] and current[field] == old[field]:
            result[field] = new[field]
    return targets, result
