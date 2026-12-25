ARG NODE_IMAGE=node:24-alpine@sha256:80f2cfe3778a08189de747e5b7d670968dd9e601092b58715685a91683d8ed70
FROM ${NODE_IMAGE} AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY . .
RUN --network=none NUXT_TELEMETRY_DISABLED=1 node_modules/.bin/nuxt build

FROM ${NODE_IMAGE} AS server
WORKDIR /app
COPY --from=build /src/.output ./.output
ENV PORT=3100 HOST=0.0.0.0
CMD ["node", ".output/server/index.mjs"]

FROM server AS script
COPY migrate.mjs ./

FROM script AS runner
COPY --from=build /src/node_modules/postgres ./node_modules/postgres

FROM runner AS complete
COPY migrations ./migrations
