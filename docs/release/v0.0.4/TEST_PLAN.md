# SectorTail v0.0.4 Quality Assurance & Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.4 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose & Evidence Policy

This Test Plan defines the automated and manual verification gates for **SectorTail `v0.0.4`**. Every claim strictly separates directly executed verification outputs (`[Verified]`) from Windows CI runners, live Docker daemon builds, host-privileged restarts, and post-tag GitHub Actions release infrastructure (`[Unverified]` / `[Human]`).

---

## 2. Automated Test Coverage Added or Updated for `v0.0.4`

1. **[`frontend/src/__tests__/SystemUpdateAndReauthFlow.test.tsx`](../../../frontend/src/__tests__/SystemUpdateAndReauthFlow.test.tsx)** (`5` tests):
   - Verifies immediate rejection with original `403` when `withReauth` runs without a mounted `ReauthModal` listener.
   - Verifies the full `/admin/update` step-up flow: `UpdateConfirmModal` -> `403 i18n:auth.reauth_required` -> `ReauthModal` rendered inside `document.body` Portal at `z-[10020]` above `z-[10000]` while `setSystemRestarting` remains uncalled -> credential submission retries `POST /system/update/apply` -> `202` enables `setSystemRestarting(true)`, pauses notifications, closes confirm modal, and renders `UpdateRestartOverlay` (`z-[10001]`).
   - Verifies cancelling `ReauthModal` via Cancel button, `Escape` key, or backdrop click throws `ReauthCancelledError`, emits zero `toast.error` calls, and restores `UpdateConfirmModal` from `"Starting..."` back to interactive state.
   - Verifies `phase === 'running'` polls receiving `{ status: 'idle' }` after fast restart transition cleanly to `restarting` and invoke `checkSystemHealth`.
   - Verifies `UpdateRestartOverlay` maps `verify_checksum` to stage `2` and `auto_rollback` to stage `3` while displaying `update.progress.auto_rolling_back_notice`.
2. **[`backend/tests/test_system_update.py`](../../../backend/tests/test_system_update.py)** (`test_online_update_sync_running_state_and_concurrent_start_guard`, `8` tests total):
   - Seeds stale `"failed"` state, dispatches two concurrent `POST /api/system/update/apply` requests while `check_for_updates` awaits, and verifies `[202, 409]` arbitration plus immediate `"running"` status with cleared `error` before background pipeline steps advance.
3. **[`backend/tests/test_admin_emergency_recovery.py`](../../../backend/tests/test_admin_emergency_recovery.py)** (`7` tests):
   - Adds cross-platform wrapper content checks (`recover-admin.sh` & `recover-admin.bat`) and scopes `bash -n recover-admin.sh` to `if os.name != "nt":` so `windows-latest` runners do not invoke the unconfigured WSL stub.

---

## 3. Mandatory Pre-Release Verification Matrix

| Gate Category | Command | Required Outcome | Target Platform |
|---|---|---|---|
| **SSOT Sync** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`, `version=0.0.4`, 9 targets synced | Cross-platform |
| **Backend Lint & Clean-Room Suite** | `ruff check backend scripts`, `.venv` Python `3.15.0`, & clean-room Python `3.12.16` `pytest -W default backend/tests` | Exit `0`, all `754` tests pass cleanly | Linux & Windows CI |
| **Python Vulnerability Audit** | `uvx pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements*.txt` | Exit `0`, `No known vulnerabilities found` | Cross-platform |
| **Static Compliance Suite** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `check_docs_sync.py --check-git-diff origin/main` | All Exit `0`, `0` broken links or one-sided doc diffs | Repository-wide |
| **Shell Syntax & Compose** | `bash -n` across all 9 POSIX scripts + `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend CI, E2E & Licenses** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`, `48` Vitest + `4` E2E passed, `0` high/critical CVEs, `0` license warnings/errors | Linux & Windows CI |
| **Archive Dry-Run** | Build `SectorTail-v0.0.4.zip` via `services.update_archive.build_release_archive` | Valid root prefix (`SectorTail-v0.0.4/`), mandatory files present, `backend/tests/` & `docs/release/` excluded | Linux / Windows |

---

## 4. Host & Post-Release Unverified Boundaries

- Full container image build (`docker build -t sectortail:ci-test .`) on a running Docker daemon (covered by GitHub Actions `security-and-container`).
- Native Windows CI (`windows-latest` Python `3.11`/`3.13`, Node `20.18`/`22`, `recover-admin.bat`, `start-windows-*.bat`) and Android Termux runtime checks.
- End-to-end live browser online update smoke test on a `v0.0.4`+ staging instance (since `v0.0.1`–`v0.0.3` must first be updated via CLI/installer/Docker to `v0.0.4`), and live `.github/workflows/release.yml` 5-asset generation after tagging `v0.0.4`.
