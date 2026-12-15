# SectorTail v0.0.3 Quality Assurance & Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.3 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose & Evidence Policy

This Test Plan defines the automated and manual verification gates for **SectorTail `v0.0.3`**. Every verification claim strictly distinguishes directly observed tool executions (`[Verified]`) from host-only, Windows CI, Docker daemon, or post-release GitHub operations (`[Unverified]` / `[Human]`) without extrapolation.

---

## 2. Automated Test Coverage Added for `v0.0.3`

1. **`backend/tests/test_server_download_resilience_and_cancel.py`**: Verifies throttled notification DB progress, HTTP/2-first + IPv4/HTTP/1.1 streaming fallback, connect/stall/total deadlines, corrupt ZIP cleanup, active job deduplication (`409`), `POST /api/servers/{id}/download/cancel`, server-deletion auto-cancel, and startup `_reconcile_orphaned_job_notifications`.
2. **`backend/tests/test_admin_emergency_recovery.py`** (7 tests): Verifies direct & `--generate-password` (`0600`) emergency recovery, policy validation, universal IP lockout cleanup, `token_invalid_before` + `iat_us` same-second login precision, temporary password TTL expiration (`i18n:auth.recovery_password_expired`), `--reset-mfa` / `--reset-passkeys` / `--reactivate` / `--create-admin` / `--no-password-reset`, multi-instance isolation (`--app-dir`, ambiguous `CWD` exit `2`, plaintext `--password` exit `2`), POSIX UID mismatch guard (exit `3`), updater/rollback whitelists, one-shot `RESET_ADMIN_REQUEST` security checks, and live Console WebSocket `4001` revocation.
3. **Expanded [`backend/tests/test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py)** (9 tests) & **`test_docker_and_container_mode.py`**: Verifies `Environment="APP_HOST=0.0.0.0"` / `Environment="APP_PORT=11443"` ordering in [`deploy/sectortail.service`](../../../deploy/sectortail.service), `render_systemd_unit()` substitution in [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh), `HOST`/`PORT` > `.env APP_HOST`/`APP_PORT` launcher/supervisor precedence, `bash -n` across all Ubuntu/Termux scripts, and `node:22-bookworm-slim` base images in [`Dockerfile`](../../../Dockerfile).
4. **Frontend Unit Suites**:
   - `frontend/src/__tests__/ServerDownloadCancel.test.tsx` (3 tests): Immediate cancel & `retry_endpoint` UI actions on `ServerCard` and `NotificationCardItem`.
   - `frontend/src/__tests__/LoginRecoveryHelpModal.test.tsx` (2 tests): Zero-API, zero-path-disclosure read-only guidance modal open/close & `Escape` behavior.
   - `frontend/src/__tests__/nextConfigRewrites.test.ts` (3 tests): Verifies `NEXT_PUBLIC_API_URL` > `APP_PORT` > `11443` rewrite precedence while explicitly ignoring `process.env.PORT='3001'` injected by `run-next.js`.

---

## 3. Mandatory Pre-Release Verification Matrix

| Gate Category | Command | Required Outcome | Target Platform |
|---|---|---|---|
| **SSOT Sync** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`, `version=0.0.3`, 9 targets synced | Cross-platform |
| **Backend Lint & Clean-Room Suite** | `ruff check backend scripts` & clean-room Python `3.12` `pytest -W default backend/tests` | Exit `0`, all 753 tests pass cleanly | Linux & Windows CI |
| **Python Vulnerability Audit** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit -r backend/requirements*.txt` | Exit `0`, `No known vulnerabilities found` | Cross-platform |
| **Static Compliance Suite** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `check_docs_sync.py --check-git-diff origin/main` | All Exit `0`, 0 one-sided doc diffs | Repository-wide |
| **Shell Syntax & Compose** | `bash -n` across all 9 POSIX scripts + `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend CI, E2E & Licenses** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`, 43 Vitest + 4 E2E passed, 0 high/critical CVEs, 0 license warnings/errors | Linux & Windows CI |
| **Archive Dry-Run** | Build `SectorTail-v0.0.3.zip` via `services.update_archive.build_release_archive` | Valid root prefix, mandatory files present, `backend/tests/` & `docs/release/` excluded | Linux / Windows |

---

## 4. Host & Post-Release Unverified Boundaries

The following checks require a live Docker daemon, Windows runners, live host daemon restarts, or GitHub release triggers and remain explicitly tracked:
- Full container image build (`docker build -t sectortail:ci-test .`) on a running Docker daemon (covered by GitHub Actions `security-and-container`).
- Native Windows CI (`windows-latest` Python `3.11`/`3.13`, Node `20.18`/`22`, `recover-admin.bat`, `start-windows-*.bat`) and Android Termux runtime smoke checks.
- Live host restart of `./start-ubuntu-dev.sh` / `/opt/sectortail` `systemd`, `./recover-admin.sh` interactive login smoke test, and live `.github/workflows/release.yml` 5-asset generation after tagging `v0.0.3`.
