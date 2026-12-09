#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
name="floo-context-demo-$$"
tmp=$(mktemp)
cleanup() {
  rm -f "$tmp"
  docker image rm "$name" >/dev/null 2>&1 || true
}
trap cleanup EXIT
if docker build --quiet -f apps/web/Dockerfile -t "$name" apps/web >"$tmp" 2>&1; then
  echo "Expected the service-only context to fail" >&2
  exit 1
fi
grep -qE 'packages/shared/message.py|apps/web/main.py' "$tmp" || { cat "$tmp"; exit 1; }
echo "Service-only context: COPY failed"
docker build --quiet -f apps/web/Dockerfile -t "$name" . >/dev/null
actual=$(docker run --rm --network none "$name")
test "$actual" = 'Shared package loaded'
echo "Repository-root context: $actual"
