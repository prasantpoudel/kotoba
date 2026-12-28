#!/bin/sh
set -eu
umask 077
mkdir -p backups
tmp=$(mktemp backups/kotoba-XXXXXXXX)
trap 'rm -f "$tmp"' EXIT
# Also work after git pull but before the first deployment of the split roles.
exists=$(docker compose exec -T db psql -X -U postgres -d postgres -Atqc \
    "SELECT COUNT(*) FROM pg_database WHERE datname = 'kotoba'")
case "$exists" in
    1) docker compose run --rm --no-deps -T backup sh /setup/backup.sh now > "$tmp" ;;
    0) docker compose exec -T db pg_dump -U postgres -d postgres -Fc > "$tmp" ;;
    *) echo "Unable to identify database" >&2; exit 1 ;;
esac
docker compose exec -T db pg_restore -f /dev/null < "$tmp"
archive="backups/kotoba-$(date +%Y%m%d-%H%M%S)-${tmp##*-}.dump"
mv "$tmp" "$archive"
echo "$archive"
