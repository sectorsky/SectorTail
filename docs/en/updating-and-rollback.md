# Updating, Rollback & Release Artifacts (`docs/en/updating-and-rollback.md`)

> **Language / 言語**: **English** | [日本語](../ja/updating-and-rollback.md)

This guide walks administrators and operators through updating SectorTail across native OS and Docker installations, recovering cleanly via Web UI or offline CLI rollback, protected user data boundaries, version SSOT maintenance, and GitHub Release artifacts.

---

## 1. Update Methods by Environment

| Environment | Recommended Method | How Restart & Data Protection Work |
|---|---|---|
| **Ubuntu / Windows / Termux (`start-*-prod` or `systemd`)** | **Online Update** (`/admin/update`) | Verifies `.sha256` / `SHA256SUMS.txt`, backs up code (`app_code.zip`) and SQLite DB (`sectortail.db.bak`) into `data/update_backups/`, applies clean sync, rebuilds if needed, and restarts cleanly via exit code `42` |
| **Air-gapped / Restricted Native Host** | **Offline Manual ZIP Update** (`/admin/update`) | Upload `SectorTail-v<version>.zip` verified beforehand; skips `pip install` / `npm install` automatically when `requirements*.txt` and `package*.json` are unchanged |
| **Native Git Checkout (CLI)** | **Manual `git pull` + Setup** | Stop SectorTail cleanly, pull changes, re-run OS setup (`setup-ubuntu.sh` / `setup-windows.ps1` / `setup-termux.sh`) so dependencies rebuild, and restart `start-*-prod` |
| **Docker / Docker Compose** | **Image Rebuild / Pull** | In-app ZIP updater intentionally returns **HTTP `409`** (`SECTOR_TAIL_CONTAINER=1`); rebuild or pull updated container image instead |

---

## 2. Step-by-Step Update Procedures

### 2.1 Native Online Update (`/admin/update`)

> [!WARNING]
> **Upgrading to `v0.0.16` (Direct Web UI from `v0.0.8`–`v0.0.15` vs. One-Time CLI from `v0.0.1`–`v0.0.7`):**
> - **`v0.0.15` -> `v0.0.16` (Direct Web UI Supported)**: Update from `/admin/update` (Online or Manual ZIP). The Python and Node.js packages are unchanged. The first start adds columns and a table for backups. Where your current backups are saved and their history stay the same. The number of retries in backup settings now also applies to sending, and `0` means no retry.
> - **`v0.0.14` -> `v0.0.16` (Direct Web UI Supported)**: The notes for `v0.0.15` above apply as well. In addition, two settings behave differently: `METRICS_RETENTION_DAYS` in `.env` now takes effect, so a number below 30 deletes older records of servers without a number of their own within a day (raise it before you update to keep them), and log settings saved on the System logs page now stay in effect after a restart. `DISCORD_BOT_TOKEN` and `DISCORD_GUILD_ID` in `.env` never had an effect and are ignored.
> - **`v0.0.13` -> `v0.0.16` (Direct Web UI Supported)**: The notes for `v0.0.14` and `v0.0.15` above apply as well. Python and Node.js packages were updated (`slowapi`, `pyotp`, `axios`, `framer-motion`, `date-fns`, `tailwind-merge`), so they are installed automatically during the update. **Offline hosts must prepare the pip and npm caches first.** An update cannot start while files are being sent or processed. An import that stopped partway, archives included, continues when you choose the same files again. Change bookmarks of the former scheduler URLs (`/admin/scheduler`, `/servers/[id]/scheduler`) to `/admin/automation` and `/servers/[id]/automation`.
> - **`v0.0.12` -> `v0.0.16` (Direct Web UI Supported)**: Use the same steps as from `v0.0.13`, including the preparation for offline hosts.
> - **`v0.0.11` -> `v0.0.16` (Direct Web UI Supported)**: Use the same steps. The first start adds the table and columns that hold server groups and display preferences. Existing data is not converted, and automations keep working as before. The menu and pages are arranged differently, but the URLs stay the same, apart from the former scheduler URLs above.
> - **`v0.0.10` -> `v0.0.16` (Direct Web UI Supported)**: Use the same steps. The first start also adds the tables for crash history and world resets. After updating, review your local backup destinations and delegation rules: destinations inside another server's backup folder, and delegations that relied on combining several rules, no longer work.
> - **`v0.0.9` -> `v0.0.16` (Direct Web UI Supported)**: The same review as from `v0.0.10` applies. The first start also converts scheduler settings, run history, approvals, and permissions into automations. A setting that the new format cannot express is kept but disabled, and its former content is written to `logs/tasks/automation_YYYY-MM-DD.log`. Review your settings on the Automation page of each server and on `/admin/automation` after updating.
> - **`v0.0.8` -> `v0.0.16` (Direct Web UI Supported)**: The same conversion as from `v0.0.9` applies.
> - **`v0.0.1`–`v0.0.7` (nested `servers`/`logs` exclusion fix)**: Running pre-`v0.0.8` updaters execute a legacy `apply_clean_sync()` filter that prunes `frontend/src/app/servers/**`, `frontend/src/app/admin/logs/page.tsx`, and `frontend/src/components/logs/*.tsx` (causing `404` on Server Management and System Logs after Web UI updates). Perform a one-time CLI/installer/Docker upgrade (`sudo bash install-ubuntu-service.sh` for Ubuntu `systemd`, Section `2.3` `git pull --ff-only` + OS setup script for native checkouts, or Section `2.4` for Docker) to reach `v0.0.8` or later; once updated, Web UI `/admin/update` and snapshot rollbacks preserve every frontend route cleanly.
> - **Additional legacy notes**: `v0.0.1`–`v0.0.3` also had the modal z-index stacking defect blocking the re-authentication prompt, and `v0.0.4`–`v0.0.5` (`systemd` `/opt/sectortail`, `start-termux-prod.sh`, or global `NODE_ENV=production`) pruned `devDependencies` during `npm install`. All three issues are resolved permanently once on `v0.0.8+`.

1. Launch SectorTail with a production supervisor (`start-ubuntu-prod.sh`, `start-windows-prod.bat`, `start-termux-prod.sh`) or `systemd` (`sectortail.service` running `startup_supervisor.py` with `RestartForceExitStatus=42` and `/var/cache/sectortail` writable cache). Under the dedicated `sectortail` system user, `/opt/sectortail` is included in `ReadWritePaths` so in-app code syncs, `pip`/`npm` updates, and supervisor internal code-`42` restarts succeed without privilege escalation.
2. Sign in as an administrator and open **System Update** (`/admin/update`).
3. Click **Check for Updates** (`GET /api/system/update/check`) to query `GITHUB_REPO` releases, confirm release notes/target version, and apply (`POST /api/system/update/apply`).
4. Before modifying files, the updater mandatorily verifies `<archive>.sha256` or `SHA256SUMS.txt` (failing closed with HTTP `400` `i18n:update.checksum_missing` if missing), snapshots active code and SQLite DB to `data/update_backups/`, stops running Minecraft servers gracefully when requested, synchronizes files, rebuilds the frontend bundle, and restarts with exit code `42`.

### 2.2 Offline Manual ZIP Update (`/admin/update`)

1. On an internet-connected machine, download `SectorTail-v<version>.zip` and `SectorTail-v<version>.zip.sha256`, and verify the SHA-256 checksum locally before transferring to the target host.
2. Open `/admin/update` and upload the ZIP (`POST /api/system/update/inspect-zip` -> `POST /api/system/update/apply-zip`, default upload cap `UPDATE_MAX_ZIP_SIZE_MB=250`).
3. SectorTail normalizes line endings, checks Python `requirements*.txt` and Node dependency definitions (ignoring app-only `"version"` changes in `package.json` / `package-lock.json`), and verifies that required frontend build packages (`next`, `@tailwindcss/postcss`, `tailwindcss`, `postcss`, `typescript`, `serwist`) exist in `frontend/node_modules`. When dependencies are unchanged and all build packages are present, `pip` and `npm` installs are skipped for offline-safe rebuilds; otherwise `npm ci --include=dev` runs with `NODE_ENV` cleared.

> [!IMPORTANT]
> When upgrading offline to a release that adds **new** Python or npm dependencies, pre-populate local wheels/npm caches on a connected host beforehand; if dependency resolution fails, the updater automatically rolls back to the pre-update snapshot.

### 2.3 Native Git Clone CLI Update

```bash
# Stop SectorTail cleanly first (Ctrl+C or systemctl stop ...), then update and re-sync dependencies:
git pull --ff-only
bash setup-ubuntu.sh            # Or: PowerShell -ExecutionPolicy Bypass -File setup-windows.ps1 / bash setup-termux.sh
bash start-ubuntu-prod.sh       # Or start-windows-prod.bat / bash start-termux-prod.sh
```

### 2.4 Docker Compose Update (Container Mode Protection)

Inside Docker containers (`SECTOR_TAIL_CONTAINER=1` or `/.dockerenv`), in-place ZIP update and rollback endpoints intentionally return **HTTP `409`** (`i18n:update.container.blocked_error`) to prevent mutating immutable image layers. Update Compose deployments safely from the host while `stop_grace_period: 90s` allows active Minecraft servers to flush worlds:

```bash
# Local build configuration (default docker-compose.yml):
git pull --ff-only
docker compose up -d --build

# Custom container registry image configuration:
# docker compose pull && docker compose up -d
```

---

## 3. Rollback & Emergency CLI Recovery

- **Web UI Snapshot Rollback (`/admin/update`)**: When SectorTail is running on native OS installations, open `/admin/update`, select an available snapshot under `data/update_backups/`, and apply rollback (with an option to restore code only or code + SQLite DB).
- **Returning from `v0.0.16` to `v0.0.15` or earlier (backups kept only elsewhere)**: Earlier versions do not know "Elsewhere only", so from the next backup on, a copy stays locally too. Direct writing also becomes making the file locally and then sending it. Check the free space. Earlier versions may be unable to restore backups that exist only elsewhere, so download the ones you need before you return. If a server shows "A restore was cut short", finish the restore first, because earlier versions do not block its start.
- **Returning from `v0.0.15` or later to `v0.0.14` or earlier**: Settings changed in the app go back to the values in `.env`, except the number of backups, the recording interval, the days to keep records, and passkeys. Set what you need in `.env` before you return. After a code-only rollback, the saved values stay in the database and apply again after the next update. A code + DB rollback also undoes settings changed since the update.
- **Returning from `v0.0.14` or later to `v0.0.13`**: First finish or cancel uploads and imports that are running or stopped partway. `v0.0.13` cannot continue file manager uploads or archives sent by `v0.0.14`. The packages of the former version are installed again, so an internet connection or prepared caches are needed.
- **Returning from `v0.0.13` or later to `v0.0.12` or earlier**: First finish or cancel imports that are running or stopped partway. Earlier versions do not take over partly sent data and list `servers/.import-staging` as an unregistered server folder. If you returned with an import left over, stop SectorTail and delete this folder. Registered servers are not affected.
- **Returning from `v0.0.12` to `v0.0.11` or earlier**: Restore code + DB. After a code-only rollback, automations of a server group are read as global ones and their group actions fail, and automations that use the condition "play time since the last success" do not run. If you have to restore the code only, first turn off the former and switch the latter to a fixed time. The groups stay in the database and work again after the next update.
- **Returning from `v0.0.11` to `v0.0.10`**: Restore code + DB. First cancel any world reset reservation on the world management screen, and make sure that no reset is running. After a code-only rollback, automated world resets do nothing but are still recorded as successful, and a remaining reservation runs at the next start after you update to `v0.0.11` again.
- **Returning to `v0.0.9` or earlier**: Always restore code + DB. The first start of `v0.0.10` or later converts scheduler data into automations. After a code-only rollback, the former version shows no schedules, and non-administrators need their scheduler permissions assigned again.
- **Emergency Offline CLI Rollback**: If an update fails to boot, restore any stored snapshot offline without Git using the root CLI wrappers around [scripts/rollback_update.py](../../scripts/rollback_update.py):

```bash
# Ubuntu / Linux (systemd service: stop service first, then run CLI rollback as directory owner)
sudo systemctl stop sectortail.service
sudo bash /opt/sectortail/rollback.sh --list       # List available snapshots
sudo bash /opt/sectortail/rollback.sh              # Automatically drops root -> sectortail and restores
sudo systemctl start sectortail.service

# Ubuntu / Linux foreground supervisor or Termux (running from repository root)
bash rollback.sh --list                 # List available snapshots
bash rollback.sh                        # Restore latest snapshot + DB + rebuild
bash rollback.sh --no-db                # Restore code only, keeping current DB
bash rollback.sh --backup-id <id> --skip-build
```

```bat
REM Windows (Command Prompt)
rollback.bat --list
rollback.bat
```

When `rollback.sh` is invoked with `sudo` against a `sectortail`-owned directory, it automatically drops privileges to `sectortail` (guarded against recursion) so restored files and rebuilt `frontend/.next` artifacts remain owned by `sectortail`. After CLI rollback finishes, start SectorTail normally (`sudo systemctl start sectortail.service`, `start-ubuntu-prod.sh`, `start-windows-prod.bat`, or `start-termux-prod.sh`). If you want to remove SectorTail cleanly before a fresh reinstallation, follow [Uninstalling SectorTail](uninstalling.md).

---

## 4. Update Whitelist & Protected User Data

[update_archive.py](../../backend/services/update_archive.py) validates mandatory entries (`backend/main.py`, `frontend/package.json`, `data/app-info.json`, `LICENSE`, `NOTICE`, `README.md`, `data/license/node-licenses.json`, `data/license/python-licenses.json`, plus core Next.js route entries `frontend/src/app/{page,dashboard/page,servers/page,admin/logs/page,admin/update/page}.tsx`), rejects ZipSlip traversal, drive prefixes, and symlinks, enforces the `2 GiB` decompression cap, and isolates root/`backend/` runtime directories cleanly without pruning nested `frontend/src/**/{servers,logs}/` sources:

| Category | Paths | Update Behavior |
|---|---|---|
| **Managed Code (`APP_CODE_TARGETS` / `CLEAN_SYNC_DIRS`)** | **Full bundle (`APP_CODE_TARGETS`)**: `backend/`, `frontend/{src,public,scripts}/`, `data/{lang,license}/`, `scripts/`, `deploy/`, `docs/` (excluding `docs/release/`, `docs/assets/screenshots/`, `backend/tests/`, `frontend/{src/__tests__,e2e}/`, `AGENTS*.md`, `DESIGN*.md`, `sw*.js*`), plus root configs (`.env.example`, `Dockerfile`, `docker-compose.yml`, `pyproject.toml`, `setup-*`, `install-ubuntu-service.sh`, `start-*`, `rollback.*`, `README*`, `LICENSE`, `NOTICE`, etc.)<br>**Stale-file pruning (`CLEAN_SYNC_DIRS`)**: `frontend/{src,public,scripts}`, `backend/{core,routers,services}`, `data/{lang,license}`, `deploy` | Applied from validated archive; obsolete files removed cleanly only within `CLEAN_SYNC_DIRS` |
| **Protected User & Instance Data (`PROTECTED_REL_*`)** | `.env`, `.env.local`, `.env.production`, `data/initial_admin_password.txt`, `data/update_backups/`, `data/update_staging/`, `data/tunnels/`, `servers/`, `backups/`, `data/java/`, `java_runtimes/`, `logs/`, `.venv/`, `venv/`, `env/`, `backend/{.venv,venv,env}/`, `frontend/{node_modules,.next,tsconfig.tsbuildinfo,public/sw*.js*,public/swe-worker-*.js*}`, `data/sftp_host_key`, `data/config/executable_allowlist.json`, custom `data/lang/*.json`, SQLite DB (`data/sector_tail.db*`) | **Never scanned into snapshots or overwritten during updates** |

---

## 5. Version SSOT & GitHub Releases Artifacts

Application name, semantic version, copyright, and license metadata originate solely in [data/app-info.json](../../data/app-info.json). Never hand-edit version strings inside `frontend/package.json`, `frontend/package-lock.json`, `frontend/public/manifest.json`, `frontend/src/lib/appInfo.generated.json`, or `pyproject.toml`.

```bash
# 1. Update data/app-info.json first, then synchronize generated metadata:
node frontend/scripts/sync-app-info.js

# 2. Verify all synced SSOT targets match cleanly (checks 10 files including package-lock.json when present; prints 9 targets):
python3 scripts/check_app_info_sync.py
```

Tagged `v*.*.*` pushes run [.github/workflows/release.yml](../../.github/workflows/release.yml), verifying full test/static/license gates and publishing:
- `SectorTail-v<version>.zip`: Clean application bundle generated via `build_release_archive` ([update_archive.py](../../backend/services/update_archive.py)) excluding tests, `AGENTS*.md`, `DESIGN*.md`, `docs/release/`, `docs/assets/screenshots/`, generated `sw*.js*`, and dev artifacts.
- `SectorTail-v<version>.zip.sha256` & `SHA256SUMS.txt`: Verifiable cryptographic digests.
- `SectorTail-v<version>.python.sbom.cdx.json` & `SectorTail-v<version>.node.sbom.cdx.json`: Validated CycloneDX 1.6 JSON Software Bills of Materials.

> [!TIP]
> For maintainers cutting a new release—including version finalization checklists, documents to update/create, GitHub Releases publishing workflow, extra-asset policy, and in-app Release Notes formatting—follow the authoritative **[Release Guide](release-guide.md)**.
