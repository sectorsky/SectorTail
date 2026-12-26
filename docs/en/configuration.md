# Environment Configuration Reference (`docs/en/configuration.md`)

> **Language / 言語**: **English** | [日本語](../ja/configuration.md)

This reference defines SectorTail's configuration hierarchy, Single Source of Truth (`data/app-info.json`), all `.env` / backend `Settings` variables, frontend environment variables, and automated config linting.

---

## 1. Configuration Principles & Evaluation Precedence

1. **Application Metadata SSOT ([data/app-info.json](../../data/app-info.json))**: Product name (`SectorTail`), version (`0.0.13`), copyright, and license live solely in `data/app-info.json` and sync to frontend artifacts via `node frontend/scripts/sync-app-info.js`. Defining `APP_NAME` or `APP_VERSION` in `.env.example` is prohibited.
2. **Template vs Runtime Separation**: [`.env.example`](../../.env.example) is tracked in Git; setup/startup launchers invoke `scripts/init_env.py` to generate `.env` with a 64-char random `SECRET_KEY` on first run while preserving existing `.env` files untouched.
3. **Precedence Order (Highest Priority First)**:
   1. Process / container environment variables (`export KEY=...`)
   2. Root `.env` file (`_PROJECT_ROOT / ".env"`, loaded regardless of working directory)
   3. Defaults declared in `Settings` ([backend/core/config.py](../../backend/core/config.py))
   4. `data/app-info.json` defaults for identity fields
   *(Selected runtime operational settings stored in `AppSetting`, such as admin log levels, override static settings once configured via UI/API.)*

---

## 2. Backend & Network Settings (`backend/core/config.py` & `.env.example`)

| Variable | Default | Description & Constraints |
|---|---|---|
| `APP_HOST` / `APP_PORT` | `0.0.0.0` / `11443` | FastAPI listen address & port (`1–65535`; read by dev/prod launchers, `systemd`, and Next.js `/api/*` rewrites unless explicit process env `HOST`/`PORT` overrides them) |
| `APP_DEBUG` | `false` | Disables `/api/docs`, `/api/redoc`, `/openapi.json` and rejects weak secrets when `false` |
| `SECRET_KEY` | `.env.example` placeholder / *(auto-generated)* | Cryptographic key for JWT, OAuth/Discord/SMTP/RCON/backup secrets & TOTP (`>= 32` chars, `>= 8` unique chars in prod; `init_env.py` / `docker-entrypoint.sh` auto-generate 64 hex chars; `config.py` fallback placeholder rejected in prod) |
| `PROXY_TRUSTED_HOSTS` | `127.0.0.1,::1` | Comma-separated reverse proxy IPs trusted for `X-Forwarded-For` / `X-Forwarded-Proto` |
| `JWT_ALGORITHM` / `JWT_EXPIRE_MINUTES` | `HS256` / `1440` | JWT algorithm (`HS256`/`HS384`/`HS512`) and TTL (`> 0`) |
| `COOKIE_SECURE_MODE` | `auto` | Auth cookie `Secure` flag (`auto`, `true`, `false`) |
| `HSTS_ENABLED` / `HSTS_MAX_AGE` | `true` / `31536000` | Emit `Strict-Transport-Security` header on HTTPS requests (`HSTS_MAX_AGE >= 0`) |
| `MFA_ISSUER_NAME` / `MFA_PENDING_TOKEN_TTL_MINUTES` / `REAUTH_TOKEN_TTL_MINUTES` | `SectorTail` / `5` / `5` | TOTP issuer label and temporary token TTLs (minutes, `> 0`) |
| `WEBAUTHN_RP_ID` / `WEBAUTHN_RP_NAME` / `WEBAUTHN_ORIGINS` | `""` / `SectorTail` / `""` | Optional Passkeys/WebAuthn RP ID, display name, and comma-separated allowed origins (empty RP ID/origins safely resolve via `AppSetting` or request origin) |
| `ADMIN_RECOVERY_TRIGGER_ENABLED` / `ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES` | `true` / `30` | Enable `<DATA_DIR>/RESET_ADMIN_REQUEST` one-shot startup admin recovery trigger and set temporary recovery password TTL in minutes (`> 0`) |
| `GRANT_EXPIRY_CHECK_INTERVAL_SECONDS` / `GRANT_EXPIRY_NOTIFY_MINUTES` | `60` / `60` | Temporary permission grant expiry polling interval and advance notification window (`> 0`) |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/sector_tail.db` | DB URI (`sqlite:///` & `sqlite+pysqlite:///` normalized to `sqlite+aiosqlite:///`; `.env.example` uses `sqlite:///./data/sector_tail.db`) |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000,http://localhost:11443` | Explicit comma-separated allowed origins (wildcard `*` forbidden; `127.0.0.1:11443` not included by default) |
| `SFTP_ENABLED` / `SFTP_HOST` / `SFTP_PORT` | `false` / `127.0.0.1` / `2222` | Embedded AsyncSSH SFTP server enable toggle, bind host, and port (`1–65535`) |
| `SERVERS_DIR` / `BACKUP_DIR` / `JAVA_DIR` / `DATA_DIR` | `./servers`, `./backups`, `./java_runtimes`, `./data` | Persistent storage roots |
| `SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS` / `SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS` / `SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS` | `30` / `60` / `900` | Server JAR/Bedrock/installer HTTP connect timeout, stalled read timeout, and total download/setup ceiling (all `> 0` seconds) |
| `BACKUP_MAX_COUNT` / `BACKUP_ALLOWED_LOCAL_ROOTS` / `BACKUP_ALLOW_PRIVATE_NETWORK` / `BACKUP_COMMAND_HOOK_TIMEOUT_SECONDS` | `10` / `""` / `false` / `300` | Retention cap (`> 0`), extra permitted local backup roots, RFC1918/ULA LAN opt-in (loopback/metadata always blocked), hook timeout (`1–3600`) |
| `METRICS_INTERVAL_SECONDS` / `METRICS_RETENTION_DAYS` | `10` / `30` | Live sampling interval (`> 0`) & retention config value (`> 0`; note raw DB cleanup uses `AppSetting["metrics_retention_days_default"]`, default `30`) |
| `metrics_player_probe_mode` *(AppSetting)* | `auto` | Admin UI monitoring mode: `auto` (SLP/RakNet + log tracking, 5m-cooldown drift sync), `log_only` (zero Ping/list), or `console_list` (legacy `list` on supported game servers only) |
| `metrics_console_probe_interval_seconds` *(AppSetting)* | `60` | Admin UI minimum interval (`10–3600`s) between stdin TPS/MSPT commands when RCON is disabled |
| `LOG_LEVEL` / `LOG_DIR` / `LOG_RETENTION_DAYS` / `LOG_MAX_BYTES` | `INFO` / `logs` / `14` / `10485760` | Level name/numeric (`DEBUG`..`CRITICAL`, `FATAL`->`CRITICAL`, `WARN`->`WARNING`, `10–50`), root log dir, retention days (`>= 0`), rotation bytes (`>= 0`) |
| `IMPORT_CHUNK_SIZE_BYTES` / `IMPORT_FOLDER_PARALLEL` / `IMPORT_MAX_SESSIONS` | `8388608` / `3` / `3` | Largest upload request in bytes (`> 0`), parallel requests while sending a folder (`> 0`; the browser uses at most 4), session target setting (`> 0`; note: `IMPORT_MAX_SESSIONS` is not runtime-enforced) |
| `IMPORT_MAX_EXTRACT_BYTES` / `IMPORT_MAX_COMPRESSION_RATIO` / `IMPORT_MAX_ENTRIES` | `214748364800` / `100` / `200000` | Decompression byte cap (`> 0`, 200 GiB), max ratio (`> 0`), max archive entries (`> 0`) |
| `IMPORT_DECLARE_TOLERANCE_PERCENT` / `IMPORT_INTERRUPT_MINUTES` / `IMPORT_COMPLETED_RETENTION_DAYS` | `110` / `30` / `7` | Declared-size tolerance % (`> 0`), interrupted session threshold (`> 0`), completed session retention (`> 0`) |
| `IMPORT_GC_INTERVAL_SECONDS` / `IMPORT_PORT_SCAN_LIMIT` / `IMPORT_UPLOAD_RATE_LIMIT_BYTES` | `60` / `200` / `0` | Import GC interval (`> 0`), port scan limit (`> 0`), upload rate limit bytes/s (`>= 0`; note: config knob not rate-throttled) |
| `GITHUB_REPO` / `GITHUB_API_BASE_URL` / `GITHUB_TOKEN` / `UPDATE_CHECK_CACHE_TTL` / `UPDATE_MAX_ZIP_SIZE_MB` | `sectorsky/SectorTail`, `https://api.github.com`, `""`, `7200`, `250` | Upstream release source, optional API token, cache TTL (`>= 0`), manual ZIP cap MB (`>= 1`) |
| `SECTOR_TAIL_CONTAINER` | `false` (`1` in Docker) | Blocks in-place ZIP updates with HTTP `409` inside OCI containers (also auto-detects `/.dockerenv`) |
| `DISCORD_BOT_TOKEN` / `DISCORD_GUILD_ID` / `CURSEFORGE_API_KEY` | `""` | Optional startup Discord bot fallback and CurseForge search API key |
| `SSL_CERTFILE` / `SSL_KEYFILE` | `""` | Optional TLS certificate & key paths when terminating TLS directly |

---

## 3. Frontend, Launcher & Container Environment Variables

| Variable | Reference | Default | Description |
|---|---|---|---|
| `FRONTEND_HOST` / `FRONTEND_PORT` | `run-next.js` / launchers | `0.0.0.0` / `3000` | Next.js web server listen host & port |
| `NEXT_ALLOWED_ORIGINS` | `next.config.js` | `localhost,127.0.0.1` | Comma-separated dev allowed origins (implicitly adds RFC1918 LAN wildcards & `CORS_ORIGINS` hostnames) |
| `NEXT_PUBLIC_LOG_LEVEL` | `@/lib/logger` | `INFO` | Browser log level (`ERROR`/`FATAL` report to `/api/system/client-logs`) |
| `NEXT_PUBLIC_API_URL` | `next.config.js` / `api.ts` | `""` (proxied `/api` -> `http://localhost:<APP_PORT\|11443>`) | Optional explicit origin for split-host deployments (no `/api` suffix) |
| `NEXT_PUBLIC_WS_URL` | `api.ts` / console / `RealtimeContext` | `""` (same-origin WS) | Optional explicit WebSocket origin for console & `/api/events/ws` overriding same-origin default |

### Container & Launcher Operational Variables

| Variable | Reference | Default | Description |
|---|---|---|---|
| `PUID` / `PGID` | `docker-compose.yml` / `docker-entrypoint.sh` | `1000` / `1000` | Host volume UID/GID remapping when container starts as `root` (`user: "0:0"`) before `gosu sectortail` |
| `TZ` | `docker-compose.yml` | `UTC` | Container timezone configuration |
| `SECTOR_TAIL_HOME` | `backend/core/config.py` | `""` | Optional explicit root override for runtime path discovery |
| `HOST` / `PORT` | `startup_supervisor.py` / launchers | *(unset)* (`APP_HOST` / `APP_PORT` default) | Optional process-level uvicorn host/port override taking precedence over `.env` `APP_HOST`/`APP_PORT` when explicitly set by caller |
| `SECTOR_TAIL_NEXT_LOG_FILE` / `SECTOR_TAIL_NEXT_LOG_REDIRECTED` | `frontend/scripts/run-next.js` | internal | Runtime log file coordination flags managed by the Next.js launcher wrapper |

> [!CAUTION]
> Variables prefixed with `NEXT_PUBLIC_` are embedded in plain text into the client JavaScript bundle. Never place `SECRET_KEY`, API tokens, passwords, or private keys into `NEXT_PUBLIC_*` variables.

---

## 4. Automated Config Verification (`scripts/check_config.py`)

Run [scripts/check_config.py](../../scripts/check_config.py) to verify every setting defined in `backend/core/config.py` matches `.env.example`, no secret names leak into `NEXT_PUBLIC_*`, and SSOT keys stay clean:

```bash
python3 scripts/check_config.py
```

---

## 5. External Metadata, Support & Contributors JSON Files

Three UTF-8 JSON files under `data/` can be edited directly without rebuilding the frontend (the backend serves them via `mtime`-cached read-only endpoints):

| File | Endpoint / UI | Purpose |
|---|---|---|
| [`data/app-info.json`](../../data/app-info.json) | `/api/licenses/summary` (`AboutAppModal`) | Application identity, version, copyright, license, and bilingual `legal` (`disclaimer` / `trademarks`). Run `node frontend/scripts/sync-app-info.js` after editing to keep build-time manifests in sync. |
| [`data/support.json`](../../data/support.json) | `/api/community/support` (`/support`) | Bilingual support page copy, sponsorship `channels` (`name`, `description`, `url`, `badge`, `primary`), `usage_items`, and `recognition_note`. |
| [`data/contributors.json`](../../data/contributors.json) | `/api/community/contributors` (`/contributors`) | Bilingual page header, `privacy_note`, and editable `contributors` array (`name`, optional `avatar`, optional `url`, `categories`: `["sponsor"]` / `["issue"]`, optional `note`). |

Example entry inside `data/contributors.json`:

```json
{
  "name": "ExampleHandle",
  "avatar": "https://github.com/example.png",
  "url": "https://github.com/example",
  "categories": ["sponsor", "issue"],
  "note": {
    "ja": "スポンサー支援・機能提案",
    "en": "Sponsor and feature suggestion"
  }
}
```

Omitting `avatar` (or providing an unreachable image URL) automatically falls back to a pastel initial badge without affecting card alignment. Only `http://`, `https://`, and local `/images/...` avatar paths are rendered.
