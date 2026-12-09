#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
scratch="$(mktemp -d)"
image="floo-private-npm-fixture:replay-$$"
trap 'docker image rm "$image" >/dev/null 2>&1 || true; rm -rf "$scratch"' EXIT
printf '%s\n' '//127.0.0.1:18765/:_authToken=local-fixture-not-a-live-credential-6b0bf51e' >"$scratch/npmrc"
docker build --network none --secret id=npmrc,src="$scratch/npmrc" -q -t "$image" . >/dev/null
test "$(docker run --rm --network none "$image" node -e 'console.log(require("floo-demo-dep")())')" = "private synthetic package"
docker image save "$image" -o "$scratch/image.tar"
python3 inspect.py "$scratch/image.tar" "$scratch/npmrc"
