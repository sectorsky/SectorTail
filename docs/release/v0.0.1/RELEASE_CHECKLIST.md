# SectorTail v0.0.1 Release Go / No-Go Checklist

**Language / 言語**: **English** | [日本語](RELEASE_CHECKLIST.ja.md)

**v0.0.1 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [README Improvement Plan](README_IMPROVEMENT_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Doc Audit](DOCUMENTATION_FINAL_AUDIT.md) | [README Report](README_IMPROVEMENT_REPORT.md) | [Final Doc Index](FINAL_DOCUMENTATION_INDEX.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md) | [Final Cleanup Report](FINAL_CLEANUP_REPORT.md)

---

## 1. Gate Overview & Sign-Off Rules

- **Target Version**: `0.0.1` (from [`data/app-info.json`](../../../data/app-info.json)) / **Release Tag**: `v0.0.1` (Standard Latest Release)
- **Rule**: Every `[Automated]` item MUST pass with `Exit 0` after the final code/doc edit. Unverified native-OS or GitHub Web actions MUST be marked explicitly as human-verified before Go sign-off—never mark an unexecuted check complete.

---

## 2. Gate 1 — Legal, Copyright & Third-Party Assets (Phase 1)

- [x] `[Automated]` Proprietary Mojang files `backend/services/item_assets/lang/en_us.json` and `ja_jp.json` are permanently deleted from Git and excluded from archives, while [`data/lang/en_US.json`](../../../data/lang/en_US.json) and [`data/lang/ja_JP.json`](../../../data/lang/ja_JP.json) remain completely intact.
- [x] `[Automated]` Runtime `ensure_vanilla_lang_json()` fetches vanilla localization into `data/cache/vanilla_assets/` and degrades safely offline without bundled Mojang assets.
- [x] `[Automated]` UI copyright footer in `data/lang/*.json`, `i18nFallbacks.ts`, and `AboutAppModal.tsx` renders `© 2026 SectorSky` (zero occurrences of `Shimarisu`), verified by `check_app_info_sync.py`.
- [x] `[Automated]` Unused `react-icons` (CC-BY-SA-3.0 risk), `@xterm/*`, `alembic`, empty `uv.lock`, tracked `tsconfig.tsbuildinfo`, and `frontend/public/images/README.md` are removed/untracked.
- [x] `[Automated]` Root `NOTICE` created (Apache-2.0 NOTICE texts, Google Font `Nunito` SIL OFL 1.1, Mojang unofficial disclaimer, third-party trademarks); `AboutAppModal.tsx` displays Mojang disclaimer and Python `renderBundled()`.
- [x] `[Automated]` `data/license/node-licenses.json` (including Vitest/Playwright devDeps) and `data/license/python-licenses.json` (including `audioop-lts` and GPL-2.0 text for `asyncssh`) regenerated and `validate-licenses.js` exits `0`.
- [x] `[Automated]` `python3 scripts/check_spdx.py` passes with `SPDX-License-Identifier: GPL-3.0-or-later` and copyright line present across all source/script files.
- [ ] `[Human]` Confirm legal comfort on `vanilla_downloader.py` runtime Mojang asset acquisition, minimal fallback terms in `vanilla_lang.py`, `BlueOak-1.0.0`, `caniuse-lite` (CC-BY-4.0), and `server_properties_fields` provenance ([RISK_REGISTER.md](RISK_REGISTER.md)).

---

## 3. Gate 2 — Security, Auth & Secret Protection (Phases 2–3)

- [x] `[Automated]` First-boot bootstrap generates a cryptographic random `admin` password (`data/initial_admin_password.txt` `0600` + stdout) and enforces `must_change_password` across REST, WebSocket, and SFTP until changed.
- [x] `[Automated]` Browser sessions use `st_access_token` (`HttpOnly; SameSite=Lax`, `Secure` on HTTPS) + CSRF double-submit `X-CSRF-Token` + `Origin` checks; `document.cookie` exposes zero JWT.
- [x] `[Automated]` Console WebSocket uses short-lived single-use `POST /api/console/{server_id}/ws-ticket`, checks `Origin`, rejects `mfa_pending`/revoked JWTs, and enforces `server.console.read`/`write`.
- [x] `[Automated]` Password min length = `12`, uniform `401` timing on unknown/disabled users, `(username, ip)` lockout, rate limits on `/api/security/reauth` + MFA endpoints, TOTP step replay guard, single-use `mfa_pending`.
- [x] `[Automated]` CSP + conditional HSTS active; `/api/docs`, `/api/redoc`, `/openapi.json` disabled when `APP_DEBUG=false`; production requires `len(SECRET_KEY) >= 32` & valid `JWT_ALGORITHM`; HKDF domain separation with legacy SHA-256 fallback decryption.
- [x] `[Automated]` `files.py` `server_id="global"` restricted to `admin`; `delete_path(".")` & `delete_java(".")` rejected; `chmod` masked to `0o777`.
- [x] `[Automated]` `LocalStorageAdapter`, `delete_backup`, `preview_backup`, and `restore_backup` strictly confined to `BACKUP_DIR` + `.env` `BACKUP_ALLOWED_LOCAL_ROOTS` + owned `BackupRecord`; backup decryption passwords sent via POST ticket; OAuth `state` bound to `user_id` with server-side vault persistence.
- [x] `[Automated]` Modpack / Mod update URLs enforce SSRF allowlist + redirect checks + IP pinning; CurseForge `overrides` bounded via `resolve_within`; `url_guard.py` fails closed on DNS errors; remote storage adapters block loopback/metadata IPs (RFC1918 gated by `BACKUP_ALLOW_PRIVATE_NETWORK=false`). *(Live third-party cloud/NAS targets remain `[Unverified]` without live credentials.)*
- [x] `[Automated]` All unpackers (ZIP, TAR, 7z, RAR, Bedrock, Import) reject symlinks/hardlinks and enforce streaming byte/entry limits; copy/compress ignore symlinks; large uploads stream to temp files.
- [x] `[Automated]` `@<argfile>` tokens blocked in `jvm_args` / `user_jvm_args.txt`; non-admins cannot write `run.sh`/`run.bat`/`*_args.txt`.
- [x] `[Automated]` RBAC/Group/Delegation privilege-escalation, `clone_server` overwrite check, `scheduler` per-task authorization, `item_assets` / `player_item_icons` authentication, and `notifications.py` scope checks verified.
- [x] `[Automated]` Embedded SFTP defaults to `SFTP_ENABLED=false` / `SFTP_HOST=127.0.0.1`, enforces lockout + `mfa_policy=="required"` + `0600` Ed25519 host key + active user re-check + fixed recovery notification.
- [x] `[Automated]` `pip-audit` (`requirements.txt` & `requirements-termux.txt`) and `npm audit --audit-level=high` report zero High/Critical CVEs (`2026-11-27`).

---

## 4. Gate 3 — Core Bugs, Platform Compatibility & Docker (Phases 4–5)

- [x] `[Automated]` `server_upgrade.py` restores backup on download failure; Forge version ignores `jvm_args`; JDK download performs single stream; `minecraft.py` keyword crashes trigger auto-restart without false `"Failed to open"` kills and handle >64KB stdout lines cleanly.
- [x] `[Automated]` `sw.ts` does not abort >10s API downloads/exports (`12s` `/api/qa-slow-export` passed + offline `/~offline` fallback verified `2026-11-27`); `world_manager.py` / `item_asset_service.py` / `item_icon_queue.py` respect `settings.BACKUP_DIR` / `DATA_DIR`; `.env.example` URLs valid; `i18nFallbacks.ts` JA/EN parity clean.
- [x] `[Automated]` Runtime minimum requirements unified across all scripts, `pyproject.toml`, and CI: **Python 3.11+** & **Node.js 20.9+**.
- [x] `[Automated]` Termux `requirements-termux.txt` & `setup-termux.sh` include Pillow; raw `psutil` calls replaced with `platform_utils` safe guards.
- [x] `[Automated]` Online updater downloads & verifies `SectorTail-v{version}.zip.sha256`; updater & rollback preserve user-uploaded custom `data/lang/*.json`; archive validation (`REQUIRED_ARCHIVE_FILES` in `update_archive.py`) enforces `backend/main.py`, `frontend/package.json`, `data/app-info.json`, `LICENSE`, `NOTICE`, `README.md`, and `data/license/*`, while `APP_CODE_FILES` and `release.yml` also include and verify `README.ja.md`.
- [ ] `[Automated]` `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.gitattributes`, `deploy/docker-entrypoint.sh` build cleanly; non-root runtime runs `/api/health` cleanly; container mode blocks in-place ZIP apply (`409`). *(`docker compose config --quiet` and unit container-`409` checks passed; `[Unverified: Docker image build and non-root container runtime, reason: permission denied on /var/run/docker.sock in current sandbox, how to verify: docker compose build && docker compose up -d && docker compose ps]`.)*
- [ ] `[Human]` Native **Windows 10/11** clean smoke test verified (`setup-windows.ps1` -> `start-windows-prod.bat` -> MC start/stop -> `rollback.bat`). *(`[Unverified: Native Windows 10/11 execution, reason: Linux workstation host only (CI windows-latest runs automated unit/ruff checks), how to verify: execute setup-windows.ps1 -> start-windows-prod.bat -> MC start/stop -> rollback.bat on Windows 10/11]`.)*
- [ ] `[Human]` Native **Android Termux** Experimental smoke test verified (`setup-termux.sh` -> `Pillow` import -> `start-termux-prod.sh`). *(`[Unverified: Physical Android Termux device run, reason: no Android device/Termux environment attached, how to verify: run setup-termux.sh -> Pillow import check -> start-termux-prod.sh on Android Termux]`.)*

---

## 5. Gate 4 — Automated QA, CI/CD & Packaging (Phases 6 & 8)

- [x] `[Automated]` `backend/tests/` contains zero `phase`/`wave`/`v001` filenames and `backend/services/import_phase4_worker.py` is renamed cleanly.
- [x] `[Automated]` `.venv/bin/python -m pytest -W default backend/tests` passes 100% with zero pollution of live `data/cache/item_assets/`. *(Concurrent `_SubReporter` / `NotificationService.update` `AsyncSession` bug discovered and fixed in Phase 8 with regression coverage.)*
- [x] `[Automated]` `ruff check backend scripts`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit` (Vitest), `npm run test:e2e` (Playwright), and `npm run build` all exit `0`.
- [x] `[Automated]` `check_app_info_sync.py`, `check_config.py`, `check_comments.py --strict`, `check_design.py`, `check_spdx.py`, `check_i18n.py`, and `check_docs_sync.py --strict --require-full-tree` all exit `0`.
- [x] `[Automated]` `.github/workflows/ci.yml` (`ubuntu-latest` + `windows-latest`), `.github/workflows/release.yml` (fixed `appInfo.generated.json` diff check + CycloneDX SBOM + `SHA256SUMS.txt`), and `.github/dependabot.yml` are valid; SBOMs & SHA-256 digests verified (`2026-11-27`).
- [x] `[Automated]` Clean-directory ZIP unpack E2E on Ubuntu passes (`CLEAN_ZIP_E2E=PASS`: random bootstrap password -> forced change -> Vanilla `1.21.4` + Adoptium JDK 21 start/WS `list`/stop -> backup/preview/restore -> `inspect-zip` -> CLI rollback + custom `fr_FR.json` preserved).

---

## 6. Gate 5 — Bilingual Documentation, Screenshots & Community Governance (Phases 7–8)

- [x] `[Automated]` Root `README.md` (EN) & `README.ja.md` (JA) include logo, verified badges, Mermaid architecture diagram, 16 server types, platform matrix, quickstart, 6-persona hub, FAQ, and Mojang/trademark disclaimers.
- [x] `[Automated]` Real production screenshots (`docs/assets/screenshots/*.png`: Light/Dark dashboards, live WS console, global scheduler, 24h analytics) captured cleanly from isolated demo data and embedded in `README.{md,ja.md}` while excluded from update ZIPs.
- [x] `[Automated]` Root `AGENTS.md` (EN) & `AGENTS.ja.md` (JA) + `backend/AGENTS.{md,ja.md}` + `frontend/AGENTS.{md,ja.md}` reach all 13 topics, enforce no-guessing & `[Unverified]` rules, and have zero AI model/vendor/IDE dependencies.
- [x] `[Automated]` All symmetric `docs/en/` & `docs/ja/` pairs (`38` total bilingual pairs verified by `check_docs_sync.py --strict --require-full-tree`), `DESIGN.{md,ja.md}`, `CONTRIBUTING.{md,ja.md}`, `SECURITY.{md,ja.md}`, `CODE_OF_CONDUCT.{md,ja.md}`, `CHANGELOG.{md,ja.md}`, and `.github/ISSUE_TEMPLATE/*` + `pull_request_template.md` pass cleanly.
- [ ] `[Human]` Inspect `README.{md,ja.md}`, screenshots, `AGENTS.{md,ja.md}`, and `SECURITY.{md,ja.md}` contact details for accuracy and tone.

---

## 7. Gate 6 — Temporary Work File Cleanup (Phase 9)

- [x] `[Human]` Review and approve exact pre-deletion manifest (paths, sizes, purposes) before removing `.tmp-release-qa/`, 0-byte `sector_tail.db`, `backend/data/`, `backend/backups/`, empty `.import-staging/`, duplicate `backend/.venv/`, `frontend/test-results/`, and stale root `.pid` files (plus confirming zero `data/cache/item_assets/test-*`, `2026-11-28`).
- [x] `[Automated]` Confirm all protected live data (`.env`, `data/sector_tail.db*`, `data/sftp_host_key`, `servers/`, `backups/`, `java_runtimes/`, `logs/`) and all formal docs/plans/screenshots remain 100% untouched.
- [x] `[Automated]` Verify host secret file permissions (`chmod 600 .env data/sftp_host_key data/sector_tail.db*`).
- [x] `[Automated]` Re-run `pytest`, `check_app_info_sync.py`, `check_i18n.py`, `check_docs_sync.py --strict --require-full-tree`, clean-archive dry-run check, and `next build` after final cleanup.

---

## 8. Gate 7 & 8 — Clean Public History, GitHub Settings & Post-Publish Check (Human Execution)

> [!CAUTION]
> Actions below mutate remote Git history / GitHub visibility. Execute ONLY with explicit maintainer approval after Gates 1–6 pass completely.

- [ ] `[Human]` Create local backup branch/tag of full pre-release `dev` history before history reset.
- [ ] `[Human]` Create clean orphan commit for `main` (`git checkout --orphan release-main && git commit -m "chore: initial public release v0.0.1"`).
- [ ] `[Automated]` Re-scan 100% of Git commits/objects in clean `main` to confirm **0** private keys, **0** tokens, **0** `.venv` files, and **0** Mojang language JSONs.
- [ ] `[Human]` Configure GitHub Repository Settings (before or immediately upon making public):
  - Description, Topics (`minecraft`, `minecraft-server`, `fastapi`, `nextjs`, `docker`, `self-hosted`), and Social Preview image.
  - Enable **Secret scanning**, **Push protection**, **Dependabot alerts / security updates**, and **Private vulnerability reporting**.
  - Protect `main` branch (require PR / status checks from `ci.yml` & `design-lint.yml`, block force-pushes).
  - Prune or archive obsolete development remote branches (`Develop`, `Pre-Release`, `feature/*`) leaving clean `main` (+ `dev`).
- [ ] `[Human]` Push `main` and annotated tag `v0.0.1`; verify `.github/workflows/release.yml` creates standard Release (`Latest`) attaching `SectorTail-v0.0.1.zip`, `.zip.sha256`, `SHA256SUMS.txt`, and both CycloneDX SBOMs.
- [ ] `[Human]` Open the GitHub repository in an unauthenticated private/incognito browser window and verify `README.md`, `README.ja.md`, logo, screenshots, Mermaid diagram, links, `LICENSE`, `SECURITY.md`, and Release download links render cleanly.
- [ ] `[Human]` Verify an existing SectorTail test instance detects `v0.0.1` via `/releases/latest` (or clean `check_for_updates` without errors).
