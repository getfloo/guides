#!/usr/bin/env bash
set -euo pipefail
root="$(mktemp -d)"
trap 'rm -rf "$root"' EXIT
git -C "$root" init -q original
git -C "$root/original" config user.email 'fixtures@example.test'
git -C "$root/original" config user.name 'Fixture'
printf 'def total(items):\n    return len(items)\n' >"$root/original/app.py"
git -C "$root/original" add app.py
git -C "$root/original" commit -qm fixture
revision="$(git -C "$root/original" rev-parse HEAD)"
git clone -q "$root/original" "$root/worker-one"
printf 'def total(items):\n    return sum(items)\n' >"$root/worker-one/app.py"
git -C "$root/worker-one" diff --binary >"$root/worker.patch"
rm -rf "$root/worker-one"
git clone -q "$root/original" "$root/worker-two"
test "$(git -C "$root/worker-two" rev-parse HEAD)" = "$revision"
git -C "$root/worker-two" apply --check "$root/worker.patch"
git -C "$root/worker-two" apply "$root/worker.patch"
(cd "$root/worker-two"; python3 -c 'from app import total; assert total([2,5]) == 7')
echo 'Fresh checkout applied the saved patch and passed the deterministic task.'
