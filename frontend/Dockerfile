FROM node:22-alpine AS build

WORKDIR /app/frontend

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ .
RUN npm run build

FROM nginx:1.27-alpine

# Rewrite the Podman network DNS gateway at container start (default: 10.89.0.1).
ARG PODMAN_DNS=10.89.0.1
ENV PODMAN_DNS=${PODMAN_DNS}

COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
RUN sed -i "s/resolver 10\.89\.0\.1 /resolver ${PODMAN_DNS} /" /etc/nginx/conf.d/default.conf
COPY --from=build /app/frontend/dist /usr/share/nginx/html

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1/healthz || exit 1

EXPOSE 80
