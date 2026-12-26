# Reverse proxy image: builds the SPA (frontend/) and serves it with nginx, which also
# terminates HTTPS and routes /api and /ws. Built from the repo root:
#   docker build -f infra/proxy/Dockerfile .
FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
COPY frontend/package.json frontend/
RUN npm ci --workspace frontend --include-workspace-root
COPY frontend frontend
RUN npm run build -w frontend

FROM nginx:1.27-alpine
# The official image runs envsubst on templates at start (fills in ${HTTPS_PORT}).
COPY infra/proxy/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/frontend/dist /usr/share/nginx/html
