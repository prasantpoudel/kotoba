#!/bin/sh
# Exercise real Compose interpolation without contacting a running application.
set -eu
tmp=$(mktemp -d)
trap 'rm -f "$tmp/curl" "$tmp/.env"; rmdir "$tmp"' EXIT
cat > "$tmp/curl" <<'SCRIPT'
#!/bin/sh
for arg do url=$arg; done
printf '%s\n' "$url"
SCRIPT
chmod 700 "$tmp/curl"
export PATH="$tmp:$PATH" COMPOSE_ENV_FILES="$tmp/.env"
unset BIND PORT SITE
check() {
    actual=$(make -s health)
    if [ "$actual" != "$1/api/v1/health" ]; then
        echo "Unexpected health target: $actual" >&2
        exit 1
    fi
}
: > "$tmp/.env"
check http://127.0.0.1:8080
printf '%s\n' 'BIND="192.0.2.10" # example' 'PORT=18080' > "$tmp/.env"
check http://192.0.2.10:18080
(export BIND=0.0.0.0 PORT=9080; check http://127.0.0.1:9080)
(export SITE=https://192.0.2.10:18080; check https://192.0.2.10:18080)
echo "Health target checks passed"
