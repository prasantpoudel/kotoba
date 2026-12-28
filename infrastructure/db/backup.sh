#!/bin/sh
set -eu
umask 077
PGPASSWORD=$(cat /key/password)
export PGPASSWORD
if [ "${1:-}" = now ]; then
    exec pg_dump -h db -U kotoba_backup -d kotoba -Fc
fi
while sleep 86400; do
    pg_dump -h db -U kotoba_backup -d kotoba -Fc -f /archives/tmp
    mv /archives/tmp "/archives/kotoba-$(date +%F).dump"
done
