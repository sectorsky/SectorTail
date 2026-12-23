# SectorTail v0.0.5 Release Go / No-Go Checklist

**Language / 言語**: **English** | [日本語](RELEASE_CHECKLIST.ja.md)

**v0.0.5 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Gate Overview & Sign-Off Rules

- **Target Version**: `0.0.5` (defined solely in [`data/app-info.json`](../../../data/app-info.json)) / **Release Tag**: `v0.0.5` (Standard Latest Release)
- **Rule**: Every `[Automated]` gate must pass cleanly after final edits before committing `dev`, merging `dev` -> `main`, or pushing tag `v0.0.5`. Host-dependent or GitHub UI actions remain marked `[Human]` until completed.

---

## 2. Gate 1 — Server Cleanup, Notification Dismissal & SSOT

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) updated to `0.0.5` and synchronized via `sync-app-info.js`; `python3 scripts/check_app_info_sync.py` confirms all 9 targets match (`version=0.0.5`, `GPL-3.0-or-later`).
- [x] `[Automated]` [`task_manager.py`](../../../backend/services/task_manager.py), [`servers.py`](../../../backend/routers/servers.py), and [`server_download_jobs.py`](../../../backend/services/server_download_jobs.py) resolve `task_types` `TypeError`, harden FK-safe `delete_server` & idle `download-jar` retry with confined `.part` cleanup, and add ServerCard direct **Retry Download** (`ServerCardModals.tsx` extracted).
- [x] `[Automated]` [`notifications.py`](../../../backend/routers/notifications.py), [`dashboard_triage_service.py`](../../../backend/services/dashboard_triage_service.py), [`TriageWidget.tsx`](../../../frontend/src/components/dashboard/widgets/TriageWidget.tsx), Notification Center, and `/notifications` support safe notification deletion / bulk **Clear finished** (`409` active guard, `security` isolation) and Triage **Acknowledge**.
- [x] `[Automated]` `pip-audit` (`backend/requirements.txt` & `requirements-termux.txt`) and `npm audit --audit-level=high` report zero High/Critical vulnerabilities, and `node frontend/scripts/validate-licenses.js` reports `0 error(s) / 0 warning(s)`.

---

## 3. Gate 2 — Uninstallation Guide & Documentation Parity

- [x] `[Automated]` Permanent guide #20 ([`docs/en/uninstalling.md`](../../en/uninstalling.md) & [`docs/ja/uninstalling.md`](../../ja/uninstalling.md)) covers data-preserving and complete removal across Ubuntu `systemd`, Ubuntu manual, Windows 10/11, Docker, and Android Termux, cross-linked across `README`, `index.md`, and lifecycle docs.
- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md), [`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md), [`updating-and-rollback.md`](../../en/updating-and-rollback.md), and [`docs/ja/updating-and-rollback.md`](../../ja/updating-and-rollback.md) document direct `v0.0.4` -> `v0.0.5` Web UI `/admin/update` support alongside the existing one-time CLI/installer/Docker notice for `v0.0.1`–`v0.0.3`.
- [x] `[Automated]` Static governance checks (`check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, and `--check-git-diff origin/main`) pass with zero issues.

---

## 4. Gate 3 — Quality Suites, Packaging & Working Tree Cleanliness

- [x] `[Automated]` `ruff check backend scripts`, `.venv` Python `pytest`, and clean-room Python `3.12` (`release.yml` parity) pass all `758` backend tests cleanly.
- [x] `[Automated]` Frontend `npm ci`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit` (`18 files / 52 tests`), `npm run build` (`38` routes), `npm run sbom`, and Playwright E2E (`4 passed`) all pass cleanly.
- [x] `[Automated]` `bash -n` across `12` POSIX scripts, `docker compose config --quiet`, and local `SectorTail-v0.0.5.zip` dry-run (`841` files, `docs/{en,ja}/uninstalling.md` present, zero test/`docs/release/` leaks) pass cleanly with `dist/` and tool noise removed.

---

## 5. Gate 4 — GitHub PR, Tagging & Post-Release Human Checks

- [ ] `[Human]` Commit and push `dev` via GitHub Desktop and confirm all PR CI checks targeting `main` (`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`, `Frontend`, `Browser E2E Smoke`, `Dependency Security & Docker Build`, `lint`, `design-lint`, including `--check-git-diff origin/main`) pass green.
- [ ] `[Human]` Merge `dev` -> `main` (preserving `dev`), pull `main` locally in GitHub Desktop, and create + push annotated tag `v0.0.5`.
- [ ] `[Human]` Confirm [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) publishes all 5 release assets (`SectorTail-v0.0.5.zip`, `SectorTail-v0.0.5.zip.sha256`, `SectorTail-v0.0.5.python.sbom.cdx.json`, `SectorTail-v0.0.5.node.sbom.cdx.json`, `SHA256SUMS.txt`), publish Release Notes with **Latest** selected, and smoke-test `v0.0.4` -> `v0.0.5` Web UI `/admin/update` plus incomplete server cleanup/retry on staging.
