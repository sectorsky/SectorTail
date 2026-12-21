# SectorTail v0.0.8 Quality Assurance & Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.8 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose & Evidence Policy

This Test Plan defines the automated and manual verification gates for **SectorTail `v0.0.8`**. Every recorded result strictly separates directly executed outputs (`[Verified]`) from Windows CI runners, live Docker daemon builds, Android Termux runtime checks, live host `/opt/sectortail` upgrades, and post-tag GitHub Actions release publishing (`[Unverified]` / `[Human]`).

---

## 2. Automated Test Coverage Added or Updated for `v0.0.8`

### 2.1 Backend Test Suites (`backend/tests/`)
1. **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: Added `test_release_archive_includes_all_repo_app_routes_and_zero_unexpected_drops` (reading `"version"` dynamically from `data/app-info.json`), `test_clean_sync_and_snapshot_preserve_nested_servers_and_logs_sources_while_protecting_runtime_dirs`, and `test_update_pipeline_rejects_missing_routes_and_rolls_back_on_incomplete_route_manifest`, and updated `_base_archive_files()` with `REQUIRED_FRONTEND_ROUTE_FILES`.
2. **[`test_core_reliability_platform_and_updater.py`](../../../backend/tests/test_core_reliability_platform_and_updater.py)**: Updated `_build_local_archive_files()` to include `REQUIRED_FRONTEND_ROUTE_FILES`.
3. **[`test_qa_audit_scripts.py`](../../../backend/tests/test_qa_audit_scripts.py)**: Added `test_check_spdx_collects_nested_servers_and_logs_dirs_in_non_git_tree`.

### 2.2 Frontend Unit & Browser E2E Suites (`frontend/`)
1. **[`CommandPaletteRoutes.test.tsx`](../../../frontend/src/__tests__/CommandPaletteRoutes.test.tsx)** (`3` tests): Verifies every `NAV_ITEMS`, `ADMIN_NAV_GROUPS`, and `SERVER_SUBROUTES` target maps to an existing `frontend/src/app/**/page.tsx`, verifies Backups routes to `/servers/srv-1/backup` and Metrics routes to `/analytics?server=srv-1` (no `/backups` or `/servers/srv-1/metrics`), and verifies `menu.metrics.read` hides the Metrics command for unauthorized non-admins.
2. **[`e2eHelpers.ts`](../../../frontend/e2e/e2eHelpers.ts)** & **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)** (`5` tests): Added test #5 checking client-side sidebar navigation (`/servers`, `/files`, `/analytics`, `/alerts`, `/admin/logs`, `/admin/update`), 29 direct GET HTTP `200` routes, and 3 F5 reloads (`/servers`, `/admin/logs`, `/servers/e2e-demo/logs`) with zero browser/5xx errors, zero Next.js 404 pages, and zero raw `i18n:` keys.

---

## 3. Mandatory Pre-Release Verification Matrix

| Gate Category | Command | Required Outcome | Target Platform |
|---|---|---|---|
| **SSOT Sync & Idempotency** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`, `version=0.0.8`, 9 targets synced, repeat run causes 0 diff | Cross-platform |
| **Backend Lint & Clean-Room Suite** | `.venv/bin/ruff check backend scripts`, `.venv/bin/python -m pytest -W default backend/tests`, & clean-room Python `3.12` `pytest` | Exit `0`, all backend tests pass cleanly | Linux & Windows CI |
| **Python Vulnerability Audit** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements*.txt` | Exit `0`, `No known vulnerabilities found` | Cross-platform |
| **Static Compliance & Stdlib Check** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `--check-git-diff origin/main`, `python3 -S scripts/rollback_update.py --help` | All Exit `0`, zero broken links or one-sided PR diffs | Repository-wide |
| **Shell Syntax & Compose** | `bash -n *.sh deploy/*.sh` + `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend CI, E2E & Licenses** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`, `0` high/critical CVEs, `0` license errors/warnings, `5 passed` E2E | Linux & Windows CI |
| **Extracted-Archive Build, SBOM & Checksum Dry-Run** | Exact `release.yml` build (`SectorTail-v0.0.8.zip`), extracted `next build` verifying `.next/app-path-routes-manifest.json`, CycloneDX `1.6` Python/Node SBOMs, `sha256sum -c` | All 39 pages & 5 log components packaged and emitted, zero dev/test leaks, digests verified `OK` | Linux / CI |

---

## 4. Host & Post-Release Unverified Boundaries

- Full container image build (`docker build -t sectortail:ci-test .`) on a live Docker daemon (verified via GitHub Actions `security-and-container` when daemon unavailable locally).
- Native Windows CI (`windows-latest` Python `3.11`/`3.13`, Node `20.18`/`22`, `setup-windows.ps1`, `start-windows-*.bat`) and Android Termux runtime checks (`setup-termux.sh`, `start-termux-prod.sh`).
- Live staging CLI upgrade from `v0.0.7` -> `v0.0.8`, subsequent Web UI `/admin/update` smoke verification, and `.github/workflows/release.yml` 5-asset publishing on tag `v0.0.8`.
