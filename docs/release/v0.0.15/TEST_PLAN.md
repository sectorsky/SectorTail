# SectorTail v0.0.15 Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.15 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose

Defines the automated gates and manual boundaries for `v0.0.15`. Observed results are recorded in the [Audit Evidence](AUDIT_EVIDENCE.md).

---

## 2. Tests Added or Updated

- **[`test_runtime_settings.py`](../../../backend/tests/test_runtime_settings.py)**: Ranges, saving and returning to the initial value, an untouched `.env`, restarts, unusable stored values, permissions and re-authentication, encrypted and masked keys, audit records, SFTP restarts, running transfers, world archives, and the forwarded port.
- **[`runtimeSettings.test.tsx`](../../../frontend/src/__tests__/runtimeSettings.test.tsx)**: Marks, units, unsaved edits, secrets, locked fields, search, and texts in both languages.
- **[`test_config.py`](../../../backend/tests/test_config.py)**: The stricter checks report each kind of omission.
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.15` counts as newer than `0.0.14`, no packages have to be installed, and the sync and its rollback leave servers and `.env` alone.
- **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**: A setting is found by search, saved, kept after reloading, and returned to its initial value in a real browser.

---

## 3. Required Gates

| Gate | Pass Criteria |
|---|---|
| `ruff`, `pytest` on Python 3.11 / 3.12 / 3.13 | Exit code `0` |
| `pytest` with the Windows build of Python | No failure that points to the product |
| Static audits, including `--check-git-diff origin/main` | No issues |
| `tsc`, ESLint, Vitest, `next build`, license check on Node.js 20.18 / 22 | Exit code `0` |
| Playwright E2E | All tests pass |
| Release archive, extracted `next build`, and frontend stage of the `Dockerfile` | All pages included, no development files |
| Update rehearsal from `v0.0.8`–`v0.0.14` | Update, rollback, and ZIP update succeed with data and settings preserved |
| Real SFTP connections while its settings change | Only the new port answers, and a failure is explained |

---

## 4. Checked in CI or by a Person

- Docker image build and Windows runners (GitHub Actions).
- Phones, Firefox, Safari, and Android Termux.
- `release.yml` on tag `v0.0.15` and the published assets.
