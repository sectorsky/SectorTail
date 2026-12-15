# SectorTail v0.0.4 Release Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.4 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Summary Risk Matrix

| Risk ID | Category | Severity | Likelihood | Mitigation / Control | Status |
|---|---|---|---|---|---|
| **R-04-01** | Upgrade Path / Legacy UI Bug | **High** | **High** | `v0.0.1`–`v0.0.3` builds cannot complete Web UI `/admin/update` to reach `v0.0.4` because `ReauthModal` renders behind `UpdateConfirmModal`. Clearly documented mandatory one-time CLI/installer/Docker upgrade steps in Release Notes, `CHANGELOG`, and `updating-and-rollback.md` | Documented & Communicated |
| **R-04-02** | UI / Step-Up Z-Index Regression | **High** | Low | Moved `ReauthModal` into `document.body` Portal at `z-[10020]`, raised `Toaster` to `10050`, and codified global z-index layering in `frontend/AGENTS.{md,ja.md}` + `SystemUpdateAndReauthFlow.test.tsx` | Mitigated (`vitest` 5 new tests) |
| **R-04-03** | UX / False Errors & Cancel Deadlock | **Medium** | Low | Added `Escape`/backdrop dismissal, synchronous `handled` guard against unmounted modals, `ReauthCancelledError` handling across all `22` UI callers, and deferred `setSystemRestarting(true)` until `202` | Mitigated (`SystemUpdateAndReauthFlow.test.tsx`) |
| **R-04-04** | Restart & Progress Polling Race | **Medium** | Low | Initialized backend `status="running"` synchronously before returning `202`, added `_starting_job` guard (`[202, 409]`), mapped `verify_checksum`/`auto_rollback` stages, and handled fast-restart `idle` polls | Mitigated (`test_system_update.py` & `SystemUpdateAndReauthFlow.test.tsx`) |
| **R-04-05** | CI / External Runtime Boundaries | **Medium** | Unknown | Guarded `bash -n` on Windows (`test_admin_emergency_recovery.py`), while live `docker build`, Windows CI runners, and live browser update restarts await CI & post-release checks | `[Unverified]` until CI & maintainer verification |

---

## 2. Detailed Risk Analysis & Rollback Safeguards

### R-04-01: In-App Web UI Upgrade Blocked on `v0.0.1`–`v0.0.3`
- **Risk**: Operators running `v0.0.1`, `v0.0.2`, or `v0.0.3` who see the `v0.0.4` update notification and click **Run Online Update** -> **Start Update** hit the old build's `ReauthModal` (`z-50`) hidden behind `UpdateConfirmModal` (`z-[10000]`), leaving the modal stuck at `"Starting..."` (manual ZIP upload has the same step-up prompt).
- **Mitigation**: Highlighted cleanly in GitHub Release Notes, [`CHANGELOG.{md,ja.md}`](../../../CHANGELOG.md), and [`updating-and-rollback.md`](../../en/updating-and-rollback.md) that `v0.0.1`–`v0.0.3` must perform a one-time upgrade via CLI/installer (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only` + OS setup script, or `docker compose up -d --build`). Once on `v0.0.4`, Web UI `/admin/update` functions properly for future updates.

### R-04-02, R-04-03 & R-04-04: Modal Stacking, Cancellation & Restart Polling Races
- **Risk**: Future modals using higher z-index values could re-bury `ReauthModal` or `Toaster`; slow preflight `await`s could accept concurrent starts; fast restarts could strand polling on `idle`.
- **Mitigation**: Global layering contract enforced in `frontend/AGENTS.{md,ja.md}`, Portal isolation in `ReauthModal.tsx`, synchronous `_starting_job` + `_set_job_state` in `update_service.py`, and regression suites in both Vitest and Pytest.

### R-04-05: CI & Post-Release Verification / Rollback Safeguards
- **Rollback Plan**: `.github/workflows/release.yml` publishes immutable `SectorTail-v0.0.4.zip` + `.sha256` + `SHA256SUMS.txt` assets; native installs can revert cleanly via `/admin/update` snapshot rollback or `bash rollback.sh` (`rollback.bat` on Windows), and Docker installs revert cleanly via the previous Git tag + `docker compose up -d --build`.
