# SectorTail v0.0.6 Quality Assurance & Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.6 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose & Evidence Policy

This Test Plan defines the automated and manual verification gates for **SectorTail `v0.0.6`**. Every claim strictly separates directly executed verification outputs (`[Verified]`) from Windows CI runners, live Docker daemon builds, Android Termux runtime checks, live host `/opt/sectortail` online updates, and post-tag GitHub Actions release infrastructure (`[Unverified]` / `[Human]`).

---

## 2. Automated Test Coverage Added or Updated for `v0.0.6`

1. **[`backend/tests/test_system_update.py`](../../../backend/tests/test_system_update.py)** (`11` tests total):
   - `test_node_manifest_hash_ignores_app_version_and_strips_node_env`: Verifies `compute_node_manifest_deps_sha256` ignores app `"version"` bumps in `package.json` / `package-lock.json` (`packages[""].version`), detects real dependency changes, and `_run_cmd_sync` removes `NODE_ENV`, `NPM_CONFIG_PRODUCTION`, and `NPM_CONFIG_OMIT` when mapped to `None`.
   - `test_update_version_bump_skips_npm_and_repairs_missing_dev_deps_with_sanitized_env`: Verifies missing declared build dependencies (`@tailwindcss/postcss`) trigger `npm ci --include=dev` with `NODE_ENV` stripped, while subsequent version-only bumps cleanly skip npm.
   - `test_build_failure_diagnostics_and_auto_rollback_rc_and_repair`: Verifies root `Cannot find module '@tailwindcss/postcss'` errors survive >1,000-char stack traces, auto-rollback checks `npm run build` exit codes (`rolled_back=False` when broken) and repairs missing `devDependencies` with `--include=dev`, and CLI `scripts/rollback_update.py` repairs missing build packages while staying offline when intact.
2. **[`backend/tests/test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py)** (`10` tests total):
   - Updated `test_deploy_systemd_unit_hardening_and_env_order` asserting `Environment="NODE_ENV=production"` is excluded from `deploy/sectortail.service`.
   - Added `test_setup_and_launcher_scripts_protect_frontend_dev_dependencies` verifying `install-ubuntu-service.sh`, `setup-ubuntu.sh`, `setup-termux.sh`, `setup-windows.ps1`, `start-termux-prod.sh`, and `scripts/startup_process_ops.py` isolate `NODE_ENV=production` away from npm installs.

---

## 3. Mandatory Pre-Release Verification Matrix

| Gate Category | Command | Required Outcome | Target Platform |
|---|---|---|---|
| **SSOT Sync** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`, `version=0.0.6`, 9 targets synced | Cross-platform |
| **Backend Lint & Clean-Room Suite** | `ruff check backend scripts`, `.venv` Python, & clean-room Python `3.12` `pytest -W default backend/tests` | Exit `0`, all `762` tests pass cleanly | Linux & Windows CI |
| **Python Vulnerability Audit** | `uv run --no-project --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements*.txt` | Exit `0`, `No known vulnerabilities found` | Cross-platform |
| **Static Compliance & Stdlib Check** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `--check-git-diff origin/main`, `python3 -S scripts/rollback_update.py --help` | All Exit `0`, zero broken links or one-sided doc diffs | Repository-wide |
| **Shell Syntax & Compose** | `bash -n` across `12` POSIX scripts + `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend CI, E2E & Licenses** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`, `52` Vitest + `4` E2E passed, `0` high/critical CVEs, `0` license errors/warnings | Linux & Windows CI |
| **Archive Dry-Run** | Build `SectorTail-v0.0.6.zip` via `services.update_archive.build_release_archive` | Valid root prefix (`SectorTail-v0.0.6/`), `version=0.0.6`, sanitized `sectortail.service`, `backend/tests/` & `docs/release/` excluded | Linux / Windows |

---

## 4. Host & Post-Release Unverified Boundaries

- Full container image build (`docker build -t sectortail:ci-test .`) on a live Docker daemon (verified via GitHub Actions `security-and-container`).
- Native Windows CI (`windows-latest` Python `3.11`/`3.13`, Node `20.18`/`22`, `setup-windows.ps1`, `start-windows-*.bat`) and Android Termux runtime checks (`setup-termux.sh`, `start-termux-prod.sh`).
- Live staging verification of `v0.0.4`/`v0.0.5` `/opt/sectortail` CLI upgrade -> `v0.0.6` -> Web UI `/admin/update`, plus `.github/workflows/release.yml` 5-asset publishing on tag `v0.0.6`.
