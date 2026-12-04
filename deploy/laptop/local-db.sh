#!/bin/bash
# The laptop server's own database: PostgreSQL 18 (the version Neon runs) in
# the virtual machine, so that this test copy of the site no longer writes
# into the main site's database. Run once, with sudo:
#
#   curl -fsSL https://raw.githubusercontent.com/Andriy-Rudyi/learn-catalan/dev/deploy/laptop/local-db.sh -o local-db.sh
#   sudo bash local-db.sh
#
# It installs PostgreSQL 18 (listening on 127.0.0.1 only, small memory
# settings), makes the role and database "langsite" with a random password,
# keeps the main database's address in /etc/langsite/env as PROD_DATABASE_URL
# and points DATABASE_URL at the local one, sets TEST_SITE=True (a banner, no
# indexing), copies the main database into it (langsite-db-refresh) and
# restarts the site. Running it again changes nothing that is already done.
set -euo pipefail
ENV_FILE=/etc/langsite/env
SITE=/srv/app/site
if [ "$(id -u)" != 0 ]; then echo "Run with sudo." >&2; exit 1; fi
[ -s "$ENV_FILE" ] || { echo "No $ENV_FILE: run setup.sh first." >&2; exit 1; }

if [ ! -x /usr/lib/postgresql/18/bin/postgres ]; then
  echo "PostgreSQL 18 from apt.postgresql.org..."
  apt-get install -y curl ca-certificates postgresql-common >/dev/null
  install -d /usr/share/postgresql-common/pgdg
  curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
    https://www.postgresql.org/media/keys/ACCC4CF8.asc
  . /etc/os-release
  echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt ${VERSION_CODENAME}-pgdg main" \
    > /etc/apt/sources.list.d/pgdg.list
  apt-get update >/dev/null
  apt-get install -y postgresql-18 >/dev/null
fi

# Little memory: the virtual machine has 2 GB, shared with the site.
cat > /etc/postgresql/18/main/conf.d/langsite.conf <<'CONF'
listen_addresses = 'localhost'
max_connections = 40
shared_buffers = 128MB
effective_cache_size = 512MB
work_mem = 4MB
maintenance_work_mem = 64MB
CONF
systemctl enable --now postgresql >/dev/null
systemctl restart postgresql

if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname = 'langsite'" | grep -q 1; then
  password=$(openssl rand -hex 24)
  sudo -u postgres psql -q -c "CREATE ROLE langsite LOGIN PASSWORD '$password'"
  sudo -u postgres createdb -O langsite langsite
  local_url="postgresql://langsite:${password}@127.0.0.1:5432/langsite"
  # The main database's address stays, as PROD_DATABASE_URL (for copying it).
  umask 077
  if ! grep -q '^PROD_DATABASE_URL=' "$ENV_FILE"; then
    sed -i 's/^DATABASE_URL=/PROD_DATABASE_URL=/' "$ENV_FILE"
  else
    sed -i '/^DATABASE_URL=/d' "$ENV_FILE"
  fi
  echo "DATABASE_URL=$local_url" >> "$ENV_FILE"
  umask 022
fi
grep -q '^TEST_SITE=' "$ENV_FILE" || echo 'TEST_SITE=True' >> "$ENV_FILE"

install -m 755 "$SITE/deploy/laptop/db-refresh.sh" /usr/local/bin/langsite-db-refresh
echo "Copying the main database into the local one..."
/usr/local/bin/langsite-db-refresh --yes
echo "Done: the site now uses its own database (PostgreSQL 18 on this machine)."
