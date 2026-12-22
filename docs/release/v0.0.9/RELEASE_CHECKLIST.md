# SectorTail v0.0.9 Release Go / No-Go Checklist

**Language / 言語**: **English** | [日本語](RELEASE_CHECKLIST.ja.md)

**v0.0.9 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Gate Overview & Sign-Off Rules

- **Target Version**: `0.0.9` (defined solely in [`data/app-info.json`](../../../data/app-info.json)) / **Release Tag**: `v0.0.9` (Standard Latest Release)
- **Rule**: Every `[Automated]` gate must pass cleanly after final edits before committing `dev`, merging `dev` -> `main`, or pushing tag `v0.0.9`. Host-dependent or GitHub UI actions remain marked `[Human]` until completed.

---

## 2. Gate 1 — Dynamic Placeholders, Bot Credential Linking & Security Audits

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) updated to `0.0.9` and synchronized via `sync-app-info.js`; repeat execution produces 0 extra diffs and `python3 scripts/check_app_info_sync.py` confirms all 9 targets match (`version=0.0.9`, `GPL-3.0-or-later`).
- [x] `[Automated]` Bedrock, Java, and proxy dynamic placeholder propagation (FIFO locking, `trigger_meta`, pure-BDS secondary avatars, 42+6 placeholder audit, circular import fix) and Bot credential set linking (`discord_bot_credential_id`, 409 delete guard, `switched_to_cred` legacy token clear, lifecycle sync) pass `test_v009_discord_placeholders_and_credentials.py` and `DiscordBotTokenSourceAndSettings.test.tsx`.
- [x] `[Automated]` `v0.0.8` -> `v0.0.9` upgrade archive, clean sync, `discord_bot_credential_id` idempotent DB migration, legacy direct token compatibility, and rollback pass `test_v008_to_v009_upgrade_migration_legacy_token_and_rollback`.
- [x] `[Automated]` `npm audit --audit-level=high` reports `0` high/critical vulnerabilities (replacing `jsdom` with `happy-dom@^21.0.4` and overriding `minimatch@^11.0.0` to `11.0.21`), `pip-audit --ignore-vuln CVE-2026-137940` passes both Python manifests (`No known vulnerabilities found, 1 ignored`), and `node frontend/scripts/validate-licenses.js` reports `0 error(s) / 0 warning(s)` (`557` Node packages).

---

## 3. Gate 2 — Documentation, Upgrade Guidance & Static Compliance

- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md), [`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md), `README*`, `AGENTS*`, `.github/ISSUE_TEMPLATE/bug_report.yml`, `docs/{en,ja}/index.md`, paired guides, and `docs/release/v0.0.9/` (`6` EN/JA pairs) updated symmetrically with `v0.0.8` -> `v0.0.9` direct Web UI / offline `devDependencies` notes and `v0.0.1`–`v0.0.7` one-time CLI/installer/Docker upgrade notice.
- [x] `[Automated]` Static governance checks (`check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, and `--check-git-diff origin/main` + working-tree diff parity) pass with zero issues (`89` EN/JA doc pairs).

---

## 4. Gate 3 — Quality Suites, Packaging & Working Tree Cleanliness

- [x] `[Automated]` `ruff check backend scripts`, `.venv` Python `3.15.0` `pytest` (`796 passed`), clean-room Python `3.12.16` `pytest` (`796 passed`), and targeted Python `3.11.7` / `3.13.16` (`62 passed` each) all pass cleanly.
- [x] `[Automated]` Frontend `npm ci`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit` (`25` files / `86` tests on `happy-dom`), `npm run build` (`29/29` static pages), `npm run sbom`, and Playwright E2E (`5 passed (1.4m)`) pass cleanly.
- [x] `[Automated]` `bash -n` across `12` POSIX scripts, `python3 -S scripts/rollback_update.py --help`, `docker compose config --quiet`, and exact `release.yml` packaging (`SectorTail-v0.0.9.zip` `899` files, `39` pages, `5` log components) + extracted-archive `next build` (`39` routes emitted) + CycloneDX `1.6` SBOM (`80` Python / `642` Node) + `sha256sum -c` dry-run pass cleanly with temporary artifacts deleted.

---

## 5. Gate 4 — GitHub PR, Tagging & Post-Release Human Checks

- [ ] `[Human]` Commit and push `dev` and confirm all PR CI checks targeting `main` (`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`, `Frontend`, `Browser E2E Smoke`, `Dependency Security & Docker Build`, `lint`, `design-lint`, including `--check-git-diff origin/main`) pass green.
- [ ] `[Human]` Merge `dev` -> `main` (preserving `dev`), pull `main` locally, and create + push annotated tag `v0.0.9`.
- [ ] `[Human]` Confirm [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) publishes all 5 release assets (`SectorTail-v0.0.9.zip`, `SectorTail-v0.0.9.zip.sha256`, `SectorTail-v0.0.9.python.sbom.cdx.json`, `SectorTail-v0.0.9.node.sbom.cdx.json`, `SHA256SUMS.txt`), edit & publish Release Notes with **Set as the latest release** selected, and verify `v0.0.8` -> `v0.0.9` `/admin/update` plus live Bedrock/Discord Bot credential linking on staging.
