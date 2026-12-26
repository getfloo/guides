#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
scratch="$(mktemp -d)"
image="floo-private-npm-fixture:replay-${scratch##*.}"
trap 'docker image rm "$image" >/dev/null 2>&1 || true; rm -rf "$scratch"' EXIT
# Copy only the fixture files to a clean monorepo context. Keep both inputs outside it.
context="$scratch/repo"
mkdir -p "$context/apps/web" "$context/pkg"
cp apps/web/main.cjs "$context/apps/web/"
cp pkg/package.json pkg/index.js "$context/pkg/"
cp registry.js "$context/"
cp Dockerfile "$context/apps/web/"
printf '%s' "fixture-$RANDOM-$RANDOM-$RANDOM" >"$scratch/expected"
printf '//127.0.0.1:18765/:_authToken=%s\n' "$(cat "$scratch/expected")" >"$scratch/npmrc"
printf '//127.0.0.1:18765/:_authToken=wrong-fixture\n' >"$scratch/wrong"

build() {
  DOCKER_BUILDKIT=1 docker build --network none --no-cache --progress=plain \
    --secret "id=registry_fixture,src=$scratch/expected" \
    -f "$context/apps/web/Dockerfile" "$@" "$context"
}

# A cache hit could conceal both failures. Require the intended diagnostic.
if build --target install >"$scratch/missing.log" 2>&1; then exit 1; fi
grep -Eiq 'secret.*npmrc.*not found|secret.*npmrc.*missing' "$scratch/missing.log"
echo "Missing npmrc blocked the install."
if build --target install --secret "id=npmrc,src=$scratch/wrong" >"$scratch/wrong.log" 2>&1; then exit 1; fi
grep -Eiq 'E401|401 Unauthorized' "$scratch/wrong.log"
echo "Wrong credential rejected by loopback registry."
build --secret "id=npmrc,src=$scratch/npmrc" -t "$image" >"$scratch/install.log" 2>&1
test "$(docker run --rm --network none "$image")" = "private synthetic package"
docker image save "$image" -o "$scratch/image.tar"
python3 inspect.py "$scratch/image.tar" "$scratch/npmrc" "$scratch/install.log"
