FROM node:24-alpine@sha256:80f2cfe3778a08189de747e5b7d670968dd9e601092b58715685a91683d8ed70 AS install
WORKDIR /app
COPY pkg /package-fixture
COPY registry.js /registry-fixture.js
RUN npm pack /package-fixture --pack-destination /tmp
# The second mount is only for the simulated registry in this offline test.
RUN --mount=type=secret,id=npmrc,required=true \
    --mount=type=secret,id=registry_fixture,required=true \
    EXPECTED="$(cat /run/secrets/registry_fixture)" node /registry-fixture.js & \
    registry=$!; \
    trap 'kill "$registry" 2>/dev/null || true' EXIT; \
    sleep 1; \
    npm install --ignore-scripts --no-audit --no-fund --fetch-retries=0 \
      --userconfig /run/secrets/npmrc --registry http://127.0.0.1:18765 \
      floo-demo-dep@1.0.0

FROM node:24-alpine@sha256:80f2cfe3778a08189de747e5b7d670968dd9e601092b58715685a91683d8ed70
WORKDIR /app
COPY --from=install /app/node_modules ./node_modules
COPY apps/web/main.cjs .
CMD ["node", "main.cjs"]
