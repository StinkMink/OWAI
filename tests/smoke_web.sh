#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
port="${PHP_SMOKE_PORT:-8097}"
tmp="$(mktemp -d)"
pid=""
cleanup() {
  if [ -n "$pid" ]; then
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  fi
  rm -rf "$tmp"
}
trap cleanup EXIT

php -d error_reporting=E_ALL -d display_errors=1 \
  -S "127.0.0.1:$port" -t web >"$tmp/server.log" 2>&1 &
pid=$!

ready=0
for _ in $(seq 1 50); do
  if curl -fsS "http://127.0.0.1:$port/" -o "$tmp/index.html" 2>/dev/null; then
    ready=1
    break
  fi
  sleep 0.1
done
if [ "$ready" -ne 1 ]; then
  echo "Web server did not start" >&2
  cat "$tmp/server.log" >&2
  exit 1
fi

grep -q "Human AI" "$tmp/index.html"
grep -q "Source check (" "$tmp/index.html"

status="$(curl -sS -o "$tmp/build.txt" -D "$tmp/build.headers" -w '%{http_code}' \
  -d 'map=kingsrow&team_size=5' "http://127.0.0.1:$port/build.php")"
test "$status" = "200"
grep -qi '^Content-Disposition: attachment; filename="human_ai_kingsrow_5v5.txt"' "$tmp/build.headers"
grep -qi '^X-Human-AI-Valid: 1' "$tmp/build.headers"
test "$(head -n 1 "$tmp/build.txt")" = "settings"

status="$(curl -sS -o "$tmp/bad.txt" -w '%{http_code}' \
  -d 'map=unknown&team_size=5' "http://127.0.0.1:$port/build.php")"
test "$status" = "400"

if grep -Eiq 'PHP (Notice|Warning|Fatal error|Parse error|Deprecated)|<b>(Notice|Warning|Fatal error|Parse error|Deprecated)' \
    "$tmp/server.log" "$tmp/index.html" "$tmp/build.txt" "$tmp/bad.txt"; then
  echo "PHP error output found" >&2
  cat "$tmp/server.log" >&2
  exit 1
fi

echo "Web smoke check OK"
