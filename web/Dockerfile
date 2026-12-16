# syntax=docker/dockerfile:1

FROM node:26-bookworm-slim@sha256:4a5807762790d6e489c993634938788d597859e636be4c5219f4f3690119ba2f AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.29-alpine@sha256:5616878291a2eed594aee8db4dade5878cf7edcb475e59193904b198d9b830de
LABEL org.opencontainers.image.title="sports-scraper-web" \
      org.opencontainers.image.source="https://github.com/pirlruc/sports-scraper" \
      org.opencontainers.image.licenses="GPL-3.0-only"
COPY nginx.conf /etc/nginx/nginx.conf
COPY --from=build /src/dist /usr/share/nginx/html
EXPOSE 8080
USER nginx
