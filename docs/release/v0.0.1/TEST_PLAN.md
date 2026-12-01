# SectorTail v0.0.1 Quality Assurance & Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.1 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [README Improvement Plan](README_IMPROVEMENT_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Doc Audit](DOCUMENTATION_FINAL_AUDIT.md) | [README Report](README_IMPROVEMENT_REPORT.md) | [Final Doc Index](FINAL_DOCUMENTATION_INDEX.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md) | [Final Cleanup Report](FINAL_CLEANUP_REPORT.md)

> [!NOTE]
> **Historical Phase 0 Snapshot (`2026-11-25`)**: This plan records pre-Phase 1–8 QA baseline metrics and test file rename targets. Renamed legacy test file paths in §2.2 are displayed as inline code spans (`...`). For current post-implementation status, see [DOCUMENTATION_FINAL_AUDIT.md](DOCUMENTATION_FINAL_AUDIT.md) and [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md).

---

## 1. Purpose, Baseline & Evidence Policy

This Test Plan defines all automated and manual verification gates required for SectorTail `v0.0.1`. Every status report MUST separate **Verified Pass**, **Verified Fail**, and **Unverified / Not Executed** (stating the environment limitation and exact verification procedure). Never treat an unexecuted test as passing.

### 1.1 Audited Read-Only Baseline (`HEAD 636241d`, 2026-11-25)

| Area | Command / Check Observed | Observed Result (`[Verified]`) | Notable Caveats / Gaps |
|---|---|---|---|
| **Backend pytest** | `.venv/bin/python -m pytest -o cache_dir=/tmp/sectortail_audit_pytest_cache -q backend/tests` | **651 passed, 3 skipped, 32 warnings** (`53.81s`; 63 files, `26,186` lines) | `conftest.py` omits `await engine.dispose()` (`Event loop is closed` warnings); `item_asset_service.py` tests write into live `data/cache/item_assets/` |
| **Backend Lint** | `ruff check backend scripts --no-cache` | **Exit 0 (Passed)** | Executed in CI (`lint.yml`), but CI omits `pytest` and Python typechecking |
| **Frontend Typecheck & ESLint** | `cd frontend && npx tsc --noEmit && npm run lint` | **Exit 0 (Passed)** | `eslint.config.mjs:12-44` disables `react/*`, `no-explicit-any`, `set-state-in-effect`; running `tsc` dirties tracked `tsconfig.tsbuildinfo` |
| **Frontend Automated Tests** | N/A | **0 tests** (Vitest / Jest / Playwright absent) | Critical release QA gap addressed in Phase 6 |
| **Repo Audit Scripts** | `check_config.py`, `check_comments.py --strict`, `check_design.py`, `check_app_info_sync.py` | **All Exit 0 (Passed)** | `check_comments.py:376` omits `missing_bilingual_files` under `--strict` |
| **Frontend Dep Vulnerabilities** | `cd frontend && npm audit --audit-level=low` | **0 vulnerabilities** | Production + dev dependencies verified clean |
| **Python Dep Vulnerabilities** | `pip-audit` | **`[Unverified]`** | `pip-audit`/`safety` not installed in current host venv; must run in Phase 6/CI |
| **Next.js Production Build** | `cd frontend && npm run build` | **Exit 0** (pre-audit Wave 3 build; needs re-run after v0.0.1 changes) | Not executed inside `.github/workflows/lint.yml` or `release.yml` |
| **i18n Parity** | Python leaf-key comparison of `ja_JP.json` vs `en_US.json` | **6,053 / 6,053 leaf keys match**, `0` missing static `t()` keys | No CI `check_i18n.py`; `i18nFallbacks.ts` drifts (`1,089` JA vs `1,134` EN) |
| **License JSON Validation** | `node frontend/scripts/validate-licenses.js` | **`[Unverified]`** (last report `2026-11-18`: `683` pkgs, `0` errors) | Omitted from `.github/workflows/*.yml`; `audioop-lts` missing in `python-licenses.json`; `72` cross-OS optional npm pkgs missing |

---

## 2. Backend Test Strategy & Test Gap Remediation

### 2.1 Harness & Workspace Hygiene Fixes (Phase 4 & Phase 6)
1. **Dispose Async Engine in Fixture**: Update [`backend/tests/conftest.py`](../../../backend/tests/conftest.py#L28-L40) to close engines via `await engine.dispose()` on teardown, eliminating `RuntimeError: Event loop is closed` thread exceptions.
2. **Isolate Cache Directories in Tests**: Anchor [`backend/services/item_asset_service.py`](../../../backend/services/item_asset_service.py#L30) and [`backend/services/item_icon_queue.py`](../../../backend/services/item_icon_queue.py#L20) to `settings.DATA_DIR` so tests using `tmp_path` never pollute workspace `data/cache/item_assets/`.
3. **Explicit Pytest Metadata**: Add `[tool.pytest.ini_options]` (`asyncio_mode = "strict"`, `testpaths = ["backend/tests"]`) to [`pyproject.toml`](../../../pyproject.toml) and list `pytest`, `pytest-asyncio`, `pip-audit`, and `cyclonedx-bom` in [`backend/requirements-dev.txt`](../../../backend/requirements-dev.txt).
4. **Hardcoded Version Decoupling**: Update `== "0.0.1"` assertions in [`backend/tests/test_app_info.py`](../../../backend/tests/test_app_info.py) and [`backend/tests/test_licenses_api.py`](../../../backend/tests/test_licenses_api.py) to compare dynamically against [`data/app-info.json`](../../../data/app-info.json).

### 2.2 Phase/Wave Test File Renaming Matrix (Phase 1)

| Historical Filename (Removed in Phase 1/6) | Renamed Feature-Based Filename |
|---|---|
| `backend/tests/test_alerts_phase2.py` | [`backend/tests/test_alerts_lifecycle.py`](../../../backend/tests/test_alerts_lifecycle.py) |
| `backend/tests/test_import_phase4.py` | [`backend/tests/test_import_execution.py`](../../../backend/tests/test_import_execution.py) |
| `backend/tests/test_metrics_phase3.py` | [`backend/tests/test_metrics_rollups.py`](../../../backend/tests/test_metrics_rollups.py) |
| `backend/tests/test_metrics_phase5.py` | [`backend/tests/test_metrics_analytics.py`](../../../backend/tests/test_metrics_analytics.py) |
| `backend/tests/test_metrics_phase7.py` | [`backend/tests/test_metrics_reports.py`](../../../backend/tests/test_metrics_reports.py) |
| `backend/tests/test_wave0_fixes.py` | [`backend/tests/test_auth_session_hardening.py`](../../../backend/tests/test_auth_session_hardening.py) |
| `backend/tests/test_wave2_power_features.py` | [`backend/tests/test_server_power_features.py`](../../../backend/tests/test_server_power_features.py) |
| `backend/tests/test_wave3_ux_consistency.py` | [`backend/tests/test_ux_consistency.py`](../../../backend/tests/test_ux_consistency.py) |
| `backend/tests/test_wave5_cpu_and_discord.py` | [`backend/tests/test_cpu_quota_and_discord.py`](../../../backend/tests/test_cpu_quota_and_discord.py) |
| `backend/tests/test_wave6_features.py` | [`backend/tests/test_platform_and_transfer.py`](../../../backend/tests/test_platform_and_transfer.py) |
| `backend/tests/test_v001_essential_features.py` | [`backend/tests/test_core_server_features.py`](../../../backend/tests/test_core_server_features.py) |
| `backend/tests/test_v001_security_and_defects.py` | [`backend/tests/test_security_defects_regression.py`](../../../backend/tests/test_security_defects_regression.py) |

### 2.3 Mandatory New Backend Tests (Phases 2–6)
1. **Console WebSocket Suite (`backend/tests/test_console_websocket.py`)**:
   - Reject raw `mfa_pending`, `reauth`, or revoked JWTs cleanly; require valid single-use WS ticket from `POST /api/console/{server_id}/ws-ticket`.
   - Enforce `Origin` validation, `must_change_password` block, `server.console.read` / `server.console.write` authorization, and non-running server closure code.
2. **`HttpOnly` Cookie, CSRF & Bootstrap Auth (`backend/tests/test_auth_httponly_csrf.py`)**:
   - Verify cookie attributes (`HttpOnly`, `SameSite=Lax`), CSRF rejection (`403`) on missing/mismatched `X-CSRF-Token`, Bearer fallback compatibility, random initial password file (`0600`) creation + unlink upon password change, `must_change_password` gate on REST/SFTP, 12-char password policy, `(username, ip)` lockout isolation, TOTP single-use step tracking, and HKDF + legacy Fernet decryption compatibility.
3. **Security Exploit Regressions (`test_security_defects_regression.py`)**:
   - Negative tests for `server_id="global"` non-admin rejection (`B-03`), `LocalStorageAdapter` & `delete_backup` escape rejection (`B-04`), Modpack/Mod SSRF + CurseForge `overrides` traversal (`B-05`, `H-1`), JVM `@argfile` & non-admin `run.sh` edit block (`B-08`), RBAC/Group/Delegation self-escalation blocks (`H-2`), `clone_server` / Scheduler task permission checks (`H-3`), TAR chained-symlink ZipSlip (`H-4`), SFTP `SFTP_ENABLED=false`, MFA `required` block, lockout, and `0600` key (`H-5`), archive bomb & Bedrock ZIP symlink limits (`H-6`), remote storage SSRF & `BACKUP_ALLOW_PRIVATE_NETWORK` toggle (`H-7`), and authenticated `item_assets` / `player_item_icons` (`M-1`).
4. **Functional & Platform Regressions**:
   - `server_upgrade` failure rollback, Forge version parsing without `jvm_args` bleed, keyword crash auto-restart without `"Failed to open"` false triggers, >64KB console stdout line survival, updater `.zip.sha256` tampering rejection, custom `data/lang/*.json` preservation, mocked Termux `psutil` `PermissionError` guards, and Docker container-mode update guards.

---

## 3. Frontend Test Strategy (Phase 6 — Vitest & Playwright)

Because the frontend currently has **zero** automated tests, Phase 6 establishes both unit/integration tests and browser E2E smoke tests using strictly GPLv3-compatible tooling (`vitest`, `@testing-library/react`, `jsdom`, `@playwright/test` — all MIT / Apache-2.0):

### 3.1 Unit & Component Tests (`frontend/vitest.config.ts`)
- **`src/__tests__/apiCsrf.test.ts`**: Verify `withCredentials: true`, automatic `X-CSRF-Token` injection from `st_csrf_token` cookie on `POST`/`PUT`/`PATCH`/`DELETE`, one-shot `X-Reauth-Token` consumption, trailing-slash strip, and absence of JS `token` cookie writes.
- **`src/__tests__/i18n.test.ts`**: Verify parameter interpolation, `i18n:<key>?param=...` backend message decoding, and fallback key consistency.
- **`src/__tests__/parsersAndBackupPaths.test.ts`**: Verify ANSI 16-color SGR parser, Minecraft `§` MOTD formatter, and recommended backup path tree normalization.

### 3.2 Browser E2E Smoke Suite (`frontend/playwright.config.ts`, `frontend/e2e/smoke.spec.ts`)
- Start test backend + production Next.js server against an isolated temp DB:
  1. Unauthenticated access to `/dashboard` redirects cleanly to `/` login screen.
  2. Public `AboutAppModal` opens before login, displays `SectorSky`, `GPL-3.0-or-later`, Mojang non-affiliation disclaimer, and loads Node/Python OSS attributions without console errors.
  3. Login with generated bootstrap password enforces redirect/lock to `/security` password change; after setting a 12+ character password, `/dashboard` renders cleanly.
  4. Verify responsive desktop (`1440x900`) and mobile (`390x844`) viewports have zero horizontal overflow (`scrollWidth <= innerWidth`) and clean `console.error` = `0`.

---

## 4. Automated Static & Audit Gate Suite

Every CI run (`ci.yml`), pre-release check (`release.yml`), and Phase 8 QA gate runs all of the following commands and expects `Exit 0`:

| Gate Script / Command | Target Verified | Phase 6 Updates |
|---|---|---|
| `python3 scripts/check_app_info_sync.py` | SSOT sync across `app-info.json`, `appInfo.generated.json`, `package*.json`, `manifest.json`, `pyproject.toml`, `README*`, `data/lang/*.json` (`footer`) | Enforce `footer` copyright `"© 2026 SectorSky"` check |
| `python3 scripts/check_config.py` | Env vars alignment between `.env.example`, `backend/core/config.py`, and configuration docs | Update expectations for `SFTP_ENABLED`, `SFTP_HOST`, `BACKUP_ALLOWED_LOCAL_ROOTS`, `BACKUP_ALLOW_PRIVATE_NETWORK` |
| `python3 scripts/check_comments.py --strict` | EN/JA docstrings and no forbidden phase/pre-release phrasing | Fix L376 to fail when `missing_bilingual_files` is non-empty |
| `python3 scripts/check_design.py` | UI design tokens, `dark:` variants, zero disallowed inline HEX | Sync with updated `DESIGN.md` / `docs/design-tokens.json` (`dream-neon-*`) |
| `python3 scripts/check_spdx.py` | Every tracked source/script file carries `SPDX-License-Identifier: GPL-3.0-or-later` | New script (`Phase 1`) |
| `python3 scripts/check_i18n.py` | `data/lang/{en_US,ja_JP}.json` leaf key & placeholder parity, zero missing static `t()` or `i18n:` keys, `i18nFallbacks.ts` parity | New script (`Phase 6`) |
| `python3 scripts/check_docs_sync.py --strict` | Symmetry across root pairs & `docs/{en,ja}/`, mutual EN/JA links, zero broken relative links, structure parity | New script (`Phase 6`) |
| `node frontend/scripts/validate-licenses.js` | Freshness vs `package-lock.json` / `requirements*.txt` + GPLv3 compatibility | Extended checks (`Phase 6`) |
| `ruff check backend scripts` | Backend Python lint (target `py311`) | Updated target `py311` (`Phase 4`) |
| `cd frontend && npx tsc --noEmit && npm run lint && npm run build` | Frontend TS types, ESLint rules, and Next.js + Serwist prod bundle | Add CI execution + check `tsconfig.tsbuildinfo` untracked |
| `pip-audit -r backend/requirements.txt` & `npm audit --audit-level=high` | Dependency CVE verification | Add to `ci.yml` (`Phase 6`) |

---

## 5. CI/CD Pipeline Design (`.github/workflows/`)

- **`ci.yml` (New — Push / Pull Request)**:
  - **Backend Matrix**: `os: [ubuntu-latest, windows-latest]`, `python-version: ["3.11", "3.13"]` -> `ruff`, `pytest -W default`, `check_app_info_sync.py`, `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_docs_sync.py --strict`.
  - **Frontend Matrix**: `os: [ubuntu-latest, windows-latest]`, `node-version: ["20.18", "22"]` -> `npm ci`, `tsc --noEmit`, `npm run lint`, `npm run test:unit`, `npm run build`, `node scripts/validate-licenses.js`, `check_design.py`, plus Ubuntu Playwright E2E smoke.
  - **Security & Container Job** (`ubuntu-latest`): `pip-audit -r backend/requirements.txt`, `pip-audit -r backend/requirements-termux.txt`, `npm audit --audit-level=high`, `docker compose config`, `docker build -t sectortail:ci-test .`.
- **`release.yml` (Hardened — Tag `v*.*.*`)**:
  - Fix L54 diff check to verify `frontend/src/lib/appInfo.generated.json`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/public/manifest.json`, and `pyproject.toml`.
  - Gate archive creation on all static checks, `pytest`, `tsc`, `eslint`, `vitest`, `validate-licenses.js`, and shared `update_archive.py` manifest rules.
  - Require mandatory release files (`backend/main.py`, `frontend/package.json`, `data/app-info.json`, `LICENSE`, `NOTICE`, `README.md`, `README.ja.md`, `data/license/node-licenses.json`, `data/license/python-licenses.json`).
  - Generate `SectorTail-v{version}.zip`, `.zip.sha256`, `SHA256SUMS.txt`, `SectorTail-v{version}.python.sbom.cdx.json`, and `SectorTail-v{version}.node.sbom.cdx.json`.

---

## 6. Cross-Platform & End-to-End Verification Matrix (Phase 8)

| Scenario | Execution Mode | Scope & Pass Criteria | Responsibility |
|---|---|---|---|
| **Clean ZIP First-Run E2E (Ubuntu)** | Automated/Scripted on local Ubuntu | Unpack `SectorTail-v0.0.1.zip`, verify `.sha256`, run `setup-ubuntu.sh` / start, verify random bootstrap password, enforce `/security` password change, create & start MC Paper/Vanilla test server, WS console command + stop, backup & restore, CLI `rollback_update.py` dry run | Agent + Human Review |
| **Docker Compose E2E (Ubuntu)** | Automated/Scripted (`docker compose up -d`) | Verify `/api/health` healthy, non-root `sectortail` user (`id`), persistence across container recreate, `409` guard on in-app ZIP apply, clean `SIGTERM` stop within 90s | Agent (or CI if Docker daemon absent) |
| **PWA & Slow Export Timeout Check** | Browser / Playwright against `next start` | Verify `sw.js` registers, offline fallback `/~offline` renders offline, and `>10s` simulated export/backup download completes without SW abortion | Agent |
| **Windows 10/11 Native Smoke** | CI `windows-latest` + Human Hardware | CI tests + native `setup-windows.ps1`, `start-windows-prod.bat`, server start/stop, local backup drive-letter path, `rollback.bat` | CI (Auto) + Human (Native OS) |
| **Termux Experimental Smoke** | Mocked pytest + Human Android Device | Automated mocked `psutil` `PermissionError` suite; native Android Termux `bash setup-termux.sh`, `Pillow` import check, `./start-termux-prod.sh`, `openjdk` launch | Agent (Mocks) + Human (`[Unverified]` until device test) |
| **External Cloud / NAS Backups** | Explicit Opt-In Sandbox / Human Test | Test S3 (MinIO) / local SFTP backup upload, archive browse/preview, restore, and retention prune | Human / Sandbox (`[Unverified]` without test targets) |
