#!/bin/sh
set -eu
umask 077
# Docker creates missing bind mounts as root. Only repair the directory itself.
if [ "$(stat -c %u /archives)" = 0 ]; then
    chown --reference=/setup /archives
fi
chmod 700 /archives
export PGHOST=db PGUSER=postgres
PGPASSWORD=$(cat /key/password)
export PGPASSWORD

admin() {
    psql -X -v ON_ERROR_STOP=1 -d postgres -Atq "$@"
}

# Run only against Kotoba's dedicated cluster. Never replace an existing database.
owner=$(admin -c "SELECT PG_GET_USERBYID(datdba) FROM pg_database WHERE datname = 'kotoba'")
if [ -n "$owner" ] && [ "$owner" != kotoba_migrator ]; then
    echo "Unexpected kotoba database owner. Check the cluster before retrying." >&2
    exit 1
fi

for role in kotoba_app kotoba_migrator kotoba_backup; do
    case "$role" in
        kotoba_app) file=/app-key/password ;;
        kotoba_migrator) file=/migration-key/password ;;
        kotoba_backup) file=/backup-key/password ;;
    esac
    if [ "$(admin -c "SELECT COUNT(*) FROM pg_roles WHERE rolname = '$role'")" = 0 ]; then
        admin -c "CREATE ROLE $role LOGIN"
    elif [ "$(admin -c "SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls OR NOT rolcanlogin FROM pg_roles WHERE rolname = '$role'")" != f ]; then
        echo "Refusing unexpected permissions on $role" >&2
        exit 1
    fi
    # psql hashes passwords client-side. Never interpolate them into SQL or arguments.
    if [ "$(admin -c "SELECT rolpassword IS NULL FROM pg_authid WHERE rolname = '$role'")" = t ]; then
        cat "$file" "$file" | admin -c "\\password $role"
    fi
    PGPASSWORD=$(cat "$file") psql -X -w -U "$role" -d postgres -qc 'SELECT 1' >/dev/null
done

if [ -z "$owner" ]; then
    tables=$(admin -c "SELECT COUNT(*) FROM pg_tables WHERE schemaname = 'public'")
    if [ "$tables" -gt 0 ]; then
        admin -c 'SELECT 1 FROM public.preferences LIMIT 1; SELECT 1 FROM public.alembic_version' >/dev/null
        if [ "$(admin -c "SELECT COUNT(*) FROM pg_stat_activity WHERE datname = 'postgres' AND pid <> PG_BACKEND_PID() AND backend_type = 'client backend'")" != 0 ]; then
            echo 'Stop legacy clients (docker compose stop backend backup) and retry.' >&2
            exit 1
        fi
        tmp=$(mktemp /archives/.pre-migration-XXXXXXXX)
        trap 'rm -f "$tmp"' EXIT
        archive="/archives/pre-migration-$(date -u +%Y%m%dT%H%M%SZ)-${tmp##*-}.dump"
        pg_dump -Fc -d postgres -f "$tmp"
        pg_restore -f /dev/null "$tmp"
        chown --reference=/archives "$tmp"
        mv "$tmp" "$archive"
        trap - EXIT
        echo "Saved $archive. Copying the legacy database without modifying its tables."
    fi
    # PostgreSQL refuses to clone a template with active sessions.
    psql -X -v ON_ERROR_STOP=1 -d template1 -c 'CREATE DATABASE kotoba OWNER kotoba_migrator TEMPLATE postgres'
fi
psql -X -v ON_ERROR_STOP=1 -d kotoba -f /setup/ownership.sql
