FROM node:22-alpine AS install
WORKDIR /app
COPY pkg /package-fixture
COPY registry.js /registry-fixture.js
RUN npm pack /package-fixture --pack-destination /tmp
RUN --mount=type=secret,id=npmrc,required=true \
    EXPECTED="$(sed -n 's/.*=//p' /run/secrets/npmrc)" node /registry-fixture.js & \
    registry=$!; \
    trap 'kill "$registry" 2>/dev/null || true' EXIT; \
    sleep 1; \
    npm install --ignore-scripts --no-audit --no-fund --fetch-retries=0 \
      --userconfig /run/secrets/npmrc --registry http://127.0.0.1:18765 \
      floo-demo-dep@1.0.0
FROM node:22-alpine
WORKDIR /app
COPY --from=install /app/node_modules ./node_modules
