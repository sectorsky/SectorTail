# SectorTail v0.0.12 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.12 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope and Goals

SectorTail **`v0.0.12`** rebuilds every page so that people who are new to servers find their way, without removing a feature. It also adds server groups, more automatic backups, and help with inviting friends.

- **Source of truth ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.12"`, `license.spdx="GPL-3.0-or-later"`.
- **Comparison base**: `origin/main` (`v0.0.11`) -> `dev` (`v0.0.12` candidate).
- **Upgrade boundary**: `v0.0.8`–`v0.0.11` update directly from `/admin/update`. `v0.0.1`–`v0.0.7` need a one-time CLI, installer, or Docker upgrade.

---

## 2. Implemented Changes

- **Navigation ([`navConfig.ts`](../../../frontend/src/components/layout/navConfig.ts), [`ServerWorkspaceLayout.tsx`](../../../frontend/src/components/server/workspace/ServerWorkspaceLayout.tsx))**: Five destinations, tabs inside a server, and a bottom tab bar on phones. All URLs stay the same.
- **First steps ([`CreateServerModal.tsx`](../../../frontend/src/components/server/CreateServerModal.tsx))**: Creating a server takes three questions, with restarts after errors and automatic backups already selected.
- **Server groups ([`server_group_service.py`](../../../backend/services/server_group_service.py), [`server_group_runner.py`](../../../backend/services/server_group_runner.py), [`automation_scope.py`](../../../backend/services/automation_scope.py))**: Ordered start, stop, and restart of servers that work together, with their own automations.
- **Backup after playing ([`play_time.py`](../../../backend/services/automation_engine/play_time.py))**: The new condition "play time since the last success" suits computers that are switched off when not in use.
- **Inviting friends ([`public_ip_service.py`](../../../backend/services/public_ip_service.py))**: Shows the address that works for the friend. An outside service is asked for the home IP address only when the router cannot tell, and this can be turned off.
- **Surfaces and typeface ([`globals.css`](../../../frontend/src/app/globals.css))**: Clear edges in both themes, larger text, and a bundled Japanese typeface.
- **Database**: The first start adds one table and five columns. No existing data is converted when updating from `v0.0.11`.

---

## 3. Deliverables

| Area | Change |
|---|---|
| `backend/services/server_group_*.py`, `automation_scope.py`, `lifecycle_guard.py`, `routers/server_groups.py` | Server groups, their operations, and their automations |
| `backend/services/public_ip_service.py`, `dashboard_guide_service.py`, `ui_preferences_service.py`, `automation_engine/play_time.py` | Home IP lookup, guidance on Home, display preferences, and play time |
| `frontend/src/app/`, `components/`, `hooks/`, `app/fonts/` | Rebuilt pages, shared parts, and the bundled typeface |
| `backend/tests/test_server_group*.py`, `test_play_time_backup.py`, `test_public_ip_lookup.py`, `test_system_update.py`, and 17 new frontend test files | Regression tests for the new features, updates, and pages |
| `CHANGELOG`, `README`, `docs/{en,ja}/`, `docs/release/v0.0.12/` | Bilingual documentation |
