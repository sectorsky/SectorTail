# SectorTail v0.0.7 Release Go / No-Go Checklist

**Language / 言語**: **English** | [日本語](RELEASE_CHECKLIST.ja.md)

**v0.0.7 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Gate Overview & Sign-Off Rules

- **Target Version**: `0.0.7` (defined solely in [`data/app-info.json`](../../../data/app-info.json)) / **Release Tag**: `v0.0.7` (Standard Latest Release)
- **Rule**: Every `[Automated]` gate must pass cleanly after final edits before committing `dev`, merging `dev` -> `main`, or pushing tag `v0.0.7`. Host-dependent or GitHub UI actions remain marked `[Human]` until completed.

---

## 2. Gate 1 — Monitoring, Upgrades, Player Detection & Discord Delivery

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) updated to `0.0.7` and synchronized via `sync-app-info.js`; repeat execution produces 0 extra diffs and `python3 scripts/check_app_info_sync.py` confirms all 9 targets match (`version=0.0.7`, `GPL-3.0-or-later`).
- [x] `[Automated]` Centralized 16-type server capabilities, Java SLP (TCP) / Bedrock RakNet Unconnected Ping (UDP), hybrid player monitoring, and proxy/`mc_xbox_broadcast` `list` guards verified in `test_protocol_ping_and_capabilities.py` (`6` tests).
- [x] `[Automated]` Unified Bedrock release resolution, channel switching, safe warning-logged non-4-segment fallback, `mc_version` DB persistence, config protection, and `.bak` executable rollback verified in `test_bedrock_and_core_upgrade.py` (`4` tests).
- [x] `[Automated]` Anchored Bedrock/Java join/leave parsing, 2000-line ring-buffer cursor fix, Discord REST API v10 delivery, token normalization, channel override precedence, `bypass_conditions`, `send_command` normalization, and 42-placeholder/avatar/icon/template suites pass (`test_scheduler_player_join_and_discord_bot.py`, `test_scheduler_v2_complete.py`, `test_discord_placeholders_and_delivery.py`, `test_discord_chat_relay_events_and_templates.py`).
- [x] `[Automated]` `pip-audit` (`backend/requirements.txt` & `requirements-termux.txt`) and `npm audit --audit-level=high` report zero High/Critical vulnerabilities, and `node frontend/scripts/validate-licenses.js` reports `0 error(s) / 0 warning(s)`.

---

## 3. Gate 2 — Responsive UX, Upgrade Guidance & Documentation Parity

- [x] `[Automated]` Per-field `+ Var` portal picker, `DiscordResponsiveWorkspace`, mobile `DiscordMessagePreview`, collapsible Scheduler task cards, and cross-app tooltips/presets verified via Vitest (`23` files / `80` tests) and `check_design.py`.
- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md), [`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md), `README*`, `AGENTS*`, `.github/ISSUE_TEMPLATE/bug_report.yml`, `docs/{en,ja}/index.md`, core permanent guides, and `docs/release/v0.0.7/` (`6` EN/JA pairs) updated symmetrically, noting `v0.0.6` Web UI upgrade compatibility vs. one-time CLI/installer upgrades for `v0.0.1`–`v0.0.5`.
- [x] `[Automated]` Static governance checks (`check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, and `--check-git-diff origin/main`) pass with zero issues (`77` EN/JA doc pairs).

---

## 4. Gate 3 — Quality Suites, Packaging & Working Tree Cleanliness

- [x] `[Automated]` `ruff check backend scripts`, `.venv` Python `3.15.0` `pytest`, and clean-room Python `3.12.16` (`release.yml` parity) pass all `786` backend tests cleanly.
- [x] `[Automated]` Frontend `npm ci`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit` (`23 files / 80 tests`), `npm run build` (`40` route entries / `29` static pages), `npm run sbom`, and Playwright E2E (`4 passed`) all pass cleanly.
- [x] `[Automated]` `bash -n` across `12` POSIX scripts, `python3 -S scripts/rollback_update.py --help`, `docker compose config --quiet`, and exact `release.yml` packaging dry-run (`SectorTail-v0.0.7.zip` `879` files, Python SBOM `80` components, Node SBOM `670` components, `sha256sum -c` OK, zero test/`docs/release/` leaks) pass cleanly with `dist/` and tool noise removed.

---

## 5. Gate 4 — GitHub PR, Tagging & Post-Release Human Checks

- [ ] `[Human]` Commit and push `dev` via GitHub Desktop and confirm all PR CI checks targeting `main` (`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`, `Frontend`, `Browser E2E Smoke`, `Dependency Security & Docker Build`, `lint`, `design-lint`, including `--check-git-diff origin/main`) pass green.
- [ ] `[Human]` Merge `dev` -> `main` (preserving `dev`), pull `main` locally in GitHub Desktop, and create + push annotated tag `v0.0.7`.
- [ ] `[Human]` Confirm [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) publishes all 5 release assets (`SectorTail-v0.0.7.zip`, `SectorTail-v0.0.7.zip.sha256`, `SectorTail-v0.0.7.python.sbom.cdx.json`, `SectorTail-v0.0.7.node.sbom.cdx.json`, `SHA256SUMS.txt`), edit & publish Release Notes with **Set as the latest release** selected, and smoke-test `/admin/update` (`v0.0.6` -> `v0.0.7`) and Discord/Bedrock flows on staging.
