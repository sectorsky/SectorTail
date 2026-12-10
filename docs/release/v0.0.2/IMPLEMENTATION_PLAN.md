# SectorTail v0.0.2 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.2 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Release Scope & Objectives

SectorTail **`v0.0.2`** builds directly on the `v0.0.1` baseline ([`docs/release/v0.0.1/`](../v0.0.1/FINAL_RELEASE_AUDIT.md)) to deliver least-privilege **Ubuntu / Linux dedicated system-user (`sectortail`) execution** and a consolidated, kernel-and-filesystem-sandboxed **single `systemd` service unit** ([`deploy/sectortail.service`](../../../deploy/sectortail.service)), while keeping Windows, Docker Compose, Android Termux (Experimental), and local Ubuntu developer scripts 100% compatible.

- **Target SSOT ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.2"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`.
- **Base Comparison**: `origin/main` (`v0.0.1`) -> `dev` (`v0.0.2` release branch candidate).
- **Non-Hardcoding Principle**: Core application runtime modules (`backend/`, `frontend/`, `scripts/`) contain zero hardcoded Linux-specific install paths (`/opt/sectortail`, `/var/cache/sectortail`) and resolve all directories dynamically via `.env` and project root.

---

## 2. Delivered Architecture & Technical Changes

### 2.1 Dedicated Unprivileged User & Single Hardened `systemd` Unit
1. **Replaced Legacy Two-Unit Layout**: Removed `deploy/sectortail-backend.service` and `deploy/sectortail-frontend.service` and introduced [`deploy/sectortail.service`](../../../deploy/sectortail.service) executing [`scripts/startup_supervisor.py`](../../../scripts/startup_supervisor.py) (`--ensure-build`) as `User=sectortail` / `Group=sectortail`.
2. **Environment Override Precedence**: Placed all default `Environment=` entries (`HOME`, `PYTHONUNBUFFERED`, `NODE_ENV`, `APP_DEBUG`, `HOST`, `PORT`, `FRONTEND_PORT`, `PIP_CACHE_DIR`, `NPM_CONFIG_CACHE`, `XDG_CACHE_HOME`) strictly **before** `EnvironmentFile=-/opt/sectortail/.env` so administrator edits in `.env` take effect properly under `systemd`.
3. **Process & Resource Control**: Configured `KillMode=mixed`, `TimeoutStopSec=120`, `LimitNOFILE=65536`, `Restart=on-failure`, `RestartForceExitStatus=42`, `RestartSec=5`, and `UMask=0027`, paired with an increased non-container `be_stop_timeout = 45.0` in [`scripts/startup_supervisor.py`](../../../scripts/startup_supervisor.py) (`45s` backend + `20s` frontend = `65s` max inside `120s`).
4. **Sandboxing Compatible with JVM & Telemetry**: Enforced `NoNewPrivileges=yes`, empty `CapabilityBoundingSet=` / `AmbientCapabilities=`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `ReadWritePaths=/opt/sectortail` (+ validated external `.env` paths), `CacheDirectory=sectortail` (`0750`), `ProtectKernel*` / `ProtectControlGroups` / `ProtectClock` / `ProtectHostname` / `PrivateDevices` / `RestrictSUIDSGID` / `RestrictRealtime` / `LockPersonality`, `RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6 AF_NETLINK`, and `SystemCallArchitectures=native`, intentionally omitting `MemoryDenyWriteExecute` (required by JVM/V8 JIT) and `ProcSubset=pid` (required by `psutil`).

### 2.2 Idempotent Service Installer (`install-ubuntu-service.sh`)
- **Pre-Flight Boundary Enforcement**:
  - Rejects `--dir`, `--in-place`, and `.env` path keys (`SERVERS_DIR`, `BACKUP_DIR`, `JAVA_DIR`, `DATA_DIR`, `LOG_DIR`, `BACKUP_ALLOWED_LOCAL_ROOTS`, `DATABASE_URL`) resolving inside `/home`, `/root`, or `/run/user` (`ProtectHome=yes`, exit code `2`), and verifies `sectortail` can traverse every existing parent ancestor (`+x`).
  - Resolves `readlink -f` on `python3`, `node`, and `npm` to reject user-home toolchains (`nvm`, `pyenv`, etc., exit code `3`) before making system changes, and verifies `sectortail` execution permission.
  - Enforces unprivileged listen ports `1024..65535` (exit code `2` on `<1024`, guiding operators to reverse proxies).
- **Safe Code Sync, Migration & Non-Destructive Permissions**:
  - Pre-creates `/var/cache/sectortail/{pip,npm,xdg}` (`0750`, `sectortail:sectortail`) before running `.venv` / `npm ci` / `npm run build` as `sectortail`.
  - Synchronizes code safely without destructive root-level `--delete`, explicitly removing only obsolete `deploy/sectortail-{backend,frontend}.service` templates.
  - `--migrate-from <old_dir>` inspects `<old_dir>/.env` for unsafe old/home paths (exit code `4`), stops active units, verifies zero running processes reference `<old_dir>`, copies runtime directories (preserving original source), and uses Python `sqlite3` online `.backup()` for WAL-consistent DB transfer.
  - `--fix-permissions` runs relative `chmod -R u+rwX,g+rX,g-w,o-rwx` (preserving `+x` on extensionless binaries across `.venv/bin/*`, `node_modules/.bin/*`, `java_runtimes/*/bin/java`, `jspawnhelper`, `bedrock_server`, and `data/tunnels/bin/*`), ensures `.sh` executables, and clamps `.env*`, `data/initial_admin_password.txt`, `data/sftp_host_key`, `data/tunnels/runtime/*`, and `data/*.db*` to `0600`.
  - `--uninstall` (with optional `--remove-user`) removes `sectortail.service`, legacy units, drop-in directories (`/etc/systemd/system/*.service.d`), and `/var/cache/sectortail` cleanly while preserving user server data.

### 2.3 Entrypoints, Rollback, Database Permissions & Updater Parity
- [`start-ubuntu-prod.sh`](../../../start-ubuntu-prod.sh): `--install-systemd` delegates to [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh), automatically omitting `--in-place` (targeting `/opt/sectortail`) when invoked under `/home`, `/root`, or `/run/user`.
- [`setup-ubuntu.sh`](../../../setup-ubuntu.sh): Grants `+x` to `install-ubuntu-service.sh` and advertises production `systemd` installation while keeping dev/foreground behavior intact.
- [`rollback.sh`](../../../rollback.sh): Blocks accidental offline rollback while `sectortail.service` (or legacy units) is active, and when run as `root` on a non-root-owned directory safely drops privileges to the directory owner with three-layer infinite-recursion guards (`SECTOR_TAIL_ROLLBACK_PRIV_DROPPED`, non-zero owner UID, effective UID mismatch).
- [`backend/database.py`](../../../backend/database.py): Adds `_resolve_sqlite_db_path()` and race-safe `_enforce_sqlite_file_permissions()` (clamping POSIX SQLite `.db`, `-wal`, and `-shm` to `0600` in `init_db()` and connection pragma setup using `cursor.fetchall()` compatible with `aiosqlite`).
- [`backend/services/update_archive.py`](../../../backend/services/update_archive.py) & [`scripts/rollback_update.py`](../../../scripts/rollback_update.py): Include `install-ubuntu-service.sh` in `APP_CODE_FILES` and `deploy` / `.service` in `CLEAN_SYNC_DIRS` / `CLEAN_SYNC_EXTENSIONS` so self-updates and CLI rollbacks prune obsolete two-unit templates while preserving `.sh` `+x` bits.
- SSOT metadata alignment: Connected `_USER_AGENT` constants in [`tunnel_binary_service.py`](../../../backend/services/tunnel_binary_service.py), [`upnp_service.py`](../../../backend/services/upnp_service.py), and [`catalog_providers.py`](../../../backend/services/catalog_providers.py) to `APP_VERSION`, bumped `data/app-info.json` to `0.0.2`, synced derived manifests, promoted [`CHANGELOG.md`](../../../CHANGELOG.md) / [`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md) entries under `## [0.0.2] - 2026-12-10`, and updated bilingual EN/JA docs and `docs/release/v0.0.2/`.

---

## 3. Target Repository Artifacts

| File / Area | Action | Purpose in `v0.0.2` |
|---|---|---|
| [`deploy/sectortail.service`](../../../deploy/sectortail.service) | Created (2 legacy units deleted) | Unified hardened `systemd` unit |
| [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) | Created | Idempotent Ubuntu least-privilege installer, migrator, permission fixer, uninstaller |
| [`start-ubuntu-prod.sh`](../../../start-ubuntu-prod.sh), [`setup-ubuntu.sh`](../../../setup-ubuntu.sh), [`rollback.sh`](../../../rollback.sh) | Modified | Safe `--install-systemd` delegation, `+x` permissions, guarded `rollback.sh` privilege drop |
| [`backend/database.py`](../../../backend/database.py), [`scripts/startup_supervisor.py`](../../../scripts/startup_supervisor.py) | Modified | POSIX SQLite `0600` clamping; `45s` non-container shutdown budget |
| [`backend/services/update_archive.py`](../../../backend/services/update_archive.py), [`scripts/rollback_update.py`](../../../scripts/rollback_update.py) | Modified | Self-update/rollback inclusion of `install-ubuntu-service.sh` and `deploy/*.service` cleanup |
| [`tunnel_binary_service.py`](../../../backend/services/tunnel_binary_service.py), [`upnp_service.py`](../../../backend/services/upnp_service.py), [`catalog_providers.py`](../../../backend/services/catalog_providers.py) | Modified | Dynamic `APP_VERSION` user-agent strings |
| [`backend/tests/test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py) | Created | 8 automated unit & shell-behavior tests |
| [`data/app-info.json`](../../../data/app-info.json) + synced manifests + EN/JA docs + `docs/release/v0.0.2/*` | Modified / Created | `0.0.2` SSOT release metadata, runbook, and 6-pair governance suite |
