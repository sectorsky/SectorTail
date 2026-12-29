# System Architecture (`docs/en/architecture.md`)

> **Language / 言語**: **English** | [日本語](../ja/architecture.md)

SectorTail combines a **Next.js 16 App Router + React 19 + TypeScript** frontend with a **FastAPI + async SQLAlchemy 2.x + SQLite (WAL)** backend, managed consistently across Ubuntu, Windows, Docker, and Android Termux.

---

## 1. High-Level Topology

```mermaid
flowchart LR
    Browser["Browser / Serwist PWA"] -->|"Same-Origin HTTP + Default WS (/api/*)"| Frontend["Next.js 16 Frontend (Port 3000)"]
    Frontend -->|"HTTP & WS Rewrite Proxy"| Backend["FastAPI / Uvicorn (Port 11443)"]
    Browser -.->|"Optional Direct WS (NEXT_PUBLIC_WS_URL)"| Backend
    Backend --> SQLite["SQLite WAL (48 Models)"]
    Backend --> MC["Managed Minecraft Processes (16 Types)"]
    Backend --> SFTP["Optional Embedded SFTP (Port 2222 / Loopback Default)"]
    Backend --> Net["UPnP / NAT-PMP / Tunnels (playit, cloudflared, frpc)"]
    Backend --> Storage["10 Backup Storage Adapters"]
```

- **Unified Request Boundary**: Browsers communicate by default with same-origin port `3000` (`FRONTEND_PORT`) for HTTP, console WebSockets, and the shared realtime event bus (`/api/events/ws`) (`getWsBase()` defaults to `window.location.host` unless `NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` is set). [next.config.js](../../frontend/next.config.js) rewrites `/api/*` requests using `NEXT_PUBLIC_API_URL` > `APP_PORT` > `11443` (`http://localhost:<port>`; launchers/supervisor propagate resolved `PORT` into `APP_PORT`), keeping multi-instance deployments isolated and avoiding cross-origin cookie headaches in LAN and reverse-proxy setups.
- **Process Supervision**: Production launchers (`start-ubuntu-prod.sh`, `start-windows-prod.bat`, `start-termux-prod.sh`, `deploy/docker-entrypoint.sh`) and the hardened Ubuntu `systemd` unit ([deploy/sectortail.service](../../deploy/sectortail.service) provisioned via [install-ubuntu-service.sh](../../install-ubuntu-service.sh)) delegate process orchestration to [scripts/startup_supervisor.py](../../scripts/startup_supervisor.py), which enforces `/api/system/health` readiness (while `Dockerfile` `HEALTHCHECK` probes `/api/health`) and coordinates zero-manual restarts after updates (backend exit status `42`).

---

## 2. Repository Directory Layout

```text
SectorTail/
├── backend/
│   ├── core/          # Config SSOT, Argon2/joserfc auth, CSRF middleware, rate limiter, logging
│   ├── routers/       # 51 HTTP/WS router modules (+ sftp_router = 52 routers / 60 mounts)
│   ├── services/      # Business logic (MC lifecycle, Passkeys/SSO, UPnP/tunnels, event bus, backups, SFTP, updater)
│   ├── tests/         # Pytest unit and integration test suite
│   ├── main.py        # FastAPI entrypoint, middleware stack, lifespan worker orchestration
│   ├── models.py      # 48 SQLAlchemy ORM models
│   ├── database.py    # Async SQLite engine, WAL pragmas, idempotent startup migrations
│   └── requirements*.txt
├── frontend/
│   ├── public/images/ # 26 first-party SVGs + 15 PWA PNG icons
│   ├── scripts/       # app-info SSOT sync, next runner, third-party license generator/validator
│   ├── src/
│   │   ├── app/       # 43 App Router pages + @serwist/next service worker source
│   │   ├── components/# Pastel UI components
│   │   ├── contexts/  # AuthContext, I18nContext, SettingsContext, RealtimeContext
│   │   ├── hooks/     # 77 hook/helper modules for domain state
│   │   └── lib/       # Axios CSRF/reauth API client, WebAuthn helper, logger, design/server tokens
│   ├── e2e/           # Playwright E2E smoke suite
│   └── next.config.js # Security headers/CSP, /api rewrite, Serwist PWA, Termux memory cache
├── data/              # app-info.json SSOT, en_US/ja_JP language packs, license JSONs, allowlist defaults
├── deploy/            # Docker entrypoint & hardened single systemd unit template (sectortail.service)
├── docs/              # Bilingual en/ & ja/ guides + design-tokens.json + per-version release records (release/vX.Y.Z/)
├── scripts/           # Environment init, supervisor, CLI rollback, 7 static compliance checkers
└── install-ubuntu-service.sh  # Idempotent Ubuntu dedicated user (sectortail) + systemd installer
```

---

## 3. Backend Runtime & Lifespan Workers

[backend/main.py](../../backend/main.py) builds the ASGI stack in explicit innermost-to-outermost middleware order:
1. `CSRFMiddleware` (validates `X-CSRF-Token` against `st_csrf_token` cookie for cookie-authenticated unsafe requests)
2. `CORSMiddleware` (`CORS_ORIGINS` without wildcards)
3. Security headers middleware (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, CSP, conditional `HSTS`)
4. `ProxyHeadersMiddleware` (normalizes `X-Forwarded-For` / `X-Forwarded-Proto` from `PROXY_TRUSTED_HOSTS`)

During `lifespan` startup, FastAPI initializes the database schema, seeds permissions/roles/admin bootstrap credentials, reconciles orphaned server processes, triggers auto-start servers (`auto_start_servers_on_boot`), and supervises recurring background tasks across cleanly cancelled shutdown boundaries:
- Live telemetry collector, `metrics_downsample.rollup_loop`, and daily `metrics_retention.retention_cleanup_loop`
- Automation (`AutomationService`: `APScheduler` for time triggers, `EventDispatcher` for event triggers)
- Anomaly alert evaluation loop (`alert_service`)
- Temporary permission grant expiry watcher (`grant_expiry_loop`)
- Download & WebSocket single-use ticket cleanup tasks (`download_ticket_service`, `ws_ticket_service`)
- Resumable import session recovery & garbage collector (`import_session_service.gc_loop`). Imports and uploads of the file manager share one transfer (`import_batch_service`, in the browser `frontend/src/lib/upload/`), with the file list and received bytes in one SQLite file per session (`import_state_store`). `file_placement` puts the files of the file manager in place together once all have arrived
- `DiscordService` auto-start coordinator & optional AsyncSSH `SFTPService` daemon
- Queued 3D item icon worker (`ItemIconQueue`)
- `PortMappingManager` (UPnP/NAT-PMP/PCP lease renewal & panel exposure sync), `TunnelManager` (`playit.gg`/`cloudflared`/`frpc` supervised runtime), and `event_bus` clean shutdown

---

## 4. Frontend Runtime & Shared State

- **Routing**: `43` App Router pages under `frontend/src/app/`, including dynamic per-server consoles, files, players, mods/datapacks, backups, automation, SSO callback (`/auth/sso/callback`), global admin panels (`/admin/*` including `/admin/network`), alerts/incidents, analytics, `/security`, and offline fallback (`~offline`).
- **Contexts & Theme State**: `AuthContext` exposes session state (`user.must_change_password`), while `/security` redirect enforcement is carried out across `AppLayout.tsx`, `useLoginAuth.ts`, and `api.ts`; `RealtimeContext` maintains the shared single-connection `WS /api/events/ws` subscription with automatic HTTP polling fallback; `I18nContext` loads dictionaries + `i18nFallbacks.ts`; `SettingsContext` manages global settings & timezone formatting (`formatDateTZ`), while Light/Dark theme state is managed via `localStorage('theme')` + `theme-change` events in `layout.tsx`, `ThemeToggle.tsx`, and `Header.tsx`.
- **HTTP Transport ([frontend/src/lib/api.ts](../../frontend/src/lib/api.ts))**: Axios configured with `withCredentials: true`, automatic `X-CSRF-Token` extraction from cookies on state-changing requests, step-up `X-Reauth-Token` retry modal integration (`withReauth()`), and `@/lib/logger` aggregation to `POST /api/system/client-logs`.
- **Cache & PWA**: `no-store, must-revalidate` enforced on HTML/API responses alongside `@serwist/next` service worker asset precaching in production builds.
