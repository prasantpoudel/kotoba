FROM postgres:17-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        python3 python3-boto3 python3-cryptography python3-psycopg2 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/src/backup.py /app/src/backup.py
RUN chmod 755 /app/src/backup.py
