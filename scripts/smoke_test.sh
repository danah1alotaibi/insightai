#!/usr/bin/env bash
# Checks a running installation from the outside: sign-up, demo data, forecast, assistant, PDF.
# Usage: scripts/smoke_test.sh http://localhost:5173
# It creates a throwaway account and deletes the demo data again.
set -euo pipefail
base="${1:-http://localhost:5173}/api/v1"
call() { curl -fsSk --max-time 120 "$@"; }
field() { python3 -c "import json,sys; print(json.load(sys.stdin)$1)"; }

curl -fsSk --retry 30 --retry-delay 2 --retry-all-errors "$base/health" > /dev/null
echo "ok  health"
token=$(call "$base/auth/register" -H 'Content-Type: application/json' \
  -d "{\"email\":\"smoke-$(date +%s)-$RANDOM@example.com\",\"full_name\":\"Smoke Test\",\"password\":\"Sm0keTestOnly\"}" \
  | field "['access_token']")
auth="Authorization: Bearer $token"
echo "ok  sign-up"
id=$(call -X POST "$base/datasets/demo" -H "$auth" | field "['id']")
echo "ok  demo data"
call "$base/datasets/$id/forecast?horizon=30" -H "$auth" | field "['status']" | grep -qx ok
echo "ok  forecast"
call "$base/datasets/$id/ask" -H "$auth" -H 'Content-Type: application/json' \
  -d '{"question":"Which products are the most profitable?"}' | grep -q "Oud Perfume"
echo "ok  assistant"
for lang in en ar; do
  call "$base/datasets/$id/report" -H "$auth" -H 'Content-Type: application/json' \
    -d "{\"lang\":\"$lang\"}" -o "/tmp/smoke-$lang.pdf"
  head -c 4 "/tmp/smoke-$lang.pdf" | grep -q "%PDF"
  echo "ok  PDF report ($lang)"
done
call -X DELETE "$base/datasets/$id" -H "$auth"
echo "All checks passed"
