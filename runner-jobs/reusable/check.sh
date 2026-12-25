#!/usr/bin/env bash
# Lint both files as a single local repository. Never dispatch them.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
git init --quiet
mkdir -p .github/workflows
caller=.github/workflows/caller.yml
called=.github/workflows/reusable-check.yml
cp "$src/caller.yml" "$caller"
cp "$src/reusable-check.yml" "$called"
lint() {
  actionlint -shellcheck='' -pyflakes='' -config-file "$src/../actionlint.yaml" "$caller" "$called"
}
reject() {
  if lint >diagnostic.txt 2>&1 || ! grep -Fq "$1" diagnostic.txt; then
    cat diagnostic.txt >&2
    exit 1
  fi
  printf 'Rejected %s\n' "$2"
}
lint
echo "Caller and reusable workflow passed actionlint"
sed '/^    uses:/i\
    runs-on: ubuntu-24.04
' "$src/caller.yml" >"$caller"
reject 'runs-on' 'runs-on beside uses'
sed 's/^      use_floo: /      wrong_input: /' "$src/caller.yml" >"$caller"
reject 'wrong_input' 'unknown input'
sed '/^    with:/,$d' "$src/caller.yml" >"$caller"
reject 'use_floo' 'missing required input'
