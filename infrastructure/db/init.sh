#!/bin/sh
set -eu
umask 077
# Preserve the original administrator secret. Each service gets a separate volume.
for dir in /key /app-key /migration-key /backup-key; do
    if [ ! -s "$dir/password" ]; then
        head -c 32 /dev/urandom | base64 > "$dir/new"
        test -s "$dir/new"
        mv "$dir/new" "$dir/password"
    fi
    chmod 600 "$dir/password"
done
chown 10001 /app-key/password /migration-key/password
