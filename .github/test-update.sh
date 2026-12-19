#!/bin/bash
# An installed copy that is one version behind: `reelfx update` through this checkout's Python ($1), and the app's button.
set -euo pipefail
py="$1"; src="$PWD"; t="$(mktemp -d)"
git clone -q "$src" "$t/new"; cd "$t/new"
git config user.name ci; git config user.email ci@example.com
git checkout -q -B main
git clone -q "$t/new" "$t/app"                                  # the installed copy
newer() { echo "$1" > "$t/new/NEWS.txt"; git -C "$t/new" add -A; git -C "$t/new" commit -qm "$1"; }
same() { [ "$(git -C "$t/app" rev-parse HEAD)" = "$(git -C "$t/new" rev-parse HEAD)" ]; }
app() { (cd "$t" && PYTHONUTF8=1 PYTHONPATH="$(cd "$t/app" && { pwd -W 2>/dev/null || pwd; })" "$py" -m reelfx.cli "$@"); }

newer 'A new thing'
app update --check | grep 'A new thing'
app update | grep 'A new thing'
same
app update | grep 'up to date'

# the button: it updates, starts again on the same port and answers with a new start time
newer 'One more thing'
app app --no-browser --port 8977 & 
get() { curl -s --max-time 5 http://127.0.0.1:8977/api/update || true; }
wait_for() { for _ in $(seq 60); do if get | grep -q "$1"; then return 0; fi; sleep 1; done; echo "no $1: $(get)"; return 1; }
wait_for '"available": true'
was="$(get | grep -o '"boot": [0-9.]*')"
curl -s -X POST http://127.0.0.1:8977/api/update
for _ in $(seq 60); do now="$(get | grep -o '"boot": [0-9.]*' || true)"; [ -n "$now" ] && [ "$now" != "$was" ] && break; sleep 1; done
[ -n "$now" ] && [ "$now" != "$was" ] || { echo 'the app did not start again'; get; exit 1; }
same
if command -v taskkill >/dev/null; then
  netstat -ano | grep '127.0.0.1:8977 .*LISTENING' | awk '{print $NF}' | sort -u | while read -r p; do taskkill //PID "$p" //F; done || true
else
  kill "$(lsof -tnP -iTCP:8977 -sTCP:LISTEN)" || true
fi
echo 'update works'
