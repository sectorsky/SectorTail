# SectorTail v0.0.11 Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.11 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose

Defines the automated gates and manual boundaries for `v0.0.11`. Observed results are recorded in the [Audit Evidence](AUDIT_EVIDENCE.md).

---

## 2. Tests Added or Updated

- **[`test_crash_analysis_and_guard.py`](../../../backend/tests/test_crash_analysis_and_guard.py)**: Causes, suspected mods, blocking and unblocking, and restarts of real child processes.
- **[`test_world_reset_engine.py`](../../../backend/tests/test_world_reset_engine.py)**: Every world layout, a failure or forced stop at any step, backups, and restores.
- **[`test_world_reset_automation.py`](../../../backend/tests/test_world_reset_automation.py)**: Reservations, launches, locks, missed schedules, permissions, and database upgrades.
- **[`test_path_and_scope_boundaries.py`](../../../backend/tests/test_path_and_scope_boundaries.py)** and **[`test_auth_session_hardening.py`](../../../backend/tests/test_auth_session_hardening.py)**: Launch files, backup destinations, delegation, and credential resets.
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.11` counts as newer than `0.0.10`, the sync adds the new modules without touching runtime data, and the snapshot removes them.
- **[`CrashAnalysisAndGuard.test.tsx`](../../../frontend/src/__tests__/CrashAnalysisAndGuard.test.tsx)** and **[`WorldResetAutomation.test.tsx`](../../../frontend/src/__tests__/WorldResetAutomation.test.tsx)**: Crash details, unblocking, and world reset settings.

---

## 3. Required Gates

| Gate | Pass Criteria |
|---|---|
| `ruff`, `pytest` on Python 3.11 / 3.12 / 3.13 | Exit code `0` |
| Static audits, including `--check-git-diff origin/main` | No issues |
| `tsc`, ESLint, Vitest, `next build`, license check on Node.js 20.18 / 22 | Exit code `0` |
| Playwright E2E | All tests pass |
| Release archive and extracted `next build` | All pages included, no development files |
| Update rehearsal from `v0.0.8`, `v0.0.9`, and `v0.0.10` | Update, rollback, and ZIP update succeed with data preserved |

---

## 4. Checked in CI or by a Person

- Docker image build and Windows runners (GitHub Actions).
- Android Termux, live Minecraft servers, and Discord delivery.
- `release.yml` on tag `v0.0.11` and the published assets.
