#!/bin/bash
# Telegram alerts from the laptop server: run every 5 minutes by
# langsite-watch.timer (installed by deploy/oracle/deploy.sh on the laptop).
# It looks at the site here, the main site (Render), the disk, the memory
# and failed services, and sends a message only when something changes
# (a problem appears, or goes away), so nothing repeats every 5 minutes.
#
# Needs in /etc/langsite/env: TELEGRAM_BOT_TOKEN (from @BotFather) and
# TELEGRAM_CHAT_ID (who gets the messages). Without them it does nothing.
#   langsite-watch --test    sends a test message
set -uo pipefail
ENV_FILE=/etc/langsite/env
STATE=/var/lib/langsite/watch
MAIN_SITE=https://learn-catalan.onrender.com
mkdir -p "$STATE"

value() { grep "^$1=" "$ENV_FILE" 2>/dev/null | tail -1 | cut -d= -f2-; }
TOKEN=$(value TELEGRAM_BOT_TOKEN)
CHAT=$(value TELEGRAM_CHAT_ID)
# A heartbeat for an outside watcher (healthchecks.io, its Telegram alert):
# when these pings stop, the laptop itself is down and says so to nobody.
HEARTBEAT=$(value HEARTBEAT_URL)
[ -n "$HEARTBEAT" ] && curl -fsS -m 10 --retry 3 -o /dev/null "$HEARTBEAT"
[ -n "$TOKEN" ] && [ -n "$CHAT" ] || exit 0

send() {
  curl -s -m 20 -o /dev/null "https://api.telegram.org/bot${TOKEN}/sendMessage" \
    --data-urlencode "chat_id=${CHAT}" --data-urlencode "text=$1"
}

if [ "${1:-}" = --test ]; then
  send "✅ langsite: сповіщення працюють. $(hostname), $(date '+%d.%m %H:%M')"
  exit 0
fi

# check NAME PROBLEM-TEXT-OR-EMPTY: a message when NAME's state changes.
check() {
  local name="$1" problem="$2" file="$STATE/$1"
  local before=""
  [ -f "$file" ] && before=$(cat "$file")
  if [ -n "$problem" ] && [ -z "$before" ]; then
    send "⚠️ langsite: $problem"
    printf '%s' "$problem" > "$file"
  elif [ -z "$problem" ] && [ -n "$before" ]; then
    send "✅ langsite: знову гаразд ($before)"
    rm -f "$file"
  fi
}

# The site on this machine (twice, a few seconds apart: a deploy restarts it).
code=$(curl -s -o /dev/null -m 20 -w '%{http_code}' http://127.0.0.1:8000/)
if [ "$code" != 200 ]; then
  sleep 20
  code=$(curl -s -o /dev/null -m 20 -w '%{http_code}' http://127.0.0.1:8000/)
fi
check site "$([ "$code" = 200 ] || echo "тестовий сайт на ноутбуці не відповідає (HTTP $code)")"

# The main site, from here: /healthz every time (it never opens the
# database), the home page only once an hour. A page every 5 minutes kept
# Neon's database awake day and night and used up its free hours (12.2026).
# A 404 from /healthz is the main site before the release that added it.
main=$(curl -s -o /dev/null -m 60 -w '%{http_code}' "$MAIN_SITE/healthz")
if [ "$main" != 200 ] && [ "$main" != 404 ]; then
  sleep 60
  main=$(curl -s -o /dev/null -m 60 -w '%{http_code}' "$MAIN_SITE/healthz")
fi
check main "$([ "$main" = 200 ] || [ "$main" = 404 ] || echo "основний сайт (Render) не відповідає (HTTP $main)")"

if [ -z "$(find "$STATE/main-page-checked" -mmin -55 2>/dev/null)" ]; then
  touch "$STATE/main-page-checked"
  page=$(curl -s -o /dev/null -m 60 -w '%{http_code}' "$MAIN_SITE/")
  check main_page "$([ "$page" = 200 ] || echo "основний сайт відкривається з помилкою (HTTP $page): можливо, база даних")"
fi

used=$(df --output=pcent / | tail -1 | tr -dc '0-9')
check disk "$([ "$used" -ge 85 ] && echo "диск віртуалки зайнятий на ${used}%")"

available=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)
check memory "$([ "$available" -lt 150 ] && echo "мало пам'яті: вільно ${available} МБ")"

failed=$(systemctl --failed --no-legend --plain 2>/dev/null | awk '{print $1}' | tr '\n' ' ')
check failed "$([ -n "$failed" ] && echo "служби впали: $failed")"
