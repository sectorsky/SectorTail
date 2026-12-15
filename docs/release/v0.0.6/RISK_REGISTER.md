# SectorTail v0.0.6 Release Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.6 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Summary Risk Matrix

| Risk ID | Category | Severity | Likelihood | Mitigation / Control | Status |
|---|---|---|---|---|---|
| **R-06-01** | Upgrade Path / Pre-`v0.0.6` `systemd` & Termux | **High** | **High** | Old `v0.0.4`–`v0.0.5` `systemd` (`/opt/sectortail`) and `start-termux-prod.sh` instances run with `NODE_ENV=production` inherited by the old updater and fail Web UI updates with missing `@tailwindcss/postcss`. Clearly documented one-time CLI/installer upgrade instructions (`sudo bash install-ubuntu-service.sh` / `setup-termux.sh`) alongside recovery FAQ steps | Documented & Communicated |
| **R-06-02** | Build / Missing `devDependencies` Under `NODE_ENV` | **High** | Low | Stripped `NODE_ENV`/`NPM_CONFIG_PRODUCTION`/`NPM_CONFIG_OMIT` in `_run_cmd`, `rollback_update.py`, and all OS bootstrap scripts; switched to `npm ci --include=dev` + `_find_missing_frontend_build_packages`; scoped `NODE_ENV=production` exclusively to Next.js subprocesses | Mitigated (`test_system_update.py` & `test_ubuntu_systemd_service.py`) |
| **R-06-03** | Rollback / Silent Rebuild Failure | **High** | Low | Enforced strict exit code checks on `sync-app-info.js`, conditional `npm ci --include=dev`, and `npm run build` inside `_execute_update_pipeline` automatic rollback and `scripts/rollback_update.py`, ensuring broken rebuilds never mark `rolled_back=True` | Mitigated (`test_build_failure_diagnostics_and_auto_rollback_rc_and_repair`) |
| **R-06-04** | Diagnostics / Truncated Logs & Secret Leaks | **Medium** | Low | Applied `mask_sensitive_text` before logging full command output via `logger.error` and prioritized root error lines in `_format_command_failure_summary` | Mitigated (unit tested + masked) |
| **R-06-05** | CI / Live Host & External Runtime Boundaries | **Medium** | Unknown | Clean-room Python `3.12`, `.venv` full `pytest`, frontend CI/E2E, and `SectorTail-v0.0.6.zip` dry-run pass locally; live `/opt/sectortail` online upgrade, Windows CI, Termux runtime, and full `docker build` await CI / staging verification | `[Unverified]` until CI & maintainer verification |

---

## 2. Detailed Risk Analysis & Rollback Safeguards

### R-06-01 & R-06-02: `devDependencies` Stripping During `v0.0.4`–`v0.0.5` `systemd`/Termux Updates
- **Risk**: Because `deploy/sectortail.service` and `start-termux-prod.sh` previously exported `NODE_ENV=production` at the supervisor/backend level, existing `v0.0.4`–`v0.0.5` installations triggering `/admin/update` prune `devDependencies` (removing `@tailwindcss/postcss`) during the pre-`v0.0.6` updater's `npm install`.
- **Mitigation**: `v0.0.6` fixes both sides (removing parent `NODE_ENV=production` from service/Termux launchers while keeping it inside `startup_process_ops.py` for Next.js subprocesses, AND stripping `NODE_ENV`/`NPM_CONFIG_PRODUCTION`/`NPM_CONFIG_OMIT` + passing `--include=dev` inside all updaters/installers), and Release Notes + [`updating-and-rollback.md`](../../en/updating-and-rollback.md) + [`troubleshooting-and-faq.md`](../../en/troubleshooting-and-faq.md) direct affected `systemd`/Termux users to run one CLI/installer upgrade (`sudo bash install-ubuntu-service.sh`) to reach `v0.0.6`.

### R-06-03 & R-06-04: Silent Rollback Failure & Truncated Diagnostics
- **Risk**: Unchecked `npm run build` calls during auto-rollback previously returned `rolled_back=True` even when `node_modules` remained broken, while `out[-600:]` discarded `Cannot find module` root lines.
- **Mitigation**: Explicit `rc != 0` assertions and missing-package auto-repair in both online/offline auto-rollback and CLI `rollback_update.py`, paired with masked 6,000-char backend logging and keyword-prioritized UI error extraction.

### R-06-05: CI & Post-Release Verification / Rollback Safeguards
- **Rollback Plan**: `.github/workflows/release.yml` publishes SHA-256 verified `SectorTail-v0.0.6.zip` + `.sha256` + `SHA256SUMS.txt`; native installs revert cleanly via `/admin/update` rollback or `bash rollback.sh` (`rollback.bat` on Windows) — now with automatic missing build package restoration — and Docker installs revert via the previous tag + `docker compose up -d --build`.
