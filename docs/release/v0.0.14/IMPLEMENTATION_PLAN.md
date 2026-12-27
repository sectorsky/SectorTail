# SectorTail v0.0.14 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.14 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope and Goals

SectorTail **`v0.0.14`** sends hundreds of thousands of files or hundreds of GB from the file manager, continues stopped imports of archives, and removes several causes of lost data and misleading errors.

- **Source of truth ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.14"`, `license.spdx="GPL-3.0-or-later"`.
- **Comparison base**: `v0.0.13` -> `dev` (`v0.0.14` candidate).
- **Upgrade boundary**: `v0.0.8`–`v0.0.13` update directly from `/admin/update`. `v0.0.1`–`v0.0.7` need a one-time CLI, installer, or Docker upgrade.

---

## 2. Implemented Changes

- **Uploads in the file manager ([`file_upload_service.py`](../../../backend/services/file_upload_service.py), [`file_placement.py`](../../../backend/services/file_placement.py), [`uploadJob.ts`](../../../frontend/src/lib/upload/uploadJob.ts))**: Uses the same transfer as folder imports. Everything is received first and then put in place, with one question about files of the same name.
- **Imports ([`import_execution_worker.py`](../../../backend/services/import_execution_worker.py), [`import_batch_service.py`](../../../backend/services/import_batch_service.py))**: Archives can be paused and continued. Received data is kept for 7 days after a failure. The version is read from the files unless the user picks one.
- **Deleting servers ([`server_removal.py`](../../../backend/services/server_removal.py))**: The server disappears at once, and its files are deleted in the background, also across a restart.
- **Server groups ([`server_group_runner.py`](../../../backend/services/server_group_runner.py), [`minecraft_control.py`](../../../backend/services/minecraft_control.py))**: A restart waits for the ports of stopped servers, does not depend on notifications being stored, and names the reason of a failure.
- **Connection screen ([`StartupHealthGate.tsx`](../../../frontend/src/components/StartupHealthGate.tsx))**: Covers the page instead of replacing it, so open windows and typed text stay.
- **SFTP on Windows ([`sftp_service.py`](../../../backend/services/sftp_service.py))**: Paths with a drive letter are converted correctly.
- **Maintenance**: Updated Python and Node.js packages, two retired settings without effect, one text per translation key, and the redirects of the former scheduler URLs removed.
- **Database**: No new tables or columns.

---

## 3. Deliverables

| Area | Change |
|---|---|
| `backend/services/file_upload_service.py`, `file_placement.py`, `server_removal.py`, `import_*.py`, `routers/file_uploads.py` | Uploads, placement, background deletion, and imports |
| `frontend/src/lib/upload/`, `components/upload/`, `components/files/` | Sending files, progress, and questions |
| `backend/tests/`, `frontend/src/__tests__/`, `frontend/e2e/smoke.spec.ts` | Regression tests |
| `requirements*.txt`, `package*.json`, `data/license/` | Package updates and license data |
| `CHANGELOG`, `README` with new screens, `docs/{en,ja}/`, `docs/release/v0.0.14/` | Bilingual documentation |
