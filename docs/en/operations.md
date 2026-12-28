# Daily Service Control, Logging, Embedded SFTP & Database Maintenance (`docs/en/operations.md`)

> **Language / 言語**: **English** | [日本語](../ja/operations.md)

This guide documents SectorTail's service lifecycle control (starting, graceful stopping, restarting, and uninstalling), partitioned logging architecture, all 8 administrator log inspection endpoints, embedded SFTP operations, SQLite WAL maintenance, and `SECRET_KEY` rotation planning.

---

## 1. Daily Service Control (Start, Stop, Restart & Removal)

- **Automatic Minecraft Shutdown Guarantee**: When the FastAPI backend stops cleanly (`SIGINT` / `SIGTERM`), [backend/main.py](../../backend/main.py) runs `stop_managed_servers_on_shutdown()` to send stop commands to active managed Minecraft servers in parallel, flush world data, release sockets/locks, and mark instances `stopped`. For planned maintenance, stopping servers individually in the Web UI beforehand is still recommended.
- **Health Endpoints**: Verify live readiness anytime with `GET /api/system/health` (`startup_supervisor.py` / operators) or `GET /api/health` (`Dockerfile` `HEALTHCHECK`).

```bash
# Docker Compose
docker compose up -d                      # Start
docker compose stop                       # Graceful stop (stop_grace_period: 90s)
docker compose restart                    # Restart
docker compose down                       # Stop & remove container (keeps ./data, ./servers, ./backups)

# Ubuntu / Linux (single hardened systemd unit)
sudo systemctl start sectortail.service
sudo systemctl stop sectortail.service
sudo systemctl restart sectortail.service

# Ubuntu / Linux (foreground supervisor & dev tmux)
# Stop start-ubuntu-prod.sh via Ctrl+C (cleans up sectortail.pid & sectortail-frontend.pid).
# Stop dev tmux sessions:
tmux kill-session -t sectortail-backend && tmux kill-session -t sectortail-frontend
```

```bat
REM Windows 10 / 11: launch with start-windows-prod.bat and stop cleanly via Ctrl+C in that window.
REM Development (start-windows-dev.bat): press Ctrl+C in both Backend & Frontend console windows.
```

- **Unregistering & Clean Removal**: On `systemd`, run `sudo bash /opt/sectortail/install-ubuntu-service.sh --uninstall` (pass `--remove-user` if you also want to delete the `sectortail` system account after verifying no processes remain). Before deleting `/opt/sectortail`, back up `servers/`, `backups/`, `data/` (including `data/sector_tail.db`), and `.env` if you need to retain server data. See [Uninstalling SectorTail](uninstalling.md) for complete removal steps across Ubuntu (`systemd` & manual), Windows, Docker Compose, and Termux.

---

## 2. Partitioned Logging Architecture (7 Subdirectories)

To isolate high-frequency output cleanly and accelerate incident triage, [backend/core/logging.py](../../backend/core/logging.py) partitions logs under `LOG_DIR` (default: `logs/`) by concern:

| Subdirectory / Path Pattern | Service / Process | Logger / Producer | Purpose |
|---|---|---|---|
| `logs/app/api_YYYY-MM-DD.log` | `sectortail-backend` | `app.*`, `__name__`, unified `uvicorn.*` / `fastapi` | Web API requests (except parts of an upload that were received normally), startup/shutdown lifecycle, auth flows |
| `logs/client/frontend_YYYY-MM-DD.log` | Browser (Client) -> `sectortail-backend` | `client.*` (`POST /api/system/client-logs`) | Browser `@/lib/logger` `ERROR`/`FATAL` events & React crashes |
| `logs/tasks/automation_YYYY-MM-DD.log` | `sectortail-backend` | `tasks.automation`, `tasks.metrics` | Automation runs, metric polling, rollups, cleanup |
| `logs/tasks/backup_YYYY-MM-DD.log` | `sectortail-backend` | `tasks.backup` | Backup execution, storage adapters, restores, retention |
| `logs/audit/operations_YYYY-MM-DD.log` | `sectortail-backend` | `audit.operations` (`audit_service.record`) | Single-line synchronous audit trail (`[AUDIT] action=...`) mirrored from `audit_logs` DB table |
| `logs/instances/<server_id>.log` | Minecraft Server | `MinecraftProcess._read_output` (`backend/services/minecraft.py`) | Isolated Minecraft server child stdout/stderr (never mixed into system loggers) |
| `logs/server/nextjs.log` | `sectortail-frontend` | Startup launchers (`start-*`, `run-next.js`) | Next.js build, SSR, and frontend server output |
| `logs/archive/YYYY-MM/<subdir>_YYYY-MM-DD.zip` | `sectortail-backend` (Archiver) | `archive_and_cleanup_logs` | Daily compressed archives rotated automatically & pruned after `LOG_RETENTION_DAYS` |

- **`sectortail-backend` vs. `sectortail-frontend` Mapping**: In `/admin/logs` and `logs/`, runtime Python API/automation/audit logs from **`sectortail-backend`** live in `app/`, `tasks/`, and `audit/`; production Next.js server logs from **`sectortail-frontend`** live in `server/nextjs.log`; browser client errors live in `client/`. On unified `systemd` deployments (`sectortail.service`), supervisor, backend, and frontend console streams are captured together under `sudo journalctl -u sectortail.service -f`.

### Log Levels, Runtime Updates & Secret Masking
- **5 Standard Uppercase Levels**: `FATAL` (`CRITICAL`), `ERROR`, `WARN` (`WARNING`), `INFO` (default), and `DEBUG`.
- **Dual Handler Levels**: At startup (`setup_logging`), `StreamHandler` uses `LOG_LEVEL` while `DailyCategoryFileHandler` starts at `DEBUG` and rotates intraday when exceeding `LOG_MAX_BYTES` (`10485760` = 10 MiB). Updating settings via `PATCH /api/admin/logs/settings` stores values in `AppSetting` and immediately calls `apply_runtime_log_settings`, which also runs at every later start while a stored value exists, syncing `StreamHandler` to the selected level and setting `DailyCategoryFileHandler` to `DEBUG` (when `LOG_LEVEL=DEBUG`) or `INFO` (suppressing noisy debug records in normal runtime logs while keeping `INFO`+ intact).
- **Secret Masking**: `SensitiveDataFilter` and `MaskingFormatter` sanitize passwords, tokens, JWTs, secrets, cookies, `Authorization` headers, URL userinfo/query tokens, and Argon2 hashes to `***MASKED***` (including formatted stack traces). Even with masking active, code must avoid logging secrets directly.

---

## 3. Administrator Log API Endpoints (All 8 Endpoints)

Every route under `/api/admin/logs` in [backend/routers/admin_logs.py](../../backend/routers/admin_logs.py) requires administrator privileges (`role == "admin"`), flushes handlers prior to reading, applies `slowapi` rate limits, and blocks symlinks and path traversal (`resolve_safe_log_path`).

| Endpoint | Method | Rate Limit | Summary |
|---|---|---|---|
| `/api/admin/logs` | `GET` | `30/minute` | List available active logs and historical ZIP archives (supports `?category=`) |
| `/api/admin/logs/tail` | `GET` | `60/minute` | Tail up to `lines` (`1–2000`, default `200`) from an active non-archive log (`?filename=`) |
| `/api/admin/logs/archive/entries` | `GET` | `60/minute` | List readable `.log` entries inside a compressed monthly ZIP archive (`?filename=archive/YYYY-MM/...zip`) |
| `/api/admin/logs/archive/tail` | `GET` | `60/minute` | Stream-tail an entry inside a monthly ZIP archive without extracting to disk (`?filename=&entry=&lines=`) |
| `/api/admin/logs/archive/raw` | `GET` | `20/minute` | Download a single decompressed entry from a historical archive ZIP as `text/plain` (`?filename=&entry=`) |
| `/api/admin/logs/settings` | `GET` | `30/minute` | Return effective `log_level`, `log_retention_days`, and `log_max_bytes` |
| `/api/admin/logs/settings` | `PATCH` | `20/minute` | Persist settings to `AppSetting`, audit the change, and apply live handler settings immediately |
| `/api/admin/logs/download` | `GET` | `10/minute` | Stream spooled ZIP bundle of recent logs (default `max_files=15`) or single file (`?format=raw` or `?filename=`) |

### Direct Log Inspection Commands

```bash
# Ubuntu / Linux: tail category logs directly
tail -f logs/app/api_$(date +%F).log
tail -f logs/audit/operations_$(date +%F).log
tail -f logs/server/nextjs.log

# Run logging & log archive test suites from repository root
.venv/bin/python -m pytest backend/tests/test_logging.py backend/tests/test_admin_log_archives.py -v
```

```powershell
# Windows PowerShell: follow UTF-8 logs
$today = Get-Date -Format "yyyy-MM-dd"
Get-Content ".\logs\app\api_$today.log" -Encoding UTF8 -Tail 50 -Wait
```

---

## 4. Embedded SFTP Operations (`SFTP_ENABLED`)

SectorTail includes an optional AsyncSSH SFTP daemon ([backend/services/sftp_service.py](../../backend/services/sftp_service.py)). Turn it on and choose the port and who can connect under Shared settings > Outside services (administrator and re-authentication), or in `.env`:

- **Safe Defaults**: `SFTP_ENABLED=false`, `SFTP_HOST=127.0.0.1`, `SFTP_PORT=2222`.
- **Host Key Persistence**: Automatically generates and stores its Ed25519 host key in `data/sftp_host_key` (protected across software updates).
- **Access & MFA Enforcement**: Authenticates against active DB accounts using the same Argon2id verification, `must_change_password` block, DB login lockout (`LoginLockout`), TOTP MFA/recovery challenge when enabled on the user account, and per-server RBAC file scopes (`build_sftp_server_scopes`).
- **Applying changes**: Saving a changed value restarts only the SFTP server, which disconnects open sessions. If the port cannot be opened, the card shows the reason. With Docker, publish the same port in `docker-compose.yml` as well.
- Expose `SFTP_PORT` (`2222`) externally only when required and restrict ingress via host firewall rules.

---

## 5. SQLite WAL Maintenance & `SECRET_KEY` Rotation Caveats

- **Safe Online Database Backup**: Because SQLite runs in **WAL mode**, never copy `data/sector_tail.db` using naive `cp` while processes write without backing up `-wal`/`-shm` or using SQLite's online `backup()` API. Dedicated system update snapshots (`app_code.zip` + `sectortail.db.bak`) and SQLite `.backup` commands maintain full transactional safety:

```bash
sqlite3 data/sector_tail.db ".backup '/tmp/sectortail-manual-backup.db'"
sqlite3 /tmp/sectortail-manual-backup.db "PRAGMA integrity_check;"
```

- **`SECRET_KEY` Rotation Impact**: Changing `SECRET_KEY` in `.env` immediately invalidates all active browser JWT sessions (`st_access_token` cookies) and makes encrypted values bound to the old key (remote backup `OAuthClientSecret` / storage secrets, `DiscordCredentialSet` tokens, `MinecraftServer.rcon_password`, `MinecraftServer.discord_bot_token`, `AppSetting` `alert_smtp_password`, `alert_webhook_url`, `curseforge_api_key` & `github_token`, saved backup encryption passwords, and stored TOTP `mfa_secret` fields) undecryptable until re-entered or cleared. Schedule downtime, notify users, and re-enroll MFA/external credentials whenever rotating `SECRET_KEY`.
