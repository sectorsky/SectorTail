# SectorTail v0.0.16 Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.16 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose

Defines the automated and manual verification of `v0.0.16`. Measured results are recorded in the [Audit Evidence](AUDIT_EVIDENCE.md).

---

## 2. Added and Updated Tests

- **[`test_backup_external_only.py`](../../../backend/tests/test_backup_external_only.py)** and **[`test_backup_destination_transfers.py`](../../../backend/tests/test_backup_destination_transfers.py)**: Saving only elsewhere, partial and complete failures, retries, and transfers to each kind of destination.
- **[`test_backup_direct.py`](../../../backend/tests/test_backup_direct.py)**: Writing directly and pausing world saving.
- **[`test_backup_remote_restore.py`](../../../backend/tests/test_backup_remote_restore.py)** and **[`test_backup_routes.py`](../../../backend/tests/test_backup_routes.py)**: Fetching, checking, restoring, and the API.
- **[`test_server_group_processes.py`](../../../backend/tests/test_server_group_processes.py)**: A scheduled group restart with real processes, in which the second server leaves closing connections on its port for 60 seconds.
- **[`test_server_start_restart_ports.py`](../../../backend/tests/test_server_start_restart_ports.py)**: Telling closing connections from a port in use, starts in the background, and notifications.
- **[`test_server_mods_modpack.py`](../../../backend/tests/test_server_mods_modpack.py)**: Installing packs of both providers on another disk, and a full disk.
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.16` is newer than `0.0.15`, no packages are installed, and syncing and rolling back leave servers, backups, and `.env` alone.
- **[`backupLocation.test.ts`](../../../frontend/src/__tests__/backupLocation.test.ts)** and **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**: The screens for choosing where to save.

---

## 3. Mandatory Gates

| Gate | Pass Criterion |
|---|---|
| `ruff`, and `pytest` on Python 3.11 / 3.12 / 3.13 | Exit code `0` |
| `pytest` with the Windows build of Python | No failure caused by the product |
| Static audits, including `--check-git-diff origin/main` | No findings |
| `tsc`, ESLint, Vitest, `next build`, and license check on Node.js 20.18 / 22 | Exit code `0` |
| Playwright E2E | All pass |
| Release archive, `next build` of the extracted archive, and the frontend stage of the `Dockerfile` | Every page included, no development files |
| Update rehearsal from `v0.0.8`–`v0.0.15` | Update, rollback, and ZIP update succeed, and data and settings are kept |
| Old and new code on the same data | Backups made by either version stay listed and can be restored as documented |

---

## 4. Checked by CI or by a Person

- Docker image build and Windows runners (GitHub Actions).
- Google Drive, OneDrive, Dropbox, S3, and a NAS with real accounts.
- Phones, Firefox, Safari, and Android Termux.
- `release.yml` on tag `v0.0.16` and the published assets.
