from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from reviews import clock
from scheduler import FSRS, Preferences
from vocabulary import Conn, prefs

router = APIRouter()


@router.get("/settings")
def settings(db: Conn):
    return prefs(db)


@router.put("/settings")
def configure(db: Conn, p: Preferences):
    try:
        p.bounds(clock())
        FSRS(p)
    except (ValueError, KeyError, OverflowError, IndexError, AssertionError):
        raise HTTPException(422, "Check timezone, steps and FSRS parameters") from None
    db.run(
        """
            UPDATE preferences
            SET data = CAST(:data AS JSONB)
        """,
        data=p.model_dump_json(),
    )
    return p


def streaks(dates: list, today):
    current = best = run = 0
    last = None
    for day in dates:
        run = run + 1 if last and (day - last).days == 1 else 1
        last = day
        best = max(best, run)
        if (today - day).days <= 1:
            current = run
    return current, best


@router.get("/statistics")
def stats(db: Conn, days: int = Query(30, ge=1, le=366), deck: UUID | None = None):
    p = prefs(db)
    today = p.bounds(clock())[0]
    start = today - timedelta(days=days - 1)
    params = {
        "deck": deck,
        "start": start,
        "zone": p.timezone,
        "hour": p.reset,
        "today": today.date(),
        "types": p.types,
    }
    scope = (
        """
            AND EXISTS (
                SELECT 1
                FROM memberships m
                WHERE m.word_id = e.word_id
                    AND m.deck_id = :deck
            )
        """
        if deck
        else ""
    )
    result = db.one(
        """
            SELECT
                COUNT(*) total,
                COUNT(*) FILTER (WHERE prior ->> 'introduced' = 'true') fresh,
                ROUND(COALESCE(SUM(duration), 0) / 60000.0, 1)::FLOAT minutes,
                ROUND(AVG((rating > 1)::INT) * 100, 1)::FLOAT accuracy,
                ROUND(
                    AVG((rating > 1)::INT) FILTER (WHERE prior ->> 'state' <> '2') * 100,
                    1
                )::FLOAT learning,
                ROUND(
                    AVG((rating > 1)::INT) FILTER (
                        WHERE prior ->> 'state' = '2'
                            AND (prior -> 'snapshot' ->> 'stability')::FLOAT >= 21
                    ) * 100,
                    1
                )::FLOAT mature,
                ARRAY[
                    COUNT(*) FILTER (WHERE rating = 1),
                    COUNT(*) FILTER (WHERE rating = 2),
                    COUNT(*) FILTER (WHERE rating = 3),
                    COUNT(*) FILTER (WHERE rating = 4)
                ] ratings
            FROM effective e
            WHERE reviewed_at >= :start
        """
        + scope,
        **params,
    )

    def local(expr: str):
        return f"DATE (({expr} AT TIME ZONE :zone) - MAKE_INTERVAL(hours => :hour))"

    history = db.rows(
        f"""
            SELECT
                {local("reviewed_at")} AS DAY,
                COUNT(*) n
            FROM effective e
            WHERE TRUE {scope}
            GROUP BY 1
            ORDER BY 1
        """,
        **params,
    )
    activity = {r["day"]: r["n"] for r in history}
    result["streak"], result["longest"] = streaks(list(activity), today.date())

    def series(first, n, values):
        return [
            {"date": d, "count": values.get(d, 0)}
            for d in (first + timedelta(days=i) for i in range(n))
        ]

    result["activity"] = series(start.date(), days, activity)
    cards = (
        """
            FROM states s
                JOIN cards e ON card_id = e.id
                JOIN words w ON w.id = e.word_id
            WHERE NOT deleted
                AND NOT suspended
                AND kind = ANY(:types)
        """
        + scope
    )
    counts = db.rows(
        """
            SELECT
                state,
                COUNT(*) n
        """
        + cards
        + " GROUP BY state",
        **params,
    )
    result["states"] = [0] * 4
    for row in counts:
        result["states"][row["state"]] = row["n"]
    forecast = db.rows(
        f"""
            SELECT
                GREATEST(:today, {local("COALESCE(w.reader_due, GREATEST(due_at, buried_until))")}) AS DAY,
                COUNT(*) n
        """
        + cards
        + """
            AND (
                state <> 0
                OR w.reader_due IS NOT NULL
            )
            GROUP BY 1
        """,
        **params,
    )
    result["forecast"] = series(today.date(), 7, {r["day"]: r["n"] for r in forecast})
    result["hard"] = db.rows(
        """
            SELECT
                e.id AS card_id,
                e.word_id,
                e.kind,
                word,
                reading,
                ARRAY(
                    SELECT definition
                    FROM meanings
                    WHERE word_id = w.id
                    ORDER BY display_order
                ) AS meanings,
                lapses,
                ROUND((snapshot ->> 'difficulty')::NUMERIC, 1)::FLOAT difficulty
        """
        + cards
        + """
            AND state <> 0
            ORDER BY lapses DESC,
                difficulty DESC
            LIMIT 12
        """,
        **params,
    )
    return result
