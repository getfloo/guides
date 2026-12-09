#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
tag="floo-guide-cron-$$"
trap 'docker image rm "$tag-broken" "$tag-fixed" >/dev/null 2>&1 || true' EXIT
command=$(python3 -c 'import tomllib; print(tomllib.load(open("floo.app.toml", "rb"))["cron"]["daily-report"]["command"])')
for target in broken fixed; do
  docker build --quiet --target "$target" -t "$tag-$target" .
done
if broken=$(docker run --rm --network none "$tag-broken" sh -c "$command" 2>&1); then
  echo "Expected a failed run without the script" >&2
  exit 1
fi
grep -q "can't open file '/app/daily_report.py'" <<< "$broken"
output=$(docker run --rm --network none "$tag-fixed" sh -c "$command && cat /tmp/daily-report.json")
test "$output" = $'{"rows": 2, "total": 25}\n{"rows": 2, "total": 25}'
echo "PASS: missing script fails; configured command writes a report with 2 rows and total 25"
