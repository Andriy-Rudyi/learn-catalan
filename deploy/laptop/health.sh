#!/bin/bash
# The state of the laptop server in one screen: run "langsite-health" on the
# virtual machine (installed and kept up to date by deploy/oracle/deploy.sh).
# It only reads; it changes nothing.
set -uo pipefail
site=/srv/app/site

section() { printf '\n== %s ==\n' "$1"; }

section "Machine"
uptime -p
free -m | awk '/Mem:/ {printf "memory: %s of %s MB used, %s MB available\n", $3, $2, $7} /Swap:/ {printf "swap: %s of %s MB used\n", $3, $2}'
df -h / | awk 'NR==2 {printf "disk: %s of %s used (%s), %s free\n", $3, $2, $5, $4}'
echo "processors: $(nproc), load: $(cut -d' ' -f1-3 /proc/loadavg)"
[ -f /var/run/reboot-required ] && echo "REBOOT REQUIRED (system updates)"

section "Services"
for unit in langsite langsite-quick-tunnel cloudflared tailscaled langsite-update.timer; do
  printf '%-24s %s\n' "$unit" "$(systemctl is-active "$unit" 2>/dev/null)"
done
failed=$(systemctl --failed --no-legend --plain 2>/dev/null | awk '{print $1}')
[ -n "$failed" ] && echo "FAILED UNITS: $failed"
echo "site workers: $(( $(pgrep -c gunicorn) - 1 ))"

section "Site"
curl -s -o /dev/null -m 20 -w 'local: HTTP %{http_code} in %{time_total}s\n' http://127.0.0.1:8000/ || echo "local: NO ANSWER"
funnel=$(tailscale funnel status 2>/dev/null | grep -o 'https://[^ ]*' | head -1)
echo "public (Tailscale Funnel): ${funnel:-off}"
tunnel=$(journalctl -u langsite-quick-tunnel --no-pager -o cat 2>/dev/null | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -1)
echo "temporary (trycloudflare): ${tunnel:-none}"

section "Version"
deployed=$(cat /srv/app/deployed 2>/dev/null || echo unknown)
latest=$(git -C "$site" rev-parse origin/dev 2>/dev/null || echo unknown)
echo "deployed: ${deployed:0:7}  dev: ${latest:0:7}$([ "$deployed" = "$latest" ] && echo '  (up to date)')"
last=$(systemctl show langsite-update.service -p ExecMainExitTimestamp --value 2>/dev/null)
echo "last update check: ${last:-never}"

section "Problems in the last 24 hours"
problems=$(journalctl -u langsite -u langsite-update -u langsite-quick-tunnel --since '24 hours ago' -p warning --no-pager -o short 2>/dev/null | grep -v 'pkg_resources' | tail -15)
echo "${problems:-none}"

section "System updates"
updates=$(apt list --upgradable 2>/dev/null | grep -c upgradable || true)
security=$(apt list --upgradable 2>/dev/null | grep -c -- '-security' || true)
echo "waiting: $updates (security: $security); unattended-upgrades installs the security ones by itself"
