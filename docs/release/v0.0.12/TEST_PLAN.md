# SectorTail v0.0.12 Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.12 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose

Defines the automated gates and manual boundaries for `v0.0.12`. Observed results are recorded in the [Audit Evidence](AUDIT_EVIDENCE.md).

---

## 2. Tests Added or Updated

- **[`test_server_groups.py`](../../../backend/tests/test_server_groups.py)**, **[`test_server_group_operations.py`](../../../backend/tests/test_server_group_operations.py)**, and **[`test_server_group_automations.py`](../../../backend/tests/test_server_group_automations.py)**: Membership, order, permissions, failures in the middle, and automations of a group.
- **[`test_play_time_backup.py`](../../../backend/tests/test_play_time_backup.py)** and **[`test_backup_runtime_rules.py`](../../../backend/tests/test_backup_runtime_rules.py)**: Play time, catching up after a power cut, number of backups kept, and hooks.
- **[`test_public_ip_lookup.py`](../../../backend/tests/test_public_ip_lookup.py)**: Fixed destinations, limits, refused answers, and turning the lookup off.
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.12` counts as newer than `0.0.11`, the sync replaces the former screens without touching runtime data, the snapshot restores them, and a finished rollback is recorded in the restored database.
- **[`OverviewLayout.test.tsx`](../../../frontend/src/__tests__/OverviewLayout.test.tsx)**, **[`ServerPageNav.test.tsx`](../../../frontend/src/__tests__/ServerPageNav.test.tsx)**, and **[`surfaceContrast.test.ts`](../../../frontend/src/__tests__/surfaceContrast.test.ts)**: Arranging pages, the phone menu, and the contrast of both themes.

---

## 3. Required Gates

| Gate | Pass Criteria |
|---|---|
| `ruff`, `pytest` on Python 3.11 / 3.12 / 3.13 | Exit code `0` |
| `pytest` with a clock as coarse as on Windows | Exit code `0` |
| Static audits, including `--check-git-diff origin/main` | No issues |
| `tsc`, ESLint, Vitest, `next build`, license check on Node.js 20.18 / 22 | Exit code `0` |
| Playwright E2E | All tests pass |
| Release archive and extracted `next build` | All pages included, no development files |
| Update rehearsal from `v0.0.8`, `v0.0.9`, `v0.0.10`, and `v0.0.11` | Update, rollback, and ZIP update succeed with data preserved |

---

## 4. Checked in CI or by a Person

- Docker image build and Windows runners (GitHub Actions).
- Android Termux, live Minecraft servers, real routers, and Discord delivery.
- `release.yml` on tag `v0.0.12` and the published assets.
