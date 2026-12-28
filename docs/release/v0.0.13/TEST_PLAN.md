# SectorTail v0.0.13 Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.13 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose

Defines the automated gates and manual boundaries for `v0.0.13`. Observed results are recorded in the [Audit Evidence](AUDIT_EVIDENCE.md).

---

## 2. Tests Added or Updated

- **[`test_import_batch_upload.py`](../../../backend/tests/test_import_batch_upload.py)**: Batches, parts, resuming, changed and unreadable files, unsafe paths and names, free space, cancelling, Windows names, and imports started by earlier versions.
- **[`folderUpload.test.ts`](https://github.com/sectorsky/SectorTail/blob/v0.0.13/frontend/src/__tests__/folderUpload.test.ts)** and **[`StartupHealthGate.test.tsx`](../../../frontend/src/__tests__/StartupHealthGate.test.tsx)**: Counting, request size, retries, pausing, and the connection screen.
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.13` counts as newer than `0.0.12`, and the sync and its rollback leave servers and partly received imports alone.
- **[`test_ci_workflows.py`](../../../backend/tests/test_ci_workflows.py)**: When CI may reuse a result, and that a release waits for the full CI.
- **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**: A folder import in a real browser, and room for the first button of the dialog.

---

## 3. Required Gates

| Gate | Pass Criteria |
|---|---|
| `ruff`, `pytest` on Python 3.11 / 3.12 / 3.13 | Exit code `0` |
| Import tests with a clock as coarse as on Windows | Exit code `0` |
| Static audits, including `--check-git-diff origin/main` | No issues |
| `tsc`, ESLint, Vitest, `next build`, license check on Node.js 20.18 / 22 | Exit code `0` |
| Playwright E2E | All tests pass |
| Release archive and extracted `next build` | All pages included, no development files |
| Update rehearsal from `v0.0.8`–`v0.0.12` | Update, rollback, and ZIP update succeed with data preserved |
| Import of 100,000 files and of one 20 GB file | Health checks answer within 1 second, and the content is identical |

---

## 4. Checked in CI or by a Person

- Docker image build and Windows runners (GitHub Actions).
- Phones, Firefox, Safari, and the folder picker of the operating system.
- `release.yml` on tag `v0.0.13` and the published assets.
