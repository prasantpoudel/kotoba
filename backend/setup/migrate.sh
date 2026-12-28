#!/bin/sh
set -eu
PGPASSWORD=$(cat /key/password)
export PGPASSWORD
alembic upgrade head
python - <<'PY'
from pathlib import Path
import psycopg

with psycopg.connect(autocommit=True, host="db", user="kotoba_migrator", dbname="kotoba") as db:
    db.execute(Path("/app/setup/grants.sql").read_text())
PY
