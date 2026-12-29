from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

import activity
import backup_settings
import flags
import reviews
import statistics_api
import transfer
import vocabulary

prefix = "/api/v1"
app = FastAPI(
    title="Kotoba", docs_url=prefix + "/docs", openapi_url=prefix + "/openapi.json"
)


@app.exception_handler(IntegrityError)
def conflict(request: Request, error: IntegrityError):
    return JSONResponse({"detail": "Duplicate or invalid record"}, 409)


@app.get(prefix + "/health")
def health(db: vocabulary.Conn):
    return db.one("""
        SELECT TRUE AS healthy
        FROM preferences
    """)


app.include_router(flags.router, prefix=prefix)
app.include_router(activity.router, prefix=prefix)
app.include_router(vocabulary.router, prefix=prefix)

app.include_router(reviews.router, prefix=prefix)
app.include_router(statistics_api.router, prefix=prefix)
app.include_router(backup_settings.router, prefix=prefix)
app.include_router(transfer.router, prefix=prefix)
