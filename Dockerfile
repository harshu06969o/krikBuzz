FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS manifests
WORKDIR /app
COPY package.json package-lock.json ./
COPY apps/api/package.json apps/api/
COPY apps/worker/package.json apps/worker/
COPY apps/web/package.json apps/web/
COPY packages/contracts/package.json packages/contracts/
COPY packages/db/package.json packages/db/
COPY packages/domain/package.json packages/domain/

FROM manifests AS checks
RUN npm ci --no-fund --no-audit
COPY . .
CMD ["npm","run","check"]

FROM checks AS build
RUN npm run build

FROM manifests AS production
RUN npm ci --omit=dev --no-fund --no-audit

FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=production /app ./
COPY --from=build /app/dist ./dist
COPY --from=build /app/apps/web/dist ./apps/web/dist
COPY --from=build /app/packages/db/migrations ./packages/db/migrations
USER node
EXPOSE 3000
CMD ["node","dist/apps/api/src/main.js"]
