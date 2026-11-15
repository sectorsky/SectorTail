# Release Process, System Update, Offline ZIP Update & Rollback Guide

> [日本語版](./releasing.md)

This document specifies the official release workflow for `https://github.com/sectorsky/SectorTail`, the Single Source of Truth (SSOT) for application versioning, the `SectorTail-v{version}.zip` archive specification, online and offline (air-gapped) update mechanics, `.env` settings, and emergency CLI rollback procedures.

---

## 1. Single Source of Truth (SSOT) for Versioning

The sole source of truth for SectorTail's version, name, copyright, and license metadata is **`data/app-info.json`**.

### Mandatory Version Bump Workflow

Never edit the version field in `frontend/package.json` or generated files manually. Always follow these steps in order:

```bash
# 1. Update "version" in data/app-info.json (e.g., "0.0.1" -> "0.2.0")

# 2. Synchronize metadata to frontend/package.json and generated assets
node frontend/scripts/sync-app-info.js

# 3. Verify SSOT synchronization across the repository
python3 scripts/check_app_info_sync.py

# 4. Run the design system linter and Python static analysis
python3 scripts/check_design.py
uvx ruff@0.17 check backend scripts/rollback_update.py
```

---

## 2. Publishing GitHub Releases & Automated Packaging

SectorTail assumes end-user environments do **not** have `.git` metadata or the `git` CLI installed. Updates are distributed as clean, self-contained ZIP archives (`SectorTail-v{version}.zip`) attached to GitHub Releases.

### Step-by-Step Release Flow

1. Bump the version in `data/app-info.json`, run `node frontend/scripts/sync-app-info.js` and `python3 scripts/check_app_info_sync.py`, and merge the commit into `main`.
2. If third-party dependencies changed, regenerate OSS license attributions (`data/license/`) per `docs/licensing.en.md`.
3. Create and push a matching SemVer tag (`v*.*.*`):
   ```bash
   git tag v0.2.0
   git push origin v0.2.0
   ```
4. GitHub Actions (`.github/workflows/release.yml`) automatically:
   - Verifies that the Git tag (`v0.2.0`) matches `"version"` in `data/app-info.json` (`0.2.0`).
   - Runs `sync-app-info.js`, `check_app_info_sync.py`, `check_design.py`, and `ruff`.
   - Packages only whitelisted application files into `SectorTail-v{version}.zip` (+ `.sha256` checksum) and self-verifies archive integrity.
   - Publishes the GitHub Release with auto-generated release notes and attached ZIP assets.

---

## 3. `SectorTail-v{version}.zip` Archive Specification

### Required Core Files (Pre-flight Archive Inspection)

Before extracting any update archive (supporting both flat archives and single top-level `SectorTail-v{version}/` directory unwrapping), SectorTail inspects every ZIP entry. Any archive missing **any of these three files** (such as a Minecraft modpack or unrelated ZIP) is immediately rejected with HTTP 400 and deleted:

- `backend/main.py`
- `frontend/package.json`
- `data/app-info.json`

Archives containing Zip Slip path traversal (`..`, absolute paths, Windows drive letters), symbolic links, or corrupted CRC entries are also rejected immediately.

### Whitelisted Application Targets (`APP_CODE_TARGETS`)

Only SectorTail's own code and static assets are backed up (`app_code.zip`) and synced:

- **Directories**:
  - `backend/` (excluding `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.venv/`, `venv/`, `*.db`, etc.)
  - `frontend/src/`, `frontend/public/`, `frontend/scripts/`
  - `data/lang/`, `data/license/` (never the entire `data/` directory)
  - `scripts/`, `deploy/`, `docs/`
- **Files**:
  - `frontend/package.json`, `frontend/package-lock.json`, `frontend/next.config.js`, `frontend/tsconfig.json`, `frontend/postcss.config.js`, `frontend/eslint.config.mjs`, `frontend/next-env.d.ts` (`tsconfig.tsbuildinfo` is excluded)
  - `data/app-info.json`, `data/config/executable_allowlist.default.json`
  - Root configs and scripts (`pyproject.toml`, `uv.lock`, `README.md`, `LICENSE`, `CONTRIBUTING.md`, `AGENTS.md`, `DESIGN.md`, `.env.example`, `setup-*.sh`, `setup-windows.ps1`, `start-*.sh`, `start-*.bat`, `rollback.sh`, `rollback.bat`)

### Protected User Data (Never Scanned or Overwritten)

To prevent multi-GB backups and protect user data, the following paths are **never** walked, copied, or overwritten during updates or rollbacks:

- Minecraft server instances (`servers/` — worlds, JARs, mods, plugins) and server backups (`backups/`)
- Installed Java runtimes (`data/java/`, `java_runtimes/`)
- User secrets and custom settings (`.env`, `data/config/executable_allowlist.json`, `data/sftp_host_key`)
- Management SQLite database files (excluded from code sync; backed up separately as `sectortail.db.bak` via SQLite's online `backup()` API, retaining the latest 2 generations in `data/update_backups/`)
- Virtual environments (`.venv/`, `venv/`), `frontend/node_modules/`, build caches (`frontend/.next/`, `frontend/tsconfig.tsbuildinfo`), and logs (`logs/`)

---

## 4. Smart Build & Offline Manual ZIP Updates

### Smart Dependency Build (Offline-Safe)

To prevent offline updates from failing due to unnecessary network calls:

1. **Python Dependencies**: SHA-256 hashes of `backend/requirements.txt` (`backend/requirements-termux.txt` on Termux) are compared before and after code sync. If unchanged, **`pip install` is skipped**. If changed and `pip install` fails while offline, SectorTail checks whether the existing Python environment already satisfies all required distributions and imports before triggering automatic rollback.
2. **Node Dependencies**: SHA-256 hashes of `frontend/package-lock.json` and `frontend/package.json` are compared. If unchanged and `frontend/node_modules/` exists, **`npm install` is skipped**, proceeding directly to `node frontend/scripts/sync-app-info.js` and `NEXT_TELEMETRY_DISABLED=1 npm run build`.

### Offline Manual ZIP Update Procedure

1. On an internet-connected machine, download `SectorTail-v{version}.zip` from `https://github.com/sectorsky/SectorTail/releases`.
2. Transfer the `.zip` file to a client that can access the SectorTail admin panel.
3. Upload the `.zip` via the System Update page (or `POST /api/system/update/inspect-zip` followed by `POST /api/system/update/apply-zip`), verify the detected target version, and start the update.
4. Once completed, the Backend waits 3 seconds and exits with code **`42`**. The production supervisor script (`start-ubuntu-prod.sh`, `start-termux-prod.sh`, or `start-windows-prod.bat`) stops the running Frontend process tree and **restarts both Backend and Frontend** so Next.js loads the newly built `.next` bundle.

---

## 5. `.env` Configuration Variables

All update settings are read from `.env` via `backend/core/config.py`:

| Variable | Default | Description |
|---|---|---|
| `GITHUB_REPO` | `sectorsky/SectorTail` | Target GitHub repository (`owner/repo`) |
| `GITHUB_API_BASE_URL` | `https://api.github.com` | Base URL for GitHub REST API |
| `GITHUB_TOKEN` | `""` | Optional GitHub Personal Access Token (`Authorization: Bearer <token>` when set; never logged) |
| `UPDATE_CHECK_CACHE_TTL` | `7200` | Cache TTL in seconds for online update checks (default: 2 hours) |
| `UPDATE_MAX_ZIP_SIZE_MB` | `250` | Maximum allowed size (MB) for uploaded or downloaded update ZIP archives |

---

## 6. Emergency CLI Rollback (Git-Independent & Fully Offline)

If any step during update extraction or `npm run build` fails, SectorTail automatically restores `app_code.zip` and `sectortail.db.bak` and keeps the current server running. In the unlikely event that the service fails to boot after an update, run the emergency rollback script from the project root:

### Ubuntu / Linux / Termux

```bash
bash rollback.sh
```

### Windows (Command Prompt / PowerShell)

```bat
rollback.bat
```

### CLI Options (`scripts/rollback_update.py`)

- `bash rollback.sh --list`: List available backup snapshots in `data/update_backups/` (up to the latest 2 generations).
- `bash rollback.sh --no-db`: Restore application code and rebuild the frontend without overwriting the SQLite database.
- `bash rollback.sh --backup-id backup_0.0.1_...`: Restore a specific backup generation.
- `bash rollback.sh --skip-build`: Restore code and database files without running `npm run build`.
