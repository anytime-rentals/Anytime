# syntax=docker/dockerfile:1

FROM node:20-alpine AS deps
WORKDIR /workspace

COPY package.json package-lock.json tsconfig.base.json ./
COPY apps/web/package.json ./apps/web/package.json
COPY apps/delivery/package.json ./apps/delivery/package.json
COPY apps/admin/package.json ./apps/admin/package.json
COPY packages/api-client/package.json ./packages/api-client/package.json
COPY packages/design-system/package.json ./packages/design-system/package.json
COPY packages/shared-types/package.json ./packages/shared-types/package.json

RUN npm ci

FROM deps AS builder
ARG APP_NAME=web
ARG NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
ARG NEXT_PUBLIC_MAP_TILE_URL=https://tile.openstreetmap.org/{z}/{x}/{y}.png
ARG NEXT_PUBLIC_APP_ENV=production

ENV NEXT_TELEMETRY_DISABLED=1 \
    NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL} \
    NEXT_PUBLIC_MAP_TILE_URL=${NEXT_PUBLIC_MAP_TILE_URL} \
    NEXT_PUBLIC_APP_ENV=${NEXT_PUBLIC_APP_ENV}

COPY packages ./packages
COPY apps/${APP_NAME} ./apps/${APP_NAME}

RUN npm run build --workspace=@anytime/${APP_NAME}

FROM node:20-alpine AS runner
ARG APP_NAME=web
ARG APP_PORT=3000

WORKDIR /app

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=${APP_PORT} \
    APP_SERVER_ENTRY=apps/${APP_NAME}/server.js

RUN addgroup --system --gid 1001 nodejs && \
    adduser --system --uid 1001 --ingroup nodejs nextjs

COPY --from=builder --chown=nextjs:nodejs /workspace/apps/${APP_NAME}/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /workspace/apps/${APP_NAME}/.next/static ./apps/${APP_NAME}/.next/static
COPY --from=builder --chown=nextjs:nodejs /workspace/apps/${APP_NAME}/public ./apps/${APP_NAME}/public

USER nextjs

EXPOSE ${APP_PORT}

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:' + (process.env.PORT || 3000) + '/').then((r) => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"

CMD ["sh", "-c", "exec node \"$APP_SERVER_ENTRY\""]
