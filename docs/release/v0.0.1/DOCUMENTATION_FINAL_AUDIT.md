# SectorTail v0.0.1 Documentation Final Audit Report

**Language / 言語**: **English** | [日本語](DOCUMENTATION_FINAL_AUDIT.ja.md)

**v0.0.1 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [README Improvement Plan](README_IMPROVEMENT_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Doc Audit](DOCUMENTATION_FINAL_AUDIT.md) | [README Report](README_IMPROVEMENT_REPORT.md) | [Final Doc Index](FINAL_DOCUMENTATION_INDEX.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md) | [Final Cleanup Report](FINAL_CLEANUP_REPORT.md)

---

## 1. Audit Overview & Constraints

- **Audit Date**: `2026-11-28` (executed after Phases 1–9 implementation and workspace cleanup)
- **Scope**: Cross-verification of all formal Markdown documentation, `docs/design-tokens.json`, and `.github/` templates against actual source files under `backend/`, `frontend/`, `scripts/`, `deploy/`, `data/`, `.github/workflows/`, and OS startup scripts.
- **Strict Read-Only Application Code Constraint**: Zero edits were made to application source code (`backend/core/`, `backend/routers/`, `backend/services/`, `frontend/src/`), scripts (`scripts/*.py`, `setup-*`, `start-*`, `rollback.*`), `.env*`, dependencies, or `data/*` (outside documentation/design-token metadata `docs/design-tokens.json`). Code-side quirks discovered during verification were documented accurately and recorded in §4.

---

## 2. Source-Code Cross-Verification Checklist (11 Audit Domains)

| # | Verification Item | Audit Result | Key Ground-Truth Evidence & Fixes Applied |
|---|---|---|---|
| 1 | **Implemented features only** | **Verified & Fixed** | Aligned Scheduler v2 (next-run evaluation + confirmation gates) vs Alert Rules (`/rules/{id}/dry-run` simulator), exact archive compress (`zip`, `tar.gz`) vs extract (`zip`, `tar.gz`, `tgz`, `7z`, `rar`) + `.tar` import, isometric 3D item/inventory rendering, and explicit Known Limitations (`v0.0.1`). |
| 2 | **API paths, methods & schemas** | **Verified & Fixed** | Verified `42` routers (`44` mounts) / `396` `@router.*` endpoints + `/api/health`; fixed `server.console.read`/`write` permissions, `X-Reauth-Token` list, WS frame schema (`history`/`log`/`server_stopped`/`error`), `POST /download-ticket` `{path, decrypt, password}`, `/api/metrics/*` & `/api/reports/*`, `/api/v1/import/*` routes. |
| 3 | **Database schema & migrations** | **Verified & Fixed** | Verified `38` ORM `Base` models in `backend/models.py` and idempotent `_ensure_column` + `_run_migrations` in `backend/database.py`; removed stale `Alembic` references from `docs/{en,ja}/database.md`. |
| 4 | **Env vars, keys & defaults** | **Verified & Fixed** | Reconciled `backend/core/config.py` and `.env.example`: explicit `12` `IMPORT_*` vars (noting 2 unenforced vars in §4), `CORS_ORIGINS` default, `LOG_LEVEL` names/integers, `METRICS_RETENTION_DAYS` vs `AppSetting`, bounds (`>0`, `>=0`, `1-65535`), plus Docker `PUID`/`PGID`/`TZ`/`HOST`/`PORT`. |
| 5 | **Supported OS & runtime versions** | **Verified & Fixed** | Verified Python `3.11+` (`pyproject.toml`, `setup-ubuntu.sh`), Node.js `20.9+`, Java `8/11/17/21/25`, Android Termux Experimental (`pkg` OpenJDK `21/23/24/25`, `7zip`, `requirements-termux.txt`, no Bedrock/Adoptium). |
| 6 | **Install, start, stop & update reproducibility** | **Verified & Fixed** | Documented `docker-compose.yml` `.env` placeholder `SECRET_KEY` override behavior, `--build` upgrade flow, `user: "0:0"` for `PUID`/`PGID`, `start-*-prod` `--ensure-build` + `/api/system/health` vs Docker `/api/health`, mandatory `.sha256` verification (`400` on missing), `PROTECTED_REL_*`, and same-origin WS (`3000` -> `11443` via proxy; direct `11443` only when `NEXT_PUBLIC_WS_URL`/`API_URL` set). |
| 7 | **Backup & restore match implementation** | **Verified & Fixed** | Verified all `10` destinations (`ADAPTERS` + `cifs` alias -> `SmbStorageAdapter`), `STENC1` AES-256-GCM + Argon2id `.enc` format + legacy Fernet fallback, local root restrictions (`BACKUP_DIR`, `BACKUP_ALLOWED_LOCAL_ROOTS`), and POST download tickets. |
| 8 | **Security constraints accuracy** | **Verified & Fixed** | Verified `12`-char password policy, per-user `User.mfa_policy`, `LoginLockout` scope (`login` + SFTP) vs `10/minute` limit on `/api/auth/mfa/verify`, unconditional loopback/metadata/CGNAT + Modpack CDN SSRF guards (`mod_download_guard.py`), `FORBIDDEN_JVM_ARG_PREFIXES` + `@argfile` block, `0600` Ed25519 SFTP key, `30s` WS vs `60s` download ticket TTL, and full `SECRET_KEY` rotation scope. |
| 9 | **License, copyright & assets accuracy** | **Verified & Fixed** | Verified `data/app-info.json` SSOT (`0.0.1`, `SectorSky`, `2026`, `GPL-3.0-or-later`), `LICENSE`, `NOTICE`, `validate-licenses.js` rules (`ERROR` vs `WARN`), `cyclonedx-py` + `cyclonedx-npm` SBOM commands, and exact `41` visual assets (`26` SVGs + `15` PNGs) in `frontend/public/images/` + `docs/design-tokens.json` (`--radius-5xl`, `--yk-gloss`, `bg-gradient-dark`, `loading-dot`). |
| 10 | **Deprecated / removed references** | **Verified & Fixed** | Converted all `86` broken clickable links to deleted/renamed legacy files in `docs/release/v0.0.1/` into inline code spans and added historical snapshot banners; removed remaining `Alembic` / nonexistent `--verbose` / `/admin/settings` SMTP / `33`-pair stale counts. |
| 11 | **README & AGENTS navigation** | **Verified & Fixed** | Upgraded `README.{md,ja.md}` across all `15` recommended sections and refined `AGENTS.{md,ja.md}` + `{backend,frontend}/AGENTS.{md,ja.md}` with First-Read Order, Task->Docs map, feature preservation, and dependency/license compliance rules. |

---

## 3. Summary of Documentation Fixes & Parity Synchronization

- **`docs/{en,ja}/` Core Guides (17 pairs = 34 files)**: Synchronized technical details and EN/JA parity across `getting-started`, `user-guide`, `import-and-backup`, `automation-and-monitoring`, `deployment`, `operations`, `updating-and-rollback`, `troubleshooting-and-faq`, `architecture`, `development`, `api-and-websocket`, `database`, `configuration`, `security-model`, `testing-and-licensing`, `glossary`, and `index`.
- **Root Governance & Design (`7` pairs + `docs/design-tokens.json` + `.github/` templates)**: Synchronized `DESIGN.{md,ja.md}` and `docs/design-tokens.json` with `globals.css` and `frontend/public/images/`, clarified `SECURITY.{md,ja.md}`, refined `CHANGELOG.{md,ja.md}`, added frontend test commands to `CONTRIBUTING.{md,ja.md}` and `.github/pull_request_template.md`, refined `CODE_OF_CONDUCT.{md,ja.md}`, and fixed GitHub links in `.github/ISSUE_TEMPLATE/bug_report.yml`.
- **Entrypoints (`README.{md,ja.md}`, `AGENTS.{md,ja.md}`, `{backend,frontend}/AGENTS.{md,ja.md}`)**: Fixed same-origin WebSocket & Docker `.env` traps, added 5-step Basic Usage & System Requirements, aligned exact `audit.operations` / `logs/audit/operations_YYYY-MM-DD.log` / `update_archive.py` rules, and linked `FINAL_DOCUMENTATION_INDEX.{md,ja.md}`.
- **Release Suite (`docs/release/v0.0.1/`, 10 pairs = 20 files)**: Eliminated all `86` broken links in the `7` Phase 0/8 files, aligned `AUDIT_EVIDENCE` table columns, updated `RISK_REGISTER` & `RELEASE_CHECKLIST` statuses, and added this audit report pair, the README improvement report pair, and the complete final index pair.

---

## 4. Code-Side Residual Observations (Untouched per Policy)

Because application source code, scripts, `.env*`, and `data/*` were strictly frozen during this documentation audit, the following minor code-side discrepancies remain as read-only observations (and are accurately reflected in documentation where operators could be impacted):

1. **`docker-compose.yml` + `.env.example` `SECRET_KEY` Precedence**: `docker-compose.yml` passes `env_file: .env` before `deploy/docker-entrypoint.sh` runs; if a user copies `.env.example` to `.env` without editing `SECRET_KEY`, the container sees the placeholder and exits instead of auto-generating `data/.env`. *(Mitigated cleanly in `README.{md,ja.md}`, `getting-started.{md,ja.md}`, and `deployment.{md,ja.md}`.)*
2. **Configuration Keys Defined Without Runtime Enforcement (`backend/core/config.py`)**: `IMPORT_MAX_SESSIONS` and `IMPORT_UPLOAD_RATE_LIMIT_BYTES` are validated in `Settings` but not actively enforced in `import_sessions` / `import_upload` in `v0.0.1`. *(Explicitly noted in `configuration.{md,ja.md}` and `import-and-backup.{md,ja.md}`.)*
3. **Metrics Retention Source Discrepancy**: `metrics_retention.retention_cleanup_loop` reads `AppSetting["metrics_retention_days_default"]` (default `30`) rather than `.env` `METRICS_RETENTION_DAYS`. *(Explicitly documented in `automation-and-monitoring.{md,ja.md}` and `configuration.{md,ja.md}`.)*
4. **Static Checker Message Strings**:
   - `scripts/check_design.py` lines `113,118` refer to `DESIGN.md §8` where third-party brand exemption rules live under `§9`.
   - `scripts/check_app_info_sync.py` line `232` prints `"All 9 target files"` while checking `10` dependent files when `frontend/package-lock.json` is present.
5. **Release Archive Policy Nuances (`backend/services/update_archive.py`)**:
   - `REQUIRED_ARCHIVE_FILES` checks `README.md` (while `README.ja.md` is bundled via `APP_CODE_FILES` and asserted in `.github/workflows/release.yml`).
   - `is_release_excluded_rel_path` matches `AGENTS*.md` and `DESIGN*.md` basenames across all directories (`backend/AGENTS*` and `frontend/AGENTS*` are confirmed excluded from release ZIPs alongside root `AGENTS*` / `DESIGN*`, even though `RELEASE_EXCLUDED_REL_PATHS` lists only root filenames).

---

## 5. Final Verification Results & Unverified Items

Final compliance scripts and link/anchor audits executed **after the last documentation edit** (`2026-11-28`):

| Check Command / Auditor | Scope | Result |
|---|---|---|
| `python3 scripts/check_docs_sync.py --strict --require-full-tree` | All `36` bilingual EN/JA pairs (`72` files) | **PASS (`Exit 0`: Verified `36` pairs, `0` issues)** |
| `python3 scripts/check_app_info_sync.py` | SSOT `data/app-info.json` vs `README*` & config targets | **PASS (`Exit 0`: `name=SectorTail`, `version=0.0.1`, `GPL-3.0-or-later`)** |
| `python3 scripts/check_config.py` | `.env.example`, `config.py`, `docs/*/configuration.md` | **PASS (`Exit 0`)** |
| `python3 scripts/check_comments.py --strict` | Bilingual source comments & forbidden phrasing | **PASS (`Exit 0`: Audited `735` files)** |
| `python3 scripts/check_spdx.py` | License & copyright headers | **PASS (`Exit 0`: `757` target files)** |
| `python3 scripts/check_i18n.py` | `data/lang/{en_US,ja_JP}.json`, `i18nFallbacks.ts`, static keys | **PASS (`Exit 0`: `6087` EN / `6087` JA keys, `1145` fallback pairs, `0` missing)** |
| `python3 scripts/check_design.py` | UI tokens & `DESIGN.{md,ja.md}` compliance | **PASS (`Exit 0`)** |
| **Markdown Link & Anchor Scan** | All formal `.md` files (`73` files) & image paths | **PASS (`TOTAL_MD=73`, `BROKEN_LINKS=0`, `BROKEN_ANCHORS=0`)** |
| **Release Archive Dry-Run** | `build_release_archive` into `/tmp` confirming `docs/release/` excluded | **PASS (`774` packaged files, `0` leaked `docs/release/` or `screenshots/`)** |

### Unverified Runtime / External Items

- `[Unverified: Docker image build and live non-root container smoke test, reason: permission denied on /var/run/docker.sock in workspace environment, how to verify: docker compose build && docker compose up -d --build && docker compose ps]`
- `[Unverified: Native Windows 10/11 runtime execution of setup-windows.ps1, start-windows-prod.bat, and rollback.bat, reason: audit host is Linux only, how to verify: run setup-windows.ps1 -> start-windows-prod.bat -> rollback.bat on Windows 10/11]`
- `[Unverified: Physical Android Termux Experimental runtime execution of setup-termux.sh and start-termux-prod.sh, reason: no Android device/Termux environment attached, how to verify: run setup-termux.sh -> start-termux-prod.sh on Android Termux]`
- `[Unverified: Live external S3, Google Drive, OneDrive, Dropbox, FTP/FTPS, SFTP, SMB, WebDAV, Discord Bot, and SMTP server integrations, reason: no external production credentials configured in read-only documentation audit, how to verify: test target connections against staging credentials in Web UI]`
- `[Unverified: Live github.com visual rendering of README.{md,ja.md}, Mermaid diagrams, shields.io badges, and Issue/PR forms, reason: git commit/push and GitHub publication are prohibited in this phase, how to verify: push changes and inspect repository pages in an incognito browser]`
