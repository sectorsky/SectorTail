# SectorTail v0.0.8 Release Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.8 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Summary Risk Matrix

| Risk ID | Category | Severity | Likelihood | Mitigation / Control | Status |
|---|---|---|---|---|---|
| **R-08-01** | Upgrade Boundary (`v0.0.1`–`v0.0.7` -> `v0.0.8`) | **High** | High (if Web UI used directly from `v0.0.7`) | Prominent upgrade notice added to `CHANGELOG.{md,ja.md}`, `docs/{en,ja}/updating-and-rollback.md`, `troubleshooting-and-faq.md`, and Release Notes directing `v0.0.1`–`v0.0.7` hosts to perform a one-time CLI/installer/Docker upgrade | Mitigated via documentation & recovery steps |
| **R-08-02** | Archive / Sync Route Exclusion Regression | **High** | Low | Root-anchored `PROTECTED_REL_PREFIXES`, `EXCLUDED_BACKEND_TOP_DIRS`, `REQUIRED_FRONTEND_ROUTE_FILES` / `REQUIRED_BUILT_APP_ROUTES` fail-closed guards, `release.yml` extracted-archive `next build`, and Playwright route reload E2E | Mitigated (`test_system_update.py`, `release.yml`, `smoke.spec.ts`) |
| **R-08-03** | Command Palette / Navigation Broken Route | **Low** | Low | Fixed `SERVER_SUBROUTES` (`/backup`, `/analytics?server=<id>` with `menu.metrics.read` guard) and added automated `page.tsx` existence assertion covering `NAV_ITEMS`, `ADMIN_NAV_GROUPS`, and `SERVER_SUBROUTES` | Mitigated (`CommandPaletteRoutes.test.tsx`) |
| **R-08-04** | Unverified Host / CI Boundaries | **Medium** | Unknown | Windows CI matrix, Android Termux runtime, full Docker image build (`DOCKER_DAEMON=DOWN` locally), and live tag `v0.0.8` `release.yml` run remain `[Unverified]` until executed on CI / maintainer hardware | Documented & `[Unverified]` until CI |

---

## 2. Detailed Risk Analysis & Rollback Safeguards

### R-08-01: Mandatory One-Time CLI/Installer/Docker Upgrade from `v0.0.1`–`v0.0.7`
- **Risk**: Running `v0.0.7` (or earlier) backends still hold the old depth-agnostic `EXCLUDED_DIR_NAMES` set in memory. Updating from `v0.0.7` via Web UI `/admin/update` causes the old updater to delete `frontend/src/app/servers/**`, `frontend/src/app/admin/logs/page.tsx`, and `frontend/src/components/logs/*.tsx` even when downloading `SectorTail-v0.0.8.zip`.
- **Mitigation**: Document clear one-time CLI/installer/Docker upgrade commands (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only && bash setup-ubuntu.sh`, `setup-windows.ps1`, `setup-termux.sh`, or `docker compose up -d --build`) in `CHANGELOG`, Release Notes, `updating-and-rollback.md`, and `troubleshooting-and-faq.md`. These commands do not overwrite `servers/`, `backups/`, `data/`, or `.env`.

### R-08-02 & R-08-03: Route Integrity & Rollback Safety
- **Risk**: Future edits to archive exclusion sets, `.dockerignore`, or navigation definitions could silently omit routes or link to non-existent paths.
- **Mitigation**: `update_service.py` checks required routes both before and after `npm run build` and triggers automatic rollback on failure; `release.yml` rebuilds directly from the extracted release ZIP and validates all repository routes in `.next/app-path-routes-manifest.json`; `CommandPaletteRoutes.test.tsx` asserts every sidebar/command-palette target resolves to an actual `page.tsx`.

### R-08-04: Unverified Runtime Environments & Rollback Procedure
- **Rollback Plan**: `.github/workflows/release.yml` publishes SHA-256 verified `SectorTail-v0.0.8.zip` + `.sha256` + `SHA256SUMS.txt`. Once on `v0.0.8`, native installs revert cleanly via `/admin/update` snapshot rollback or `bash rollback.sh` (`rollback.bat` on Windows), and Docker installs revert via the previous tag + `docker compose up -d --build`.
