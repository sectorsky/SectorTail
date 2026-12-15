# SectorTail v0.0.3 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.3 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Release Scope & Objectives

SectorTail **`v0.0.3`** builds upon the `v0.0.2` baseline ([`docs/release/v0.0.2/`](../v0.0.2/FINAL_RELEASE_AUDIT.md)) to deliver four high-impact security, reliability, and multi-instance operability enhancements while preserving full compatibility across **Ubuntu / Linux**, **Windows 10/11**, **Docker**, and **Android Termux (Experimental)**:

- **Target SSOT ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.3"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`.
- **Base Comparison**: `origin/main` (`v0.0.2` baseline) -> `dev` (`v0.0.3` release candidate).
- **Non-Breaking Stewardship**: Existing `data/app-info.json` SSOT workflows, clean archive update contracts ([`update_archive.py`](../../../backend/services/update_archive.py)), RBAC boundaries, and SQLite WAL safety remain 100% intact.

---

## 2. Delivered Architecture & Technical Changes

### 2.1 Docker Node.js 22 LTS Base Image Security Upgrade
1. **Mitigated EOL Node.js 20 Advisories**: Upgraded the frontend build/runtime base image in [`Dockerfile`](../../../Dockerfile) from End-of-Life `node:20-bookworm-slim` to `node:22-bookworm-slim` (Node.js 22 LTS `22.24.0+`, mitigating the December 2026 Node.js vulnerabilities including `CVE-2026-143941`–`CVE-2026-143948`).
2. **Test & Documentation Synchronization**: Updated Docker validation assertions in [`test_docker_and_container_mode.py`](../../../backend/tests/test_docker_and_container_mode.py), root/frontend `AGENTS*.md`, [`docs/en/deployment.md`](../../en/deployment.md), [`docs/ja/deployment.md`](../../ja/deployment.md), and [`CHANGELOG.{md,ja.md}`](../../../CHANGELOG.md).

### 2.2 Bedrock & Multi-Type Download Resilience, Job Cancellation & Startup Reconciliation
1. **Resilient Streaming & Bounded Deadlines ([`server_download.py`](../../../backend/services/server_download.py), [`config.py`](../../../backend/core/config.py))**:
   - Added configurable positive-integer timeout controls (`SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS=30`, `SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS=60`, `SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS=900`).
   - Replaced unthrottled per-chunk SQLite notification writes with `ThrottledSetupNotifier`, fixed the Bedrock size-cap lookup fallback (`IMPORT_MAX_EXTRACT_BYTES`), and implemented HTTP/2-first streaming with automatic IPv4 + HTTP/1.1 transport fallback (`stream_url_to_file_with_resilience`).
   - Eliminated duplicate `create_server` background tasks and ensured corrupt ZIP (`BadZipFile`), timeout, cancellation, and unexpected failures always purge staging artifacts/subprocesses and transition notifications/tasks cleanly.
2. **Cancellation API, Startup Orphan Repair & UI Actions ([`server_download_jobs.py`](../../../backend/services/server_download_jobs.py), [`servers.py`](../../../backend/routers/servers.py))**:
   - Added active job registration, duplicate-download `409` guard, auto-cancellation on server deletion, and `POST /api/servers/{server_id}/download/cancel` (RBAC + `server_download_cancel` audit action) with `TaskManager` `cancelling`/`cancelled` lifecycle states.
   - Added startup `_reconcile_orphaned_job_notifications` reconciliation across `server` / `backup` / `restore` jobs and interactive cancel + `retry_endpoint` UI buttons across `ServerCard` and `NotificationCardItem`.

### 2.3 Cross-Platform Administrator Emergency Recovery
1. **Host-Trusted Core Engine & Expiry ([`admin_recovery_service.py`](../../../backend/services/admin_recovery_service.py), [`auth.py`](../../../backend/routers/auth.py))**:
   - Implemented isolated SQLite WAL recovery restricted strictly to `role == "admin"` (or `--create-admin`), supporting interactive `getpass` resets, `0600` time-limited temporary passwords (`data/admin_recovery_password.txt`, default `ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES=30` via `User.recovery_password_expires_at`), `--reset-mfa` (preserving `mfa_policy`), `--reset-passkeys`, `--reactivate`, `--no-password-reset`, multi-IP `LoginLockout` clearing, and sanitized audit logs (`admin.emergency_recovery`, `auth.recovery_password.expired`).
   - Hardened one-shot `<DATA_DIR>/RESET_ADMIN_REQUEST` startup consumption (`ADMIN_RECOVERY_TRIGGER_ENABLED=true`, symlink & `4096`B checks, plaintext `password=` rejection, unlink-before-DB-write, and `RecoveryError` startup guard).
   - Enforced temporary password expiration in `/login`, MFA pending flows, and SFTP auth, and added microsecond `iat_us` JWT timestamps ([`security.py`](../../../backend/core/security.py), [`session_service.py`](../../../backend/services/session_service.py)) plus immediate Console WebSocket re-verification ([`console.py`](../../../backend/routers/console.py)) closing revoked sessions with `4001`/`4003`.
2. **Multi-Instance Safety & Zero-Leakage Help Modal ([`recover_admin.py`](../../../scripts/recover_admin.py), [`recover-admin.sh`](../../../recover-admin.sh), [`recover-admin.bat`](../../../recover-admin.bat), [`LoginRecoveryHelpModal.tsx`](../../../frontend/src/components/auth/LoginRecoveryHelpModal.tsx))**:
   - Enforced `--db-path` > `--env-file` > `--app-dir` > script root resolution, ambiguous `CWD` rejection (exit `2`), plaintext CLI `--password` rejection (exit `2`), POSIX `root`-to-owner automatic privilege drop + UID mismatch refusal (exit `3`), `--list-admins`, `--dry-run`, pre-write instance fingerprint verification, and read-only login guidance modal without API calls or path disclosure.

### 2.4 Multi-Instance `.env` `APP_PORT` & Next.js Proxy Resolution Fix
1. **Unified Port Precedence**: Updated all development and production launchers (`start-{ubuntu,termux,windows}-{dev,prod}*`), [`startup_supervisor.py`](../../../scripts/startup_supervisor.py), [`deploy/sectortail.service`](../../../deploy/sectortail.service), and [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) to resolve `HOST`/`PORT` > `.env APP_HOST/APP_PORT` > `0.0.0.0`/`11443` cleanly and propagate `APP_PORT`.
2. **Self-Proxy Loop Prevention**: Updated [`frontend/next.config.js`](../../../frontend/next.config.js) (`rewrites()`) and [`frontend/src/lib/api.ts`](../../../frontend/src/lib/api.ts) (`resolveSsrBackendPort()`) to read `NEXT_PUBLIC_API_URL` > `APP_PORT` > `11443` and never read `process.env.PORT` (which [`frontend/scripts/run-next.js`](../../../frontend/scripts/run-next.js) binds to `FRONTEND_PORT`), preventing coexisting instances from colliding on `11443` or looping `/api/*` requests back into Next.js (`ECONNABORTED` / `ECONNRESET`).

---

## 3. Target Repository Artifacts Summary

| Component / Area | Action | Purpose in `v0.0.3` |
|---|---|---|
| [`Dockerfile`](../../../Dockerfile), [`test_docker_and_container_mode.py`](../../../backend/tests/test_docker_and_container_mode.py) | Modified | Node.js `22` LTS container migration & regression test |
| [`server_download.py`](../../../backend/services/server_download.py), [`server_download_jobs.py`](../../../backend/services/server_download_jobs.py), [`servers.py`](../../../backend/routers/servers.py), [`task_manager.py`](../../../backend/services/task_manager.py), [`notification_service.py`](../../../backend/services/notification_service.py), `ServerCard` / `NotificationCard*` | Modified / Created | Download resilience, timeout config, cancellation API/UI, startup orphan reconciliation |
| [`admin_recovery_service.py`](../../../backend/services/admin_recovery_service.py), [`recover_admin.py`](../../../scripts/recover_admin.py), [`recover-admin.sh`](../../../recover-admin.sh), [`recover-admin.bat`](../../../recover-admin.bat), [`LoginRecoveryHelpModal.tsx`](../../../frontend/src/components/auth/LoginRecoveryHelpModal.tsx), `auth` / `security` / `session_service` / `console` / `database` / `update_archive` | Modified / Created | Cross-platform emergency admin recovery, temp password TTL, `iat_us` fix, live WS revocation |
| [`next.config.js`](../../../frontend/next.config.js), [`api.ts`](../../../frontend/src/lib/api.ts), `start-*.{sh,bat}`, [`startup_supervisor.py`](../../../scripts/startup_supervisor.py), [`sectortail.service`](../../../deploy/sectortail.service), [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) | Modified | Multi-instance `.env` `APP_PORT` propagation and Next.js proxy resolution |
| [`data/app-info.json`](../../../data/app-info.json) + synced manifests + EN/JA docs + [`admin-recovery.md`](../../en/admin-recovery.md) + `docs/release/v0.0.3/*` | Modified / Created | `0.0.3` SSOT metadata, bilingual documentation, and 6-pair governance suite |
