#!/bin/sh
# Run from the repository root. Use an isolated Compose project without any host ports.
set -eu
tmp=$(mktemp -d)
project="kotobatest$(date +%s)$$"
cat > "$tmp/test.yaml" <<'YAML'
services:
  provision:
    volumes: [test_archives:/archives]
  backup:
    volumes: [test_archives:/archives]
  migrate:
    image: ${TEST_IMAGE}
  backend:
    image: ${TEST_IMAGE}
volumes:
  test_archives:
YAML
export TEST_IMAGE="${TEST_IMAGE:-$project-backend}"
dc() {
    docker compose --env-file .env.example -p "$project" -f compose.yaml -f "$tmp/test.yaml" "$@"
}
cleanup() {
    dc down -v
    rm -f "$tmp/test.yaml"
    rmdir "$tmp"
}
trap cleanup EXIT
if [ "$TEST_IMAGE" = "$project-backend" ]; then
    dc build backend backup
fi
dc up -d --wait db
dc run --rm --no-deps -T --user 0 -v "${project}_secret:/legacy:ro" \
    -e DATABASE_URL=postgresql+psycopg://postgres@db/postgres backend \
    sh -ec 'export PGPASSWORD=$(cat /legacy/password); alembic upgrade head'
sql() {
    dc exec -T db psql -X -v ON_ERROR_STOP=1 -Atq -U postgres -d "$1"
}
sql postgres <<'SQL'
INSERT INTO decks (name, image_data) VALUES ('Sample', 'sample-data');
INSERT INTO words (word, reading, normalized_word, normalized_reading)
VALUES ('空', 'そら', '空', 'そら');
INSERT INTO cards (word_id, kind) SELECT id, 'Recognition' FROM words;
INSERT INTO states (card_id, repetitions) SELECT id, 5 FROM cards;
INSERT INTO events (card_id, rating, reviewed_at, idempotency_key)
SELECT id, 3, NOW(), GEN_RANDOM_UUID() FROM cards;
SQL
dc up -d --no-build backend backup
dc exec -T backup sh -ec '
    python3 /app/src/backup.py --archive-once
    owner=$(stat -c %u:%g /archives)
    test "$(stat -c %u:%g:%a /archives)" = "$owner:700"
    for dump in /archives/pre-migration-*.dump /archives/kotoba-*.dump; do
        test "$(stat -c %u:%g:%a "$dump")" = "$owner:600"
        pg_restore -f /dev/null "$dump"
    done
'
check="SELECT word, image_data, repetitions, rating FROM words, decks, states, events"
test "$(echo "$check" | sql postgres)" = '空|sample-data|5|3'
test "$(echo "$check" | sql kotoba)" = '空|sample-data|5|3'
sql kotoba <<'SQL'
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname IN ('kotoba_app', 'kotoba_backup', 'kotoba_migrator')
            AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls OR rolreplication)
    ) OR HAS_TABLE_PRIVILEGE('kotoba_backup', 'words', 'INSERT,UPDATE,DELETE,TRUNCATE')
        OR HAS_SCHEMA_PRIVILEGE('kotoba_app', 'public', 'CREATE')
        OR HAS_TABLE_PRIVILEGE('kotoba_app', 'alembic_version', 'UPDATE') THEN
        RAISE EXCEPTION 'Unexpected privileges';
    END IF;
END $$;
SET ROLE kotoba_app;
INSERT INTO events (card_id, rating, reviewed_at, idempotency_key)
SELECT id, 4, NOW(), GEN_RANDOM_UUID() FROM cards;
SQL
dc run --rm -T --no-deps provision
test "$(echo 'SELECT COUNT(*) FROM effective' | sql kotoba)" = 2
test "$(echo 'SELECT COUNT(*) FROM effective' | sql postgres)" = 1
dc exec -T backup sh -ec 'python3 /app/src/backup.py --dump-stdout > /archives/test.dump; pg_restore -f /dev/null /archives/test.dump'
dc exec -T backend python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health", timeout=5)'
echo "Kotoba database upgrade checks passed"
