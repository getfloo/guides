#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
tag="floo-guide-env-$$"
trap 'docker image rm "$tag-broken" "$tag-fixed" >/dev/null 2>&1 || true' EXIT
for target in broken fixed; do
  docker build --quiet --target "$target" --build-arg VITE_API_URL=https://example.test/api -t "$tag-$target" .
done
test "$(docker run --rm "$tag-broken" cat bundle.js)" = 'globalThis.apiUrl = "missing";'
test "$(docker run --rm "$tag-fixed" cat bundle.js)" = 'globalThis.apiUrl = "https://example.test/api";'
echo "PASS: missing build argument reproduced; fixed browser asset has the expected URL"
