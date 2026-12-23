# SectorTail v0.0.10 Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.10 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose

Defines the automated gates and manual boundaries for `v0.0.10`. Observed results are recorded in the [Audit Evidence](AUDIT_EVIDENCE.md).

---

## 2. Tests Added or Updated

- **[`test_automation_triggers.py`](../../../backend/tests/test_automation_triggers.py)**: One run per occurrence, OR events, "A and B" within a window, state changes, chain limit, and validation.
- **[`test_automation_migration.py`](../../../backend/tests/test_automation_migration.py)**: Every conversion rule, preserved history and permissions, repeatable start, and full rollback on failure.
- **[`test_automation_notification_modes.py`](../../../backend/tests/test_automation_notification_modes.py)**: The three modes for success, failure, skip, approval, in-app messages, and backups.
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.10` counts as newer than `0.0.9`, scheduler sources are removed by the sync, and the snapshot restores them.
- **[`AutomationEditorAndList.test.tsx`](../../../frontend/src/__tests__/AutomationEditorAndList.test.tsx)** and **[`runNextBuildCleanup.test.ts`](../../../frontend/src/__tests__/runNextBuildCleanup.test.ts)**: Editor, list, and development type cleanup.
- **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**: Redirects with query, event to history and notification, and phone-width layout.

---

## 3. Required Gates

| Gate | Pass Criteria |
|---|---|
| `ruff`, `pytest` on Python 3.11 / 3.12 / 3.13 | Exit code `0` |
| Static audits, including `--check-git-diff origin/main` | No issues |
| `tsc`, ESLint, Vitest, `next build`, license check on Node.js 20.18 / 22 | Exit code `0` |
| Playwright E2E | All tests pass |
| Release archive and extracted `next build` | All pages included, no development files |
| Update rehearsal from `v0.0.8` and `v0.0.9` | Update, rollback, and ZIP update succeed with data preserved |

---

## 4. Checked in CI or by a Person

- Docker image build and Windows runners (GitHub Actions).
- Android Termux, live Minecraft servers, and Discord delivery.
- `release.yml` on tag `v0.0.10` and the published assets.
