# SectorTail v0.0.10 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.10 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope and Goals

SectorTail **`v0.0.10`** redesigns the scheduler as **Automation** (trigger, conditions, actions) and adds a notification center setting per automation.

- **Source of truth ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.10"`, `license.spdx="GPL-3.0-or-later"`.
- **Comparison base**: `origin/main` (`v0.0.9`) -> `dev` (`v0.0.10` candidate).
- **Upgrade boundary**: `v0.0.8` and `v0.0.9` update directly from `/admin/update`. `v0.0.1`–`v0.0.7` need a one-time CLI, installer, or Docker upgrade.

---

## 2. Implemented Changes

- **Event triggers ([`event_dispatcher.py`](../../../backend/services/automation_engine/event_dispatcher.py))**: Each occurrence of a registered event starts exactly one run. `state.changed` runs once when a condition becomes true.
- **Conditions ([`condition_eval.py`](../../../backend/services/automation_engine/condition_eval.py))**: AND / OR / NOT combinations of states and "event occurred / did not occur within the last N seconds".
- **Notification center setting ([`notification_service.py`](../../../backend/services/notification_service.py))**: `always`, `on_error`, or `none`. Run history, logs, and Discord deliveries are unaffected.
- **Migration ([`automation_migration.py`](../../../backend/services/automation_migration.py))**: Converts settings, history, approvals, permissions, and delegation rules in one transaction on first start.
- **Pages and API**: `/admin/automation`, `/servers/[id]/automation` (each with `/test`), and `/api/automations`. The four former page URLs redirect with HTTP 307 until v0.1.0.
- **Update safety ([`run-next.js`](../../../frontend/scripts/run-next.js))**: Production builds discard types left by the development server, which would otherwise reference deleted pages and fail an in-app update.

---

## 3. Deliverables

| Area | Change |
|---|---|
| `backend/services/automation_engine/`, `automation_service.py`, `automation_migration.py`, `routers/automations.py` | New engine, migration, and API |
| `frontend/src/components/automation/`, `frontend/src/lib/automation/`, `next.config.js` | New list, editor, test pages, and redirects |
| `backend/tests/test_automation_*.py`, `test_system_update.py`, `AutomationEditorAndList.test.tsx`, `runNextBuildCleanup.test.ts`, `smoke.spec.ts` | Regression tests for triggers, migration, notifications, updates, and pages |
| `CHANGELOG`, `README`, `docs/{en,ja}/`, `docs/release/v0.0.10/` | Bilingual documentation |
