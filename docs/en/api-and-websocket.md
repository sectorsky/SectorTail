# REST API & WebSocket Protocol (`docs/en/api-and-websocket.md`)

> **Language / 言語**: **English** | [日本語](../ja/api-and-websocket.md)

SectorTail exposes REST APIs and real-time WebSockets (server consoles and application-wide event bus) via FastAPI across **52 router modules** (`51` files under `backend/routers/` plus `sftp_router` from `backend/services/sftp_service.py`, registered across **60 `include_router` mounts** in [backend/main.py](../../backend/main.py)).

---

## 1. Router Mount Inventory (60 Mounts)

| Domain | Prefix(es) | Router Modules |
|---|---|---|
| **Auth, Passkeys, SSO & Security** | `/api/auth`, `/api/auth/passkeys`, `/api/auth/sso`, `/api/users`, `/api/security`, `/api/security/passkeys`, `/api/security/webauthn`, `/api/security/sso`, `/api/admin/sso` | `auth`, `passkeys` (3 mounts), `sso` (3 mounts), `users_me`, `users`, `security` |
| **RBAC, Groups & Delegation** | `/api/roles`, `/api/groups`, `/api/delegation`, `/api/server-scope` | `roles`, `groups`, `delegation`, `server_scope` |
| **Servers, Mods, Datapacks & Worlds** | `/api/servers`, `/api/server-groups` | `servers`, `server_groups`, `server_tags`, `server_mods`, `server_mods_search`, `server_mods_updates`, `datapacks`, `world_resets`, `player_item_icons` |
| **Network, UPnP & Tunneling** | `/api/network`, `/api/servers` | `network` (`network_router` + `server_network_router`) |
| **Console, Events, Files, Transfer & SFTP** | `/api/console`, `/api/events`, `/api/files`, `/api/transfer`, `/api/sftp`, `/api/assets`, `/api/java` | `console`, `events`, `files`, `file_uploads`, `transfer`, `sftp_service.sftp_router`, `item_assets`, `java` |
| **Backups & Import** | `/api/backup`, `/api/v1/import` | `backup`, `import_sessions`, `import_local` |
| **Players & Discord** | `/api/players`, `/api/discord`, `/api/servers` | `players`, `discord_bot`, `discord_credentials` (2 mounts; CRUD + `POST .../credentials/{credential_id}/test`), `discord_templates` (2 mounts; `/placeholders` + global/server `/templates` CRUD) |
| **Automation, Metrics, Reports & Alerts** | `/api/automations`, `/api/metrics`, `/api/metrics/views`, `/api/reports`, `/api/alerts` | `automations` (includes `POST .../run-now` `bypass_conditions`), `metrics`, `metrics_admin`, `metrics_export`, `metrics_views`, `reports` (2 mounts), `alerts` |
| **System, Logs, Audit & Meta** | `/api/health`, `/api/dashboard`, `/api/notifications`, `/api/settings`, `/api/system`, `/api/tasks`, `/api/audit`, `/api/admin/logs`, `/api/i18n`, `/api/licenses`, `/api/community` | `main.py` (`/api/health`), `dashboard`, `notifications`, `settings`, `system`, `tasks`, `audit`, `admin_logs`, `i18n`, `licenses`, `community` |

**Server group API (`server_groups`)**: `GET /api/server-groups` lists the groups with at least one visible server. `POST /api/server-groups` and `PUT /api/server-groups/{id}` take `name`, `server_ids` in starting order, and `ready_timeout_seconds` (30–3600); `PUT` also needs the current `revision` and answers `409` when someone else has changed the group. `DELETE /api/server-groups/{id}` removes the group and keeps its servers. Every change needs `server.update` on each server of the group before and after it, and on each server of a group that a server is taken from. `POST /api/server-groups/{id}/{start|stop|restart}` begins an operation in the background and answers `202`; `/resume` starts the servers a failed or cancelled start left out, and `/cancel` ends it before the next server. Servers without `server.lifecycle.{start,stop,restart}` are left out. `run` in the group carries the progress, limited to visible servers. Starting or stopping a server that another operation has answers `409`. `automations` in the answer to `GET` counts the automations of the group (`null` when they may not be read). Because `DELETE` removes them too, it takes the confirmed number as `?automations=N` and answers `409` when the real number differs. Adding a server to a group with automations also needs `server.automation.write` on that server and the permissions of the actions in use. The list, creation, import, `/executions`, and `/confirmations` of `/api/automations` accept `group_id` instead of `server_id`.

**Import upload API (`import_sessions`, `server.create` permission)**:

- Create a session with `POST /api/v1/import/sessions`, passing `import_type="folder"`, `folder_name`, `total_files`, and `total_bytes`. For an archive, pass `import_type="archive"`, `file_name`, and `total_bytes`. A name that is taken gets a number.
- `POST /api/v1/import/sessions/{id}/files` registers up to 2,000 files at a time. The body has `scan` (any ID for this list), `files` (an array of `[path, size, modification time in seconds]`), `empty_dirs`, and `final`. The answer's `files` returns `[file ID, received bytes]` in the same order. Registering again with a new `scan` resumes the upload: files with the same size and time keep what was received. An archive is registered as a list of one file; another size answers `409` (`IMPORT_SOURCE_CHANGED`) and keeps what was received.
- The body of `PUT /api/v1/import/sessions/{id}/batch` is a 4-byte big-endian header length, a JSON header `[[file ID, offset, length], ...]`, and the data in the same order, up to 500 parts and `IMPORT_CHUNK_SIZE_BYTES`. Sending the same content again is harmless. An offset beyond the received bytes answers `409` (`IMPORT_CHUNK_ORDER`, `params.expected`), and too little free space answers `507`. Files that this system cannot store are listed in `failed`.
- `POST /api/v1/import/sessions/{id}/skip` leaves out files that were not received (`file_ids`).
- `PUT /api/v1/import/sessions/{id}/compare` takes samples of files in the format of `batch` and returns the IDs of files that differ from what was received in `differing`. Use it before continuing an upload. With `?discard=true`, differing files are received from the start again.
- `GET /api/v1/import/sessions/{id}` returns only counts and sizes, not the list. If `config.attention` is present, the import has stopped with everything received still there. Choose `jar_file` or `target_server_name` with `PATCH`, or remove the cause, then `commit` again. `kept` tells how much is stored and when it will be deleted.
- Leave `mc_version` and `java_version` empty or out to use the values detected from the files.
- The earlier way, sending a `manifest` or an archive in order with `PUT .../chunks`, still works.

**File upload API (`file_uploads`, `server.file.write` permission)**:

- Create an upload with `POST /api/files/{server_id}/uploads`, passing `path` (the destination folder), `total_files`, and `total_bytes`. `GET` lists your unfinished uploads.
- Then use `POST .../files`, `PUT .../batch`, `PUT .../compare`, and `POST .../skip` below `/api/files/{server_id}/uploads/{id}` in the same format as the import. The files are placed as soon as everything has arrived. `upload.status` in the answer is `completed` once they are in place, and `processing` until then.
- If names are taken or files cannot be sent, the answer to the last page of the list has `review` with the numbers and up to 100 names. Continue with `POST .../conflicts` and a `policy` (`overwrite`, `skip`, or `keep_both`). `left_out` in its answer holds the IDs of files that need not be sent.
- If `upload.attention` is present, the files wait to be placed and everything received is kept. `POST .../place` tries again. For `UPLOAD_SERVER_RUNNING` (worlds of a running server would be replaced), pass `mode` as `stop` (needs `server.lifecycle.stop`) or `now`. For `UPLOAD_CONFLICT` (a file with the same name appeared while sending), use `POST .../conflicts`.
- `DELETE` cancels the upload and leaves the destination unchanged.
- `POST /api/files/{server_id}/upload` is the earlier way to send one file in one request (up to 2 GiB). A failure leaves the present file unchanged.

**Crash analysis API (`servers`)**:

- `GET /api/servers/{server_id}/crashes?limit=10`: Crash history and block state (`server.console.read`).
- `GET /api/servers/{server_id}/logs/analysis?log_id=...`: Analysis of the given log (`server.console.read`).
- `POST /api/servers/{server_id}/crash-guard/reset`: Removes the block without starting the server (`server.lifecycle.start`).
- `crash_guard_state` in server responses is `closed` (normal), `half_open` (checking stability after a manual start), or `open` (blocked).

**World reset API (`world_resets`)**:

- `GET /api/servers/{server_id}/world/reset-targets`: Dimensions and additional worlds an automated reset can select (`server.settings.read`).
- `GET /api/servers/{server_id}/world/reset-jobs`: The reserved or running reset, upcoming ones, and recent results (`server.settings.read`; upcoming resets also need `server.automation.read`).
- `DELETE /api/servers/{server_id}?delete_files=true`: Removes the registration and answers with `{"removing_files": true}`, while the folder is deleted in the background. The result is reported as a notification, and a deletion cut off by a restart goes on afterwards.
- `DELETE /api/servers/{server_id}/world/reset-jobs/active`: Cancels the reservation (`server.settings.write`). Returns `409` while a reset is running and `404` without a reservation.
- `start` and `restart` on a server with a reservation return `{"background": true}` and continue with the reset and the launch. The result is reported as a notification. The answer is the same when only connections of a stopped server are left on a port; the launch then follows once the port is free, and only a failure is reported. A port that another app uses answers `409`.
- Creating, updating, duplicating, importing, enabling, running, and approving an automation that contains `world_reset` requires `X-Reauth-Token`. Running it returns `{"status": "queued"}`.

**Values for display**:

- `online_players` in `GET /api/servers`: Players on a running server, taken from the values already collected. It is `null` when unknown or without `server.lifecycle.read`.
- `backup_running` in `GET /api/servers/{server_id}/status`: `true` while a backup is in progress (`server.lifecycle.read`).

**Backups (`/api/backup/{server_id}`)**:

- Restore, preview, download, and delete accept `backup_id` instead of `path`; `backup_id` wins if both are given. For a backup that exists only elsewhere, `path` is where the file would be locally, and there is no file.
- `local_state` in `GET .../list`: `kept` (there is a local file), `none` (only elsewhere), or `held` (kept for now because it could not be sent).
- `POST .../restore-plan`: How a restore would work (`normal`, `direct`, or `impossible`), with the space needed and available. A `direct` restore needs `direct: true` in `options`.
- `POST .../fetch` and `POST .../fetch-state`: Bring a file from elsewhere into a temporary local file, and report the progress.
- `POST .../held/{backup_id}/resend` and `DELETE .../held/{backup_id}`: Send a held backup again, or discard it.
- `GET .../connections` and `DELETE .../connections/{connection_id}`: List and delete kept connection details. Secrets are never returned.
- `DELETE .../restore-state`: Clear the mark of a restore that was cut short, so the server can start.
- `GET /api/dashboard/overview?widgets=...&digest_since=...`: Includes `away_digest` (events since the given time, up to seven days back, or the last 24 hours by default) and `next_steps` (suggested next actions). Figures the user may not read are `null` or left out.

---

## 2. Authentication, CSRF & Step-Up Re-Authentication

SectorTail supports dual-mode authentication (`HttpOnly` cookies for browsers and `Authorization: Bearer <jwt>` for non-browser CLI/automation clients):

- **Browser Cookie + Double-Submit CSRF**:
  - `POST /api/auth/login` (`OAuth2PasswordRequestForm` form-encoded; `/api/auth/mfa/verify`, `/api/auth/mfa/bootstrap`, `/api/auth/passkeys/{login,mfa}/*`, and `/api/auth/sso/{slug}/authorize` + `/api/auth/sso/exchange`) sets `st_access_token` (`HttpOnly`, `SameSite=Lax`, conditional `Secure`) and JS-readable `st_csrf_token`.
  - Every state-changing request (`POST`, `PUT`, `PATCH`, `DELETE`) authenticated via cookies (except CSRF-exempt login/auth/error-log endpoints) requires a matching `X-CSRF-Token` header checked with constant-time comparison (`CSRFMiddleware`), plus Origin/Referer checks against trusted hosts and `CORS_ORIGINS`.
- **Display Preferences**: `/api/auth/me` returns `ui_preferences`, and `PATCH /api/users/me/ui-preferences` updates any of `advanced_open`, `dismissed_guides`, and `home_seen_at`. They are stored with the account, so every device shares them.
- **Mandatory Initial Rotation Gate**: Accounts with `must_change_password=true` (created on bootstrap) are blocked from general management APIs until password change completes (`POST /api/users/me/password`, `/api/auth/me`, and `/api/auth/logout` remain accessible).
- **Settings Shared with `.env` (`/api/settings/runtime`)**: `GET` (`menu.settings.read`) lists each setting with its effective `value`, the `initial` value, `initial_from_env`, `changed`, `protected`, and its range. Secrets are masked. `PATCH` (`menu.settings.write`) takes `{"values": {"BACKUP_MAX_COUNT": 20}, "reset": ["METRICS_INTERVAL_SECONDS"]}`, checks everything before saving anything, and applies it at once. An unknown or `.env`-only name and a value out of range answer `400`. `GET /api/settings/env` lists the `.env`-only settings with the reason and withholds most values.
- **Step-Up Re-Authentication (`X-Reauth-Token`)**: High-privilege endpoints (`POST/DELETE /api/settings/oauth-clients`, `PATCH /api/settings/runtime` when it touches a protected setting, `POST/PUT/DELETE /api/admin/sso/providers*`, `POST /api/network/binaries/{provider}/install`, `POST/PUT/DELETE /api/network/tunnels*`, `POST /api/system/update/{apply,apply-zip,rollback}`, `DELETE /api/servers/{id}`, `POST /api/servers/{id}/{rcon/regenerate,force-kill}`, `DELETE /api/users/{id}`, `POST /api/users/{id}/mfa/force-reset`, backup profile command hooks, alert incident `execute`/`approve`, and `POST /api/security/sessions/revoke-all`) issue short-lived tokens (`REAUTH_TOKEN_TTL_MINUTES=5`) via `POST /api/security/reauth` or `POST /api/security/passkeys/reauth/verify` and verify `X-Reauth-Token` on retry. *(Self-service `POST /api/security/mfa/disable` verifies password + TOTP code directly in the request body instead of `X-Reauth-Token`.)*

---

## 3. Single-Use WebSocket Console & Shared Event Bus Protocols

Both live console streaming and application-wide realtime updates authenticate via single-use 30-second tickets (`ws_ticket_service`) without exposing persistent JWTs in URL query strings:

1. **Live Server Console (`WS /api/console/{server_id}/ws?ticket=<ticket>`)**:
   - Browser calls `POST /api/console/{server_id}/ws-ticket` (`server.console.read` + server scope), connects with `Origin` validation (`is_allowed_origin`), receives `{"type": "history", "messages": [...]}` / `{"type": "log", "message": "..."}` / `{"type": "server_stopped"}`, and may send `{"type": "command", "command": "..."}` when `server.console.write` is granted (close codes `4001`, `4003`, `4004`). Automatically degrades to `GET /api/console/{server_id}/logs` + `POST /api/console/{server_id}/command` if WS upgrades fail.
2. **Shared Application Realtime Event Bus (`WS /api/events/ws?ticket=<ticket>`)**:
   - Browser calls `POST /api/events/ws-ticket` (requires active authenticated session without `must_change_password`), connects once per tab via `RealtimeContext`, and sends JSON `{"type": "subscribe", "channels": [...]}` / `{"type": "unsubscribe", ...}` or `{"type": "ping"}` across 4 channels: `notifications`, `tasks_lifecycle`, `dashboard_alerts`, and `metrics`.
   - Server streams JSON envelopes (`{"type": "event", "channel": "...", "event": "...", "server_id": "...|null", "ts": "...", "data": {...}}`) filtered per-user by RBAC and `RoleServerScope`, re-checking token revocation and `user.is_active` every heartbeat interval (`4001` close on revocation). Automatically degrades silently to HTTP polling when WebSocket upgrades are unavailable.

---

## 4. Rate Limiting, `i18n:` Errors & OpenAPI Visibility

- **Rate Limits**: `slowapi` enforces tight limits on login/MFA verification, password changes (`/api/users/me/password`), `/api/security/*` MFA/reauth routes, file download tickets, `/api/admin/logs/*`, metrics export (`/api/metrics/{server_id}/export`), and client error log ingestion (`/api/system/client-logs`), returning HTTP `429` when exceeded (`RateLimitExceeded`).
- **Download Job Control, Conflict Guards & Notification Cleanup**: `POST /api/servers/{server_id}/download-jar` (permitted for `admin`, `server.update`, or in-scope `server.create`) cleans stale `.part` files, supersedes prior failed/cancelled setup notices for that server, and returns HTTP `409` (`i18n:api.servers.download_already_running`) if a setup/download job is already active. `POST /api/servers/{server_id}/download/cancel` cancels any active download task or installer subprocess and immediately settles orphaned `running`/`cancelling` `server` notifications to `cancelled`. Failed and cancelled server setup notifications include `detail.retry_endpoint` (`/servers/{server_id}/download-jar`) for one-click retry. For finished notifications, `DELETE /api/notifications/{notification_id}` and `DELETE /api/notifications` (`menu.notifications.read`; administrators or owners of personal notifications) delete non-security terminal notifications (`success`, `failed`, `cancelled`) while rejecting `running`/`cancelling` jobs with HTTP `409`.
- **Bedrock Release Channel, Preview, Upgrade & Live Player Sync Endpoints**: `GET /api/servers/bedrock-version?channel=stable|preview` resolves canonical Bedrock Dedicated Server versions/URLs from Mojang's official links API (falling back to `Bedrock-OSS/BDS-Versions`). `GET|POST /api/servers/download-preview` accepts `bedrock_channel` and `POST /api/servers/{server_id}/upgrade` accepts optional `bedrock_manual_url` and `bedrock_channel` (allowing empty `target_version` for Bedrock latest resolution) while guarding against active processes or concurrent download jobs. Non-4-segment Bedrock version tokens are normalized with a warning log to fall back to the active channel's latest release (strict manual URL validation remains enforced), and resolved 4-segment versions are persisted to `minecraft_servers.mc_version` on both creation/download and upgrade. `GET /api/players/{server_id}/online` serves the shared cache/log snapshot by default and runs an on-demand RCON-first `list` refresh only when `refresh=true` on `list`-capable server types.
- **Translatable Error Keys**: Validation and operational errors frequently return `detail` values prefixed with `i18n:` (e.g., `i18n:update.container.blocked_error`) alongside optional parameter payloads for clean client localization.
- **Discord Placeholders, Templates, Bot Credential Linking & Alert Channel Testing**: `GET /api/discord/placeholders` exposes the 42-entry dynamic placeholder catalog; `/api/discord/templates` and `/api/servers/{server_id}/discord/templates` serve 17 built-in presets and CRUD custom templates (`DiscordMessageTemplate`). `POST /api/servers` (global `bot` sets only) and `PATCH /api/servers/{server_id}` (global or same-server `bot` sets) accept `discord_bot_credential_id` (plus `clear_discord_bot_token` on update) and persist `discord_config` (`discord_config_json`); `DiscordCredentialSet` responses include `linked_server_count` / `linked_server_names`, deleting a linked credential returns HTTP `409 Conflict` (`i18n:discord_cred.error.in_use_by_servers`), and `POST /api/alerts/channels/test` accepts `"discord"` (sending severity-colored Embeds) alongside `"email"` and `"webhook"`.
- **OpenAPI Surface**: When `APP_DEBUG=false` (production default), `/api/docs`, `/api/redoc`, and `/openapi.json` return `404`. Enable `APP_DEBUG=true` only in isolated development environments.
