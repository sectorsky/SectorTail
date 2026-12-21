# SectorTail v0.0.8 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.8 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Release Scope & Objectives

SectorTail **`v0.0.8`** resolves the production `404 This page could not be found.` defect affecting **Server Management (`/servers` & `/servers/[id]/*`)** and **System Logs (`/admin/logs`)** after Web UI `/admin/update`, fixes the **Command Palette** per-server subroute 404 bug (`/backups` -> `/backup` and `/metrics` -> `/analytics?server=<id>`), adds fail-closed route integrity guards across archive packaging/build/rollback, and establishes 3-layer recurrence prevention across **Ubuntu / Linux**, **Windows 10/11**, **Docker**, and **Android Termux (Experimental)**:

- **Target SSOT ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.8"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`.
- **Base Comparison**: `origin/main` (`v0.0.7` baseline) -> `dev` (`v0.0.8` release candidate).
- **Upgrade Boundary**: Because **`v0.0.1`–`v0.0.7`** running backends still execute the depth-agnostic `EXCLUDED_DIR_NAMES` filter inside `apply_clean_sync()`, upgrading to **`v0.0.8`** requires a one-time CLI/installer/Docker upgrade (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only && bash setup-ubuntu.sh`, `setup-windows.ps1`, `setup-termux.sh`, or `docker compose up -d --build`). Once on `v0.0.8`, Web UI `/admin/update` and snapshot rollbacks preserve all 39 routes safely.

---

## 2. Delivered Technical Changes

### 2.1 Root-Scoped Archive Exclusions & Fail-Closed Route Guards
1. **Archive & Clean-Sync Filter Fix ([`update_archive.py`](../../../backend/services/update_archive.py), [`rollback_update.py`](../../../scripts/rollback_update.py), [`.dockerignore`](../../../.dockerignore), [`check_spdx.py`](../../../scripts/check_spdx.py))**:
   - Removed `"servers"`, `"backups"`, `"java_runtimes"`, `"logs"`, and `"env"` from the depth-agnostic `EXCLUDED_DIR_NAMES` set so nested source trees (`frontend/src/app/servers/**` 12 pages, `frontend/src/app/admin/logs/page.tsx`, and `frontend/src/components/logs/*.tsx` 5 components — 18 files total) are always included and preserved.
   - Scoped runtime exclusions strictly to repository root (`PROTECTED_REL_PREFIXES` including `"env/"`, `"backend/env/"`, `"data/tunnels/"`) and `backend/` top level (`EXCLUDED_BACKEND_TOP_DIRS`), aligned stdlib-only `scripts/rollback_update.py`, anchored `.dockerignore` entries with leading `/`, and scoped `scripts/check_spdx.py` pruning to root/backend top level so nested frontend sources are always audited outside Git.
2. **Pre/Post-Build Manifest Validation ([`update_archive.py`](../../../backend/services/update_archive.py), [`update_service.py`](../../../backend/services/update_service.py))**:
   - Added `REQUIRED_FRONTEND_ROUTE_FILES` (`page.tsx`, `dashboard/page.tsx`, `servers/page.tsx`, `admin/logs/page.tsx`, `admin/update/page.tsx`) into `REQUIRED_ARCHIVE_FILES` (`13` mandatory files total) and `REQUIRED_BUILT_APP_ROUTES` (`"/"`, `"/dashboard"`, `"/servers"`, `"/admin/logs"`, `"/admin/update"`).
   - Added `_verify_frontend_routes_present(root)` before `npm run build` and `_verify_built_route_manifest(root)` after `npm run build` inside `_run_smart_dependencies_and_build()`, raising `RuntimeError` to trigger automatic rollback if any required route is missing.

### 2.2 3-Layer Recurrence Prevention
1. **Backend Regression Tests ([`test_system_update.py`](../../../backend/tests/test_system_update.py), [`test_core_reliability_platform_and_updater.py`](../../../backend/tests/test_core_reliability_platform_and_updater.py), [`test_qa_audit_scripts.py`](../../../backend/tests/test_qa_audit_scripts.py))**:
   - Added assertions verifying every tracked in-scope file (including all 39 App Router pages and 5 log components) is included in release archives, clean syncs/snapshots preserve nested sources while protecting runtime directories, missing route manifests trigger rollback, and `check_spdx.py` audits nested `servers`/`logs` directories without `.git`.
   - Updated `test_release_archive_includes_all_repo_app_routes_and_zero_unexpected_drops` to read `"version"` dynamically from `data/app-info.json`.
2. **Release CI Extracted-Archive Build Check ([`.github/workflows/release.yml`](../../../.github/workflows/release.yml))**:
   - Extended `Build clean release archive` to assert every repository `frontend/src/app/**/page.tsx` and `frontend/src/components/logs/*.tsx` exists inside `SectorTail-v<ver>.zip`, extract the ZIP into `.tmp-release-qa/archive-verify`, run `NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production npm run build`, and verify `.next/app-path-routes-manifest.json` emits 100% of repository routes.
3. **Playwright Production Route & Reload E2E ([`e2eHelpers.ts`](../../../frontend/e2e/e2eHelpers.ts), [`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts))**:
   - Extracted shared browser error tracking, raw `i18n:` leak checking, Next.js 404 detection, and synthetic `e2e-demo` API mocks (including `/api/files/e2e-demo/*`) into `e2eHelpers.ts`, and added test #5 verifying client-side sidebar clicks, 29 direct GET HTTP `200` routes, and 3 F5 reloads (`/servers`, `/admin/logs`, `/servers/e2e-demo/logs`).

### 2.3 Command Palette Per-Server Subroute 404 Fix
- Updated [`sidebarNavConfig.ts`](../../../frontend/src/components/layout/sidebarNavConfig.ts) with `ServerSubroute` and `resolveServerSubrouteHref`, changing `/backups` to `/backup` and routing `/metrics` to `/analytics?server=<id>` gated by `menu.metrics.read`.
- Updated [`CommandPaletteModal.tsx`](../../../frontend/src/components/layout/CommandPaletteModal.tsx) to respect `requiredPermission` and use `resolveServerSubrouteHref`, and added [`CommandPaletteRoutes.test.tsx`](../../../frontend/src/__tests__/CommandPaletteRoutes.test.tsx) validating every navigation/palette destination against real `frontend/src/app/**/page.tsx` files.

---

## 3. Target Repository Artifacts Summary

| Component / Area | Action | Purpose in `v0.0.8` |
|---|---|---|
| [`update_archive.py`](../../../backend/services/update_archive.py), [`update_service.py`](../../../backend/services/update_service.py), [`rollback_update.py`](../../../scripts/rollback_update.py), [`check_spdx.py`](../../../scripts/check_spdx.py), [`.dockerignore`](../../../.dockerignore) | Modified | Root-scoped runtime exclusions, `REQUIRED_FRONTEND_ROUTE_FILES` / `REQUIRED_BUILT_APP_ROUTES` fail-closed guards, aligned SPDX audit & Docker ignore |
| [`sidebarNavConfig.ts`](../../../frontend/src/components/layout/sidebarNavConfig.ts), [`CommandPaletteModal.tsx`](../../../frontend/src/components/layout/CommandPaletteModal.tsx) | Modified | Fix `/backups` -> `/backup` and `/metrics` -> `/analytics?server=<id>` with `menu.metrics.read` permission gating |
| [`test_system_update.py`](../../../backend/tests/test_system_update.py), [`test_core_reliability_platform_and_updater.py`](../../../backend/tests/test_core_reliability_platform_and_updater.py), [`test_qa_audit_scripts.py`](../../../backend/tests/test_qa_audit_scripts.py), [`CommandPaletteRoutes.test.tsx`](../../../frontend/src/__tests__/CommandPaletteRoutes.test.tsx) | Created / Modified | Regression coverage for archive inclusions, rollback guards, SPDX scanning, and real App Router route mapping |
| [`.github/workflows/release.yml`](../../../.github/workflows/release.yml), [`e2eHelpers.ts`](../../../frontend/e2e/e2eHelpers.ts), [`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts) | Created / Modified | Extracted-archive production `next build` route gate and Playwright navigation/direct/reload 200 smoke checks |
| [`data/app-info.json`](../../../data/app-info.json) + synced manifests + EN/JA docs + `docs/release/v0.0.8/*` | Created / Modified | `0.0.8` SSOT metadata, `CHANGELOG` promotion, `v0.0.1`–`v0.0.7` upgrade notice, and 6-pair `v0.0.8` release suite |
