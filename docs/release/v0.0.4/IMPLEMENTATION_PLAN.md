# SectorTail v0.0.4 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.4 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Release Scope & Objectives

SectorTail **`v0.0.4`** resolves the online update execution hang and standardizes step-up re-authentication, cancellation UX, update progress monitoring, and backend job concurrency across all native OS entrypoints while keeping full compatibility across **Ubuntu / Linux**, **Windows 10/11**, **Docker**, and **Android Termux (Experimental)**:

- **Target SSOT ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.4"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`.
- **Base Comparison**: `origin/main` (`v0.0.3` baseline) -> `dev` (`v0.0.4` release candidate).
- **Important Upgrade Boundary**: Because `v0.0.1`–`v0.0.3` contain the `ReauthModal` z-index stacking defect resolved in `v0.0.4`, existing `v0.0.1`–`v0.0.3` installations must upgrade to `v0.0.4` once via CLI/installer (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only` + OS setup script, or Docker rebuild); from `v0.0.4` onward, in-app Web UI updates (`/admin/update`) work normally.

---

## 2. Delivered Technical Changes

### 2.1 Step-Up Re-Authentication Portal, Z-Index Layering & Cancellation Semantics
1. **React Portal & Global Z-Index Hierarchy ([`ReauthModal.tsx`](../../../frontend/src/components/ReauthModal.tsx), [`layout.tsx`](../../../frontend/src/app/layout.tsx), [`reauth.ts`](../../../frontend/src/lib/reauth.ts))**:
   - Upgraded `ReauthModal` to render via `createPortal(..., document.body)` at **`z-[10020]`** (`role="dialog"`, `aria-modal="true"`), preventing `UpdateConfirmModal` (`z-[10000]`), `UpdateRestartOverlay` (`z-[10001]`), and nested confirmation dialogs (`z-[60]`) from hiding the step-up prompt.
   - Configured `<Toaster containerStyle={{ zIndex: 10050 }} />` in [`layout.tsx`](../../../frontend/src/app/layout.tsx) so error/info toasts stay visible above all modals.
   - Added `Escape` key and backdrop-click cancellation when idle, disabled close/cancel controls during credential submission, synchronized `openRef` inside `useEffect`, and released waiting promises on unmount.
   - Added `ReauthCancelledError`, `isReauthCancelled()`, and synchronous `sectortail:reauth-required` `handled` detection in [`reauth.ts`](../../../frontend/src/lib/reauth.ts) so unmounted callers fail fast without hanging and cancellations are distinguishable from authorization failures.
2. **App-Wide Cancel Toast Suppression (`22` Caller Locations)**:
   - Updated [`useSystemUpdateExecution.ts`](../../../frontend/src/hooks/useSystemUpdateExecution.ts) and all `21` sibling `withReauth` UI/hook callers across security, server controls, backups, network/tunnels, alerts, users, and settings to suppress false red error toasts via `isReauthCancelled(err)`.

### 2.2 Update Execution Hook, Progress Overlay & Backend Concurrency Safety
1. **Deferred Restart Flag & Fast-Restart Recovery ([`useSystemUpdateExecution.ts`](../../../frontend/src/hooks/useSystemUpdateExecution.ts), [`UpdateRestartOverlay.tsx`](../../../frontend/src/components/admin/update/UpdateRestartOverlay.tsx))**:
   - Deferred `setSystemRestarting(true)` and `pauseNotificationPolling()` until `applySystemUpdate` / `applySystemUpdateZip` / `rollbackSystemUpdate` returns `202 Accepted`, preserving normal 401/offline/error handling prior to job acceptance.
   - Transitioned `phase === 'running'` polls receiving `{ status: 'idle' }` into `enterRestarting(false)` so fast restarts cleanly poll `/api/system/health` for the new version and reload.
   - Mapped `verify_checksum` (`38%`) to stage index `2` and `auto_rollback` (`90%`) to stage index `3` without stage rewinds, and added the bilingual `update.progress.auto_rolling_back_notice` warning banner (`data/lang/{en_US,ja_JP}.json`, [`i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts)).
2. **Backend Start Race & Synchronous State Guard ([`update_service.py`](../../../backend/services/update_service.py))**:
   - Added `_starting_job` / `_is_update_job_busy()` concurrency protection across preflight `await` boundaries in `inspect_uploaded_update_zip`, `start_online_update`, `apply_uploaded_update_zip`, and `start_rollback`.
   - Synchronously initialized `_set_job_state(status="running", ...)` right before scheduling background execution and returning `202 Accepted`.
3. **CI / Documentation Parity**:
   - Guarded `bash -n recover-admin.sh` in [`test_admin_emergency_recovery.py`](../../../backend/tests/test_admin_emergency_recovery.py) behind `if os.name != "nt":` (with cross-platform wrapper checks) for GitHub Actions `windows-latest` runners, standardized the z-index hierarchy in [`frontend/AGENTS.{md,ja.md}`](../../../frontend/AGENTS.md), and added explicit `v0.0.1`–`v0.0.3` upgrade instructions to [`CHANGELOG.{md,ja.md}`](../../../CHANGELOG.md) and [`updating-and-rollback.md`](../../en/updating-and-rollback.md).

---

## 3. Target Repository Artifacts Summary

| Component / Area | Action | Purpose in `v0.0.4` |
|---|---|---|
| [`ReauthModal.tsx`](../../../frontend/src/components/ReauthModal.tsx), [`reauth.ts`](../../../frontend/src/lib/reauth.ts), [`layout.tsx`](../../../frontend/src/app/layout.tsx), `21` `withReauth` UI callers (`22` including `useSystemUpdateExecution.ts`) | Modified | `document.body` Portal (`z-[10020]`), `Toaster` (`10050`), `Escape`/backdrop cancel, `ReauthCancelledError` toast suppression |
| [`useSystemUpdateExecution.ts`](../../../frontend/src/hooks/useSystemUpdateExecution.ts), [`UpdateRestartOverlay.tsx`](../../../frontend/src/components/admin/update/UpdateRestartOverlay.tsx), [`update_service.py`](../../../backend/services/update_service.py) | Modified | Deferred restart flag, `idle` -> `restarting` recovery, `verify_checksum`/`auto_rollback` stage UI, synchronous `running` state & `_starting_job` lock |
| [`data/lang/{en_US,ja_JP}.json`](../../../data/lang/en_US.json), [`i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts) | Modified | Bilingual `update.progress.auto_rolling_back_notice` keys & fallbacks |
| [`SystemUpdateAndReauthFlow.test.tsx`](../../../frontend/src/__tests__/SystemUpdateAndReauthFlow.test.tsx), [`test_system_update.py`](../../../backend/tests/test_system_update.py), [`test_admin_emergency_recovery.py`](../../../backend/tests/test_admin_emergency_recovery.py) | Created / Modified | Step-up update flow, cancellation, fast-restart & stage UI tests, concurrent start guard test, Windows CI bash guard |
| [`data/app-info.json`](../../../data/app-info.json) + synced manifests + EN/JA docs + `docs/release/v0.0.4/*` | Modified / Created | `0.0.4` SSOT metadata, CLI upgrade notice for `v0.0.1`–`v0.0.3`, z-index guide, and 6-pair release suite |
