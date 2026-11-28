# REST API & WebSocket Protocol (`docs/en/api-and-websocket.md`)

> **Language / 言語**: **English** | [日本語](../ja/api-and-websocket.md)

SectorTail exposes REST APIs and real-time console WebSockets via FastAPI across **42 router modules** (`41` files under `backend/routers/` plus `sftp_router` from `backend/services/sftp_service.py`, registered across **44 `include_router` mounts** in [backend/main.py](../../backend/main.py)).

---

## 1. Router Mount Inventory (44 Mounts)

| Domain | Prefix(es) | Router Modules |
|---|---|---|
| **Auth, Users & Security** | `/api/auth`, `/api/users`, `/api/security` | `auth`, `users_me`, `users`, `security` |
| **RBAC, Groups & Delegation** | `/api/roles`, `/api/groups`, `/api/delegation`, `/api/server-scope` | `roles`, `groups`, `delegation`, `server_scope` |
| **Servers, Mods & Worlds** | `/api/servers` | `servers`, `server_tags`, `server_mods`, `server_mods_search`, `server_mods_updates`, `player_item_icons` |
| **Console, Files, Transfer & SFTP** | `/api/console`, `/api/files`, `/api/transfer`, `/api/sftp`, `/api/assets`, `/api/java` | `console`, `files`, `transfer`, `sftp_service.sftp_router`, `item_assets`, `java` |
| **Backups & Import** | `/api/backup`, `/api/v1/import` | `backup`, `import_sessions`, `import_local` |
| **Players & Discord** | `/api/players`, `/api/discord`, `/api/servers` | `players`, `discord_bot`, `discord_credentials` (2 mounts) |
| **Scheduler, Metrics, Reports & Alerts** | `/api/scheduler`, `/api/metrics`, `/api/metrics/views`, `/api/reports`, `/api/alerts` | `scheduler`, `metrics`, `metrics_admin`, `metrics_export`, `metrics_views`, `reports` (2 mounts), `alerts` |
| **System, Logs, Audit & Meta** | `/api/health`, `/api/dashboard`, `/api/notifications`, `/api/settings`, `/api/system`, `/api/tasks`, `/api/audit`, `/api/admin/logs`, `/api/i18n`, `/api/licenses` | `main.py` (`/api/health`), `dashboard`, `notifications`, `settings`, `system`, `tasks`, `audit`, `admin_logs`, `i18n`, `licenses` |

---

## 2. Authentication, CSRF & Step-Up Re-Authentication

SectorTail supports dual-mode authentication (`HttpOnly` cookies for browsers and `Authorization: Bearer <jwt>` for non-browser CLI/automation clients):

- **Browser Cookie + Double-Submit CSRF**:
  - `POST /api/auth/login` (`OAuth2PasswordRequestForm` form-encoded; `/api/auth/mfa/verify` and `/api/auth/mfa/bootstrap` for TOTP/setup) sets `st_access_token` (`HttpOnly`, `SameSite=Lax`, conditional `Secure`) and JS-readable `st_csrf_token`.
  - Every state-changing request (`POST`, `PUT`, `PATCH`, `DELETE`) authenticated via cookies (except CSRF-exempt login/auth/error-log endpoints) requires a matching `X-CSRF-Token` header checked with constant-time comparison (`CSRFMiddleware`), plus Origin/Referer checks against trusted hosts and `CORS_ORIGINS`.
- **Mandatory Initial Rotation Gate**: Accounts with `must_change_password=true` (created on bootstrap) are blocked from general management APIs until password change completes (`POST /api/users/me/password`, `/api/auth/me`, and `/api/auth/logout` remain accessible).
- **Step-Up Re-Authentication (`X-Reauth-Token`)**: High-privilege endpoints (`POST/DELETE /api/settings/oauth-clients`, `POST /api/system/update/{apply,apply-zip,rollback}`, `DELETE /api/servers/{id}`, `POST /api/servers/{id}/{rcon/regenerate,force-kill}`, `DELETE /api/users/{id}`, `POST /api/users/{id}/mfa/force-reset`, backup profile command hooks, alert incident `execute`/`approve`, and `POST /api/security/sessions/revoke-all`) issue short-lived tokens (`REAUTH_TOKEN_TTL_MINUTES=5`) via `POST /api/security/reauth` and verify `X-Reauth-Token` on retry. *(Self-service `POST /api/security/mfa/disable` verifies password + TOTP code directly in the request body instead of `X-Reauth-Token`.)*

---

## 3. Single-Use WebSocket Console Protocol

Console streaming authenticates securely without placing persistent JWTs inside query strings or cookies alone:

1. **Ticket Issuance**: Authenticated browser client calls `POST /api/console/{server_id}/ws-ticket` (enforcing `server.console.read` / server-scope authorization) and receives a short-lived single-use ticket (`ws_ticket_service`, 30s TTL).
2. **WebSocket Handshake & Wire Messages**: Browser opens `WS /api/console/{server_id}/ws?ticket=<ticket>`. The backend consumes the ticket once, validates `Origin` (`is_allowed_origin`), streams JSON frames (`{"type": "history", "messages": [...]}` -> `{"type": "log", "message": "..."}` / `{"type": "server_stopped"}`), and accepts client `{"type": "command", "command": "..."}` only when `server.console.write` is granted (returning `{"type": "error", ...}` otherwise). Close codes use `4001` (invalid auth/ticket), `4003` (disallowed origin / missing `server.console.read` / `must_change_password`), and `4004` (server not running).
3. **Graceful Polling Fallback**: When a network intermediary drops WebSocket upgrades (common on misconfigured reverse proxies), the UI automatically falls back to `GET /api/console/{server_id}/logs` polling and posts commands via `POST /api/console/{server_id}/command`.

No other WebSocket channels exist in `v0.0.1`.

---

## 4. Rate Limiting, `i18n:` Errors & OpenAPI Visibility

- **Rate Limits**: `slowapi` enforces tight limits on login/MFA verification, password changes (`/api/users/me/password`), `/api/security/*` MFA/reauth routes, file download tickets, `/api/admin/logs/*`, metrics export (`/api/metrics/{server_id}/export`), and client error log ingestion (`/api/system/client-logs`), returning HTTP `429` when exceeded (`RateLimitExceeded`).
- **Translatable Error Keys**: Validation and operational errors frequently return `detail` values prefixed with `i18n:` (e.g., `i18n:update.container.blocked_error`) alongside optional parameter payloads for clean client localization.
- **OpenAPI Surface**: When `APP_DEBUG=false` (production default), `/api/docs`, `/api/redoc`, and `/openapi.json` return `404`. Enable `APP_DEBUG=true` only in isolated development environments.
