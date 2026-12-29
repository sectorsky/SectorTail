# SectorTail v0.0.16 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.16 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope and Goals

SectorTail **`v0.0.16`** can keep backups only in another place, such as a USB disk, a NAS, or a cloud service, without using local space for them. It also repairs group restarts in which servers after the first did not start, and modpacks whose mods were not installed.

- **Source of truth ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.16"`, `license.spdx="GPL-3.0-or-later"`.
- **Comparison base**: `v0.0.15` -> `dev` (`v0.0.16` candidate).
- **Upgrade boundary**: `v0.0.8`–`v0.0.15` update directly from `/admin/update`. `v0.0.1`–`v0.0.7` need a one-time CLI, installer, or Docker upgrade.

---

## 2. Implemented Changes

- **Where to save ([`backup_delivery.py`](../../../backend/services/backup_delivery.py), [`BackupLocationTab.tsx`](../../../frontend/src/components/backup/BackupLocationTab.tsx))**: "Local only", "Local and elsewhere", or "Elsewhere only". The local file is deleted only after the copy has been checked. When nothing could be sent, the latest backup is held locally.
- **Writing directly ([`backup_direct.py`](../../../backend/services/backup_direct.py))**: Saves straight to the destination, with the server running or stopped. World saving is paused for a limited time only.
- **Restoring from elsewhere ([`backup_fetch.py`](../../../backend/services/backup_fetch.py), [`backup_restore.py`](../../../backend/services/backup_restore.py))**: The file is fetched and checked before the server is stopped. With too little space, files can be restored straight from the other place.
- **Kept connection details ([`backup_connections.py`](../../../backend/services/backup_connections.py))**: Encrypted details stay while a backup exists only at a destination that no settings use any more.
- **Recovery ([`backup_recovery.py`](../../../backend/services/backup_recovery.py), [`backup_leftovers.py`](../../../backend/services/backup_leftovers.py))**: Unfinished files are removed, and a server whose restore was cut short does not start by accident.
- **Ports ([`server_lifecycle_service.py`](../../../backend/services/server_lifecycle_service.py))**: When only connections of a stopped server are left on a port, every start waits until it is free. A port that another app uses is still an error, and the log names it.
- **Readiness of a group ([`server_group_runner.py`](../../../backend/services/server_group_runner.py))**: A Bedrock server that takes connections over TCP counts as ready.
- **Modpacks ([`modpack_worker.py`](../../../backend/services/modpack_worker.py))**: Mods reach a server folder on another disk than the temporary folder. An existing file is only replaced by a complete one.
- **Database**: Columns for backups and servers, and the table `retained_backup_connections`, are added at the first start. The defaults keep existing settings as they were.
- **Packages**: No changed Python or Node.js packages.

---

## 3. Deliverables

| Area | Change |
|---|---|
| `backend/services/backup_*.py`, `services/storage/`, `routers/backup.py` | Saving, sending, restoring, and cleaning up |
| `backend/services/server_lifecycle_service.py`, `minecraft_control.py`, `server_group_runner.py`, `routers/servers.py` | Waiting for ports, starts in the background |
| `backend/services/modpack_worker.py` | Installing modpacks |
| `backend/models.py`, `backend/database.py` | New columns and table |
| `frontend/src/components/backup/`, `hooks/`, `lib/restoreSource.ts` | Backup and restore screens |
| `backend/tests/`, `frontend/src/__tests__/`, `frontend/e2e/smoke.spec.ts` | Regression tests |
| `CHANGELOG`, `README` with new screenshots, `AGENTS`, `docs/{en,ja}/`, `docs/release/v0.0.16/` | Bilingual documentation |
