# SectorTail v0.0.15 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.15 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope and Goals

SectorTail **`v0.0.15`** lets administrators change most settings of `.env` on screen, without editing the file or restarting. It also repairs settings that silently had no effect, the import of world archives, and the port forwarding of the management screen.

- **Source of truth ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.15"`, `license.spdx="GPL-3.0-or-later"`.
- **Comparison base**: `v0.0.14` -> `dev` (`v0.0.15` candidate).
- **Upgrade boundary**: `v0.0.8`–`v0.0.14` update directly from `/admin/update`. `v0.0.1`–`v0.0.7` need a one-time CLI, installer, or Docker upgrade.

---

## 2. Implemented Changes

- **Classification ([`setting_registry.py`](../../../backend/core/setting_registry.py))**: States for every setting whether the app may change it, within which range, and whether it needs a confirmed administrator. Settings that stay in `.env` carry a reason.
- **Applying changes ([`runtime_settings.py`](../../../backend/services/runtime_settings.py))**: Stores only changed settings in `app_settings`, puts them on top of the values from `.env` at startup and on saving, and restores the original value on request. Unusable stored values are ignored. `.env` is never written.
- **API ([`settings.py`](../../../backend/routers/settings.py))**: `GET` and `PATCH /api/settings/runtime`. The older settings APIs use the same storage.
- **Screens ([`RuntimeSettingField.tsx`](../../../frontend/src/components/admin/settings/RuntimeSettingField.tsx), [`adminSettingsIndex.ts`](../../../frontend/src/lib/adminSettingsIndex.ts))**: 29 more settings in Shared settings and on the page for sign-in security, a search across pages, and a list of what only `.env` can change.
- **Repaired settings**: `METRICS_RETENTION_DAYS` takes effect, and saved log settings stay in effect after a restart. `DISCORD_BOT_TOKEN` and `DISCORD_GUILD_ID`, which nothing used, are retired.
- **Fixes**: World archives can be imported again ([`servers.py`](../../../backend/routers/servers.py)), and port forwarding for the management screen follows `APP_PORT` ([`port_mapping_manager.py`](../../../backend/services/port_mapping_manager.py)).
- **Checks ([`check_config.py`](../../../scripts/check_config.py))**: Reports settings that are not classified, labelled, or documented in both languages, and code that reads a setting that does not exist.
- **Database and packages**: No new tables or columns, and no changed Python or Node.js packages.

---

## 3. Deliverables

| Area | Change |
|---|---|
| `backend/core/setting_registry.py`, `services/runtime_settings.py`, `routers/settings.py`, `routers/admin_logs.py` | Classification, storage, and API |
| `frontend/src/components/admin/settings/`, `components/security/`, `hooks/useRuntimeSettings.tsx`, `lib/` | Input fields, search, and pages |
| `.env.example`, `scripts/check_config.py` | Marks for changeable settings and stricter checks |
| `backend/tests/`, `frontend/src/__tests__/`, `frontend/e2e/smoke.spec.ts` | Regression tests |
| `CHANGELOG`, `README` with new screens, `AGENTS`, `docs/{en,ja}/`, `docs/release/v0.0.15/` | Bilingual documentation |
