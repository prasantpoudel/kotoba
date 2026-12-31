#!/bin/sh
set -eu
umask 077
if [ -L backups ]; then
    echo "Expected a local backups directory, not a symlink" >&2
    exit 1
fi
mkdir -p backups
python3 infrastructure/build.py --backup
# An older deployment may have made the bind mount root-owned. Repair it
# before the first backup, even when the new provision job has not run yet.
if [ ! -w backups ] || [ ! -x backups ]; then
    docker compose run --rm --no-deps -T backup sh -ec '
        test "$(stat -c %u /archives)" = 0
        chmod 700 /archives
        chown "$1:$2" /archives
    ' sh "$(id -u)" "$(id -g)"
fi
chmod 700 backups
tmp=$(mktemp backups/kotoba-XXXXXXXX)
trap 'rm -f "$tmp"' EXIT
# Also work after git pull but before the first deployment of the split roles.
exists=$(docker compose exec -T db psql -X -U postgres -d postgres -Atqc \
    "SELECT COUNT(*) FROM pg_database WHERE datname = 'kotoba'")
case "$exists" in
    1) docker compose run --rm --no-deps -T backup python3 /app/src/backup.py --dump-stdout > "$tmp" ;;
    0) docker compose exec -T db pg_dump -U postgres -d postgres -Fc > "$tmp" ;;
    *) echo "Unable to identify database" >&2; exit 1 ;;
esac
docker compose exec -T db pg_restore -f /dev/null < "$tmp"
archive="backups/kotoba-$(date +%Y%m%d-%H%M%S)-${tmp##*-}.dump"
mv "$tmp" "$archive"
echo "$archive"
