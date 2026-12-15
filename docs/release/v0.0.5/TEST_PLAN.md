# SectorTail v0.0.5 Quality Assurance & Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.5 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose & Evidence Policy

This Test Plan defines the automated and manual verification gates for **SectorTail `v0.0.5`**. Every claim strictly distinguishes directly observed command outputs (`[Verified]`) from Windows CI runners, live Docker daemon image builds, host-privileged restarts, and post-tag GitHub Actions release infrastructure (`[Unverified]` / `[Human]`).

---

## 2. Automated Test Coverage Added or Updated for `v0.0.5`

1. **[`backend/tests/test_server_download_resilience_and_cancel.py`](../../../backend/tests/test_server_download_resilience_and_cancel.py)** (`11` tests total):
   - `test_download_jar_retry_when_idle_cleans_part_files_and_supersedes_notifications`: Verifies idle `POST /api/servers/{server_id}/download-jar` starts cleanly without `task_types` `TypeError` (HTTP 500), deletes confined top-level `.part` files, and marks prior failed setup notifications `superseded_by_retry=True` and read.
   - `test_delete_incomplete_server_when_idle_and_with_fk_constraints`: Verifies idle `DELETE /api/servers/{server_id}` removes dependent records in topological order under SQLite `PRAGMA foreign_keys=ON` without HTTP 500, purges `TaskManager` state, and writes `server_delete` with `server_id=None`.
2. **[`backend/tests/test_notification_lifecycle_and_i18n.py`](../../../backend/tests/test_notification_lifecycle_and_i18n.py)** (`5` tests total):
   - `test_notification_delete_and_clear_finished_rbac_and_guards`: Verifies `DELETE /api/notifications/{id}` and `DELETE /api/notifications` enforce administrator/owner RBAC, protect `running`/`cancelling` notifications with `409`, isolate `security` notifications, and record audit events.
3. **[`backend/tests/test_dashboard.py`](../../../backend/tests/test_dashboard.py)** (`7` tests total):
   - `test_dashboard_triage_excludes_read_and_superseded_failed_notifications`: Verifies Dashboard Triage aggregation excludes failed notifications once read by the active user or marked `superseded_by_retry=True`.
4. **[`frontend/src/__tests__/TriageAndNotificationCleanup.test.tsx`](../../../frontend/src/__tests__/TriageAndNotificationCleanup.test.tsx)** (`3` tests):
   - Verifies one-click **Acknowledge** triggers in `TriageWidget`, immediate **Retry** and Delete visibility on collapsed failed cards in `NotificationCardItem`, and UI state callbacks cleanly (`18` Vitest files / `52` unit tests total).

---

## 3. Mandatory Pre-Release Verification Matrix

| Gate Category | Command | Required Outcome | Target Platform |
|---|---|---|---|
| **SSOT Sync** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`, `version=0.0.5`, 9 targets synced | Cross-platform |
| **Backend Lint & Clean-Room Suite** | `ruff check backend scripts`, `.venv` Python, & clean-room Python `3.12` `pytest -W default backend/tests` | Exit `0`, all `758` tests pass cleanly | Linux & Windows CI |
| **Python Vulnerability Audit** | `uv pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements*.txt` | Exit `0`, `No known vulnerabilities found` | Cross-platform |
| **Static Compliance Suite** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `check_docs_sync.py --check-git-diff origin/main` | All Exit `0`, zero broken links or one-sided doc diffs | Repository-wide |
| **Shell Syntax & Compose** | `bash -n` across POSIX scripts + `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend CI, E2E & Licenses** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`, `52` Vitest + `4` E2E passed, `0` high/critical CVEs, `0` license errors/warnings | Linux & Windows CI |
| **Archive Dry-Run** | Build `SectorTail-v0.0.5.zip` via `services.update_archive.build_release_archive` | Valid root prefix (`SectorTail-v0.0.5/`), `uninstalling.md` included, `backend/tests/` & `docs/release/` excluded | Linux / Windows |

---

## 4. Host & Post-Release Unverified Boundaries

- Full container image build (`docker build -t sectortail:ci-test .`) on an active Docker daemon (covered by GitHub Actions `security-and-container`).
- Native Windows CI (`windows-latest` Python `3.11`/`3.13`, Node `20.18`/`22`, `start-windows-*.bat`, `recover-admin.bat`) and Android Termux runtime checks.
- Live Web UI `/admin/update` upgrade smoke test from `v0.0.4` -> `v0.0.5` on staging (plus post-release confirmation of 5 assets from `.github/workflows/release.yml` on tag `v0.0.5`).
