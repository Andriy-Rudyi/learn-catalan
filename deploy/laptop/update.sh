#!/bin/bash
# Put the newest commit of the branch dev in place, when there is one.
# Run every 5 minutes by langsite-update.timer (see setup.sh); with
# --force it deploys even when nothing changed.
set -euo pipefail
site=/srv/app/site
env_file=/etc/langsite/env
mark=/srv/app/deployed
# What langsite-health shows, readable by every user (/srv/app is not).
state=/var/lib/langsite
cd /srv/app  # not the caller's home, which the user "app" cannot read

sudo -u app git -C "$site" fetch -q origin dev
latest=$(sudo -u app git -C "$site" rev-parse origin/dev)
mkdir -p "$state"
printf '%s %s\n' "$latest" "$(date -u '+%Y-%m-%d %H:%M UTC')" > "$state/checked"
if [ "${1:-}" != --force ] && [ -f "$mark" ] && [ "$(cat "$mark")" = "$latest" ]; then
  exit 0
fi
# The deploy script of the commit itself, so that changes to it apply at once;
# the site's folder is left alone until the script has everything ready.
script=$(mktemp)
trap 'rm -f "$script"' EXIT
sudo -u app git -C "$site" show "$latest:deploy/oracle/deploy.sh" > "$script"
# "-": no web server in front (the tunnel goes straight to the site).
bash "$script" "$latest" - < "$env_file"
echo "$latest" > "$mark"
printf '%s %s\n' "$latest" "$(date -u '+%Y-%m-%d %H:%M UTC')" > "$state/deployed"
chmod 644 "$state/checked" "$state/deployed"
