#!/bin/sh
# Restores a dump made by backup.sh into the database named by PGDATABASE.
# It replaces what is in that database, so stop the application first (see docs/deployment.md).
#
#   restore.sh /backups/auth-20260101T030000Z.dump
set -eu

file="${1:?usage: restore.sh /backups/auth-<timestamp>.dump}"
pg_restore --list "$file" >/dev/null
pg_restore --clean --if-exists --no-owner --dbname "$PGDATABASE" "$file"
echo "restored $file into $PGDATABASE"
