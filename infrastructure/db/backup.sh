#!/bin/sh
set -eu
umask 077
PGPASSWORD=$(cat /key/password)
export PGPASSWORD
if [ "${1:-}" = now ]; then
    exec pg_dump -h db -U kotoba_backup -d kotoba -Fc
fi
archive() {
    tmp=$(mktemp /archives/.kotoba-XXXXXXXX)
    trap 'rm -f "$tmp"' EXIT
    pg_dump -h db -U kotoba_backup -d kotoba -Fc -f "$tmp"
    chown --reference=/archives "$tmp"
    mv "$tmp" "/archives/kotoba-$(date +%F).dump"
    trap - EXIT
}
if [ "${1:-}" = once ]; then
    archive
    exit
fi
while sleep 86400; do
    archive
done
