# SectorTail v0.0.6 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.6 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Release Scope & Objectives

SectorTail **`v0.0.6`** resolves the online/manual ZIP update build failure caused by inheriting `NODE_ENV=production` during `npm install` (which stripped `devDependencies` such as `@tailwindcss/postcss`), enforces build-time and rollback verification/self-repair, scopes `NODE_ENV=production` strictly to Next.js build/runtime subprocesses across all operating systems, and enhances masked failure diagnostics across **Ubuntu / Linux**, **Windows 10/11**, **Docker**, and **Android Termux (Experimental)**:

- **Target SSOT ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.6"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`.
- **Base Comparison**: `origin/main` (`v0.0.5` / `v0.0.4` baseline) -> `dev` (`v0.0.6` release candidate).
- **Important Upgrade Boundary**: Installations running **`v0.0.4`–`v0.0.5` under Ubuntu `systemd` (`/opt/sectortail`)**, **Android Termux (`start-termux-prod.sh`)**, or with global **`NODE_ENV=production`** inherit `NODE_ENV=production` inside the pre-`v0.0.6` updater process and must upgrade once via CLI/installer (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only && bash setup-ubuntu.sh`, or `git pull --ff-only && bash setup-termux.sh`). Legacy `v0.0.1`–`v0.0.3` installations on all platforms also still require a one-time CLI/installer/Docker upgrade. Once on `v0.0.6`, Web UI `/admin/update` operates cleanly everywhere.

---

## 2. Delivered Technical Changes

### 2.1 Dependency-Only Node Manifest Hashing & Environment Sanitization
1. **Normalized Manifest Dependency Hash ([`update_archive.py`](../../../backend/services/update_archive.py))**:
   - Added `compute_node_manifest_deps_sha256(path)` to exclude app-only `"version"` metadata (`package.json` top-level `"version"` and `package-lock.json` `"version"` / `packages[""].version`) while hashing dependency-affecting keys (`dependencies`, `devDependencies`, `optionalDependencies`, `peerDependencies`, `overrides`, `engines`, `workspaces`).
2. **Environment Variable Stripping & Required Build Package Guard ([`update_service.py`](../../../backend/services/update_service.py))**:
   - Extended `_run_cmd_sync` and `_run_cmd` so `extra_env` entries mapped to `None` remove inherited `NODE_ENV`, `NPM_CONFIG_PRODUCTION`, and `NPM_CONFIG_OMIT` case-insensitively before invoking npm.
   - Added `_find_missing_frontend_build_packages(root)` verifying `(node_modules/<pkg>/package.json).is_file()` for declared build packages (`next`, `@tailwindcss/postcss`, `tailwindcss`, `postcss`, `typescript`, `serwist`) and `_build_npm_install_argv(root, npm_bin)` running `npm ci --include=dev --prefer-offline --no-audit --no-fund` (`--maxsockets=4` on Windows, `npm install --include=dev` fallback when lockfile is absent).

### 2.2 Rollback Verification, Self-Repair & Masked Failure Diagnostics
1. **Strict Auto-Rollback Exit Checks & Dependency Restore ([`update_service.py`](../../../backend/services/update_service.py))**:
   - Updated `_execute_update_pipeline` rollback recovery to verify exit codes on `sync-app-info.js`, conditional `npm ci --include=dev` restoration (when build packages are missing or lockfile deps changed relative to the failed state), and `npm run build`, never reporting `rolled_back=True` if rollback rebuild fails.
   - Added `_log_command_failure` (logging `mask_sensitive_text` scrubbed output up to 6,000 chars via `logger.error`) and `_format_command_failure_summary` prioritizing high-signal error lines (`Error:`, `Cannot find module`, `Failed to compile`, etc.) over trailing stack frames.
2. **CLI Rollback Self-Heal ([`rollback_update.py`](../../../scripts/rollback_update.py))**:
   - Kept `scripts/rollback_update.py` strictly Python stdlib-only and added `_find_missing_frontend_build_packages(project_root)` so CLI rollback automatically repairs missing build dependencies via stripped-env `npm ci --include=dev --prefer-offline` when needed while remaining 100% network-free when all packages are intact.

### 2.3 Multi-OS `NODE_ENV` Scoping & Documentation Parity
1. **Service & Bootstrap Hardening ([`deploy/sectortail.service`](../../../deploy/sectortail.service), [`start-termux-prod.sh`](../../../start-termux-prod.sh), [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh), [`setup-ubuntu.sh`](../../../setup-ubuntu.sh), [`setup-termux.sh`](../../../setup-termux.sh), [`setup-windows.ps1`](../../../setup-windows.ps1))**:
   - Removed service-wide `NODE_ENV=production` from `deploy/sectortail.service` and `start-termux-prod.sh` so `scripts/startup_process_ops.py` scopes `NODE_ENV=production` strictly to Next.js build and runtime subprocesses.
   - Stripped `NODE_ENV` / `NPM_CONFIG_PRODUCTION` / `NPM_CONFIG_OMIT` and passed `--include=dev` during frontend installs in all OS bootstrap scripts (`install-ubuntu-service.sh`, `setup-ubuntu.sh`, `setup-termux.sh`, `setup-windows.ps1`).
2. **SSOT & Release Documentation Parity**:
   - Updated [`data/app-info.json`](../../../data/app-info.json) (`0.0.6`), synced manifests, updated [`CHANGELOG.{md,ja.md}`](../../../CHANGELOG.md), `README*`, `AGENTS*`, `.github/ISSUE_TEMPLATE/bug_report.yml`, [`updating-and-rollback.md`](../../en/updating-and-rollback.md), [`troubleshooting-and-faq.md`](../../en/troubleshooting-and-faq.md), and core permanent guides, plus this 6-pair `docs/release/v0.0.6/` suite.

---

## 3. Target Repository Artifacts Summary

| Component / Area | Action | Purpose in `v0.0.6` |
|---|---|---|
| [`update_archive.py`](../../../backend/services/update_archive.py), [`update_service.py`](../../../backend/services/update_service.py), [`rollback_update.py`](../../../scripts/rollback_update.py) | Modified | Normalized dependency hash, `NODE_ENV` sanitization + `--include=dev`, missing build dep detection/repair, rollback `rc` validation, masked failure logging & error summary |
| [`deploy/sectortail.service`](../../../deploy/sectortail.service), [`start-termux-prod.sh`](../../../start-termux-prod.sh), [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh), `setup-{ubuntu,termux,windows*}` | Modified | Scope `NODE_ENV=production` away from backend updater and sanitize `npm` bootstrap environments across all OSes |
| [`test_system_update.py`](../../../backend/tests/test_system_update.py), [`test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py) | Modified | Automated coverage for normalized hashes, `NODE_ENV` stripping, missing build dep repair, diagnostic error extraction, auto/CLI rollback verification, and unit/script invariants |
| [`data/app-info.json`](../../../data/app-info.json) + synced manifests + EN/JA guides + `docs/release/v0.0.6/*` | Created / Modified | `0.0.6` SSOT metadata, `systemd`/Termux `v0.0.4`–`v0.0.5` upgrade notice, `getPostCssPlugins` FAQ repair steps, and 6-pair release suite |
