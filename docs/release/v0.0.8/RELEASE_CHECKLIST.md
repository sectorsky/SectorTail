# SectorTail v0.0.8 Release Go / No-Go Checklist

**Language / 言語**: **English** | [日本語](RELEASE_CHECKLIST.ja.md)

**v0.0.8 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Gate Overview & Sign-Off Rules

- **Target Version**: `0.0.8` (defined solely in [`data/app-info.json`](../../../data/app-info.json)) / **Release Tag**: `v0.0.8` (Standard Latest Release)
- **Rule**: Every `[Automated]` gate must pass cleanly after final edits before committing `dev`, merging `dev` -> `main`, or pushing tag `v0.0.8`. Host-dependent or GitHub UI actions remain marked `[Human]` until completed.

---

## 2. Gate 1 — Production 404 Fix, Route Guards & Command Palette Fix

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) updated to `0.0.8` and synchronized via `sync-app-info.js`; repeat execution produces 0 extra diffs and `python3 scripts/check_app_info_sync.py` confirms all 9 targets match (`version=0.0.8`, `GPL-3.0-or-later`).
- [x] `[Automated]` Root-scoped `update_archive.py` exclusions, `REQUIRED_FRONTEND_ROUTE_FILES` / `REQUIRED_BUILT_APP_ROUTES` fail-closed guards, aligned `rollback_update.py` / `.dockerignore` / `check_spdx.py`, and dynamic version lookup pass in `test_system_update.py`, `test_core_reliability_platform_and_updater.py`, and `test_qa_audit_scripts.py`.
- [x] `[Automated]` Command Palette `SERVER_SUBROUTES` (`/backup`, `/analytics?server=<id>` with `menu.metrics.read` guard) passes `CommandPaletteRoutes.test.tsx`.
- [x] `[Automated]` `pip-audit` (`backend/requirements.txt` & `requirements-termux.txt`) and `npm audit --audit-level=high` report zero High/Critical vulnerabilities, and `node frontend/scripts/validate-licenses.js` reports `0 error(s) / 0 warning(s)`.

---

## 3. Gate 2 — Documentation, Upgrade Guidance & Static Compliance

- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md), [`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md), `README*`, `AGENTS*`, `.github/ISSUE_TEMPLATE/bug_report.yml`, `docs/{en,ja}/index.md`, paired guides, and `docs/release/v0.0.8/` (`6` EN/JA pairs) updated symmetrically with the mandatory one-time CLI/installer/Docker upgrade notice for `v0.0.1`–`v0.0.7`.
- [x] `[Automated]` Static governance checks (`check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, and `--check-git-diff origin/main` + working-tree diff parity) pass with zero issues (`83` EN/JA doc pairs).

---

## 4. Gate 3 — Quality Suites, Packaging & Working Tree Cleanliness

- [x] `[Automated]` `ruff check backend scripts`, `.venv` Python `3.15.0` `pytest` (`790 passed`), clean-room Python `3.12.16` `pytest` (`790 passed`), and targeted Python `3.11.7` / `3.13.16` (`40 passed` each) all pass cleanly.
- [x] `[Automated]` Frontend `npm ci`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit` (`24` files / `83` tests), `npm run build` (`29/29` static pages), `npm run sbom`, and Playwright E2E (`5 passed (1.6m)`) pass cleanly.
- [x] `[Automated]` `bash -n` across `12` POSIX scripts, `python3 -S scripts/rollback_update.py --help`, `docker compose config --quiet`, and exact `release.yml` packaging (`SectorTail-v0.0.8.zip` `897` files, `39` pages, `5` log components) + extracted-archive `next build` (`39` routes emitted) + CycloneDX `1.6` SBOM + `sha256sum -c` dry-run pass cleanly with temporary artifacts deleted.

---

## 5. Gate 4 — GitHub PR, Tagging & Post-Release Human Checks

- [ ] `[Human]` Commit and push `dev` via GitHub Desktop and confirm all PR CI checks targeting `main` (`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`, `Frontend`, `Browser E2E Smoke`, `Dependency Security & Docker Build`, `lint`, `design-lint`, including `--check-git-diff origin/main`) pass green.
- [ ] `[Human]` Merge `dev` -> `main` (preserving `dev`), pull `main` locally in GitHub Desktop, and create + push annotated tag `v0.0.8`.
- [ ] `[Human]` Confirm [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) publishes all 5 release assets (`SectorTail-v0.0.8.zip`, `SectorTail-v0.0.8.zip.sha256`, `SectorTail-v0.0.8.python.sbom.cdx.json`, `SectorTail-v0.0.8.node.sbom.cdx.json`, `SHA256SUMS.txt`), edit & publish Release Notes with **Set as the latest release** selected, and verify CLI upgrade `v0.0.7` -> `v0.0.8` plus `/servers`, `/admin/logs`, and Command Palette navigation on staging.
