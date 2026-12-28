# SectorTail v0.0.13 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.13 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope and Goals

SectorTail **`v0.0.13`** makes it possible to import a server folder with around 100,000 files from the browser, shows how far the import has come, and continues where it stopped. It also speeds up CI without dropping a check.

- **Source of truth ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.13"`, `license.spdx="GPL-3.0-or-later"`.
- **Comparison base**: `v0.0.12` -> `dev` (`v0.0.13` candidate).
- **Upgrade boundary**: `v0.0.8`–`v0.0.12` update directly from `/admin/update`. `v0.0.1`–`v0.0.7` need a one-time CLI, installer, or Docker upgrade.

---

## 2. Implemented Changes

- **Receiving folders ([`import_state_store.py`](../../../backend/services/import_state_store.py), [`import_batch_service.py`](../../../backend/services/import_batch_service.py))**: The file list and received bytes moved from the main database into one small database per import. Small files arrive together, and large files in parts.
- **Sending folders ([`folderUpload.ts`](https://github.com/sectorsky/SectorTail/blob/v0.0.13/frontend/src/lib/import/folderUpload.ts), [`batchSender.ts`](https://github.com/sectorsky/SectorTail/blob/v0.0.13/frontend/src/lib/import/batchSender.ts))**: The upload runs outside the page components, never loads whole files into memory, retries by itself, and can be paused and resumed.
- **Screens ([`FolderUploadStatus.tsx`](https://github.com/sectorsky/SectorTail/blob/v0.0.13/frontend/src/components/import/FolderUploadStatus.tsx), [`LargeFolderNotice.tsx`](https://github.com/sectorsky/SectorTail/blob/v0.0.13/frontend/src/components/import/LargeFolderNotice.tsx))**: Progress with files, size, speed, and remaining time; advice before large folders; and a decision about files that could not be read.
- **Finishing an import ([`import_execution_worker.py`](../../../backend/services/import_execution_worker.py))**: Several JAR files or a name that is taken lead to a question instead of deleting the received data.
- **Connection screen ([`StartupHealthGate.tsx`](../../../frontend/src/components/StartupHealthGate.tsx))**: One failed request no longer replaces the whole screen.
- **Security ([`import_session_service.py`](../../../backend/services/import_session_service.py))**: Server names of imports can no longer point outside the `servers` folder.
- **CI ([`ci.yml`](../../../.github/workflows/ci.yml), [`release.yml`](../../../.github/workflows/release.yml))**: Parallel tests, reuse of a full run of the same files from the last hour, and a release only after the full CI has passed.
- **Database**: No new tables or columns. The first start moves the file lists of old folder imports out of the main database.

---

## 3. Deliverables

| Area | Change |
|---|---|
| `backend/services/import_*.py`, `routers/import_sessions.py`, `path_safety.py` | Receiving, resuming, finishing, and cancelling folder imports |
| `frontend/src/lib/import/`, `components/import/`, `components/ui/Dialog.tsx` | Sending folders, progress, and the import screens |
| `backend/tests/test_import_batch_upload.py`, `test_system_update.py`, `test_ci_workflows.py`, `folderUpload.test.ts`, `StartupHealthGate.test.tsx`, `smoke.spec.ts` | Regression tests |
| `.github/workflows/`, `.github/scripts/find_verified_run.py` | Faster CI and a gated release |
| `CHANGELOG`, `README`, `docs/{en,ja}/`, `docs/release/v0.0.13/` | Bilingual documentation |
