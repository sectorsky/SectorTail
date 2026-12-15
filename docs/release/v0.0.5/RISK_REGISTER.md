# SectorTail v0.0.5 Release Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.5 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Summary Risk Matrix

| Risk ID | Category | Severity | Likelihood | Mitigation / Control | Status |
|---|---|---|---|---|---|
| **R-05-01** | Database / SQLite Foreign Key Integrity | **High** | Low | `delete_server` removes all dependent records in topological child-to-parent order via ORM `delete(Model)`/`update(Model)` under `PRAGMA foreign_keys=ON` and writes the `server_delete` audit row with `server_id=None` | Mitigated (Pytest lifecycle/FK tests) |
| **R-05-02** | Security / Notification Isolation & Active Task Race | **High** | Low | `DELETE /api/notifications*` restricts access to administrators or personal recipients, preserves `409` on active `running`/`cancelling` jobs, keeps `security` notifications isolated, and logs `AuditAction.NOTIFICATION_DELETE`/`CLEAR` | Mitigated (`test_notification_lifecycle_and_i18n.py` & `TriageAndNotificationCleanup.test.tsx`) |
| **R-05-03** | Upgrade Path / Legacy `v0.0.1`–`v0.0.3` Boundary | **Medium** | **High** | Instances on `v0.0.4` upgrade smoothly via Web UI `/admin/update`; `v0.0.1`–`v0.0.3` builds still hit the legacy `ReauthModal` z-index defect and require one CLI/installer/Docker upgrade. Clearly documented in Release Notes & `updating-and-rollback.md` | Documented & Communicated |
| **R-05-04** | Filesystem / `.part` Cleanup Containment | **Medium** | Low | `cleanup_stale_part_files` resolves server directories via `resolve_within` confinement and deletes only top-level `*.part` artifacts | Mitigated (`server_download_jobs.py` & tests) |
| **R-05-05** | CI / External Runtime Boundaries | **Medium** | Unknown | Local Linux suite, clean-room Python `3.12`, frontend build/unit/E2E, and archive dry-run pass; full `docker build`, Windows CI matrix, and `v0.0.5` live tag release remain tracked under `[Unverified]` until CI completion | `[Unverified]` until CI & maintainer verification |

---

## 2. Detailed Risk Analysis & Rollback Safeguards

### R-05-01 & R-05-04: Incomplete Server Purge, Download Retry & Filesystem Containment
- **Risk**: Orphaned child rows (alert incidents, scheduler confirmations, notification reads, audit rows) or leftover `.part` files could cause HTTP 500 or failed retries when cleaning up interrupted server setups.
- **Mitigation**: `TaskManager.has_active_task_for_server` accepts `task_types`, `purge_server_tasks` clears in-memory tasks, `delete_server` cascades cleanly in child-to-parent dependency order under `PRAGMA foreign_keys=ON`, and `cleanup_stale_part_files` clears confined top-level `.part` artifacts alongside `supersede_failed_server_notifications`.

### R-05-02 & R-05-03: Notification Cleanup RBAC & `v0.0.1`–`v0.0.3` Upgrade Boundary
- **Risk**: Unauthorized users deleting shared notifications or interrupting active download/backup tasks; legacy `v0.0.1`–`v0.0.3` installations expecting Web UI `/admin/update` to reach `v0.0.5` directly.
- **Mitigation**: Strict backend ownership/`409`/`security`-type guards covered by Pytest + Vitest, plus explicit separation in Release Notes, [`CHANGELOG.{md,ja.md}`](../../../CHANGELOG.md), and [`updating-and-rollback.md`](../../en/updating-and-rollback.md) showing direct Web UI updates for `v0.0.4` -> `v0.0.5` and one-time CLI/installer/Docker updates for `v0.0.1`–`v0.0.3`.

### R-05-05: CI & Post-Release Verification / Rollback Safeguards
- **Rollback Plan**: `.github/workflows/release.yml` publishes SHA-256 verified `SectorTail-v0.0.5.zip` + `.sha256` + `SHA256SUMS.txt`; native installs revert cleanly via `/admin/update` rollback or `bash rollback.sh` (`rollback.bat` on Windows), Docker installs revert cleanly via the previous Git tag + `docker compose up -d --build`, and operators decommissioning an installation can follow the new [Uninstalling Guide](../../en/uninstalling.md).
