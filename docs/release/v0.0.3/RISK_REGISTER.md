# SectorTail v0.0.3 Release Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.3 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Summary Risk Matrix

| Risk ID | Category | Severity | Likelihood | Mitigation / Control | Status |
|---|---|---|---|---|---|
| **R-03-01** | Security / Base Image | **High** | Low | Upgraded `Dockerfile` builder & runtime to `node:22-bookworm-slim` (Node.js 22 LTS `22.24.0+`) addressing `CVE-2026-143941`–`143948` | Mitigated (`test_docker_and_container_mode.py`) |
| **R-03-02** | Availability / Server Setup | **High** | Medium | Added HTTP/2-first + automatic IPv4/HTTP/1.1 fallback (`stream_url_to_file_with_resilience`), connect/stall/total timeouts, job cancellation, temp cleanup, and startup orphan repair | Mitigated (`test_server_download_resilience_and_cancel.py`) |
| **R-03-03** | Security / Admin Recovery | **Critical** | Low | Host-trusted CLI (`getpass`, plaintext `--password` rejected, admin-only, universal lockout clear + session/WS revocation) + unlink-before-DB-write `RESET_ADMIN_REQUEST` (`O_NOFOLLOW`, `password=` blocked) | Mitigated (`test_admin_emergency_recovery.py`) |
| **R-03-04** | Database / POSIX WAL Lock | **High** | Low | `recover-admin.sh` drops `root` -> DB owner (`runuser`/`gosu`/`sudo`) with recursion guard; Python refuses UID mismatch (exit `3`) and clamps SQLite files to `0600` | Mitigated (`test_admin_emergency_recovery.py`) |
| **R-03-05** | Multi-Instance Routing | **High** | Low | CLI enforces `--db-path` > `--env-file` > `--app-dir` + ambiguous `CWD` guard; launchers propagate `.env` `APP_PORT` and `next.config.js` ignores `run-next.js`'s `PORT` | Mitigated (`test_ubuntu_systemd_service.py`, `nextConfigRewrites.test.ts`) |
| **R-03-06** | Auth / Same-Second Login | **Medium** | Low | Added microsecond `iat_us` claim alongside standard integer `iat` so immediate logins within the same second after session invalidation succeed cleanly | Mitigated (`test_admin_emergency_recovery.py`) |
| **R-03-07** | Container / External Runtimes | **Medium** | Unknown | Local sandbox lacks live Docker daemon (`unix:///home/.../.docker/desktop/docker.sock` absent), Windows runners, and live PID 1 `systemd` mutation | `[Unverified]` until CI PR/tag & maintainer verification |

---

## 2. Detailed Risk Analysis & Rollback Safeguards

### R-03-01 & R-03-02: Container CVE Exposure & Hanging Server Downloads
- **Risk**: EOL `node:20-bookworm-slim` carried known CVEs, while dual-stack/HTTP/2 CDN stalls and unthrottled SQLite progress notifications could leave server creation tasks permanently stuck in `running`.
- **Mitigation**: `Dockerfile` runs on `node:22-bookworm-slim`; [`server_download.py`](../../../backend/services/server_download.py) enforces bounded deadlines (`SERVER_DOWNLOAD_*_TIMEOUT_SECONDS`), fallback transport retries, active job cancellation, and `_reconcile_orphaned_job_notifications` recovery on startup.

### R-03-03, R-03-04 & R-03-06: Privileged Account Recovery & SQLite Ownership Integrity
- **Risk**: Unauthenticated web password resets or persistent reset environment variables introduce severe compromise vectors, running SQLite recovery as `root` corrupts `sectortail` WAL/SHM ownership, and integer-second `iat` vs microsecond `token_invalid_before` caused immediate post-reset logins within 1s to fail with `401`.
- **Mitigation**: Zero web reset endpoint exists (`LoginRecoveryHelpModal` is read-only), `RESET_ADMIN_REQUEST` is consumed before SQLite mutation, `recover-admin.sh` / [`admin_recovery_service.py`](../../../backend/services/admin_recovery_service.py) enforce UID parity and `0600` files, and `iat_us` prevents sub-second false revocation.

### R-03-05 & R-03-07: Multi-Instance Port Collisions & Release Rollback
- **Risk**: Unattended `PORT=11443` defaults or reading `process.env.PORT` inside Next.js rewrites caused self-proxy `ECONNABORTED` loops and cross-instance misrouting when `.env` `APP_PORT` differed from `11443`.
- **Rollback Plan**: Releases produce immutable `SectorTail-v0.0.3.zip` + `.sha256` + `SHA256SUMS.txt` artifacts; native installs can downgrade cleanly via `/admin/update` rollback or `bash rollback.sh` (`rollback.bat` on Windows), while Docker users redeploy the previous Git tag via `docker compose up -d --build`.
