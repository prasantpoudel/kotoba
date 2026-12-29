"""Library-wide activity. Load revision content only when an entry is expanded."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query

import lineage
from vocabulary import Conn, get

router = APIRouter()
PAGE = 20


@router.get("/lineage")
def timeline(
    db: Conn,
    page: int = Query(0, ge=0),
    q: str = Query("", max_length=200),
    kind: Literal[
        "", "Import", "Export", "Added", "Edited", "Revert", "Archive", "Baseline"
    ] = "",
):
    rows = db.rows(
        """
            WITH
                activity AS (
                    SELECT
                        b.id,
                        b.created_at,
                        b.actor,
                        'Import' AS kind,
                        b.source,
                        b.filename,
                        b.mode,
                        b.summary,
                        single_entry.result ->> 'word' AS word,
                        single_entry.result ->> 'reading' AS reading
                    FROM import_batches b
                        LEFT JOIN LATERAL (
                            SELECT r.result
                            FROM word_revisions r
                            WHERE r.batch_id = b.id
                            ORDER BY r.seq
                            LIMIT 1
                        ) single_entry ON b.summary ->> 'received' = '1'
                    UNION ALL
                    SELECT
                        id,
                        created_at,
                        actor,
                        'Export',
                        'JSON',
                        'kotoba-words.json',
                        NULL,
                        JSONB_BUILD_OBJECT('exported', word_count),
                        NULL,
                        NULL
                    FROM vocabulary_exports
                    UNION ALL
                    SELECT
                        id,
                        created_at,
                        actor,
                        CASE
                            WHEN origin IN ('Revert', 'Archive') THEN origin
                            WHEN prior = '{}'::JSONB THEN 'Added'
                            ELSE 'Edited'
                        END,
                        origin,
                        NULL,
                        NULL,
                        NULL,
                        result ->> 'word',
                        result ->> 'reading'
                    FROM word_revisions
                    WHERE batch_id IS NULL
                    UNION ALL
                    SELECT
                        w.id,
                        w.created_at,
                        NULL,
                        'Baseline',
                        'Before tracking',
                        NULL,
                        NULL,
                        NULL,
                        COALESCE(first_edit.prior ->> 'word', w.word),
                        COALESCE(first_edit.prior ->> 'reading', w.reading)
                    FROM words w
                        LEFT JOIN LATERAL (
                            SELECT prior
                            FROM word_revisions
                            WHERE word_id = w.id
                            ORDER BY seq
                            LIMIT 1
                        ) first_edit ON TRUE
                    WHERE first_edit.prior IS NULL
                        OR first_edit.prior <> '{}'::JSONB
                )
            SELECT a.*
            FROM activity a
            WHERE (
                    :kind = ''
                    OR a.kind = :kind
                )
                AND (
                    :q = ''
                    OR STRPOS(
                        LOWER(CONCAT_WS(' ', a.actor, a.filename, a.source, a.word, a.reading, a.id)),
                        LOWER(:q)
                    ) > 0
                    OR EXISTS (
                        SELECT 1
                        FROM word_revisions r
                        WHERE (
                                r.batch_id = a.id
                                OR r.id = a.id
                            )
                            AND STRPOS(
                                LOWER(
                                    CONCAT_WS(
                                        ' ',
                                        r.result ->> 'word',
                                        r.result ->> 'reading',
                                        r.prior ->> 'word',
                                        r.prior ->> 'reading'
                                    )
                                ),
                                LOWER(:q)
                            ) > 0
                    )
                )
            ORDER BY a.created_at DESC,
                (a.kind = 'Baseline'),
                a.id DESC
            LIMIT :size
            OFFSET :offset
        """,
        q=q.strip(),
        kind=kind,
        size=PAGE + 1,
        offset=page * PAGE,
    )
    return {"items": rows[:PAGE], "more": len(rows) > PAGE}


@router.get("/lineage/{id}")
def details(
    db: Conn, id: UUID, page: int = Query(0, ge=0), q: str = Query("", max_length=200)
):
    rows = db.rows(
        """
            SELECT
                r.word_id,
                r.row_number,
                r.prior,
                r.result,
                r.origin,
                ARRAY(
                    SELECT c.change
                    FROM word_contributions c
                    WHERE c.revision_id = r.id
                        AND c.change ->> 'action' = 'shared'
                    ORDER BY c.position
                ) AS shared
            FROM word_revisions r
            WHERE (
                    r.id = :id
                    OR r.batch_id = :id
                )
                AND (
                    :q = ''
                    OR STRPOS(
                        LOWER(
                            CONCAT_WS(
                                ' ',
                                r.result ->> 'word',
                                r.result ->> 'reading',
                                r.prior ->> 'word',
                                r.prior ->> 'reading'
                            )
                        ),
                        LOWER(:q)
                    ) > 0
                )
            ORDER BY r.row_number
            LIMIT :size
            OFFSET :offset
        """,
        id=id,
        offset=page * PAGE,
        size=PAGE + 1,
        q=q.strip(),
    )
    items = []
    for row in rows[:PAGE]:
        result = row["result"]
        items.append(
            {
                "word": result["word"],
                "reading": result["reading"],
                "row": row["row_number"],
                "changes": lineage.changes(row["prior"], result) + row["shared"],
            }
        )
    return {"items": items, "more": len(rows) > PAGE}


@router.get("/lineage/{id}/baseline")
def baseline(db: Conn, id: UUID):
    rows = db.rows(
        """
            SELECT prior
            FROM word_revisions
            WHERE word_id = :id
            ORDER BY seq
            LIMIT 1
        """,
        id=id,
    )
    value = rows[0]["prior"] if rows else lineage.snapshot(get(db, id))
    if not value:
        return {"items": [], "more": False}
    return {
        "items": [
            {
                "word": value["word"],
                "reading": value["reading"],
                "row": None,
                "changes": lineage.changes({}, value),
            }
        ],
        "more": False,
    }
