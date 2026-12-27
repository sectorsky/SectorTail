# SectorTail v0.0.14 Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.14 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose

Defines the automated gates and manual boundaries for `v0.0.14`. Observed results are recorded in the [Audit Evidence](AUDIT_EVIDENCE.md).

---

## 2. Tests Added or Updated

- **[`test_file_uploads.py`](../../../backend/tests/test_file_uploads.py)**, **[`uploadJob.test.ts`](../../../frontend/src/__tests__/uploadJob.test.ts)**, **[`fileUploads.test.tsx`](../../../frontend/src/__tests__/fileUploads.test.tsx)**: Equal names, placement and undo, running servers, resuming, permissions, and links.
- **[`test_import_recovery.py`](../../../backend/tests/test_import_recovery.py)**, **[`ImportServerFields.test.tsx`](../../../frontend/src/__tests__/ImportServerFields.test.tsx)**: Failed and interrupted imports, archives that continue, and the detected version.
- **[`test_server_removal.py`](../../../backend/tests/test_server_removal.py)**, **[`serverDeletion.test.ts`](../../../frontend/src/__tests__/serverDeletion.test.ts)**: Background deletion, failures, restarts, and answers that were lost.
- **[`test_server_group_processes.py`](../../../backend/tests/test_server_group_processes.py)**, **[`test_server_group_operations.py`](../../../backend/tests/test_server_group_operations.py)**: Restarts with real processes and ports, a busy database, and backups that begin meanwhile.
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.14` counts as newer than `0.0.13`, and the sync and its rollback leave servers and partly received files alone.
- **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**: Files and a folder sent in a real browser, equal names, and an outage.

---

## 3. Required Gates

| Gate | Pass Criteria |
|---|---|
| `ruff`, `pytest` on Python 3.11 / 3.12 / 3.13 | Exit code `0` |
| Upload and import tests with a clock as coarse as on Windows | Exit code `0` |
| `pytest` with the Windows build of Python | No failure that points to the product |
| Static audits, including `--check-git-diff origin/main` | No issues |
| `tsc`, ESLint, Vitest, `next build`, license check on Node.js 20.18 / 22 | Exit code `0` |
| Playwright E2E | All tests pass |
| Release archive, extracted `next build`, and frontend stage of the `Dockerfile` | All pages included, no development files |
| Update rehearsal from `v0.0.8`–`v0.0.13` | Update, rollback, and ZIP update succeed with data preserved |
| Upload of 300,000 files and of one very large file | Identical content, and other requests are still answered |

---

## 4. Checked in CI or by a Person

- Docker image build and Windows runners (GitHub Actions).
- Phones, Firefox, Safari, and Android Termux.
- `release.yml` on tag `v0.0.14` and the published assets.
