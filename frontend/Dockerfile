FROM node:24-bookworm-slim AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json pnpm-lock.yaml ./
RUN npm install -g pnpm@10.34.10 \
    && pnpm install --frozen-lockfile --store-dir /tmp/pnpm-store \
    && rm -rf /tmp/pnpm-store /root/.npm
COPY next.config.mjs postcss.config.mjs tsconfig.json next-env.d.ts ./
COPY public public
COPY src src
RUN KOTOBA_STATIC=1 pnpm build && chmod -R a+rX out && rm -rf .next

FROM caddy:2
COPY --from=build /app/out /srv
USER nobody
CMD ["caddy", "file-server", "--root", "/srv", "--listen", ":3000"]
