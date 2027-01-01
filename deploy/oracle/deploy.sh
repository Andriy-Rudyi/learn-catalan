#!/bin/bash
# Put a commit of the site in place on the Oracle server and (re)start it.
#
#   sudo bash deploy.sh <commit or origin/dev> <host>    < the settings (KEY=value lines)
#
# Run by .github/workflows/deploy-oracle.yml over SSH; the settings come
# from the repository secret ORACLE_APP_ENV. <host> is the server's public
# IP or domain: an IP is served as <ip with dashes>.sslip.io, a free name
# that points at it, so Caddy can get an HTTPS certificate; "-" for no web
# server in front (the laptop, deploy/laptop/update.sh).
#
# The new version is prepared in a folder beside the site's, while the old
# one goes on working: the files of the running site change only right before
# it is restarted, and not at all when the preparation fails.
set -euo pipefail
commit="$1"
host="$2"
site=/srv/app/site
next=/srv/app/next
venv=/srv/app/venv
env_file=/etc/langsite/env
# Commands run as the user "app" from here: from the caller's home (sudo
# keeps the folder) uv would try to read its uv.toml and be refused.
cd /srv/app

# The settings, only readable by root (systemd reads them for the app).
umask 077
cat > "$env_file.new"
mv "$env_file.new" "$env_file"
umask 022

sudo -u app git -C "$site" fetch -q origin dev
commit=$(sudo -u app git -C "$site" rev-parse "$commit^{commit}")

# A second working tree of the same repository (300 MB). Where there is no
# room for one, the site's own folder is used, as before.
prepare() {
  if [ -e "$next/.git" ] && sudo -u app git -C "$next" checkout -q --force "$commit"; then return 0; fi
  rm -rf "$next"
  sudo -u app git -C "$site" worktree prune
  [ "$(df --output=avail -BM /srv/app | tail -1 | tr -dc 0-9)" -ge 1500 ] || return 1
  install -d -o app -g app "$next" && sudo -u app git -C "$site" worktree add -q --force --detach "$next" "$commit"
}
if ! prepare; then
  echo "No folder for the new version: preparing it in the site's own." >&2
  rm -rf "$next"
  next="$site"
  sudo -u app git -C "$site" checkout -q --force "$commit"
fi

if [ ! -x "$venv/bin/python" ]; then
  sudo -u app uv venv --python 3.11 "$venv"
fi
sudo -u app env VIRTUAL_ENV="$venv" uv pip install -q -r "$next/requirements.txt"

# Migrations and the idempotent seeds, as on Render.
# The settings are read line by line (KEY=value, as systemd reads them),
# not sourced, so that & or ? in a database address stay as they are.
run_flask() {
  sudo -u app bash -c '
    while IFS= read -r line || [ -n "$line" ]; do
      line="${line%$'"'"'\r'"'"'}"
      [[ "$line" =~ ^[A-Za-z_][A-Za-z0-9_]*= ]] && export "$line"
    done
    cd "$0" && FLASK_APP=run.py "$1/bin/flask" "${@:2}"
  ' "$next" "$venv" "$@" < "$env_file"
}
run_flask db upgrade
run_flask vocabulary seed --update
run_flask vocabulary dacco-import
run_flask vocabulary apertium-words
run_flask vocabulary extra-words
run_flask vocabulary apertium-import
run_flask vocabulary pivot-import
run_flask grammar seed

# One worker per processor (a Python process uses one at a time), as many
# as the memory holds: about 350 MB each, 600 MB left for the rest (the
# small AMD server, 1 GB: 1; the laptop's virtual machine, 2 GB and 3
# processors: 3; Ampere, 12 GB and 2 processors: 2).
memory_mb=$(( $(awk '/MemTotal/ {print $2}' /proc/meminfo) / 1024 ))
# A local PostgreSQL (the laptop's test database) takes about 350 MB.
systemctl is-active --quiet postgresql && memory_mb=$(( memory_mb - 350 ))
by_memory=$(( (memory_mb - 600) / 350 ))
workers=$(nproc)
[ "$by_memory" -lt "$workers" ] && workers=$by_memory
[ "$workers" -lt 1 ] && workers=1

cat > /etc/systemd/system/langsite.service <<UNIT
[Unit]
Description=Language learning site (gunicorn)
After=network-online.target
Wants=network-online.target

[Service]
User=app
Group=app
WorkingDirectory=$site
EnvironmentFile=$env_file
Environment=FLASK_APP=run.py
ExecStart=$venv/bin/gunicorn run:app --bind 127.0.0.1:8000 --workers $workers --threads 4 --timeout 120 --max-requests 2000 --max-requests-jitter 200
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
# Everything is ready: the new files, and at once the new process.
sudo -u app git -C "$site" checkout -q --force "$commit"
systemctl enable --now langsite
systemctl restart langsite

# Host "-": no web server in front (the laptop, deploy/laptop/: a
# Cloudflare Tunnel or Tailscale Funnel goes straight to port 8000). Its
# helper commands are kept up to date from the repository.
if [ "$host" = - ]; then
  domain=127.0.0.1:8000
  install -m 755 "$site/deploy/laptop/update.sh" /usr/local/bin/langsite-update
  install -m 755 "$site/deploy/laptop/health.sh" /usr/local/bin/langsite-health
  install -m 755 "$site/deploy/laptop/db-refresh.sh" /usr/local/bin/langsite-db-refresh
  install -m 755 "$site/deploy/laptop/watch.sh" /usr/local/bin/langsite-watch
  cat > /etc/systemd/system/langsite-watch.service <<'UNIT'
[Unit]
Description=Telegram alerts about the site (deploy/laptop/watch.sh)
After=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/langsite-watch
UNIT
  cat > /etc/systemd/system/langsite-watch.timer <<'UNIT'
[Unit]
Description=Look at the site every 5 minutes, alert on Telegram when something changes

[Timer]
OnBootSec=3min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
UNIT
  systemctl daemon-reload
  systemctl enable --now langsite-watch.timer >/dev/null 2>&1
else
  if [[ "$host" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    domain="${host//./-}.sslip.io"
  else
    domain="$host"
  fi
  cat > /etc/caddy/Caddyfile <<CADDY
$domain {
	encode gzip
	reverse_proxy 127.0.0.1:8000
}
CADDY
  systemctl reload caddy || systemctl restart caddy
fi

for attempt in $(seq 1 30); do
  if curl -fsS -o /dev/null http://127.0.0.1:8000/; then
    echo "Deployed $commit: $domain"
    exit 0
  fi
  sleep 2
done
journalctl -u langsite -n 50 --no-pager
echo "The site did not answer." >&2
exit 1
