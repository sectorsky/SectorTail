# Updating, Packaging & Rollback Guide (`docs/en/updating-and-rollback.md`)

> **Language / 言語**: **English** | [日本語](../ja/updating-and-rollback.md)

This guide defines SectorTail's version Single Source of Truth (SSOT), release archive artifacts (ZIP, SHA-256 checksums, CycloneDX SBOMs), online/offline/container upgrade paths, protected user data boundaries, and emergency CLI rollback.

---

## 1. Version Single Source of Truth (`data/app-info.json`)

Application name, semantic version, copyright, and license metadata originate solely in [data/app-info.json](../../data/app-info.json). Never hand-edit version strings inside `frontend/package.json`, `frontend/package-lock.json`, `frontend/public/manifest.json`, `frontend/src/lib/appInfo.generated.json`, or `pyproject.toml`.

```bash
# 1. Update data/app-info.json first, then synchronize generated metadata:
node frontend/scripts/sync-app-info.js

# 2. Verify all synced SSOT targets match cleanly (checks 10 files including package-lock.json when present; prints 9 targets):
python3 scripts/check_app_info_sync.py
```

---

## 2. GitHub Releases & Supply-Chain Artifacts

Tagged `v*.*.*` pushes run [.github/workflows/release.yml](../../.github/workflows/release.yml), verifying full test/static/license gates and publishing:
- `SectorTail-v<version>.zip`: Clean application bundle generated via `build_release_archive` ([update_archive.py](../../backend/services/update_archive.py)) excluding tests, `AGENTS*.md`, `DESIGN*.md`, `docs/release/`, `docs/assets/screenshots/`, generated `sw*.js*`, and dev artifacts.
- `SectorTail-v<version>.zip.sha256` & `SHA256SUMS.txt`: Verifiable cryptographic digests.
- `SectorTail-v<version>.python.sbom.cdx.json` & `SectorTail-v<version>.node.sbom.cdx.json`: Validated CycloneDX 1.6 JSON Software Bills of Materials.

---

## 3. Online, Offline ZIP & Container Upgrade Paths

- **Online Update (`/admin/update`, `GET /api/system/update/check` -> `POST /api/system/update/apply`)**: Fetches release metadata from `GITHUB_REPO`, **mandatorily** verifies archive checksums (`<archive>.sha256` or `SHA256SUMS.txt` / `SHA256SUM.txt` — failing closed with HTTP `400` `i18n:update.checksum_missing` if missing), snapshots current application code (`app_code.zip`) plus SQLite database (`sectortail.db.bak`) into `data/update_backups/`, performs clean sync, runs smart build checks, and triggers restart exit code `42` handled by `start-*-prod` / `systemd`.
- **Container Mode Protection (`SECTOR_TAIL_CONTAINER`)**: Inside Docker containers (`SECTOR_TAIL_CONTAINER=1` or `/.dockerenv`), in-place ZIP update and rollback endpoints intentionally return **HTTP `409`** (`i18n:update.container.blocked_error`). Upgrade local-build Compose deployments via `git pull && docker compose up -d --build` (or `docker compose pull && docker compose up -d` if pulling from your own container registry).
- **Offline Manual ZIP Update (`POST /api/system/update/inspect-zip` -> `POST /api/system/update/apply-zip`)**:
  1. Download `SectorTail-v<version>.zip` and its `.sha256` digest on an internet-connected host and verify checksum integrity before transfer.
  2. Upload the ZIP under `/admin/update` (max size governed by `UPDATE_MAX_ZIP_SIZE_MB=250`).
  3. SectorTail compares SHA-256 hashes of `backend/requirements*.txt` and `frontend/package*.json`: when unchanged, `pip install` and `npm install` are skipped so offline rebuilds succeed cleanly.

> [!IMPORTANT]
> If upgrading offline across versions that add **new** Python or npm dependencies, pre-populate local wheels/npm caches or prepare dependencies on a connected host beforehand; if dependency resolution fails, the updater automatically rolls back to the pre-update snapshot.

---

## 4. Update Whitelist & Protected User Data

[update_archive.py](../../backend/services/update_archive.py) validates mandatory entries (`backend/main.py`, `frontend/package.json`, `data/app-info.json`, `LICENSE`, `NOTICE`, `README.md`, `data/license/node-licenses.json`, `data/license/python-licenses.json`), rejects ZipSlip traversal, drive prefixes, and symlinks, enforces the `2 GiB` decompression cap, and isolates runtime directories cleanly:

| Category | Paths | Update Behavior |
|---|---|---|
| **Managed Code (`APP_CODE_TARGETS` / `CLEAN_SYNC_DIRS`)** | **Full bundle (`APP_CODE_TARGETS`)**: `backend/`, `frontend/{src,public,scripts}/`, `data/{lang,license}/`, `scripts/`, `deploy/`, `docs/` (excluding `docs/release/`, `docs/assets/screenshots/`, `backend/tests/`, `frontend/{src/__tests__,e2e}/`, `AGENTS*.md`, `DESIGN*.md`, `sw*.js*`), plus root configs (`.env.example`, `Dockerfile`, `docker-compose.yml`, `pyproject.toml`, `setup-*`, `start-*`, `rollback.*`, `README*`, `LICENSE`, `NOTICE`, etc.)<br>**Stale-file pruning (`CLEAN_SYNC_DIRS`)**: `frontend/{src,public,scripts}`, `backend/{core,routers,services}`, `data/{lang,license}` | Applied from validated archive; obsolete files removed cleanly only within `CLEAN_SYNC_DIRS` |
| **Protected User & Instance Data (`PROTECTED_REL_*`)** | `.env`, `.env.local`, `.env.production`, `data/initial_admin_password.txt`, `data/update_backups/`, `data/update_staging/`, `servers/`, `backups/`, `data/java/`, `java_runtimes/`, `logs/`, `.venv/`, `venv/`, `backend/{.venv,venv}/`, `frontend/{node_modules,.next,tsconfig.tsbuildinfo,public/sw*.js*,public/swe-worker-*.js*}`, `data/sftp_host_key`, `data/config/executable_allowlist.json`, custom `data/lang/*.json`, SQLite DB (`data/sector_tail.db*`) | **Never scanned into snapshots or overwritten during updates** |

---

## 5. Emergency CLI Rollback (Offline Recovery)

If an update fails to boot, restore the most recent snapshot (`data/update_backups/`, retaining recent backup generations) offline without Git using the root CLI wrappers around [scripts/rollback_update.py](../../scripts/rollback_update.py):

```bash
# Ubuntu / Linux / Termux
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
