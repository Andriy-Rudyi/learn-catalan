#!/bin/bash
# The site on an old laptop: a VirtualBox virtual machine with Ubuntu
# Server 24.04 (64-bit), reachable from the internet through a Cloudflare
# Tunnel, so that no port of the home router has to be opened.
#
# Inside the virtual machine, once:
#
#   curl -fsSL https://raw.githubusercontent.com/Andriy-Rudyi/learn-catalan/dev/deploy/laptop/setup.sh -o setup.sh
#   sudo bash setup.sh
#
# It installs what the site needs (the same layout as the Oracle server,
# deploy/oracle/setup.sh), asks for the site's settings the first time
# (the Environment of the Render service: DATABASE_URL, SECRET_KEY...),
# starts the site and keeps it up to date: every 5 minutes it looks at the
# branch dev and, when there is a new commit, puts it in place
# (update.sh, which runs deploy/oracle/deploy.sh).
#
# The tunnel:
#   sudo bash setup.sh                    a temporary address *.trycloudflare.com,
#                                         no account needed (changes at every restart)
#   sudo bash setup.sh <tunnel token>     a lasting address of a tunnel made in the
#                                         Cloudflare dashboard (Zero Trust -> Networks
#                                         -> Tunnels), for a domain whose DNS is on Cloudflare
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
TOKEN="${1:-}"
ENV_FILE=/etc/langsite/env
RAW=https://raw.githubusercontent.com/Andriy-Rudyi/learn-catalan/dev

if [ "$(id -u)" != 0 ]; then echo "Run with sudo." >&2; exit 1; fi

apt-get update
apt-get install -y git curl ca-certificates unattended-upgrades

# Swap: the virtual machine has about 2 GB of memory; installing the
# packages and the first seeds need more for a moment.
if [ ! -f /swapfile ]; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# uv installs Python 3.11 (the version the site runs on) and the packages.
command -v uv >/dev/null ||
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh

id app >/dev/null 2>&1 || useradd --system --create-home --home-dir /srv/app --shell /usr/sbin/nologin app
mkdir -p /etc/langsite /srv/app
chown app:app /srv/app
if [ ! -d /srv/app/site/.git ]; then
  sudo -u app git clone --branch dev https://github.com/Andriy-Rudyi/learn-catalan.git /srv/app/site
fi

# The site's settings: KEY=value lines, as in Render's Environment tab.
if [ ! -s "$ENV_FILE" ]; then
  cat <<'ASK'

Paste the site's settings, one KEY=value a line (from Render: the service,
Environment, "Edit", copy them). At least DATABASE_URL and SECRET_KEY.
Leave BASE_DOMAIN out while trying the temporary address: with it the site
sends every other address to catalan.langwave.app.
End with an empty line and then Ctrl+D.

ASK
  umask 077
  cat > "$ENV_FILE"
  umask 022
fi
grep -q '^DATABASE_URL=' "$ENV_FILE" || { echo "No DATABASE_URL in $ENV_FILE." >&2; exit 1; }

# Cloudflare Tunnel: cloudflared connects out to Cloudflare, which sends the
# visitors' requests back through that connection to the site on port 8000.
if ! command -v cloudflared >/dev/null; then
  curl -fsSL -o /tmp/cloudflared.deb \
    https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
  dpkg -i /tmp/cloudflared.deb
  rm -f /tmp/cloudflared.deb
fi
if [ -n "$TOKEN" ]; then
  systemctl disable --now langsite-quick-tunnel 2>/dev/null || true
  cloudflared service install "$TOKEN" || systemctl restart cloudflared
else
  cat > /etc/systemd/system/langsite-quick-tunnel.service <<'UNIT'
[Unit]
Description=Temporary public address of the site (trycloudflare.com)
After=network-online.target langsite.service
Wants=network-online.target

[Service]
ExecStart=/usr/bin/cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
fi

# Keeping up to date: update.sh every 5 minutes.
curl -fsSL "$RAW/deploy/laptop/update.sh" -o /usr/local/bin/langsite-update
chmod 755 /usr/local/bin/langsite-update
cat > /etc/systemd/system/langsite-update.service <<'UNIT'
[Unit]
Description=Put the newest commit of the site in place
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/langsite-update
UNIT
cat > /etc/systemd/system/langsite-update.timer <<'UNIT'
[Unit]
Description=Look for a new commit of the site every 5 minutes

[Timer]
OnBootSec=2min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload

echo "First deploy (installs the packages and the dictionaries: 15-30 minutes on this laptop)..."
/usr/local/bin/langsite-update --force
systemctl enable --now langsite-update.timer

if [ -z "$TOKEN" ]; then
  systemctl enable --now langsite-quick-tunnel
  echo "Waiting for the temporary address..."
  for attempt in $(seq 1 30); do
    url=$(journalctl -u langsite-quick-tunnel --no-pager -o cat | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -1 || true)
    [ -n "$url" ] && break
    sleep 2
  done
  echo
  echo "The site: ${url:-(not yet; see: journalctl -u langsite-quick-tunnel)}"
  echo "The address changes when the machine restarts:  langsite-url  prints the current one."
  cat > /usr/local/bin/langsite-url <<'URL'
#!/bin/bash
journalctl -u langsite-quick-tunnel --no-pager -o cat | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -1
URL
  chmod 755 /usr/local/bin/langsite-url
else
  echo
  echo "The site is served through your Cloudflare tunnel (its public hostname must point at http://localhost:8000)."
fi
