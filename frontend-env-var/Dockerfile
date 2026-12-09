FROM node:24-alpine AS base
WORKDIR /app
COPY build.mjs .

FROM base AS broken
RUN node build.mjs

FROM base AS fixed
ARG VITE_API_URL
ENV VITE_API_URL=$VITE_API_URL
RUN node build.mjs
