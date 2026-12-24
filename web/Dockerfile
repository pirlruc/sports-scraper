# syntax=docker/dockerfile:1

FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM alpine:3.25@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e AS runtime
RUN apk upgrade --no-cache \
    && apk add --no-cache nginx=1.30.9-r0 \
    && adduser -D -u 10001 app \
    && mkdir -p /rootfs/etc/nginx /rootfs/lib /rootfs/usr/lib /rootfs/usr/sbin /rootfs/var/lib/nginx/logs /rootfs/tmp \
    && touch /rootfs/tmp/.keep /rootfs/var/lib/nginx/logs/.keep \
    && chown -R 10001:10001 /rootfs/var /rootfs/tmp \
    && chmod 1777 /rootfs/tmp \
    && cp /usr/sbin/nginx /rootfs/usr/sbin/nginx \
    && cp -a /lib/ld-musl-*.so.1 /rootfs/lib/ \
    && cp -a /usr/lib/libpcre2-8.so.* /usr/lib/libssl.so.* /usr/lib/libcrypto.so.* /usr/lib/libz.so.* /rootfs/usr/lib/ \
    && cp /etc/nginx/mime.types /rootfs/etc/nginx/mime.types \
    && grep -E '^(root|app):' /etc/passwd > /rootfs/etc/passwd \
    && grep -E '^(root|app):' /etc/group > /rootfs/etc/group

FROM scratch
LABEL org.opencontainers.image.title="sports-scraper-web" \
      org.opencontainers.image.source="https://github.com/pirlruc/sports-scraper" \
      org.opencontainers.image.licenses="GPL-3.0-only"
COPY --from=runtime /rootfs/etc /etc
COPY --from=runtime /rootfs/lib /lib
COPY --from=runtime /rootfs/usr /usr
COPY --from=runtime --chown=10001:10001 /rootfs/var /var
COPY --from=runtime --chown=10001:10001 --chmod=1777 /rootfs/tmp /tmp
COPY nginx.conf security-headers.conf api-headers.conf api-upstream.conf /etc/nginx/
COPY --from=build /src/dist /usr/share/nginx/html
EXPOSE 8080
USER 10001:10001
CMD ["/usr/sbin/nginx", "-e", "stderr", "-g", "daemon off;"]
