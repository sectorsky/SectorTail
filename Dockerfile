# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: Production multi-stage Dockerfile for SectorTail (Next.js frontend + FastAPI backend).
# JA: SectorTail 本番環境向けマルチステージ Dockerfile（Next.js フロントエンド + FastAPI バックエンド）。
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Build Next.js frontend production bundle / フロントエンド本番ビルド
# ------------------------------------------------------------------------------
FROM node:25-bookworm-slim AS frontend-builder

WORKDIR /build

COPY data/app-info.json /build/data/app-info.json
COPY pyproject.toml /build/pyproject.toml
COPY frontend/package.json frontend/package-lock.json /build/frontend/
COPY frontend/next.config.js frontend/tsconfig.json frontend/postcss.config.js frontend/eslint.config.mjs frontend/next-env.d.ts /build/frontend/
COPY frontend/scripts /build/frontend/scripts
COPY frontend/public /build/frontend/public
COPY frontend/src /build/frontend/src

WORKDIR /build/frontend
RUN npm ci --no-audit --no-fund \
    && NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production npm run build \
    && npm prune --omit=dev

# ------------------------------------------------------------------------------
# Stage 2: Build Python virtualenv / Python バックエンド依存パッケージビルド
# ------------------------------------------------------------------------------
FROM python:3.12-slim-bookworm AS backend-builder

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       gcc g++ make pkg-config \
       libffi-dev libssl-dev libjpeg62-turbo-dev zlib1g-dev libpng-dev libwebp-dev libfreetype6-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /app/.venv
COPY backend/requirements.txt /tmp/requirements.txt
RUN /app/.venv/bin/pip install --no-cache-dir --upgrade pip \
    && /app/.venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt

# ------------------------------------------------------------------------------
# Stage 3: Eclipse Temurin OpenJDK 21 JRE / プリインストール Java 21 ランタイム
# ------------------------------------------------------------------------------
FROM eclipse-temurin:21-jre-jammy AS java-runtime

# ------------------------------------------------------------------------------
# Stage 4: Minimal non-root production runtime / 軽量非 root 本番ランタイム
# ------------------------------------------------------------------------------
FROM python:3.12-slim-bookworm AS runtime

LABEL org.opencontainers.image.title="SectorTail" \
      org.opencontainers.image.description="Integrated Minecraft Server Management Platform" \
      org.opencontainers.image.licenses="GPL-3.0-or-later" \
      org.opencontainers.image.source="https://github.com/sectorsky/SectorTail"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates curl gosu \
       libfreetype6 libjpeg62-turbo libpng16-16 libstdc++6 libwebp7 \
       p7zip-full tini tzdata zlib1g \
    && rm -rf /var/lib/apt/lists/*

# EN: Copy Node.js 22 runtime binaries from builder stage for Next.js SSR and rewrite proxy.
# JA: Next.js 本番サーバーおよびリライトプロキシ用にビルダーステージから Node.js 22 ランタイムを導入する。
COPY --from=frontend-builder /usr/local/bin/node /usr/local/bin/node
COPY --from=frontend-builder /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -sf /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -sf /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

# EN: Provide OpenJDK 21 baseline while allowing users to download other versions into /app/java_runtimes.
# JA: 既定の OpenJDK 21 ランタイムを備えつつ、追加バージョンは /app/java_runtimes へ動的配置可能にする。
COPY --from=java-runtime /opt/java/openjdk /opt/java/openjdk

# EN: Create dedicated non-root service user sectortail (UID/GID 1000).
# JA: コンテナ内プロセスを実行する専用の非 root ユーザー sectortail (UID/GID 1000) を作成する。
RUN groupadd -g 1000 sectortail \
    && useradd -u 1000 -g sectortail -m -d /app -s /usr/sbin/nologin sectortail

WORKDIR /app

COPY --from=backend-builder /app/.venv /app/.venv

COPY --from=frontend-builder /build/frontend/.next /app/frontend/.next
COPY --from=frontend-builder /build/frontend/node_modules /app/frontend/node_modules
COPY --from=frontend-builder /build/frontend/public /app/frontend/public
COPY --from=frontend-builder /build/frontend/scripts /app/frontend/scripts
COPY --from=frontend-builder /build/frontend/package.json /app/frontend/package.json
COPY --from=frontend-builder /build/frontend/package-lock.json /app/frontend/package-lock.json
COPY --from=frontend-builder /build/frontend/next.config.js /app/frontend/next.config.js
COPY --from=frontend-builder /build/frontend/src/lib/appInfo.generated.json /app/frontend/src/lib/appInfo.generated.json

COPY backend /app/backend
COPY scripts /app/scripts
COPY deploy /app/deploy
COPY .env.example LICENSE NOTICE README.md pyproject.toml rollback.sh recover-admin.sh /app/

# EN: Store immutable defaults separately so empty ./data bind mounts initialize cleanly on startup.
# JA: 空の ./data バインドマウント利用時にも起動時同期できるよう不変同梱データを別途退避保持する。
COPY data/app-info.json /opt/sectortail-defaults/data/app-info.json
COPY data/lang/en_US.json data/lang/ja_JP.json /opt/sectortail-defaults/data/lang/
COPY data/license/node-licenses.json data/license/python-licenses.json /opt/sectortail-defaults/data/license/
COPY data/config/executable_allowlist.default.json /opt/sectortail-defaults/data/config/executable_allowlist.default.json

RUN mkdir -p /app/data/lang /app/data/license /app/data/config \
             /app/servers /app/backups /app/logs/app /app/logs/server /app/java_runtimes \
    && cp -a /opt/sectortail-defaults/data/. /app/data/ \
    && chmod +x /app/deploy/docker-entrypoint.sh /app/rollback.sh /app/recover-admin.sh \
    && chown -R sectortail:sectortail /app /opt/sectortail-defaults

ENV SECTOR_TAIL_CONTAINER=1 \
    SECTOR_TAIL_HOME=/app \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    NEXT_TELEMETRY_DISABLED=1 \
    NODE_ENV=production \
    APP_HOST=0.0.0.0 \
    APP_PORT=11443 \
    FRONTEND_HOST=0.0.0.0 \
    FRONTEND_PORT=3000 \
    JAVA_HOME=/opt/java/openjdk \
    PATH="/app/.venv/bin:/opt/java/openjdk/bin:/usr/local/bin:/usr/bin:/bin" \
    PYTHONPATH="/app:/app/backend"

USER sectortail

EXPOSE 3000 11443

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${APP_PORT:-11443}/api/health" | /app/.venv/bin/python -c "import json,sys; d=json.load(sys.stdin); sys.exit(0 if d.get('status')=='ok' and d.get('ready') is True else 1)"

ENTRYPOINT ["/usr/bin/tini", "--", "/app/deploy/docker-entrypoint.sh"]
CMD ["/app/.venv/bin/python", "-u", "/app/scripts/startup_supervisor.py"]
