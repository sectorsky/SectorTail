# SectorTail v0.0.1 Release Implementation, Verification & Documentation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.1 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [README Improvement Plan](README_IMPROVEMENT_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Doc Audit](DOCUMENTATION_FINAL_AUDIT.md) | [README Report](README_IMPROVEMENT_REPORT.md) | [Final Doc Index](FINAL_DOCUMENTATION_INDEX.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md) | [Final Cleanup Report](FINAL_CLEANUP_REPORT.md)

> [!NOTE]
> **Historical Phase 0 Snapshot (`2026-11-25`)**: This master execution plan reflects the Phase 0 baseline prior to Phases 1–9 implementation. Links to files subsequently deleted or renamed have been converted to inline code spans (`...`). For final verified post-implementation status and documentation inventory, see [DOCUMENTATION_FINAL_AUDIT.md](DOCUMENTATION_FINAL_AUDIT.md) and [FINAL_DOCUMENTATION_INDEX.md](FINAL_DOCUMENTATION_INDEX.md).

---

## 1. Purpose & Baseline Snapshot

This implementation plan guides **SectorTail `v0.0.1`** from its current development state (`dev` branch, `HEAD 636241d`, audited on 2026-11-25) to a clean, legally compliant, hardened, tested, and fully documented initial public release under **GPL-3.0-or-later**.

- **Baseline Status (`[Verified]`)**:
  - Single Source of Truth ([`data/app-info.json`](../../../data/app-info.json)): `name="SectorTail"`, `version="0.0.1"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`.
  - Tracked files: `819` files across `250` commits (`.git` ~99.25 MiB due to historical `.venv` and key artifacts).
  - Backend: FastAPI + SQLAlchemy 2.x async + SQLite (`aiosqlite`), 42 router modules, 37 ORM models, 63 test files (`651 passed, 3 skipped, 32 warnings` in read-only pytest run).
  - Frontend: Next.js `16.4.6` + React `19.2.4` + TypeScript `6.0.2` + Tailwind CSS v4 + `@serwist/next`, 35 page routes, 45 custom hooks, `0` automated tests.
  - Security & Legal Blockers identified in [AUDIT_EVIDENCE.md](AUDIT_EVIDENCE.md): `B-01` through `B-10`, plus `H-1`–`H-7` and `M-1`–`M-8`.
- **Execution Principles**:
  - Ground every change in observed code; clearly distinguish `[Verified]`, `[Needs Confirmation]`, and `[Unverified]`.
  - Keep Windows, Ubuntu, Docker, and Termux (`Experimental`) compatibility intact and verified without degrading existing Minecraft server creation/lifecycle features.
  - Maintain full AI model, vendor, and IDE neutrality across all rules, processes, and documentation.
  - Perform zero unapproved destructive Git history mutations or public release actions; separate Phase 9 cleanup behind explicit manifest confirmation.

---

## 2. Approved Release Decisions (All 10 Policies Confirmed)

1. **Git Public History**: Create a clean initial history (`orphan` initial commit for public `main`) excluding historical private keys (`6d188ec`, `cbf55f0`), `.venv/` (`6,842` files), and Mojang localization files (`e2a7ea6b`). Execute history creation and `push` only after final approval.
2. **Minecraft Client Assets**: Permanently remove `backend/services/item_assets/lang/en_us.json` and `ja_jp.json` from Git and release packages (strictly preserving SectorTail's own [`data/lang/en_US.json`](../../../data/lang/en_US.json) and [`data/lang/ja_JP.json`](../../../data/lang/ja_JP.json)). Fetch vanilla localization JSON (e.g., `ja_jp.json`) at runtime from Mojang `assetIndex` into `data/cache/vanilla_assets/` alongside `client.jar`, require authentication on asset/icon endpoints, and add official Mojang non-affiliation disclaimers.
3. **Initial Admin Bootstrap & Forced Password Change**: Generate a cryptographically random initial `admin` password on first DB initialization (stdout notice + `0600` file `data/initial_admin_password.txt`), and enforce a `must_change_password` gate blocking REST APIs, WebSockets, and SFTP until changed.
4. **Runtime Targets & Termux Classification**: Standardize all scripts, `pyproject.toml`, and CI to **Python 3.11+** and **Node.js 20.9+**, with Ubuntu + Windows CI matrices. Fix Termux startup crash (`Pillow` / `psutil`) and explicitly document Termux as **Experimental (best-effort with documented constraints)**.
5. **Embedded SFTP & Local Backup Policy**: Set `SFTP_ENABLED=false` and `SFTP_HOST=127.0.0.1` by default (paired with lockout, forced MFA when policy is `required`, and `0600` Ed25519 host key). Confine local backups to `BACKUP_DIR` plus explicit `.env` allowlist `BACKUP_ALLOWED_LOCAL_ROOTS` (and `BACKUP_ALLOW_PRIVATE_NETWORK=false` default for remote LAN NAS opt-in).
6. **v0.0.1 Scope**: Include all P0/P1/M-1..M-8 security fixes (including **JWT `HttpOnly` Cookie + CSRF + CSP/HSTS**), confirmed bug fixes, **full Docker support**, **frontend test suite (Vitest + Playwright smoke)**, CI/CD, and bilingual docs. Defer Passkeys/WebAuthn, user SSO login, UPnP/tunneling, Hangar/SpigotMC, Datapacks, and non-console WebSockets to documented Known Limitations / Roadmap.
7. **Bilingual Documentation Structure**: Root entry pairs `README.md`/`README.ja.md`, `AGENTS.md`/`AGENTS.ja.md` (model/IDE-agnostic), `DESIGN.md`/`DESIGN.ja.md`; minimal subdirectory `backend/AGENTS.{md,ja.md}` and `frontend/AGENTS.{md,ja.md}`; symmetric `docs/en/` and `docs/ja/` permanent guides; versioned release records under `docs/release/v0.0.1/`.
8. **Licensing, `NOTICE`, SPDX, SBOM & Release ZIP**: Add root plain-text `NOTICE`, generate CycloneDX SBOMs in `.github/workflows/release.yml`, assert `LICENSE`/`NOTICE`/`data/license/*` in archive validation, exclude dev-only files from user release ZIPs, and prepend `SPDX-License-Identifier: GPL-3.0-or-later` + copyright header across all source files.
9. **Work File & Naming Cleanup**: Remove tracked `frontend/tsconfig.tsbuildinfo`, `frontend/public/images/README.md`, `uv.lock`, unused deps (`react-icons`, `@xterm/*`, `alembic`), `[F-161]` tag, dead code, and rename `import_phase4_worker.py` plus the 12 `test_*_phase*`/`test_wave*`/`test_v001_*` test files to descriptive feature names.
10. **Release Type & Branch Cleanup**: Publish `v0.0.1` as a standard GitHub Release (Latest) to match the built-in updater (`/releases/latest`) while clearly stating initial-release caveats in release notes and READMEs; prepare instructions to consolidate public branches around `main` (+ `dev`).

---

## 3. Phase Dependency Architecture & Traceability Matrix

```mermaid
flowchart TD
    P0["Phase 0: Release Plan Bundle (docs/release/v0.0.1 EN/JA)"]
    P1["Phase 1: Legal, Mojang Runtime Assets, SPDX & Repo Hygiene"]
    P2["Phase 2: Auth Overhaul (HttpOnly Cookie/CSRF, Bootstrap Admin, WS Ticket)"]
    P3["Phase 3: Filesystem, Backup, Archive, SSRF, RBAC & SFTP Hardening"]
    P4["Phase 4: Core Bug Fixes, Win/Ubuntu/Termux Unification & Updater SHA-256"]
    P5["Phase 5: Full Docker Support (Dockerfile, Compose, Container Mode)"]
    P6["Phase 6: Backend/Frontend Tests (Vitest/Playwright), CI/CD & SBOM"]
    P7["Phase 7: Bilingual Docs (docs/en & docs/ja), README, AGENTS & GitHub Gov"]
    P8["Phase 8: Final Cross-Platform QA, Real Screenshots & Go/No-Go Gate"]
    P9["Phase 9: Temp File Cleanup & Clean Public Release Prep"]

    P0 --> P1
    P1 --> P2
    P1 --> P4
    P2 --> P3
    P3 --> P5
    P4 --> P5
    P3 --> P6
    P5 --> P6
    P5 --> P7
    P6 --> P7
    P7 --> P8
    P8 --> P9
```

| # | Required Release Work Area | Primary Phases | Related Artifacts |
|---|---|---|---|
| 1 | Resolve release blockers & critical bugs | Phase 1, Phase 2, Phase 3, Phase 4 | [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md), [RISK_REGISTER.md](RISK_REGISTER.md) |
| 2 | Security, auth, file ops & secret protections | Phase 2, Phase 3 | [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md), [AUDIT_EVIDENCE.md](AUDIT_EVIDENCE.md) |
| 3 | Licensing, copyright & third-party assets | Phase 1 | [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md), [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) |
| 4 | Windows, Ubuntu, Termux (+ Docker) compatibility | Phase 4, Phase 5, Phase 6, Phase 8 | [TEST_PLAN.md](TEST_PLAN.md) |
| 5 | Testing, CI/CD & automated checks | Phase 6 | [TEST_PLAN.md](TEST_PLAN.md) |
| 6 | Version SSOT, app metadata & distribution integrity | Phase 1, Phase 4, Phase 6 | [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md), [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) |
| 7 | End-user documentation | Phase 7 | [DOCUMENTATION_PLAN.md](DOCUMENTATION_PLAN.md) |
| 8 | Developer documentation | Phase 7 | [DOCUMENTATION_PLAN.md](DOCUMENTATION_PLAN.md) |
| 9 | AI agent documentation (model/IDE-agnostic) | Phase 7 | [DOCUMENTATION_PLAN.md](DOCUMENTATION_PLAN.md) |
| 10 | Operations, maintenance & release docs | Phase 7 | [DOCUMENTATION_PLAN.md](DOCUMENTATION_PLAN.md) |
| 11 | Navigation from `README` & `AGENTS` | Phase 7 | [README_IMPROVEMENT_PLAN.md](README_IMPROVEMENT_PLAN.md), [DOCUMENTATION_PLAN.md](DOCUMENTATION_PLAN.md) |
| 12 | GitHub public launch preparation | Phase 6, Phase 7, Phase 9 | [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) |
| 13 | Final QA & release Go/No-Go decision | Phase 8 | [TEST_PLAN.md](TEST_PLAN.md), [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) |
| 14 | Work file isolation & final cleanup | Phase 9 | [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md), [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) |

---

## 4. Detailed Phase Specifications (Phases 0–9)

---

### Phase 0: Official Release Plan Bundle Materialization (`docs/release/v0.0.1/`)

1. **Phase Name & Goal**: Materialize the bilingual (English + Japanese) formal release engineering plan bundle (`14` Markdown files across `7` topics) under `docs/release/v0.0.1/`.
2. **Problems Solved**: Moves audited findings, policy decisions, test matrices, documentation maps, risk mitigations, and go/no-go gates from transient chat/draft records into version-controlled repository artifacts.
3. **Target Files & Features**:
   - `[NEW]` `docs/release/v0.0.1/IMPLEMENTATION_PLAN.md` / `IMPLEMENTATION_PLAN.ja.md`
   - `[NEW]` `docs/release/v0.0.1/TEST_PLAN.md` / `TEST_PLAN.ja.md`
   - `[NEW]` `docs/release/v0.0.1/DOCUMENTATION_PLAN.md` / `DOCUMENTATION_PLAN.ja.md`
   - `[NEW]` `docs/release/v0.0.1/README_IMPROVEMENT_PLAN.md` / `README_IMPROVEMENT_PLAN.ja.md`
   - `[NEW]` `docs/release/v0.0.1/RELEASE_CHECKLIST.md` / `RELEASE_CHECKLIST.ja.md`
   - `[NEW]` `docs/release/v0.0.1/RISK_REGISTER.md` / `RISK_REGISTER.ja.md`
   - `[NEW]` `docs/release/v0.0.1/AUDIT_EVIDENCE.md` / `AUDIT_EVIDENCE.ja.md`
4. **Changes**: Create all `14` UTF-8 (LF) Markdown files with bidirectional EN/JA switchers, relative links verified against existing files, and zero references using clickable links to uncreated future files.
5. **Out of Scope / Unchanged Areas**: All application source code (`backend/`, `frontend/`, `scripts/`), runtime configuration, `data/`, `.github/`, existing `README.md` / `AGENTS.md` / `docs/*.md`, and Git commits/branches.
6. **Prerequisites**: User approval of the master plan.
7. **Dependent Phases**: None (entry phase).
8. **Risks & Mitigations**: Bilingual drift or broken relative links -> validate headings, mutual links, secret-pattern absence, and `git status -s` programmatically upon completion.
9. **Windows Verification**: Confirm UTF-8 LF encoding and non-reserved Windows filenames.
10. **Ubuntu Verification**: Automated Python verification of link integrity, LF newlines, and zero secret exposure.
11. **Termux Verification**: N/A (text documentation only).
12. **Python Tests**: Not required (no Python code changed).
13. **Frontend Lint / Typecheck / Build**: Not required (no frontend code changed).
14. **i18n Verification**: Confirm `data/lang/*.json` remains untouched.
15. **Security Verification**: Regex check ensuring zero private keys, tokens, or real secrets exist inside `docs/release/v0.0.1/`.
16. **Documentation Update Targets**: The `14` new Markdown documents in `docs/release/v0.0.1/`.
17. **Bilingual Sync Verification**: Automated check confirming 1:1 H1/H2 parity and mutual links across all `7` EN/JA pairs.
18. **Completion Criteria**: All `14` files created, parity/link/secret checks pass, and `git status -s` shows only untracked `docs/release/v0.0.1/`.
19. **Rollback Method**: `rm -rf docs/release/v0.0.1`.
20. **Human Review Required**: Confirm whether to execute Phases 1–9 sequentially or approve per phase.

---

### Phase 1: Legal, Mojang Runtime Asset Retrieval, Licensing, SPDX & Repo Hygiene

1. **Phase Name & Goal**: Eliminate legal/copyright release blockers (`B-01`, `B-10`), move Mojang language retrieval strictly to runtime cache, add `NOTICE` and source-wide SPDX headers, remove unused risky dependencies, and clean tracked work noise and phase-numbered filenames.
2. **Problems Solved**: Proprietary Mojang `"Do not distribute!"` JSONs committed/shipped (`en_us.json`, `ja_jp.json`), wrong UI copyright `"Shimarisu"`, missing Mojang non-affiliation disclaimer, unused `react-icons` bundling CC-BY-SA-3.0 icons, missing GPL-2.0 text for `asyncssh` and missing `audioop-lts` in `data/license/python-licenses.json`, tracked `frontend/tsconfig.tsbuildinfo`, publicly served `frontend/public/images/README.md`, empty `uv.lock`, dead code (`users_me.py`, `minecraft.py`), and `phase`/`wave` filenames.
3. **Target Files & Features**:
   - `[DELETE]` `backend/services/item_assets/lang/en_us.json`, `backend/services/item_assets/lang/ja_jp.json` (strictly preserve `data/lang/en_US.json` and `data/lang/ja_JP.json`)
   - `[DELETE]` `frontend/public/images/README.md`, `uv.lock`; untrack `frontend/tsconfig.tsbuildinfo`
   - `[MODIFY]` [`backend/services/item_assets/vanilla_downloader.py`](../../../backend/services/item_assets/vanilla_downloader.py), [`backend/services/item_assets/vanilla_lang.py`](../../../backend/services/item_assets/vanilla_lang.py), [`backend/services/item_asset_service.py`](../../../backend/services/item_asset_service.py)
   - `[MODIFY]` [`data/lang/ja_JP.json`](../../../data/lang/ja_JP.json), [`data/lang/en_US.json`](../../../data/lang/en_US.json), [`frontend/src/contexts/i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts), [`frontend/src/components/about/AboutAppModal.tsx`](../../../frontend/src/components/about/AboutAppModal.tsx), [`scripts/check_app_info_sync.py`](../../../scripts/check_app_info_sync.py)
   - `[MODIFY]` [`frontend/package.json`](../../../frontend/package.json), [`frontend/next.config.js`](../../../frontend/next.config.js), [`backend/requirements.txt`](../../../backend/requirements.txt), [`backend/requirements-termux.txt`](../../../backend/requirements-termux.txt), [`frontend/scripts/generate-licenses.js`](../../../frontend/scripts/generate-licenses.js), [`data/license/node-licenses.json`](../../../data/license/node-licenses.json), [`data/license/python-licenses.json`](../../../data/license/python-licenses.json), [`data/license/validation-report.json`](../../../data/license/validation-report.json), [`.gitignore`](../../../.gitignore)
   - `[MODIFY]` [`backend/routers/users_me.py`](../../../backend/routers/users_me.py#L20-L47), [`backend/services/minecraft.py`](../../../backend/services/minecraft.py#L1240-L1358) (dead-code removal)
   - `[RENAME]` `backend/services/import_phase4_worker.py` -> [`backend/services/import_execution_worker.py`](../../../backend/services/import_execution_worker.py) (sync callers and `tasks.import_*` i18n keys) + rename the `12` phase/wave/v001 test files to feature names (see [TEST_PLAN.md](TEST_PLAN.md))
   - `[NEW]` `NOTICE` (plain-text third-party notices + OFL/Mojang disclaimer) and `scripts/check_spdx.py` + add `SPDX-License-Identifier: GPL-3.0-or-later` and `Copyright (C) 2026 SectorSky` headers across all tracked source/script files.
4. **Changes**:
   - Extend `vanilla_downloader.py` with `ensure_vanilla_lang_json(mc_version, locale)` resolving `assetIndex.url` -> `minecraft/lang/<locale>.json` hash -> `https://resources.download.minecraft.net/<hash[:2]>/<hash>` into `settings.DATA_DIR / "cache/vanilla_assets" / mc_version / "lang" / f"{locale}.json"`, falling back offline to `client.jar` `en_us.json` or item IDs.
   - Replace `© 2026 Shimarisu All Rights Reserved.` with `© 2026 SectorSky` and verify in `check_app_info_sync.py`; add Mojang unofficial disclaimer and `renderBundled()` call for Python packages in `AboutAppModal.tsx`.
   - Remove `react-icons`, `@xterm/xterm`, `@xterm/addon-fit`, and `alembic`; enhance `generate-licenses.js` with `GPL-2.0-or-later`, `CC-BY-3.0`, `CC-BY-4.0`, and `OFL-1.1` text fallbacks; include `Nunito` SIL OFL 1.1 and Apache-2.0 NOTICE texts in root `NOTICE`.
   - Clean `.gitignore` (`[F-161]` tag removal, deduplicate `.env`, add `.ruff_cache/`, `.mypy_cache/`, `data/java/`, `*.sha256`, `coverage/`, `.tmp-release-qa/`).
5. **Out of Scope / Unchanged Areas**: Authentication flows, server process control, existing `data/lang/{ja_JP,en_US}.json` translation keys outside footer/disclaimer/renamed task status.
6. **Prerequisites**: Phase 0 completed.
7. **Dependent Phases**: Phase 0.
8. **Risks & Mitigations**: SPDX header injection breaking shell shebangs (`#!`), Next.js `'use client'` directives, or [`scripts/check_comments.py`](../../../scripts/check_comments.py) docstring rules -> place SPDX after line-1 shebang / before `'use client'` cleanly per language syntax and verify all files with `check_comments.py --strict` and `check_spdx.py`.
9. **Windows Verification**: Validate `.bat` (`REM`) and `.ps1` (`#`) syntax after SPDX insertion.
10. **Ubuntu Verification**: Confirm `chmod +x` shell scripts keep `#!/usr/bin/env bash` on line 1; run `npm ci && npm run licenses`.
11. **Termux Verification**: Confirm [`setup-termux.sh`](../../../setup-termux.sh) keeps `#!/data/data/com.termux/files/usr/bin/bash` on line 1.
12. **Python Tests**: Run full `pytest` ensuring all renamed test modules are collected and pass.
13. **Frontend Lint / Typecheck / Build**: `npx tsc --noEmit && npm run lint && npm run build`; verify `git status` shows no dirty `tsconfig.tsbuildinfo`.
14. **i18n Verification**: Verify `data/lang/ja_JP.json` and `en_US.json` retain equal leaf keys and updated footer/disclaimer strings.
15. **Security Verification**: Confirm `backend/services/item_assets/lang/*.json` and `react-icons` are completely absent from git index and lockfiles.
16. **Documentation Update Targets**: `NOTICE` (new); doc migration in Phase 7.
17. **Bilingual Sync Verification**: Compare new disclaimer/footer strings in `data/lang/*.json` and `i18nFallbacks.ts`.
18. **Completion Criteria**: `check_spdx.py`, `check_comments.py --strict`, `check_app_info_sync.py`, `validate-licenses.js`, `pytest`, and `next build` all exit `0`.
19. **Rollback Method**: Revert Phase 1 commits on working branch.
20. **Human Review Required**: Review `NOTICE`, Mojang disclaimer wording in `AboutAppModal.tsx`, and minimal fallback vocabulary in `vanilla_lang.py`.

---

### Phase 2: Auth Overhaul (`HttpOnly` Cookie + CSRF + CSP/HSTS), Bootstrap Admin Gate & WS Ticket

1. **Phase Name & Goal**: Eliminate authentication/session vulnerabilities (`B-06`, `B-07`, `M-2`, `M-3`, `M-4`, `M-7`) and migrate browser sessions from JS-readable cookies to `HttpOnly` cookies with CSRF, CSP, HSTS, bootstrap password gating, and WebSocket tickets.
2. **Problems Solved**: Fixed `admin`/`admin` with no forced password change, console WebSocket accepting `mfa_pending`/revoked JWTs and exposing tokens in `?token=`, JS-readable JWT cookies vulnerable to XSS, missing CSP/HSTS headers, 6-char min password, username-only in-memory DoS lockout, unthrottled MFA/reauth endpoints, TOTP 90s replay, Swagger exposure under `APP_DEBUG=false`, weak `SECRET_KEY` acceptance, and unseparated JWT/Fernet keys.
3. **Target Files & Features**:
   - `[MODIFY]` [`backend/models.py`](../../../backend/models.py), [`backend/database.py`](../../../backend/database.py) (`User.must_change_password`, `User.mfa_last_used_step`, random bootstrap password logged once + written to `0600` `data/initial_admin_password.txt` and unlinked on change)
   - `[NEW]` `backend/core/csrf.py` (Double-Submit `st_csrf_token` cookie + `X-CSRF-Token` constant-time match + `Origin`/`Referer` check)
   - `[MODIFY]` [`backend/core/security.py`](../../../backend/core/security.py), [`backend/core/crypto.py`](../../../backend/core/crypto.py), [`backend/core/config.py`](../../../backend/core/config.py), [`backend/main.py`](../../../backend/main.py)
   - `[MODIFY]` [`backend/routers/auth.py`](../../../backend/routers/auth.py), [`backend/routers/security.py`](../../../backend/routers/security.py), [`backend/routers/users.py`](../../../backend/routers/users.py), [`backend/routers/users_me.py`](../../../backend/routers/users_me.py), [`backend/routers/console.py`](../../../backend/routers/console.py), [`backend/services/mfa_service.py`](../../../backend/services/mfa_service.py), [`backend/services/user_service.py`](../../../backend/services/user_service.py)
   - `[MODIFY]` [`frontend/src/lib/api.ts`](../../../frontend/src/lib/api.ts), [`frontend/src/contexts/AuthContext.tsx`](../../../frontend/src/contexts/AuthContext.tsx), [`frontend/src/hooks/useConsoleConnection.ts`](../../../frontend/src/hooks/useConsoleConnection.ts), [`frontend/src/hooks/consoleConnectionUtils.ts`](../../../frontend/src/hooks/consoleConnectionUtils.ts), [`frontend/src/app/security/page.tsx`](../../../frontend/src/app/security/page.tsx)
4. **Changes**:
   - **Hybrid Bearer + `HttpOnly` Cookie Auth**: Issue `st_access_token` (`HttpOnly; SameSite=Lax; Path=/`, `Secure` over HTTPS) + readable `st_csrf_token` (`SameSite=Lax; Path=/`) on login/MFA verification; clear both on logout. `get_current_user` prefers `Authorization: Bearer` (preserving API/automated test compatibility) and falls back to `st_access_token` cookie while enforcing CSRF header + `Origin` checks on cookie-authenticated mutations. Frontend enables `withCredentials: true`, drops `Cookies.get('token')`, and attaches `X-CSRF-Token`.
   - **Forced Initial Password Change**: Enforce `must_change_password` in `authenticate_token()`, WebSocket auth, and SFTP auth—blocking all routes except `/api/auth/me`, `/api/auth/logout`, `/api/users/me/password`, and `/api/i18n/*` (`403 i18n:auth.password_change_required`) until updated. Redirect UI users automatically to `/security` password setup.
   - **WebSocket Single-Use Ticket**: Add `POST /api/console/{server_id}/ws-ticket` (30s TTL, single-use); `console_ws` validates `Origin`, consumes the ticket, re-runs full `authenticate_token` (active user, non-pending scope, non-revoked session, active registry), and checks `must_change_password`.
   - **Auth & Config Hardening**: Raise `PASSWORD_MIN_LENGTH` to `12`, run constant-time dummy Argon2 verify on missing/disabled accounts with uniform `401`, key lockout on `(username, ip)` with DB/persistent backoff, rate-limit `/api/security/reauth` and all MFA endpoints, prevent TOTP step reuse (`mfa_last_used_step`) and reuse of `mfa_pending` tokens, validate `deleg.can_manage_target` in MFA admin overrides. Add CSP + conditional HSTS headers, disable `/api/docs`, `/api/redoc`, and `/openapi.json` when `APP_DEBUG=false`, enforce `len(SECRET_KEY) >= 32` and `JWT_ALGORITHM in {"HS256","HS384","HS512"}` in production, and separate Fernet encryption via HKDF (with transparent legacy SHA-256 decryption fallback).
5. **Out of Scope / Unchanged Areas**: Server file manager, backup adapters, SFTP service internals (handled in Phase 3).
6. **Prerequisites**: Phase 1 completed.
7. **Dependent Phases**: Phase 1.
8. **Risks & Mitigations**: CSP breaking Next.js inline bootstrap scripts, Monaco CDN loader, or Serwist SW -> carefully whitelist script hashes/nonces or self-origin/Monaco CDN + test full production build in Phase 6/8. Existing encrypted secrets failing under HKDF -> fallback decrypt with legacy SHA-256 key and re-encrypt on write.
9. **Windows Verification**: Ensure `0600` initial password file write/unlink degrades safely without fatal ACL errors on Windows NTFS.
10. **Ubuntu Verification**: Verify file mode `0600` on `data/initial_admin_password.txt`; verify cookie behavior over both `http://localhost:3000` and HTTPS reverse proxy headers.
11. **Termux Verification**: Verify LAN browser access uses CSRF + `HttpOnly` cookie properly over HTTP without `Secure` mismatch.
12. **Python Tests**: Add `test_auth_httponly_csrf.py` and `test_console_websocket.py`; run full `pytest`.
13. **Frontend Lint / Typecheck / Build**: Update `api.ts`, `AuthContext.tsx`, WS hooks, and `/security` password-change gate UI; pass `tsc`, `eslint`, and `next build`.
14. **i18n Verification**: Add matching JA/EN keys for forced password change, 12-char password policy, and CSRF error messages.
15. **Security Verification**: Verify `mfa_pending` WS bypass fails, missing CSRF header fails (`403`), `must_change_password` blocks server endpoints (`403`), and `document.cookie` exposes no JWT.
16. **Documentation Update Targets**: Deferred to Phase 7 (`security-model.md`, `api-and-websocket.md`, `configuration.md`).
17. **Bilingual Sync Verification**: Verify all new auth i18n keys exist identically in `ja_JP.json` and `en_US.json`.
18. **Completion Criteria**: All auth/CSRF/WS/crypto security tests and `next build` pass.
19. **Rollback Method**: Revert Phase 2 commits (`must_change_password` / `mfa_last_used_step` columns remain backwards-compatible with defaults).
20. **Human Review Required**: Verify first-boot random password display and `/security` forced password-change UX.

---

### Phase 3: Filesystem, Backup, Archive, SSRF, RBAC & Embedded SFTP Hardening

1. **Phase Name & Goal**: Resolve all remaining Critical (`B-03`, `B-04`, `B-05`, `B-08`), High (`H-1`–`H-7`), and Medium (`M-1`, `M-5`, `M-6`, `M-8`) vulnerabilities across file ops, backups, archives, mod downloads, JVM launch args, RBAC/delegation/scheduler, SFTP, and unauthenticated endpoints.
2. **Problems Solved**: Global file read bypass, arbitrary host file delete/RCE via backup APIs & `LocalStorageAdapter`, modpack/mod-update SSRF & `overrides` path escape, `@argfile` JVM bypass & writable `run.sh`, RBAC/group/delegation/clone/scheduler privilege escalations, TAR chained-symlink ZipSlip, unbounded zip/RAR/tar/Bedrock decompression bombs, symlink-following copies, SFTP open-by-default/no-lockout/`0664` key/`TypeError`, remote backup SSRF/DNS rebinding, unauthenticated `item-icon`/`item_assets` DoS, and full-file RAM buffering.
3. **Target Files & Features**:
   - `[MODIFY]` [`backend/routers/files.py`](../../../backend/routers/files.py), [`backend/services/file_service.py`](../../../backend/services/file_service.py), [`backend/services/transfer_service.py`](../../../backend/services/transfer_service.py)
   - `[MODIFY]` [`backend/routers/backup.py`](../../../backend/routers/backup.py), [`backend/services/backup_service.py`](../../../backend/services/backup_service.py), [`backend/services/backup_restore.py`](../../../backend/services/backup_restore.py), [`backend/services/backup_runtime.py`](../../../backend/services/backup_runtime.py), [`backend/services/backup_destinations.py`](../../../backend/services/backup_destinations.py), [`backend/services/storage/local.py`](../../../backend/services/storage/local.py), [`backend/services/storage/remote.py`](../../../backend/services/storage/remote.py), [`backend/services/storage/url_guard.py`](../../../backend/services/storage/url_guard.py), [`backend/services/webhook_guard.py`](../../../backend/services/webhook_guard.py)
   - `[MODIFY]` [`backend/routers/server_mods_updates.py`](../../../backend/routers/server_mods_updates.py), [`backend/routers/server_mods_search.py`](../../../backend/routers/server_mods_search.py), [`backend/services/modpack_worker.py`](../../../backend/services/modpack_worker.py)
   - `[MODIFY]` [`backend/services/launch_command.py`](../../../backend/services/launch_command.py), [`backend/routers/servers.py`](../../../backend/routers/servers.py), [`backend/services/server_clone_service.py`](../../../backend/services/server_clone_service.py), [`backend/services/java_manager.py`](../../../backend/services/java_manager.py)
   - `[MODIFY]` [`backend/routers/roles.py`](../../../backend/routers/roles.py), [`backend/routers/groups.py`](../../../backend/routers/groups.py), [`backend/routers/delegation.py`](../../../backend/routers/delegation.py), [`backend/services/delegation_service.py`](../../../backend/services/delegation_service.py), [`backend/routers/scheduler.py`](../../../backend/routers/scheduler.py), [`backend/routers/discord_credentials.py`](../../../backend/routers/discord_credentials.py), [`backend/routers/metrics_admin.py`](../../../backend/routers/metrics_admin.py)
   - `[MODIFY]` [`backend/services/import_engine/safety.py`](../../../backend/services/import_engine/safety.py), [`backend/services/import_engine/archives.py`](../../../backend/services/import_engine/archives.py), [`backend/services/sevenzip.py`](../../../backend/services/sevenzip.py), [`backend/services/server_download.py`](../../../backend/services/server_download.py)
   - `[MODIFY]` [`backend/services/sftp_service.py`](../../../backend/services/sftp_service.py), [`backend/main.py`](../../../backend/main.py), [`backend/core/config.py`](../../../backend/core/config.py), [`.env.example`](../../../.env.example), [`backend/routers/notifications.py`](../../../backend/routers/notifications.py)
   - `[MODIFY]` [`backend/routers/item_assets.py`](../../../backend/routers/item_assets.py), [`backend/routers/player_item_icons.py`](../../../backend/routers/player_item_icons.py) + frontend backup download & item-icon callers.
4. **Changes**:
   - **File & Backup Containment**: Restrict `server_id="global"` in `files.py` strictly to `admin`; forbid `delete_path(base, ""|".")` and `delete_java(".")`; mask `chmod` to `0o777`. Require DB `BackupRecord` ownership + `resolve_within` under `BACKUP_DIR` (and `.env` allowlist `BACKUP_ALLOWED_LOCAL_ROOTS`) for all `LocalStorageAdapter`, `delete_backup`, `preview_backup`, and `restore_backup` calls. Replace query-string backup decryption passwords with POST body/ticket exchange; verify `notif.server_id == server_id` on cancel; HMAC-bind OAuth `state` to `user_id` and store OAuth tokens server-side without returning secrets to the browser. Add `ReauthDep` + subprocess timeouts on admin backup command hooks.
   - **SSRF & Archive Safety**: Enforce trusted mod CDN allowlist + SSRF checks (redirect validation + IP pinning) in `install_modpack`, `modpack_worker`, and `update_install_mod`; validate `overrides_dir` inside `extract_dir`. Make `url_guard.py` fail closed on DNS failures; block loopback/link-local/metadata IPs on FTP/FTPS/SFTP/SMB adapters (gating private RFC1918 LAN targets behind `.env` `BACKUP_ALLOW_PRIVATE_NETWORK=false` default) and enable host-key pinning option for SFTP backups. Reject symlinks/hardlinks across all unpackers (ZIP, TAR, 7z, RAR, Bedrock ZIP, Import), enforce real streaming byte/entry limits, prevent symlink following during copy/compress/transfer, and stream large world/Bedrock uploads/downloads via disk temp files.
   - **JVM & RBAC Isolation**: Reject `@<argfile>` tokens in `jvm_args` and `user_jvm_args.txt`; block non-admin writes to `run.sh`/`run.bat`/`*_args.txt`. Enforce "cannot grant privileges or scopes exceeding caller's own" and forbid self-escalation across `roles.py`, `groups.py`, `delegation.py`, and `delegation_service.py` (fail closed on empty allowlists). Require target server permissions for `clone_server(overwrite=True)` and per-task permissions in `scheduler.py`; fix `scheduler.py:524-525` runtime error and restrict `/api/scheduler/events` to write permission. Scope `metrics_admin` retention policy listing to caller's servers and validate `discord_credentials` global inherit source.
   - **SFTP & Asset Auth**: Set `SFTP_ENABLED=false` and `SFTP_HOST=127.0.0.1` by default; enforce SFTP brute-force lockout, `mfa_policy=="required"` block when unenrolled, fix `notify_mfa_recovery_used` signature mismatch, generate Ed25519 key with `0600` mode, and re-check `is_active` / permissions on operations. Require `require_server_permission("server.player.read")` + server-side `render_hash` derivation on `item_assets` / `player_item_icons`, and apply notification scope filtering in `notifications.py:35-36`.
5. **Out of Scope / Unchanged Areas**: Core UI layouts, Minecraft download installers outside URL safety, Docker configuration.
6. **Prerequisites**: Phase 2 completed (`HttpOnly` cookie enables authenticated browser `<img>` requests to `/api/assets/items/...` and `/api/servers/.../item-icon/...`).
7. **Dependent Phases**: Phase 2.
8. **Risks & Mitigations**: Existing setups expecting SFTP open on boot or LAN NAS SMB backups -> document `SFTP_ENABLED=true` and `BACKUP_ALLOW_PRIVATE_NETWORK=true` clearly in `.env.example` and release notes.
9. **Windows Verification**: Verify Windows drive-letter path validation in `LocalStorageAdapter` and `BACKUP_ALLOWED_LOCAL_ROOTS`.
10. **Ubuntu Verification**: Verify symlink rejection tests, `0600` SFTP host key generation, and server isolation tests.
11. **Termux Verification**: Verify `BACKUP_DIR` containment under Termux directories.
12. **Python Tests**: Add regression tests proving every `B-03..B-08`, `H-1..H-7`, and `M-1..M-8` exploit vector fails with `400`/`403` and passes all existing tests.
13. **Frontend Lint / Typecheck / Build**: Verify updated backup download / OAuth callback / item icon callers pass `tsc`, `eslint`, and `next build`.
14. **i18n Verification**: Add JA/EN keys for new error responses (disallowed local backup root, `@argfile` blocked, private-network backup blocked, SFTP disabled).
15. **Security Verification**: Automated negative test suite verifying SSRF, ZipSlip symlink chains, zip bomb limits, RBAC escalation blocks, and authenticated item assets.
16. **Documentation Update Targets**: `.env.example` updates now; full documentation updates in Phase 7.
17. **Bilingual Sync Verification**: `.env.example` bilingual comments and `data/lang/*.json` parity check.
18. **Completion Criteria**: `check_config.py`, `check_comments.py --strict`, full `pytest`, and `next build` pass with 0 security regressions.
19. **Rollback Method**: Revert Phase 3 commits.
20. **Human Review Required**: Confirm `BACKUP_ALLOW_PRIVATE_NETWORK=false` and `SFTP_ENABLED=false` defaults align with user expectations.

---

### Phase 4: Core Functional Bug Fixes, Win/Ubuntu/Termux Alignment & Updater Integrity

1. **Phase Name & Goal**: Resolve verified functional bugs, PWA 10-second timeout cutoffs, Termux boot crash (`B-09`), runtime version contradictions, and updater checksum / custom language loss issues.
2. **Problems Solved**: Silent server-upgrade failure corrupting DB, `forge_version` fallback to `jvm_args`, double ~200MB JDK download, broken crash auto-restart on log keyword detection, false-positive `"Failed to open"` process kill, 64KB stdout line cutoff killing console reader, 10s SW timeout on large downloads/exports, hardcoded relative dirs (`backups/dimension_resets`, `data/cache/item_assets`), double `/api/api` `.env.example` comments, Termux missing `Pillow` + 3 raw `psutil` calls, Node `>=18` vs `20.9+` and Python `>=3.14` vs `3.11+` script/CI contradictions, unverified `.sha256` on online updates, deletion of custom `data/lang/*.json` during update/rollback, and triple-duplicated archive allowlists.
3. **Target Files & Features**:
   - `[MODIFY]` [`backend/services/server_upgrade.py`](../../../backend/services/server_upgrade.py), [`backend/services/server_download.py`](../../../backend/services/server_download.py), [`backend/services/java_manager.py`](../../../backend/services/java_manager.py), [`backend/services/minecraft.py`](../../../backend/services/minecraft.py)
   - `[MODIFY]` [`backend/services/world_manager.py`](../../../backend/services/world_manager.py), [`backend/services/item_icon_queue.py`](../../../backend/services/item_icon_queue.py), [`backend/services/item_asset_service.py`](../../../backend/services/item_asset_service.py), [`backend/routers/player_item_icons.py`](../../../backend/routers/player_item_icons.py), [`backend/services/metrics_probe.py`](../../../backend/services/metrics_probe.py)
   - `[MODIFY]` [`frontend/src/app/sw.ts`](../../../frontend/src/app/sw.ts), [`frontend/src/contexts/i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts), [`.env.example`](../../../.env.example)
   - `[MODIFY]` [`backend/requirements-termux.txt`](../../../backend/requirements-termux.txt), [`setup-termux.sh`](../../../setup-termux.sh), [`setup-ubuntu.sh`](../../../setup-ubuntu.sh), [`setup-windows.ps1`](../../../setup-windows.ps1), [`pyproject.toml`](../../../pyproject.toml)
   - `[MODIFY]` [`backend/services/update_service.py`](../../../backend/services/update_service.py), [`backend/services/update_archive.py`](../../../backend/services/update_archive.py), [`scripts/rollback_update.py`](../../../scripts/rollback_update.py)
4. **Changes**:
   - **Lifecycle & Installer Fixes**: Abort and restore backup in `server_upgrade.py` when `_download_jar_for_server()` returns `False`; remove `jvm_args` initial assignment in `server_download.py:2088`; use `HEAD` / single-stream download in `java_manager.py`; separate crash flag in `minecraft.py` so keyword crashes still run `_auto_restart_after_crash()`, refine crash keywords to avoid benign `"Failed to open"`, and raise subprocess stream `limit=1024*1024` with `LimitOverrunError` chunk recovery.
   - **PWA, Paths & Env**: Exempt slow streaming/export `/api/` routes (or rely on browser network directly without 10s cutoff) in `sw.ts`; derive `world_manager.py`, `item_asset_service.py`, and `item_icon_queue.py` paths from `settings.BACKUP_DIR` and `settings.DATA_DIR`; fix `.env.example:27-28` URL examples; align `i18nFallbacks.ts` JA/EN parity.
   - **OS & Dependency Alignment**: Add `python-pillow` / build libs to `setup-termux.sh` and Pillow + consistent Pydantic range to `requirements-termux.txt`; route the `3` raw `psutil.cpu_percent()`/`virtual_memory()` calls through `platform_utils` safe helpers (and document process CPU fallback constraint on Termux). Enforce Node `>=20.9.0` in `setup-ubuntu.sh` and `setup-windows.ps1`; add `chmod +x` for `start-ubuntu-dev-concurrently.sh` and `rollback.sh`; align `pyproject.toml` to `requires-python = ">=3.11"` and Ruff `target-version = "py311"`.
   - **Updater Integrity**: Download and verify `SectorTail-v{ver}.zip.sha256` before extraction in `update_service.py` (fail closed if missing or mismatched); protect non-built-in `data/lang/*.json` from `CLEAN_SYNC_DIRS` pruning in `update_archive.py` and `rollback_update.py`; add `LICENSE`, `NOTICE`, `README.{md,ja.md}`, and `data/license/*.json` to `REQUIRED_ARCHIVE_FILES`; exclude dev-only files (`backend/tests`, `AGENTS*`, `DESIGN*`, `docs/release`, `docs/assets/screenshots`, `frontend/public/sw.js*`) from user release archives via a shared manifest helper.
5. **Out of Scope / Unchanged Areas**: Auth middleware (Phase 2), Docker files (Phase 5), doc rewrites (Phase 7).
6. **Prerequisites**: Phase 1 completed.
7. **Dependent Phases**: Phase 1.
8. **Risks & Mitigations**: `target-version = "py311"` revealing Python 3.12+ syntax features -> run `ruff check` immediately and resolve any compatibility issues cleanly. Excluding dev docs from `update_archive.py` must not drop files needed by `check_app_info_sync.py` or `tests` in the git repo (only excluded from the packaged user runtime ZIP!).
9. **Windows Verification**: Verify `setup-windows.ps1` `20.9.0` version parser and `Path` handling in `world_manager.py`/`update_archive.py`.
10. **Ubuntu Verification**: `bash -n setup-ubuntu.sh`, updater `.sha256` verification test, custom `data/lang/fr_FR.json` preservation test during update & rollback.
11. **Termux Verification**: `bash -n setup-termux.sh`, mocked Termux `PermissionError` tests on `player_item_icons.py`, `item_icon_queue.py`, and `metrics_probe.py`.
12. **Python Tests**: Add tests for failed upgrade rollback, keyword crash auto-restart, >64KB stdout line survival, updater `.sha256` verification, and custom lang survival; run full `pytest`.
13. **Frontend Lint / Typecheck / Build**: Verify `sw.ts` + `i18nFallbacks.ts` changes build cleanly under Serwist webpack build.
14. **i18n Verification**: Verify `i18nFallbacks.ts` alignment and updated error messages across `data/lang/*.json`.
15. **Security Verification**: Verify tampered `.sha256` or missing digest blocks online archive extraction cleanly.
16. **Documentation Update Targets**: Deferred to Phase 7 (`getting-started.md`, `updating-and-rollback.md`, `troubleshooting-and-faq.md`).
17. **Bilingual Sync Verification**: Verify any added i18n messages exist in both `ja_JP.json` and `en_US.json`.
18. **Completion Criteria**: Full `pytest`, `ruff`, `next build` pass, and running `pytest` leaves zero `test-*` folders in workspace `data/cache/item_assets/`.
19. **Rollback Method**: Revert Phase 4 commits.
20. **Human Review Required**: Confirm whether custom/dev exclusion in user release ZIP matches update expectations (users receiving source ZIP still run production app without needing `backend/tests`).

---

### Phase 5: Full Docker Support (`Dockerfile`, `docker-compose.yml` & Container-Safe Mode)

1. **Phase Name & Goal**: Implement production-grade multi-stage Docker containerization, persistent volume orchestration, healthchecks, and container-safe updater UX.
2. **Problems Solved**: Lack of any official Docker support (`Dockerfile`/`docker-compose.yml`), plus the risk of breaking ephemeral container layers if users trigger the self-modifying in-place ZIP updater inside Docker.
3. **Target Files & Features**:
   - `[NEW]` `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.gitattributes`, `deploy/docker-entrypoint.sh`
   - `[MODIFY]` [`backend/core/config.py`](../../../backend/core/config.py), [`backend/services/update_service.py`](../../../backend/services/update_service.py), [`backend/services/update_archive.py`](../../../backend/services/update_archive.py), [`frontend/src/components/admin/update/OnlineUpdateCard.tsx`](../../../frontend/src/components/admin/update/OnlineUpdateCard.tsx), [`frontend/src/components/admin/update/ManualZipUpdateCard.tsx`](../../../frontend/src/components/admin/update/ManualZipUpdateCard.tsx)
4. **Changes**:
   - **Multi-stage `Dockerfile`**: Build Next.js production bundle in `node:20-bookworm-slim`, install backend `.venv` in `python:3.12-slim-bookworm`, assemble minimal `debian:bookworm-slim` runtime with Python 3.12 + Node 20 runtime + `p7zip-full` + `curl` + `tini` + OpenJDK 21, create non-root user `sectortail`, set `SECTOR_TAIL_CONTAINER=1`, expose `3000` / `11443`, configure `HEALTHCHECK` against `/api/health`, and launch `scripts/startup_supervisor.py` via `tini` + `deploy/docker-entrypoint.sh`.
   - **`docker-compose.yml`**: Configure persistent mounts (`./data:/app/data`, `./servers:/app/servers`, `./backups:/app/backups`, `./logs:/app/logs`, `./java_runtimes:/app/java_runtimes`), default port mappings (`3000:3000`, `11443:11443`, `25565-25575:25565-25575/tcp`, `19132:19132/udp`, commented `2222:2222` for optional SFTP), `.env` initialization support, and `stop_grace_period: 90s` for clean Minecraft `stop` saves on `SIGTERM`.
   - **Container Mode Awareness**: Detect `SECTOR_TAIL_CONTAINER=1` or `/.dockerenv` in backend config/update check (`is_container: true`). Allow version check notifications, block self-modifying ZIP apply/rollback (`409` container-managed), and display clear i18n Docker upgrade instructions (`docker compose pull && docker compose up -d`) in `/admin/update`. Also whitelist Docker files in `update_archive.py` / `release.yml` as appropriate.
5. **Out of Scope / Unchanged Areas**: Bare-metal Windows/Ubuntu/Termux in-place updater flow.
6. **Prerequisites**: Phase 3 and Phase 4 completed.
7. **Dependent Phases**: Phase 3, Phase 4.
8. **Risks & Mitigations**: UID/GID mismatch on Linux host bind mounts or sudden world kill on container stop -> document `PUID`/`PGID` (or host folder ownership) in entrypoint + enforce `tini` signal forwarding and `stop_grace_period: 90s`.
9. **Windows Verification**: Add `.gitattributes` forcing `eol=lf` for `deploy/*.sh` and `*.sh` so Docker Desktop (WSL2) builds cleanly from Windows clones.
10. **Ubuntu Verification**: Validate `docker compose config`, build container image (`docker build`), verify container startup health and bind-mount persistence (or flag for CI if local daemon unavailable).
11. **Termux Verification**: Verify non-container detection remains `false` on native Termux.
12. **Python Tests**: Add tests for container-mode detection (update check stays active, apply/rollback safely guarded).
13. **Frontend Lint / Typecheck / Build**: Verify `OnlineUpdateCard.tsx` and `ManualZipUpdateCard.tsx` stay <=300 lines, preserve UI design tokens & `dark:` variants, and pass `tsc`/`eslint`/`check_design.py`.
14. **i18n Verification**: Add container-mode update notice keys to both `ja_JP.json` and `en_US.json`.
15. **Security Verification**: Verify runtime container runs as non-root `sectortail` user and `.dockerignore` excludes `.env`, `*.db*`, `servers/`, `backups/`, `.git`, `node_modules/`.
16. **Documentation Update Targets**: Deferred to Phase 7 (`getting-started.md`, `deployment.md`, `updating-and-rollback.md`, `README.{md,ja.md}`).
17. **Bilingual Sync Verification**: New container i18n keys verified across JA/EN.
18. **Completion Criteria**: Container tests, `tsc`, `eslint`, `next build`, and Docker build/compose config checks pass.
19. **Rollback Method**: Revert Phase 5 commits.
20. **Human Review Required**: Confirm default exposed Minecraft port range (`25565-25575/tcp`, `19132/udp`) in `docker-compose.yml`.

---

### Phase 6: Automated QA Expansion (Vitest / Playwright), CI/CD Pipelines & SBOM Generation

1. **Phase Name & Goal**: Establish automated frontend testing, close critical backend test gaps, enforce repo-wide i18n/doc/SPDX checks via scripts, configure Ubuntu + Windows CI with CVE scanning and Docker verification, and harden `.github/workflows/release.yml` with CycloneDX SBOM generation.
2. **Problems Solved**: `0` frontend tests, `0` WebSocket tests, `conftest.py` unclosed engine warnings, missing `pytest` deps in `pyproject.toml`/`requirements-dev.txt`, `check_comments.py --strict` L376 bug, no `check_i18n.py` or `check_docs_sync.py`, CI missing `pytest`/`tsc`/`eslint`/`next build`/`validate-licenses.js`/Windows matrix/security scans, broken `release.yml:54` path (`frontend/src/generated/app-info.json`), duplicated archive allowlists, and missing SBOM / Dependabot.
3. **Target Files & Features**:
   - `[MODIFY]` [`backend/tests/conftest.py`](../../../backend/tests/conftest.py), [`pyproject.toml`](../../../pyproject.toml), [`backend/requirements-dev.txt`](../../../backend/requirements-dev.txt)
   - `[NEW]` `backend/tests/test_console_websocket.py`, `backend/tests/test_auth_httponly_csrf.py` (covering WS tickets/MFA/revocation, CSRF, bootstrap gate, RBAC escalation, SFTP limits/lockout)
   - `[MODIFY]` [`frontend/package.json`](../../../frontend/package.json), [`frontend/scripts/validate-licenses.js`](../../../frontend/scripts/validate-licenses.js), [`scripts/check_comments.py`](../../../scripts/check_comments.py)
   - `[NEW]` `frontend/vitest.config.ts`, `frontend/playwright.config.ts`, `frontend/src/__tests__/*` (API CSRF/auth client, i18n interpolation & fallback, ANSI/MOTD parser, backup path utilities), `frontend/e2e/smoke.spec.ts`
   - `[NEW]` `scripts/check_i18n.py`, `scripts/check_docs_sync.py`
   - `[NEW]` `.github/workflows/ci.yml`, `.github/dependabot.yml`
   - `[MODIFY]` [`.github/workflows/lint.yml`](../../../.github/workflows/lint.yml), [`.github/workflows/release.yml`](../../../.github/workflows/release.yml), [`backend/services/update_archive.py`](../../../backend/services/update_archive.py) (shared archive builder helper invoked by `release.yml`)
4. **Changes**:
   - Fix `db_session` cleanup (`await engine.dispose()`), add `[tool.pytest.ini_options]`, and declare test/audit/SBOM packages (`pytest`, `pytest-asyncio`, `pip-audit`, `cyclonedx-bom`) in `requirements-dev.txt`.
   - Fix `check_comments.py:376` so `--strict` rejects `missing_bilingual_files`, resolving any uncovered docstrings revealed across codebase.
   - Implement Vitest unit suite + Playwright smoke tests (`login`, `AboutAppModal`, auth guard redirect, responsive check) cleanly as `devDependencies`, then regenerate `data/license/node-licenses.json` and extend `validate-licenses.js` with GPL-3.0-or-later compatibility & lockfile-staleness assertions.
   - Build `scripts/check_i18n.py` (JA/EN key/placeholder parity + static `t()` & backend `i18n:` key validation) and `scripts/check_docs_sync.py` (root & `docs/{en,ja}/` file symmetry, mutual links, broken link check, H1/H2/code-block parity, `--check-git-diff`).
   - Build `.github/workflows/ci.yml` (`ubuntu-latest` + `windows-latest`, Python `3.11`/`3.13`, Node `20.18`/`22`, backend `pytest` + `ruff` + all `scripts/check_*.py`, frontend `tsc` + `eslint` + `vitest` + `next build` + `validate-licenses` + Playwright E2E, `pip-audit`, `npm audit`, `docker build`).
   - Fix `.github/workflows/release.yml`: verify `frontend/src/lib/appInfo.generated.json` (plus `manifest.json`, `package*.json`, `pyproject.toml`), run full CI gates prior to packaging, call shared manifest builder from `update_archive.py`, enforce mandatory legal files (`LICENSE`, `NOTICE`, `data/license/*`, `README*.md`), and publish CycloneDX SBOMs (`*.python.sbom.cdx.json`, `*.node.sbom.cdx.json`) + `SHA256SUMS.txt` alongside `.zip` & `.zip.sha256`.
5. **Out of Scope / Unchanged Areas**: Application runtime business features (test/CI infrastructure only).
6. **Prerequisites**: Phases 3, 4, and 5 completed.
7. **Dependent Phases**: Phase 3, Phase 4, Phase 5.
8. **Risks & Mitigations**: Adding Vitest/Playwright introduces many transitive npm devDependencies -> run `npm run generate-licenses` and `validate-licenses.js` to guarantee MIT/Apache/BSD compatibility and keep `node-licenses.json` exact. Notice Chromium Playwright browsers can fail in restricted CI sandboxes -> configure standard `npx playwright install --with-deps chromium` in CI only after build.
9. **Windows Verification**: Ensure all Python check scripts use POSIX normalization (`Path.as_posix()`) and `ci.yml` `windows-latest` steps use cross-platform shells.
10. **Ubuntu Verification**: Run full CI command list locally (all `check_*.py`, `ruff`, `pytest -W default`, `tsc`, `eslint`, `vitest`, `next build`, Playwright, `pip-audit`, `npm audit`).
11. **Termux Verification**: Run `pip-audit` against `backend/requirements-termux.txt`.
12. **Python Tests**: Full `pytest` passes with `0` `Event loop is closed` thread warnings and `test_console_websocket.py` + `test_auth_httponly_csrf.py` green.
13. **Frontend Lint / Typecheck / Build**: `tsc`, `eslint`, `vitest run`, `playwright test`, and `next build` all exit `0`.
14. **i18n Verification**: `python3 scripts/check_i18n.py` exits `0`.
15. **Security Verification**: `pip-audit` and `npm audit --audit-level=high` report zero unmitigated high/critical CVEs.
16. **Documentation Update Targets**: Deferred to Phase 7 (`testing-and-licensing.md`, `updating-and-rollback.md`).
17. **Bilingual Sync Verification**: Verify `check_docs_sync.py` parses `docs/release/v0.0.1/*.{md,ja.md}` cleanly before Phase 7 expands `docs/{en,ja}/`.
18. **Completion Criteria**: All automated tests, audits, security scans, and release-archive dry run exit `0`.
19. **Rollback Method**: Revert Phase 6 commits.
20. **Human Review Required**: Confirm `dependabot.yml` schedule (weekly recommended) and Playwright browser cache policy.

---

### Phase 7: Bilingual Documentation System (`docs/en` & `docs/ja`), `README`, `AGENTS` & GitHub Governance

1. **Phase Name & Goal**: Build the permanent, model-agnostic bilingual documentation architecture (`README.{md,ja.md}`, `AGENTS.{md,ja.md}`, `DESIGN.{md,ja.md}`, subdirectory `AGENTS`, `docs/en/` & `docs/ja/`, GitHub community governance templates) synchronized strictly with the verified codebase.
2. **Problems Solved**: Monolingual Japanese `README.md`/`AGENTS.md`, vendor/IDE references (`Claude Code`, `Copilot`, `Cursor`, `Codex`), broken script/path links, stale technical descriptions, missing user/dev/ops/security/API/DB/troubleshooting/glossary guides, reversed `docs/` filename conventions, missing `SECURITY.md`/`CODE_OF_CONDUCT.md`/`CHANGELOG.md`/Issue Templates.
3. **Target Files & Features**:
   - `[MODIFY / NEW]` Root pairs: `README.md` (EN) & `README.ja.md` (JA), `AGENTS.md` (EN) & `AGENTS.ja.md` (JA), `DESIGN.md` (EN) & `DESIGN.ja.md` (JA) (+ sync [`docs/design-tokens.json`](../../../docs/design-tokens.json) to `dream-neon-*`), `CONTRIBUTING.md` (EN) & `CONTRIBUTING.ja.md` (JA), `SECURITY.md` (EN) & `SECURITY.ja.md` (JA), `CODE_OF_CONDUCT.md` (EN) & `CODE_OF_CONDUCT.ja.md` (JA), `CHANGELOG.md` (EN) & `CHANGELOG.ja.md` (JA).
   - `[NEW]` Subdirectory AI guides: `backend/AGENTS.{md,ja.md}`, `frontend/AGENTS.{md,ja.md}`.
   - `[DELETE / MIGRATE]` Legacy `docs/CONFIGURATION.md`, `docs/logging.md`, `docs/commenting.{md,en.md}`, `docs/licensing.{md,en.md}`, `docs/releasing.{md,en.md}` -> migrated, corrected, and unified into symmetric `docs/en/` and `docs/ja/` (updating script references via `git grep "docs/"`).
   - `[NEW]` Symmetric 17-topic pairs in `docs/en/*.md` and `docs/ja/*.md` (`34` files: `index`, `getting-started`, `user-guide`, `import-and-backup`, `automation-and-monitoring`, `deployment`, `operations`, `updating-and-rollback`, `troubleshooting-and-faq`, `architecture`, `development`, `api-and-websocket`, `database`, `configuration`, `security-model`, `testing-and-licensing`, `glossary`).
   - `[NEW / MODIFY]` `.github/ISSUE_TEMPLATE/{bug_report.yml,feature_request.yml,config.yml}` and [`.github/pull_request_template.md`](../../../.github/pull_request_template.md) (bilingual + fixed `CONTRIBUTING` links).
4. **Changes**: Follow [DOCUMENTATION_PLAN.md](DOCUMENTATION_PLAN.md) and [README_IMPROVEMENT_PLAN.md](README_IMPROVEMENT_PLAN.md) completely: persona navigation in README, 13-target model-agnostic AI routing in AGENTS, known limitations & roadmap honesty, mandatory Mojang unofficial disclaimer, bidirectional correspondence tables, and `check_docs_sync.py --strict` passing cleanly.
5. **Out of Scope / Unchanged Areas**: Runtime code behavior (only doc/message references to old `docs/` filenames update if checked by tests/linters).
6. **Prerequisites**: Phase 5 and Phase 6 completed so CLI commands, env vars, Docker, and test commands are final.
7. **Dependent Phases**: Phase 5, Phase 6.
8. **Risks & Mitigations**: Breaking existing checks/scripts that look for `README.md` or old `docs/*.md` paths -> search `git grep` for `README`, `AGENTS`, `DESIGN`, `CONTRIBUTING`, and `docs/` across `scripts/`, `backend/`, and `frontend/` and update atomically.
9. **Windows Verification**: Verify Windows setup/start/rollback/Docker Desktop command examples match real scripts.
10. **Ubuntu Verification**: Run `python3 scripts/check_docs_sync.py --strict` and `check_app_info_sync.py`.
11. **Termux Verification**: Verify Experimental status, Java package commands, and known limitations match Phase 4 implementation.
12. **Python Tests**: Re-run full `pytest` (ensuring `test_app_info.py` and `test_licenses_api.py` pass with updated doc references).
13. **Frontend Lint / Typecheck / Build**: Verify `check_design.py` passes against updated `DESIGN.md` / `docs/design-tokens.json`.
14. **i18n Verification**: Verify glossary terms match `data/lang/{en_US,ja_JP}.json`.
15. **Security Verification**: Confirm zero internal hostnames, developer paths (`/home/...`), private IPs, or secret placeholders slip into documentation.
16. **Documentation Update Targets**: Full root, subdirectory, `docs/{en,ja}/`, and `.github/` governance suite.
17. **Bilingual Sync Verification**: `python3 scripts/check_docs_sync.py --strict` exits `0`.
18. **Completion Criteria**: All 7-column correspondence rows marked synced, zero broken links, zero AI vendor/IDE coupling, and all CI linters exit `0`.
19. **Rollback Method**: Revert Phase 7 commits.
20. **Human Review Required**: Review `README.{md,ja.md}`, `AGENTS.{md,ja.md}`, `SECURITY.{md,ja.md}` contact channel, and `CHANGELOG.{md,ja.md}`.

---

### Phase 8: Final Cross-Platform QA, Real Screenshots & Go/No-Go Release Gate

1. **Phase Name & Goal**: Execute full end-to-end verification across the clean packaged ZIP, Docker Compose, security suite, and automated gates; capture verified real-app screenshots for `README`; and produce the formal Go/No-Go record.
2. **Problems Solved**: Eliminates integration surprises across phases, replaces placeholder image concepts with verified real screenshots of the actual UI, and distinguishes verified results from OS tests requiring native user hardware.
3. **Target Files & Features**:
   - `[NEW (on approval)]` `docs/assets/screenshots/*.png` (clean demo DB screenshots in light & dark mode; excluded from runtime update ZIPs)
   - `[MODIFY]` `docs/release/v0.0.1/RELEASE_CHECKLIST.{md,ja.md}`, `docs/release/v0.0.1/RISK_REGISTER.{md,ja.md}`, `README.{md,ja.md}` (screenshot image embeds)
4. **Changes**:
   - Build `SectorTail-v0.0.1.zip` + `.sha256` + SBOMs into `.tmp-release-qa/`; unpack into isolated directory `.tmp-release-qa/clean-install/`; install deps cleanly; test random bootstrap password creation -> login -> forced password change -> server creation & lifecycle start/WS console/stop -> backup & restore -> CLI rollback & update preflight.
   - Start clean demo instance on production Next.js build (`npm run build && npm run start`), capture light/dark screenshots with synthetic non-sensitive data (`survival-main`), stop cleanly, embed in `README.{md,ja.md}`.
   - Execute full automated Verification Suite and record actual results in `RELEASE_CHECKLIST.{md,ja.md}` (explicitly labeling Windows native and Termux hardware runs as `[Unverified]` until human execution unless run in CI/device).
5. **Out of Scope / Unchanged Areas**: No feature additions or unplanned refactors.
6. **Prerequisites**: Phases 1–7 completed.
7. **Dependent Phases**: Phase 7.
8. **Risks & Mitigations**: Sensitive local workspace info appearing in screenshots -> run screenshot capture strictly against isolated `.tmp-release-qa/` data/env, never real workspace `data/sector_tail.db`.
9. **Windows Verification**: Verify GitHub Actions `windows-latest` run + deliver Windows manual smoke checklist.
10. **Ubuntu Verification**: Clean ZIP unpack + end-to-end server start/backup/restore + Docker Compose smoke run.
11. **Termux Verification**: Deliver Termux Experimental hardware smoke checklist + record automated mock results transparently.
12. **Python Tests**: `.venv/bin/python -m pytest -W default backend/tests` exits `0`.
13. **Frontend Lint / Typecheck / Build**: `tsc --noEmit`, `npm run lint`, `vitest run`, `playwright test`, and `npm run build` all exit `0`.
14. **i18n Verification**: `python3 scripts/check_i18n.py` exits `0` and verified manually in UI screenshots.
15. **Security Verification**: Secret scan, `pip-audit`, `npm audit`, CSP/Cookie check, and exploit regression suite all pass.
16. **Documentation Update Targets**: `RELEASE_CHECKLIST.{md,ja.md}`, `RISK_REGISTER.{md,ja.md}`, screenshot links in `README.{md,ja.md}`.
17. **Bilingual Sync Verification**: `python3 scripts/check_docs_sync.py --strict` exits `0`.
18. **Completion Criteria**: All automated gates pass with exact evidence recorded; any human hardware checks clearly queued for sign-off.
19. **Rollback Method**: Re-run failing phase remediation if any gate fails.
20. **Human Review Required**: Inspect captured screenshots, confirm Windows/Termux native hardware checks (if applicable), and grant Go sign-off for Phase 9.

---

### Phase 9: Temporary Work File Cleanup, Clean Public History & GitHub Launch Prep

1. **Phase Name & Goal**: Safely remove all release-QA temporary files and workspace leftovers after pre-deletion review, verify host secret permissions, and execute human-approved clean orphan history + GitHub public release preparation.
2. **Problems Solved**: Prevents temporary test logs/caches/archives from cluttering the repo or public archive and ensures zero historical private keys, `.venv`, or Mojang files ship in public Git history.
3. **Target Files & Features**:
   - **Cleanup Manifest Candidates (delete ONLY after explicit list confirmation)**:
     - `.tmp-release-qa/` (isolated QA extraction, scans, build dry-run outputs)
     - Leftover stale dev artifacts: `./sector_tail.db` (0-byte), `./backend/data/`, `./backend/backups/`, empty `./.import-staging/`, duplicate `./backend/.venv/`, `data/cache/item_assets/test-*` / `mock-*`
   - **Strictly Protected Assets (NEVER delete)**:
     - Live user/instance state: `./data/sector_tail.db*`, `./data/sftp_host_key`, `./.env`, `./servers/`, `./backups/`, `./java_runtimes/`, `./logs/`
     - Permanent project & release records: all source files, `LICENSE`, `NOTICE`, `README*`, `AGENTS*`, `DESIGN*`, `docs/en/`, `docs/ja/`, `docs/assets/screenshots/`, `docs/release/v0.0.1/*.{md,ja.md}`
4. **Changes**:
   - Generate exact pre-deletion inventory (path, size, purpose) and remove approved items only.
   - Tighten local secret file permissions (`chmod 600 .env data/sftp_host_key data/sector_tail.db`).
   - Run final full check suite + `git status --ignored` check.
   - **Human-Approved Public Launch Sequence (never auto-executed without explicit user command)**:
     1. Preserve local backup ref of pre-cleanup `dev` history.
     2. Create clean orphan branch `main` (`git checkout --orphan release-main && git commit -m "chore: initial public release v0.0.1"`), re-scan 100% of Git objects/history for secrets, Mojang assets, and binaries (`0` hits required).
     3. Verify GitHub web settings (Description, Topics, Social Preview, Secret scanning, Push protection, Dependabot, Private vulnerability reporting, `main` branch protection, cleanup obsolete remote branches `Develop`/`Pre-Release`/`feature/*`).
     4. Push `main` & tag `v0.0.1` -> `.github/workflows/release.yml` publishes standard Release (`Latest`) with `.zip`, `.zip.sha256`, `SHA256SUMS.txt`, and CycloneDX SBOMs -> verify public repo page, README screenshots/links, and updater response from an unauthenticated incognito browser.
5. **Out of Scope / Unchanged Areas**: All application source code, formal docs, and user runtime data.
6. **Prerequisites**: Phase 8 Go sign-off completed.
7. **Dependent Phases**: Phase 8.
8. **Risks & Mitigations**: Accidental deletion of live `servers/` or `data/sector_tail.db` -> mandatory pre-deletion manifest confirmation; explicit allowlist-only deletion script/step.
9. **Windows Verification**: N/A (local release hygiene).
10. **Ubuntu Verification**: `stat -c "%a %n" .env data/sftp_host_key` (`600`), clean `git status`.
11. **Termux Verification**: N/A.
12. **Python Tests**: Post-cleanup final `pytest` smoke verification passes.
13. **Frontend Lint / Typecheck / Build**: Post-cleanup `check_app_info_sync.py`, `check_design.py`, and `next build` pass.
14. **i18n Verification**: `python3 scripts/check_i18n.py` passes.
15. **Security Verification**: Full Git history scan across the orphan release branch returns `0` secrets, `0` `.venv` files, and `0` Mojang language files.
16. **Documentation Update Targets**: Final checkmarks recorded in `RELEASE_CHECKLIST.{md,ja.md}`.
17. **Bilingual Sync Verification**: `python3 scripts/check_docs_sync.py --strict` final pass.
18. **Completion Criteria**: Workspace free of temporary QA clutter, all checks green, clean public `main` & GitHub Release live and verified anonymously.
19. **Rollback Method**: Pre-orphan history backup ref remains intact locally; GitHub Release/tag can be unpublished by maintainer if post-publish smoke fails.
20. **Human Review Required**: Approve pre-deletion manifest, execute/approve Git history & remote push/branch cleanup, configure GitHub repository settings, and complete incognito public verification.

---

## 5. Temporary Work File & Cleanup Protocol

1. **Isolation Rule**: During Phases 1–8, all scratch logs, temporary archive unpacks, CVE reports, temporary screenshots, and helper QA outputs MUST be placed strictly inside `.tmp-release-qa/` (added to `.gitignore` and excluded from release archives).
2. **Never Deleted Automatically**: Formal docs (`README*`, `AGENTS*`, `DESIGN*`, `docs/en/`, `docs/ja/`), release engineering records (`docs/release/v0.0.1/`), final audit evidence, licenses/notices (`LICENSE`, `NOTICE`, `data/license/*`), user runtime data (`servers/`, `backups/`, `data/sector_tail.db*`, `.env`), and approved screenshots are permanently protected.
3. **Manifest Gate**: Before any cleanup in Phase 9, list every deletion target with size and reason; execute deletion only after verification confirms no protected assets match.
