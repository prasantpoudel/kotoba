import os
from typing import Any
from urllib.parse import unquote, urlsplit

from fastapi import HTTPException, Request
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

engine = create_engine(
    os.environ["DATABASE_URL"], pool_pre_ping=True, hide_parameters=True
)


class DB(Session):
    def rows(self, sql: str, **params: Any) -> list[dict]:
        return [dict(r) for r in self.execute(text(sql), params).mappings()]

    def one(self, sql: str, **params: Any) -> dict:
        result = self.rows(sql, **params)
        if not result:
            raise HTTPException(404, "Item unavailable")
        return result[0]

    def run(self, sql: str, **params: Any) -> None:
        self.execute(text(sql), params)


def transaction(request: Request):
    with DB(engine) as db, db.begin():
        # This is a client-supplied display label, never an authorization identity.
        actor = unquote(request.headers.get("x-kotoba-actor", "")).strip()
        db.info["actor"] = actor[:80] if actor and actor.isprintable() else None
        db.info["origin"] = request.headers.get("x-kotoba-origin", "").strip()
        if request.method != "GET":
            origin = request.headers.get("origin")
            if (
                origin
                and origin != os.getenv("DEV_ORIGIN")
                and urlsplit(origin).netloc != request.headers.get("host")
            ):
                raise HTTPException(403, "Origin mismatch")
            db.run("SELECT PG_ADVISORY_XACT_LOCK(40042) ")
        yield db
