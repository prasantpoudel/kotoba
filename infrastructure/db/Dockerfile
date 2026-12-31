# Keep pg_dump on the same major version as the Compose database.
FROM debian:trixie-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates postgresql-client-17 \
        python3 python3-boto3 python3-cryptography python3-psycopg2 \
    && rm -rf /var/lib/apt/lists/*

COPY --chmod=644 backend/src/backup.py /app/src/backup.py
