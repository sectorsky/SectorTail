# SectorTail v0.0.11 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.11 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope and Goals

SectorTail **`v0.0.11`** adds crash analysis, automatic start blocking, and automated world resets. It also fixes security defects in delegation, backups, and launch file protection.

- **Source of truth ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.11"`, `license.spdx="GPL-3.0-or-later"`.
- **Comparison base**: `origin/main` (`v0.0.10`) -> `dev` (`v0.0.11` candidate).
- **Upgrade boundary**: `v0.0.8`–`v0.0.10` update directly from `/admin/update`. `v0.0.1`–`v0.0.7` need a one-time CLI, installer, or Docker upgrade.

---

## 2. Implemented Changes

- **Crash analysis ([`crash_analysis_service.py`](../../../backend/services/crash_analysis_service.py))**: Finds the probable cause and up to three suspected mods or plugins from crash reports and logs.
- **Automatic start blocking ([`crash_guard_service.py`](../../../backend/services/crash_guard_service.py))**: Stops automatic starts and restarts of servers that keep crashing, until someone starts or unblocks them.
- **Automated world resets ([`engine.py`](../../../backend/services/world_reset/engine.py), [`service.py`](../../../backend/services/world_reset/service.py))**: Resets a world at the scheduled time or right before the next start. A backup is made first, and a failed or interrupted reset is undone.
- **World storage of Minecraft 26.1 or later ([`layout.py`](../../../backend/services/world_reset/layout.py))**: Detects the former and the current layout, and refuses to erase anything when the layout is unclear.
- **Security fixes ([`delegation_service.py`](../../../backend/services/delegation_service.py), [`backup_scope.py`](../../../backend/services/backup_scope.py), [`path_safety.py`](../../../backend/services/path_safety.py))**: Close privilege escalation, access to other servers' backups, and launch file protection bypasses.
- **Database**: The first start adds two tables and five columns. No existing data is converted when updating from `v0.0.10`.

---

## 3. Deliverables

| Area | Change |
|---|---|
| `backend/services/world_reset/`, `routers/world_resets.py`, `crash_*_service.py`, `backup_scope.py` | New engine, API, analysis, and access rules |
| `frontend/src/components/crash/`, `components/server/WorldResetScheduleSection.tsx`, `components/automation/tasks/WorldResetTaskNotes.tsx` | Crash details, world reset schedule, and automation action settings |
| `backend/tests/test_crash_analysis_and_guard.py`, `test_path_and_scope_boundaries.py`, `test_world_reset_*.py`, `test_system_update.py`, `CrashAnalysisAndGuard.test.tsx`, `WorldResetAutomation.test.tsx` | Regression tests for crashes, security boundaries, world resets, updates, and pages |
| `CHANGELOG`, `README`, `docs/{en,ja}/`, `docs/release/v0.0.11/` | Bilingual documentation |
