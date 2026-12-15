# SectorTail v0.0.4 Release Go / No-Go Checklist

**Language / 言語**: **English** | [日本語](RELEASE_CHECKLIST.ja.md)

**v0.0.4 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Gate Overview & Sign-Off Rules

- **Target Version**: `0.0.4` (defined solely in [`data/app-info.json`](../../../data/app-info.json)) / **Release Tag**: `v0.0.4` (Standard Latest Release)
- **Rule**: Every `[Automated]` gate must pass cleanly after final code and documentation edits before committing `dev`, merging `dev` -> `main`, or pushing tag `v0.0.4`. Host-dependent or GitHub UI actions remain marked `[Human]` until completed.

---

## 2. Gate 1 — Version SSOT, Step-Up Reauth & Progress Safety

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) updated to `0.0.4` and synchronized via `sync-app-info.js`; `python3 scripts/check_app_info_sync.py` confirms all 9 targets match (`version=0.0.4`, `GPL-3.0-or-later`).
- [x] `[Automated]` [`ReauthModal.tsx`](../../../frontend/src/components/ReauthModal.tsx) renders via `document.body` Portal at `z-[10020]` above `UpdateConfirmModal` (`z-[10000]`) & `UpdateRestartOverlay` (`z-[10001]`), `<Toaster>` uses `zIndex: 10050`, and `ReauthCancelledError` toast suppression covers all `22` `withReauth` UI callers.
- [x] `[Automated]` [`useSystemUpdateExecution.ts`](../../../frontend/src/hooks/useSystemUpdateExecution.ts), [`UpdateRestartOverlay.tsx`](../../../frontend/src/components/admin/update/UpdateRestartOverlay.tsx), and [`update_service.py`](../../../backend/services/update_service.py) defer `setSystemRestarting`, map `verify_checksum`/`auto_rollback` cleanly (`update.progress.auto_rolling_back_notice`), transition fast-restarted `idle` polls to health checks, and guard concurrent update starts (`test_system_update.py` & `SystemUpdateAndReauthFlow.test.tsx`).
- [x] `[Automated]` `pip-audit` (`backend/requirements.txt` & `backend/requirements-termux.txt`) and `npm audit --audit-level=high` report zero High/Critical vulnerabilities, and `node frontend/scripts/validate-licenses.js` reports `0 error(s) / 0 warning(s)`.

---

## 3. Gate 2 — Upgrade Boundary Notice & Documentation Parity

- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md), [`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md), [`docs/en/updating-and-rollback.md`](../../en/updating-and-rollback.md), and [`docs/ja/updating-and-rollback.md`](../../ja/updating-and-rollback.md) clearly warn that `v0.0.1`–`v0.0.3` cannot upgrade to `v0.0.4` via Web UI `/admin/update` and document exact CLI/installer/Docker upgrade steps.
- [x] `[Automated]` Standardized z-index hierarchy and `isReauthCancelled(err)` rules are documented symmetrically in [`frontend/AGENTS.md`](../../../frontend/AGENTS.md) and [`frontend/AGENTS.ja.md`](../../../frontend/AGENTS.ja.md).
- [x] `[Automated]` `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, and `--check-git-diff origin/main` pass with `0` issues across all EN/JA pairs (`58` pairs total).

---

## 4. Gate 3 — Quality Suites, Packaging & Working Tree Cleanliness

- [x] `[Automated]` `ruff check backend scripts`, `.venv` Python `3.15.0` `pytest`, and clean-room Python `3.12.16` (`release.yml` parity) pass all `754` backend tests cleanly (with Windows WSL stub fix verified in [`test_admin_emergency_recovery.py`](../../../backend/tests/test_admin_emergency_recovery.py)).
- [x] `[Automated]` Frontend `npm ci`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit` (`17 files / 48 tests`), `npm run build` (`38` routes), `npm run sbom`, and Playwright E2E (`4 passed`) all pass cleanly.
- [x] `[Automated]` `bash -n` across 9 scripts, `docker compose config --quiet`, and local `SectorTail-v0.0.4.zip` dry-run (`838` files, zero test/dev/`docs/release/` leaks) pass cleanly with `dist/` and tool noise removed.

---

## 5. Gate 4 — GitHub PR, Tagging & Post-Release Human Checks

- [ ] `[Human]` Commit and push `dev` via GitHub Desktop and confirm all PR CI checks targeting `main` (`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`, `Frontend`, `Browser E2E Smoke`, `Dependency Security & Docker Build`, `lint`, `design-lint`, including `--check-git-diff origin/main`) pass green.
- [ ] `[Human]` Merge `dev` -> `main` (preserving `dev`), pull `main` locally in GitHub Desktop, and create + push annotated tag `v0.0.4`.
- [ ] `[Human]` Confirm [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) publishes all 5 release assets (`SectorTail-v0.0.4.zip`, `SectorTail-v0.0.4.zip.sha256`, `SectorTail-v0.0.4.python.sbom.cdx.json`, `SectorTail-v0.0.4.node.sbom.cdx.json`, `SHA256SUMS.txt`), publish Release Notes prominently displaying the `v0.0.1`–`v0.0.3` CLI/Docker upgrade notice with **Latest** selected, and verify CLI upgrade -> `/admin/update` flow on staging.
