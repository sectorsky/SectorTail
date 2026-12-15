# SectorTail v0.0.6 Release Go / No-Go Checklist

**Language / 言語**: **English** | [日本語](RELEASE_CHECKLIST.ja.md)

**v0.0.6 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Gate Overview & Sign-Off Rules

- **Target Version**: `0.0.6` (defined solely in [`data/app-info.json`](../../../data/app-info.json)) / **Release Tag**: `v0.0.6` (Standard Latest Release)
- **Rule**: Every `[Automated]` gate must pass cleanly after final edits before committing `dev`, merging `dev` -> `main`, or pushing tag `v0.0.6`. Host-dependent or GitHub UI actions remain marked `[Human]` until completed.

---

## 2. Gate 1 — `NODE_ENV` Isolation, Updater Dependency Sync & Rollback Safety

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) updated to `0.0.6` and synchronized via `sync-app-info.js`; `python3 scripts/check_app_info_sync.py` confirms all 9 targets match (`version=0.0.6`, `GPL-3.0-or-later`).
- [x] `[Automated]` `compute_node_manifest_deps_sha256` ([`update_archive.py`](../../../backend/services/update_archive.py)), `_run_cmd_sync` env stripping (`NODE_ENV`/`NPM_CONFIG_PRODUCTION`/`NPM_CONFIG_OMIT`), `_find_missing_frontend_build_packages`, and `npm ci --include=dev` ([`update_service.py`](../../../backend/services/update_service.py)) prevent `devDependencies` pruning (`getPostCssPlugins` / `@tailwindcss/postcss`) and auto-repair missing build packages.
- [x] `[Automated]` Automatic rollback ([`update_service.py`](../../../backend/services/update_service.py)) and CLI rollback ([`rollback_update.py`](../../../scripts/rollback_update.py)) verify exit codes on `sync-app-info.js` and `npm run build`, restore missing/changed `devDependencies` cleanly, log masked diagnostic output via `_log_command_failure`, and extract root error lines via `_format_command_failure_summary`.
- [x] `[Automated]` [`deploy/sectortail.service`](../../../deploy/sectortail.service) and [`start-termux-prod.sh`](../../../start-termux-prod.sh) remove parent-wide `NODE_ENV=production` (scoped inside `startup_process_ops.py` strictly to Next.js subprocesses), and all OS setup scripts (`install-ubuntu-service.sh`, `setup-ubuntu.sh`, `setup-termux.sh`, `setup-windows.ps1`) strip `NODE_ENV` and pass `--include=dev`.
- [x] `[Automated]` `pip-audit` (`backend/requirements.txt` & `requirements-termux.txt`) and `npm audit --audit-level=high` report zero High/Critical vulnerabilities, and `node frontend/scripts/validate-licenses.js` reports `0 error(s) / 0 warning(s)`.

---

## 3. Gate 2 — Upgrade Boundary Notice & Documentation Parity

- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md), [`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md), [`updating-and-rollback.md`](../../en/updating-and-rollback.md), and [`updating-and-rollback.ja.md`](../../ja/updating-and-rollback.md) clearly warn that `v0.0.4`–`v0.0.5` `systemd` (`/opt/sectortail`) / Termux (`start-termux-prod.sh`) / global `NODE_ENV=production` instances (plus `v0.0.1`–`v0.0.3`) require one CLI/installer upgrade to reach `v0.0.6`, and [`troubleshooting-and-faq.md`](../../en/troubleshooting-and-faq.md) documents `getPostCssPlugins` recovery steps.
- [x] `[Automated]` `README*`, `AGENTS*`, `.github/ISSUE_TEMPLATE/bug_report.yml`, `docs/{en,ja}/index.md`, core permanent guides, and `docs/release/v0.0.6/` (`6` EN/JA pairs) are updated symmetrically.
- [x] `[Automated]` Static governance checks (`check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, and `--check-git-diff origin/main`) pass with zero issues.

---

## 4. Gate 3 — Quality Suites, Packaging & Working Tree Cleanliness

- [x] `[Automated]` `ruff check backend scripts`, `.venv` Python `pytest`, and clean-room Python `3.12.16` (`release.yml` parity) pass all `762` backend tests cleanly.
- [x] `[Automated]` Frontend `npm ci`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit` (`18 files / 52 tests`), `npm run build` (`38` routes / `29` static pages), `npm run sbom`, and Playwright E2E (`4 passed`) all pass cleanly.
- [x] `[Automated]` `bash -n` across `12` POSIX scripts, `python3 -S scripts/rollback_update.py --help`, `docker compose config --quiet`, and local `SectorTail-v0.0.6.zip` dry-run (`841` files, `version=0.0.6`, zero test/`docs/release/` leaks) pass cleanly with `dist/` and tool noise removed.

---

## 5. Gate 4 — GitHub PR, Tagging & Post-Release Human Checks

- [ ] `[Human]` Commit and push `dev` via GitHub Desktop and confirm all PR CI checks targeting `main` (`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`, `Frontend`, `Browser E2E Smoke`, `Dependency Security & Docker Build`, `lint`, `design-lint`, including `--check-git-diff origin/main`) pass green.
- [ ] `[Human]` Merge `dev` -> `main` (preserving `dev`), pull `main` locally in GitHub Desktop, and create + push annotated tag `v0.0.6`.
- [ ] `[Human]` Confirm [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) publishes all 5 release assets (`SectorTail-v0.0.6.zip`, `SectorTail-v0.0.6.zip.sha256`, `SectorTail-v0.0.6.python.sbom.cdx.json`, `SectorTail-v0.0.6.node.sbom.cdx.json`, `SHA256SUMS.txt`), publish Release Notes prominently displaying the `v0.0.4`–`v0.0.5` `systemd`/Termux one-time CLI/installer upgrade notice with **Latest** selected, and verify CLI upgrade -> `v0.0.6` -> `/admin/update` flow on staging.
