# syntax=docker/dockerfile:1
# The Next.js web app as a standalone server (next.config.ts, NEXT_OUTPUT=standalone).
# Build: docker build -t jobmatch-web:<tag> --build-arg API_URL=http://api:8000 web
# API_URL is read at build time: the /api rewrite is compiled into the server.

ARG NODE_IMAGE=node:24-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202

FROM ${NODE_IMAGE} AS deps
WORKDIR /app
COPY package.json package-lock.json ./
# Exactly package-lock.json; fails if it doesn't match package.json.
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund

FROM ${NODE_IMAGE} AS build
WORKDIR /app
ARG API_URL=http://api:8000
ENV API_URL=${API_URL} NEXT_OUTPUT=standalone NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

# --- Runtime: node and the traced files only; no npm packages beyond what pages import ---
FROM ${NODE_IMAGE} AS runtime
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
# The server needs only node. npm, corepack and yarn come with the base image; Trivy found
# known vulnerabilities in npm's own bundled packages (tar, promzard), so they are removed.
RUN rm -rf /usr/local/lib/node_modules /opt/yarn-* \
    /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack /usr/local/bin/yarn \
    /usr/local/bin/yarnpkg
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
# The node image's unprivileged user; the files stay root's and read-only.
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["node", "-e", "fetch('http://127.0.0.1:3000/login').then(r => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]
# node, not npm: SIGTERM reaches the server directly, so it shuts down cleanly.
CMD ["node", "server.js"]
