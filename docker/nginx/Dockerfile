FROM node:24-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=web /web/dist /srv/enersight
COPY docker/nginx/enersight.conf /etc/nginx/conf.d/default.conf
COPY docker/nginx/start-proxy.sh /opt/enersight/start-proxy.sh
