# Changelog (`CHANGELOG.md`)

> **Language / 言語**: **English** | [日本語 (CHANGELOG.ja.md)](CHANGELOG.ja.md)

All notable changes to **SectorTail** are documented in this file.  
Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and semantic versioning tracked in [data/app-info.json](data/app-info.json); see [Release Guide](docs/en/release-guide.md) for the release and release-notes publishing workflow.

---

## [Unreleased]

- Future post-`v0.0.6` enhancements and community requests will be tracked on [GitHub Issues](https://github.com/sectorsky/SectorTail/issues).

---

## [0.0.6] - 2026-12-16

### Fixed
- **Online/Offline Update `NODE_ENV=production` `devDependencies` Pruning & Rollback Hardening (`update_service.py`, `update_archive.py`, `rollback_update.py`, `sectortail.service`, OS setup/launchers)**:
  - Stripped `NODE_ENV`, `NPM_CONFIG_PRODUCTION`, and `NPM_CONFIG_OMIT` during updater/rollback/installer npm runs and enforced `npm ci --include=dev --prefer-offline --no-audit --no-fund` (`npm install --include=dev` fallback when `package-lock.json` is absent), preventing Next.js `getPostCssPlugins` (`@tailwindcss/postcss`) build failures when running under `systemd` or global `NODE_ENV=production`.
  - Replaced raw text manifest comparisons with `compute_node_manifest_deps_sha256` (ignoring app-only `"version"` bumps in `package.json` / `package-lock.json`) combined with `_find_missing_frontend_build_packages` checks (`next`, `@tailwindcss/postcss`, `tailwindcss`, `postcss`, `typescript`, `serwist`) so version-only updates safely skip npm while missing build packages trigger automatic self-repair.
  - Hardened automatic and CLI rollbacks to verify `sync-app-info.js` and `npm run build` exit codes (no longer marking failed rebuilds as successful), repair missing/changed `node_modules` with `--include=dev` before rebuilding, removed service-wide `NODE_ENV=production` from `deploy/sectortail.service` and `start-termux-prod.sh` (scoping it strictly to Next.js subprocesses via `startup_process_ops.py`), and added masked detailed failure logging plus high-signal error line extraction (`_log_command_failure` / `_format_command_failure_summary`).

### Upgrade Notice
- **Upgrading `systemd` / Termux `v0.0.4`–`v0.0.5` and Legacy `v0.0.1`–`v0.0.3` Environments**:
  - Installations running **`v0.0.4`–`v0.0.5` under Ubuntu `systemd` (`/opt/sectortail`)**, **Android Termux (`start-termux-prod.sh`)**, or with global **`NODE_ENV=production`** inherit `NODE_ENV=production` in the running pre-`v0.0.6` updater process (causing `npm install` to prune `devDependencies` during update) and must upgrade once via CLI/installer (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only && bash setup-ubuntu.sh`, or `git pull --ff-only && bash setup-termux.sh`).
  - Existing **`v0.0.1`–`v0.0.3`** installations on any platform must continue performing a one-time CLI/installer/Docker upgrade to bypass the pre-`v0.0.4` modal stacking bug. Once on `v0.0.6`, Web UI `/admin/update` operates cleanly across all supported native platforms.

---

## [0.0.5] - 2026-12-15

### Added
- **Notification Cleanup & Dashboard Triage Acknowledgement (`notifications.py`, `dashboard_triage_service.py`, `TriageWidget.tsx`, `NotificationCenter.tsx`, `notifications/page.tsx`)**: Added `DELETE /api/notifications/{notification_id}` and `DELETE /api/notifications` (permitting administrators or personal-notification owners to delete finished `success`/`failed`/`cancelled` entries while protecting active `running`/`cancelling` tasks with `409` and keeping `security` notifications isolated), added optimistic delete / bulk **Clear finished** controls in Notification Center and `/notifications`, filtered read and `superseded_by_retry` failed notifications out of Dashboard Triage, and added one-click **Acknowledge** buttons on failed Triage rows.
- **Direct ServerCard Retry Download (`ServerCard.tsx`, `ServerCardModals.tsx`, `useServerCardActions.ts`)**: Surfaced a one-click **Retry Download** action on stopped incomplete server cards (`!jar_ready`), exposed immediate **Retry** actions on collapsed failed notifications with `retry_endpoint`, cleaned stale top-level `.part` files via confined `cleanup_stale_part_files`, and auto-superseded/marked read prior failed setup notifications on retry.

### Fixed
- **HTTP 500 on Server Deletion & Download Retry When Idle (`task_manager.py`, `servers.py`)**: Fixed `TaskManager.has_active_task_for_server` missing the `task_types` keyword argument (which caused `DELETE /api/servers/{server_id}` and `POST /api/servers/{server_id}/download-jar` to raise `TypeError` 500 whenever no download job was active in memory), added `TaskManager.purge_server_tasks`, hardened `delete_server` to clean all dependent tables in topological dependency order under SQLite `PRAGMA foreign_keys=ON` (recording the `server_delete` audit row without an orphaned server FK), and aligned `download-jar` RBAC with `download/cancel`.

### Documentation
- **Cross-Platform Uninstallation Guide & Cross-Links (`docs/{en,ja}/uninstalling.md`, `index.md`, `README*`)**: Added the bilingual `uninstalling.md` guide (permanent topic #20) covering data-preserving vs. complete removal steps for Ubuntu `systemd` (`/opt/sectortail`), Ubuntu manual Git/ZIP, Windows 10/11, Docker / Docker Compose, and Android Termux, and cross-linked it across `README`, `index.md`, `getting-started.md`, `deployment.md`, `operations.md`, `updating-and-rollback.md`, and `troubleshooting-and-faq.md`.

---

## [0.0.4] - 2026-12-15

### Fixed
- **Online Update / High-Privilege Action Step-Up Reauth Deadlock & Progress Resilience (`ReauthModal`, `reauth.ts`, `layout.tsx`, `useSystemUpdateExecution.ts`, `UpdateRestartOverlay.tsx`, `update_service.py`)**: Rendered `ReauthModal` via a `document.body` React Portal at `z-[10020]` with `Toaster` raised to `zIndex: 10050` (preventing `UpdateConfirmModal` at `z-[10000]` or nested confirmation modals at `z-[60]` from hiding the step-up prompt and freezing the UI at "Starting..."), added `Escape` / backdrop dismissal and `ReauthCancelledError` handling (`isReauthCancelled`) across all `withReauth` callers, deferred `setSystemRestarting(true)` until `202 Accepted`, mapped `verify_checksum` / `auto_rollback` stages cleanly (`update.progress.auto_rolling_back_notice`), transitioned fast-restarted `idle` status polls into health-check verification, and synchronized backend `_starting_job` concurrency guards and initial `running` state before `202` return.

### Upgrade Notice
- **Upgrading from `v0.0.1` / `v0.0.2` / `v0.0.3`**: Because those earlier builds contain the `ReauthModal` z-index stacking defect fixed in `v0.0.4`, in-app Web UI updates (`/admin/update` online or manual ZIP) cannot complete when running `v0.0.1`–`v0.0.3`. Please upgrade once from the host CLI or installer (`sudo bash install-ubuntu-service.sh` for Ubuntu `systemd`, `git pull --ff-only` followed by your OS setup script for native checkouts, or `git pull --ff-only && docker compose up -d --build` for Docker); from `v0.0.4` onward, Web UI `/admin/update` operates normally.

---

## [0.0.3] - 2026-12-15

### Added
- **Cross-Platform Administrator Emergency Recovery (`recover-admin.sh`, `recover-admin.bat`, `scripts/recover_admin.py`)**: Added host-authenticated administrator recovery supporting interactive `getpass` password resets (plaintext CLI password args rejected), temporary `0600` recovery password generation (`data/admin_recovery_password.txt`, expiring after `ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES=30` via `users.recovery_password_expires_at`), multi-instance target isolation (`--db-path` > `--env-file` > `--app-dir`, ambiguity guard, pre-write instance fingerprint & `--dry-run` / `--list-admins`), POSIX UID/WAL `0600` protection with automatic `root` privilege drop, `--reset-mfa` / `--reset-passkeys` / `--reactivate` / `--create-admin` / `--no-password-reset`, one-shot startup trigger `<DATA_DIR>/RESET_ADMIN_REQUEST` (`ADMIN_RECOVERY_TRIGGER_ENABLED=true`, unlinked before DB writes), read-only `LoginRecoveryHelpModal` on `/`, live `UserSession` / `token_invalid_before` / Console WebSocket revocation, audit logging (`admin.emergency_recovery`, `auth.recovery_password.expired`), and [Admin Recovery Guide](docs/en/admin-recovery.md).
- **Server Download Cancellation, Retry & Startup Orphan Reconciliation**: Added `POST /api/servers/{server_id}/download/cancel` (RBAC + audit action `server_download_cancel`) alongside `backend/services/server_download_jobs.py` job registry, `TaskManager` `cancelling`/`cancelled` states, `409` duplicate-download guard, automatic active-download cancellation on server deletion, immediate cancel buttons on `ServerCard` and `NotificationCardItem` for `server` notifications, one-click `retry_endpoint` support on failed/cancelled server notifications, and `_reconcile_orphaned_job_notifications` startup repair (`server`/`backup`/`restore`).
- **Configurable Server Download Timeouts (`.env` / `config.py`)**: Added `SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS=30`, `SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS=60`, and `SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS=900` with positive-integer config validation.

### Fixed
- **Multi-Instance `.env` `APP_PORT` Resolution & Next.js `/api/*` Proxy Misrouting**: Fixed `start-{ubuntu,termux,windows}-{dev,prod}*`, `deploy/sectortail.service`, `install-ubuntu-service.sh`, `scripts/startup_supervisor.py`, `frontend/next.config.js`, and `frontend/src/lib/api.ts` so explicit `HOST`/`PORT` overrides take precedence over `.env` `APP_HOST`/`APP_PORT` (defaulting to `0.0.0.0`/`11443`) across both backend binding and `/api/*` proxy rewrites, preventing coexisting instances from colliding on port `11443` or forwarding WebUI logins to another instance's backend.
- **Bedrock & Multi-Type Server Download Stalls & Permanent Running Notifications**: Replaced unthrottled per-chunk notification DB writes (`ThrottledSetupNotifier`), fixed a Bedrock archive size-cap fallback reading `IMPORT_MAX_ARCHIVE_BYTES` safely from `IMPORT_MAX_EXTRACT_BYTES`, added HTTP/2-first streaming with automatic IPv4 + HTTP/1.1 fallback transport retries (`stream_url_to_file_with_resilience`) and stall/total deadlines across all 16 server types, deduplicated `create_server` background tasks, and ensured corrupt archives (`BadZipFile`), timeouts, and cancellation always clean up temporary files/subprocesses and settle notification/task state cleanly.

### Security
- **Docker Node.js Base Image Upgrade (`Dockerfile`)**: Migrated the frontend builder and copied container runtime from End-of-Life `node:20-bookworm-slim` to `node:22-bookworm-slim` (Node.js 22 LTS `22.24.0+`, mitigating the December 2026 Node.js security advisories including `CVE-2026-143941`–`CVE-2026-143948`).

---

## [0.0.2] - 2026-12-10

### Added
- **Ubuntu Least-Privilege `systemd` Installer (`install-ubuntu-service.sh`)**: Idempotent installer setting up `/opt/sectortail` under dedicated non-login system user `sectortail`, pre-creating `/var/cache/sectortail` (`0750`), validating system Python/Node runtimes against user-home toolchains and `ProtectHome=yes` path boundaries, preserving executable bits on extensionless binaries during `--fix-permissions`, supporting safe WAL-consistent copy migration (`--migrate-from`), and providing clean `--uninstall` / `--remove-user` teardown.
- **Single Hardened `systemd` Unit (`deploy/sectortail.service`)**: Consolidated supervisor unit with `User=sectortail`, `Group=sectortail`, `UMask=0027`, `KillMode=mixed`, `TimeoutStopSec=120`, `LimitNOFILE=65536`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `NoNewPrivileges=yes`, empty `CapabilityBoundingSet=`, `CacheDirectory=sectortail`, and `Environment=` defaults ordered before `EnvironmentFile=`.

### Changed
- **Ubuntu Launchers, Rollback & SQLite File Permissions**: Consolidated legacy `sectortail-backend.service` and `sectortail-frontend.service` into `deploy/sectortail.service`; updated `start-ubuntu-prod.sh --install-systemd` to delegate safely to `/opt/sectortail` when invoked under user home paths; added active-service protection and guarded root-to-owner privilege dropping to `rollback.sh`; clamped POSIX SQLite database/WAL/SHM files (`sector_tail.db*`) to `0600` in `backend/database.py`; increased supervisor non-container backend stop timeout to `45s`; added `deploy/*.service` cleanup to `update_archive.py` / `rollback_update.py`.

---

## [0.0.1] - 2026-11-27

### Added
- **Multi-Edition Minecraft Server Management**: Full lifecycle support (create, configure, start, stop, restart, clone, delete) across **16 server types** in 6 categories (`vanilla`, `bedrock`, `forge`, `neoforge`, `fabric`, `paper`, `purpur`, `folia`, `velocity`, `bungeecord`, `waterdogpe`, `viaproxy`, `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast`, `youer`).
- **Live Console, Shared Event Bus, Files, Datapacks & Players**: Single-use WebSocket console streaming plus shared application-wide realtime event bus (`WS /api/events/ws` across notifications, tasks/lifecycle, dashboard/alerts, and metrics) with automatic HTTP polling fallback, `server.properties` editing, confined file manager (`resolve_within`), archive compress (`zip`, `tar.gz`) & extract (`zip`, `tar.gz`, `tgz`, `7z`, `rar`), world/dimension reset & ZIP transfer, dedicated **Datapacks** management UI (`world/datapacks/` upload, Modrinth install, `.disabled` toggle, live `/reload`), online/offline player administration, **Modrinth / CurseForge / Hangar / SpigotMC** Mod/Plugin browsers, and isometric 3D item/inventory previews.
- **Automated Port Forwarding & Tunneling**: Gateway diagnostics and automatic router port mapping via UPnP IGD / NAT-PMP / PCP with periodic lease renewal, plus 3-way external tunnel orchestration (`playit.gg`, Cloudflare Quick/Token `cloudflared`, and FRP `frpc`) with SHA-256 verified binary downloads stored under protected `data/tunnels/`.
- **Backups & Import Pipelines**: 10 storage destinations (`local`, `google_drive`, `s3`, `onedrive`, `dropbox`, `ftp`, `ftps`, `sftp`, `smb`, `webdav`), archive encryption/restore, and 4 server import flows (`archive`, `folder`, `directory`, `orphan`).
- **Automation, Telemetry, Alerts & Notifications**: Multi-action cron scheduler with next-run evaluation & confirmation gates, CPU/RAM/disk/player metrics with live WS push and daily rollups, alert rules (with dry-run simulator) & incident approvals, printable/PDF telemetry reports, Discord Bot/Webhooks, and SMTP email delivery.
- **Security, Passkeys, OIDC SSO, RBAC & Embedded SFTP**: Argon2id password hashing (`argon2-cffi`), JWT sessions (`joserfc`), `HttpOnly` auth cookies + CSRF double-submit tokens (`X-CSRF-Token`), forced random initial admin password rotation (`/security`), **Passkeys / WebAuthn** (passwordless login, MFA step-up, and reauthentication via `cbor_minimal` + `cryptography`), **User Login OIDC/OAuth2 SSO** (PKCE S256, HKDF state binding, strict isolation from backup OAuth, JIT provisioning OFF by default), TOTP MFA + single-use recovery codes, step-up re-authentication (`X-Reauth-Token`), scoped RBAC/delegation, structured audit logs, and optional loopback-bound embedded SFTP (`SFTP_ENABLED=false` by default).
- **Cross-Platform, Containerization & Updating**: Ubuntu (`setup-ubuntu.sh`, `start-ubuntu-prod.sh --install-systemd`), Windows (`setup-windows.ps1`), Docker / Docker Compose (`Dockerfile`, `docker-compose.yml`, non-root `deploy/docker-entrypoint.sh`), Android Termux Experimental (`setup-termux.sh`), SHA-256 verified updates, CycloneDX 1.6 SBOMs, and offline CLI rollback (`rollback.sh` / `rollback.bat`).
- **Yumekawa-Styled Pastel UI, Bilingual i18n & Documentation**: Tailwind CSS v4 Daydream Light & Twilight Dark UI, Next.js 16 `@serwist/next` PWA, `en_US` / `ja_JP` i18n with custom user pack preservation, GPL-3.0-or-later compliance (`LICENSE`, `NOTICE`, third-party license inventories), and full bilingual EN/JA documentation suite (`docs/en/`, `docs/ja/`).
