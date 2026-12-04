#!/bin/bash
# Replace the laptop's test database with a copy of the main one (Neon):
#
#   sudo langsite-db-refresh          (asks first)
#   sudo langsite-db-refresh --yes
#
# It only reads the main database (pg_dump through its direct address, never
# through the pooler, see .github/workflows/backup.yml) and refuses to write
# anywhere but a database on this machine. Everything in the test database
# is lost; the site stops for the minute it takes.
set -euo pipefail
ENV_FILE=/etc/langsite/env
if [ "$(id -u)" != 0 ]; then echo "Run with sudo." >&2; exit 1; fi

value() { grep "^$1=" "$ENV_FILE" | tail -1 | cut -d= -f2-; }
prod=$(value PROD_DATABASE_URL)
test_db=$(value DATABASE_URL)
[ -n "$prod" ] || { echo "No PROD_DATABASE_URL in $ENV_FILE (run local-db.sh)." >&2; exit 1; }
case "$test_db" in
  postgresql://*@127.0.0.1:*|postgresql://*@localhost:*) ;;
  *) echo "DATABASE_URL is not a database on this machine: refusing to overwrite it." >&2; exit 1 ;;
esac
prod=$(printf '%s' "$prod" | sed 's/-pooler\././')

if [ "${1:-}" != --yes ]; then
  read -r -p "Replace the test database with a copy of the main one? [y/N] " answer
  [ "$answer" = y ] || [ "$answer" = Y ] || exit 0
fi

dump=$(mktemp /var/tmp/langsite-XXXXXX.dump)
trap 'rm -f "$dump"' EXIT
echo "Reading the main database..."
/usr/lib/postgresql/18/bin/pg_dump --format=custom --no-owner --no-privileges "$prod" > "$dump"
echo "Main database: $(du -h "$dump" | cut -f1)"

# No deploy may write into the database while it is being restored (the
# update timer runs every 5 minutes and seeds the dictionary).
systemctl stop langsite-update.timer
while systemctl is-active --quiet langsite-update.service; do
  echo "Waiting for the running update to finish..."; sleep 10
done
trap 'rm -f "$dump"; systemctl start langsite-update.timer' EXIT
systemctl stop langsite
sudo -u postgres dropdb --if-exists langsite
sudo -u postgres createdb -O langsite langsite
# Extensions of Neon's own that this server lacks only print warnings.
/usr/lib/postgresql/18/bin/pg_restore --no-owner --no-privileges --dbname "$test_db" "$dump" || true
# A restored database has no planner statistics: without them the dictionary
# search takes seconds instead of a fraction of one.
sudo -u postgres vacuumdb --quiet --analyze-only langsite
tables=$(sudo -u postgres psql -d langsite -tAc "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'")
systemctl start langsite
echo "Test database: $tables tables, copied $(date -u '+%Y-%m-%d %H:%M UTC')."
mkdir -p /var/lib/langsite
date -u '+%Y-%m-%d %H:%M UTC' > /var/lib/langsite/db-copied
chmod 644 /var/lib/langsite/db-copied
