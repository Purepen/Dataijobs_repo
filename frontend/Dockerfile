# PLAN 12.1: the website. Multi-stage: install + build, then a small runtime with Next's standalone server.
FROM node:24-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# build-time copies of runtime settings that pre-rendered pages read (fly.toml [build.args])
ARG NOINDEX=""
ARG SITE_URL=""
ENV NOINDEX=$NOINDEX SITE_URL=$SITE_URL
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:24-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
USER node
EXPOSE 3000
CMD ["node", "server.js"]
