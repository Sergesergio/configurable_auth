#!/bin/sh
# Writes a compressed, verified Postgres dump to /backups and deletes the ones older than the
# retention period. The connection comes from the standard PG* environment variables.
#
#   backup.sh --once    take one backup and exit
#   backup.sh           take a backup now, then one every BACKUP_INTERVAL_SECONDS
set -eu

dir=/backups
retention="${BACKUP_RETENTION_DAYS:-14}"
interval="${BACKUP_INTERVAL_SECONDS:-86400}"

run_once() {
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  partial="$dir/.partial-$stamp.dump"
  pg_dump --format=custom --no-owner --file "$partial"
  # A dump that cannot be listed is useless, so never keep one.
  pg_restore --list "$partial" >/dev/null
  mv "$partial" "$dir/auth-$stamp.dump"
  find "$dir" -name '.partial-*.dump' -mmin +60 -delete
  find "$dir" -name 'auth-*.dump' -mtime +"$retention" -delete
  echo "backup written: auth-$stamp.dump"
}

if [ "${1:-}" = "--once" ]; then
  run_once
  exit 0
fi

while true; do
  run_once || echo "backup FAILED" >&2
  sleep "$interval"
done
