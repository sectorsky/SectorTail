# SectorTail v0.0.5 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.5 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Release Scope & Objectives

SectorTail **`v0.0.5`** resolves post-upgrade incomplete Bedrock/Java server deadlocks (HTTP 500 on server delete and retry when idle), gives administrators and users clean controls to delete finished notifications and acknowledge Dashboard Triage failures, exposes one-click ServerCard retry recovery, and adds a complete cross-platform bilingual uninstallation guide across **Ubuntu / Linux**, **Windows 10/11**, **Docker**, and **Android Termux (Experimental)**:

- **Target SSOT ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.5"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`.
- **Base Comparison**: `origin/main` (`v0.0.4` baseline) -> `dev` (`v0.0.5` release candidate).
- **Upgrade Path Notes**: Instances running `v0.0.4` upgrade directly to `v0.0.5` via Web UI `/admin/update` (online update or manual ZIP). Earlier `v0.0.1`–`v0.0.3` installations must still perform a one-time CLI/installer/Docker upgrade to pass the `v0.0.4` `ReauthModal` z-index fix before using Web UI `/admin/update`.

---

## 2. Delivered Technical Changes

### 2.1 Incomplete Server Deletion, Topological FK Cleanup & Download Retry
1. **`TaskManager` Signature & Purge Cleanup ([`task_manager.py`](../../../backend/services/task_manager.py), [`servers.py`](../../../backend/routers/servers.py))**:
   - Added the optional `task_types` filter keyword argument to `TaskManager.has_active_task_for_server`, resolving the `TypeError` (HTTP 500) raised whenever `DELETE /api/servers/{server_id}` or `POST /api/servers/{server_id}/download-jar` was called while no in-memory download task was active.
   - Added `TaskManager.purge_server_tasks(server_id)` to clear residual in-memory task state when deleting a server.
   - Aligned `POST /api/servers/{server_id}/download-jar` RBAC enforcement with `/download/cancel` (`admin`, global `server.update`, or scoped `server.create`).
2. **Topological `PRAGMA foreign_keys=ON` Deletion & Audit Integrity ([`servers.py`](../../../backend/routers/servers.py))**:
   - Updated `delete_server` to remove all dependent records in topological child-to-parent order via ORM `delete(Model)` / `update(Model)` queries (`ServerPortMapping`, `TunnelEndpoint`, metrics/rollups/events/player privacy hashes, `AlertIncidentEntry` -> `AlertIncident` -> `AlertRule`, `SchedulerConfirmation` / `SchedulerExecutionLog` -> `SchedulerProfile`, `ScheduledTask`, `Backup` -> `BackupProfile`, `NotificationRead` -> `Notification`, `RoleServerScope`, delegation grants, tags, Discord credentials, `ImportSession`, and `AuditLog`), recording the `server_delete` audit event with `server_id=None` so deletion succeeds atomically under SQLite FK constraints and publishes `triage.updated` / `notification.deleted` events.
3. **Confined Stale `.part` Cleanup & Direct ServerCard Retry ([`server_download_jobs.py`](../../../backend/services/server_download_jobs.py), [`ServerCard.tsx`](../../../frontend/src/components/server/ServerCard.tsx), [`ServerCardModals.tsx`](../../../frontend/src/components/server/ServerCardModals.tsx), [`useServerCardActions.ts`](../../../frontend/src/components/server/useServerCardActions.ts))**:
   - Added `cleanup_stale_part_files` (using `resolve_within` confinement) and `supersede_failed_server_notifications` when retrying downloads.
   - Extracted card confirmation modals into `ServerCardModals.tsx` (keeping `ServerCard.tsx` under 300 lines) and added a one-click **Retry Download** action on stopped incomplete (`!jar_ready`) server cards.

### 2.2 Notification Deletion API/UI & Dashboard Triage Acknowledgement
1. **Notification Delete / Bulk Clear Endpoints ([`notifications.py`](../../../backend/routers/notifications.py), [`audit_service.py`](../../../backend/services/audit_service.py))**:
   - Added `DELETE /api/notifications/{notification_id}` and `DELETE /api/notifications` (`DELETE /api/notifications/`), permitting administrators or personal notification owners to delete terminal notifications (`success` / `failed` / `cancelled`) while blocking active `running` / `cancelling` jobs (`409`), isolating `security` notifications, and writing `AuditAction.NOTIFICATION_DELETE` / `AuditAction.NOTIFICATION_CLEAR` audit entries.
   - Integrated optimistic removal and bulk **Clear finished** controls across [`NotificationCenter.tsx`](../../../frontend/src/components/NotificationCenter.tsx), [`notifications/page.tsx`](../../../frontend/src/app/notifications/page.tsx), [`NotificationCardItem.tsx`](../../../frontend/src/components/notifications/NotificationCardItem.tsx), [`NotificationCardActions.tsx`](../../../frontend/src/components/notifications/NotificationCardActions.tsx), [`useNotificationActions.ts`](../../../frontend/src/hooks/useNotificationActions.ts), and [`notificationStore.ts`](../../../frontend/src/lib/notificationStore.ts), and exposed **Retry** directly on collapsed failed notifications with `retry_endpoint`.
2. **Triage Filtering & One-Click Acknowledge ([`dashboard_triage_service.py`](../../../backend/services/dashboard_triage_service.py), [`TriageWidget.tsx`](../../../frontend/src/components/dashboard/widgets/TriageWidget.tsx), [`useDashboard.ts`](../../../frontend/src/hooks/useDashboard.ts))**:
   - Updated Dashboard Triage queries to exclude notifications marked read by the user (`NotificationRead`) or flagged `detail.superseded_by_retry == true`.
   - Added `acknowledgeFailedNotification` in `useDashboard.ts` and per-item **Acknowledge** buttons in `TriageWidget.tsx`.

### 2.3 Cross-Platform Uninstallation Documentation & Bilingual Sync
1. **Permanent Guide #20 ([`docs/en/uninstalling.md`](../../en/uninstalling.md), [`docs/ja/uninstalling.md`](../../ja/uninstalling.md))**:
   - Authored symmetric EN/JA guides covering both data-preserving removal and complete purge across Ubuntu `systemd` (`/opt/sectortail`), Ubuntu manual Git/ZIP installs, Windows 10/11, Docker / Docker Compose, and Android Termux.
   - Cross-linked `uninstalling.md` across `README.{md,ja.md}`, `docs/{en,ja}/index.md` (`20` guides), `getting-started.md`, `deployment.md`, `operations.md`, `updating-and-rollback.md`, `troubleshooting-and-faq.md`, `user-guide.md`, and `api-and-websocket.md`, and bumped SSOT/release documentation for `v0.0.5`.

---

## 3. Target Repository Artifacts Summary

| Component / Area | Action | Purpose in `v0.0.5` |
|---|---|---|
| [`task_manager.py`](../../../backend/services/task_manager.py), [`servers.py`](../../../backend/routers/servers.py), [`server_download_jobs.py`](../../../backend/services/server_download_jobs.py) | Modified | `task_types` fix, `purge_server_tasks`, topological FK-safe `delete_server`, `.part` cleanup, supersede & retry RBAC alignment |
| [`notifications.py`](../../../backend/routers/notifications.py), [`dashboard_triage_service.py`](../../../backend/services/dashboard_triage_service.py), [`audit_service.py`](../../../backend/services/audit_service.py) | Modified | `DELETE /api/notifications*` endpoints, `409`/security guards, audit actions, read/superseded Triage exclusion |
| [`ServerCard.tsx`](../../../frontend/src/components/server/ServerCard.tsx), [`ServerCardModals.tsx`](../../../frontend/src/components/server/ServerCardModals.tsx), [`TriageWidget.tsx`](../../../frontend/src/components/dashboard/widgets/TriageWidget.tsx), Notification Center/Page & stores/hooks | Created / Modified | Direct **Retry Download**, Triage **Acknowledge**, notification delete & **Clear finished**, collapsed Retry visibility |
| [`data/lang/{en_US,ja_JP}.json`](../../../data/lang/en_US.json), [`i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts), regression test suites | Created / Modified | Bilingual UI keys & fallbacks + Pytest and Vitest regression tests (`TriageAndNotificationCleanup.test.tsx`, backend lifecycle/dashboard/notification tests) |
| [`docs/en/uninstalling.md`](../../en/uninstalling.md), [`docs/ja/uninstalling.md`](../../ja/uninstalling.md), [`data/app-info.json`](../../../data/app-info.json) + synced manifests + EN/JA docs + `docs/release/v0.0.5/*` | Created / Modified | Cross-platform uninstall guide #20, `0.0.5` SSOT metadata, `.github/ISSUE_TEMPLATE/bug_report.yml`, and 6-pair release suite |
