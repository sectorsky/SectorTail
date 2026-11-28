# SectorTail v0.0.1 Release Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.1 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [README Improvement Plan](README_IMPROVEMENT_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Doc Audit](DOCUMENTATION_FINAL_AUDIT.md) | [README Report](README_IMPROVEMENT_REPORT.md) | [Final Doc Index](FINAL_DOCUMENTATION_INDEX.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md) | [Final Cleanup Report](FINAL_CLEANUP_REPORT.md)

---

## 1. Summary Risk Matrix

| Risk ID | Category | Severity | Likelihood | Target Phase | Status |
|---|---|---|---|---|---|
| **R-SEC-01** | Security | **Critical** | High | Phase 2–3 | Mitigated (Verified in Phase 2–3 & 8 QA) |
| **R-SEC-02** | Security | **High** | Medium | Phase 2 | Mitigated (Verified in Phase 2 & 8 QA) |
| **R-SEC-03** | Security | **Medium** | Medium | Phase 2 | Mitigated (Verified in Phase 6 & 8 Next.js Prod Build) |
| **R-SEC-04** | Security | **High** | Medium | Phase 3 | Mitigated (Unit/Local Verified; External Targets `[Unverified]`) |
| **R-SEC-05** | Security | **Critical** | High | Phase 9 | Open (Orphan History Reset Planned in Phase 9) |
| **R-LEG-01** | Legal | **Critical** | Certain | Phase 1 | Resolved (Deleted & Excluded; Verified in Phase 1 & 8) |
| **R-LEG-02** | Legal (`[Needs Confirmation]`) | **High** | Medium | Phase 1 / Phase 8 | Pending Human Legal Review (Gate 1) |
| **R-LEG-03** | Legal (`[Needs Confirmation]`) | **Medium** | Low–Med | Phase 1 / Phase 8 | Pending Human Legal Review (Gate 1) |
| **R-LEG-04** | Legal | **Medium** | Medium | Phase 1 | Resolved (`© 2026 SectorSky` & `NOTICE` Verified) |
| **R-TEC-01** | Technical | **Medium** | High | Phase 1 | Resolved (`check_spdx.py` & `check_comments.py --strict` Pass) |
| **R-TEC-02** | Technical | **High** | Medium | Phase 4 | Resolved (Verified via Clean-ZIP E2E & CLI Rollback) |
| **R-TEC-03** | Technical | **High** | Medium | Phase 5 | Partial (`docker compose config` & 409 Verified; Daemon Build `[Unverified]`) |
| **R-TEC-04** | Technical | **Medium** | Low | Phase 4 | Resolved (`ruff check` `py311` Clean) |
| **R-TEC-05** | Technical | **High** | Medium | Phase 8 | Resolved (`_SubReporter` / `NotificationService` `AsyncSession` Fixed & Tested) |
| **R-QA-01** | QA / Platform | **High** | High | Phase 4 / Phase 8 | Open (Ubuntu Verified; Windows & Termux Hardware `[Unverified]`) |
| **R-QA-02** | QA / Security | **Medium** | Unknown | Phase 6 | Resolved (`pip-audit` & `npm audit`: 0 High/Critical CVEs) |
| **R-QA-03** | QA / Legal | **Low** | Medium | Phase 6 | Resolved (`validate-licenses.js` 0 Errors / 0 Warnings) |
| **R-OPS-01** | Release / Ops | **High** | Low–Med | Phase 9 | Resolved (Phase 9 Allowlist Cleanup Verified `2026-11-28`) |
| **R-OPS-02** | Release / Ops | **Medium** | Medium | Phase 9 | Open (Orphan History, GitHub Settings & Push Pending Human Execution) |

---

## 2. Security Risks & Mitigations

### R-SEC-01: Critical & High Multi-Tenant RCE / Traversal / SSRF / RBAC Chains (`B-03`–`B-08`, `H-1`–`H-7`, `M-1`–`M-8`)
- **Description**: Audited codebase permits cross-server reads (`server_id="global"`), host file deletion/RCE via `LocalStorageAdapter`/`delete_backup`, Modpack SSRF + `overrides` traversal, WebSocket MFA/revocation bypass, `admin`/`admin` without forced password change, JVM `@argfile` bypass, TAR symlink-chain ZipSlip, decompression bombs, and RBAC self-elevation.
- **Mitigation**: Fixed systematically in **Phase 2** and **Phase 3** with exploit regression tests in `test_console_websocket.py`, `test_auth_httponly_csrf.py`, and `test_security_defects_regression.py`.
- **Owner / Verification**: Phase 2–3 implementation; Gate 2 automated tests.

### R-SEC-02: HKDF Encryption Key Separation Breaking Existing Encrypted Secrets
- **Description**: Migrating DB Fernet key derivation from unsalted `SHA256(SECRET_KEY)` to domain-separated HKDF (`M-7`) could fail to decrypt previously stored Discord tokens, OAuth tokens, RCON passwords, or SMTP credentials in existing `data/sector_tail.db` instances.
- **Mitigation & Status (`2026-11-28`)**: Implemented dual-key decryption in [`backend/core/crypto.py`](../../../backend/core/crypto.py) (tries HKDF-derived Fernet first, falls back cleanly to legacy SHA-256 Fernet on `InvalidToken`, and re-encrypts with HKDF when re-saved) with dedicated regression coverage in `test_auth_httponly_csrf.py`. **Mitigated.**

### R-SEC-03: Strict CSP Breaking Next.js Initialization, Monaco Editor, or Serwist SW
- **Description**: Enabling strict `Content-Security-Policy` (`M-2`) could block inline `<Script>` initialization in [`frontend/src/app/layout.tsx`](../../../frontend/src/app/layout.tsx#L139-L165), CDN loading of `@monaco-editor/react` (`cdn.jsdelivr.net`), or service worker registration.
- **Mitigation & Status (`2026-11-28`)**: Configured tailored CSP directives for self-origin scripts/WS/Monaco CDN + hash-allowed init scripts, verified against production Next.js build (`next start`) and Playwright E2E in **Phase 6** and **Phase 8**. **Mitigated.**

### R-SEC-04: Remote Storage SSRF Filter Blocking Legitimate Self-Hosted LAN NAS Backups
- **Description**: Blocking all private IPs (`192.168.x.x`, `10.x.x.x`) in FTP/FTPS/SFTP/SMB adapters (`H-7`) would block self-hosters backing up to a local LAN NAS.
- **Mitigation & Status (`2026-11-28`)**: Loopback (`127.0.0.0/8`, `::1`), CGNAT (`100.64.0.0/10`), and link-local/cloud metadata (`169.254.0.0/16`, `fe80::/10`) are always blocked, while RFC1918 LAN targets are gated behind `.env` `BACKUP_ALLOW_PRIVATE_NETWORK=false` default. **Mitigated (unit verified; external hardware `[Unverified]`).**

### R-SEC-05: Historical Secrets, `.venv`, and Mojang Files in Existing Git Commits (`B-02`)
- **Description**: Existing 250-commit history contains SFTP private key blocks (`6d188ec`, `cbf55f0`), `6,842` `.venv/` files (`cbf55f0`), and Mojang localization files (`e2a7ea6b`).
- **Mitigation**: User approved **orphan clean initial `main` commit** for public release (`Phase 9`), followed by mandatory 100% object re-scan (`0` secret hits required) before pushing `main`. Never force-push or erase local backup ref until public verification completes.

---

## 3. Legal, Copyright & Third-Party Asset Risks

### R-LEG-01: Proprietary Mojang Client Localization JSONs in Git & Archives (`B-01`)
- **Description**: Legacy deleted files `backend/services/item_assets/lang/en_us.json` (`#L8477`) and `ja_jp.json` contained explicit `"Copyright Mojang AB. Do not distribute!"` notices and were bundled in releases.
- **Mitigation & Status (`2026-11-28`)**: Deleted both files in **Phase 1**, moved vanilla translation loading (`en_us`/`ja_jp`/etc.) strictly to runtime Mojang `assetIndex` downloads under gitignored `data/cache/vanilla_assets/`, and preserved SectorTail's own [`data/lang/{en_US,ja_JP}.json`](../../../data/lang/en_US.json). **Resolved.**

### R-LEG-02: `[Needs Confirmation]` Unauthenticated Runtime Download of Mojang `client.jar` & HTTP Texture Streaming
- **Description**: Even without bundling Mojang files in Git, [`backend/services/item_assets/vanilla_downloader.py`](../../../backend/services/item_assets/vanilla_downloader.py#L176-L232) downloads Mojang's `client.jar` / `assetIndex` at runtime without user Mojang auth and [`backend/routers/item_assets.py`](../../../backend/routers/item_assets.py#L89-L100) serves extracted PNGs to authenticated browser users.
- **Status & Mitigation**: Per user direction (Policy #2), this stays automated at runtime only in self-hosted storage (`data/cache/vanilla_assets/`), paired with mandatory API authentication (**Phase 3**), non-distribution in releases, and official Mojang non-affiliation disclaimer (**Phase 1/7**). Maintainer should conduct final legal check before release (**Gate 1**).

### R-LEG-03: `[Needs Confirmation]` Undocumented Provenance on Minor Texts, SVG Trademarks & Indirect OSS Terms
- **Items Marked `[Needs Confirmation]`**:
  1. 185 hardcoded translation entries (`_VANILLA_JA_JP` / `_VANILLA_EN_US`) inside [`backend/services/item_assets/vanilla_lang.py`](../../../backend/services/item_assets/vanilla_lang.py#L53-L256).
  2. Provenance of 1-line `server_properties_fields.*` descriptions in `data/lang/*.json` (confirm non-verbatim from CC-BY-SA-3.0 Minecraft Wiki).
  3. Origin/trademark notice for `logo.svg` and server-type SVGs containing third-party product labels (`XBOX`, `NEO`, `PURPUR`, etc.).
  4. Indirect npm packages `BlueOak-1.0.0` (13 pkgs) and `caniuse-lite` (`CC-BY-4.0`) + Google Font `Nunito` (`OFL-1.1`).
- **Mitigation**: Document attributions explicitly in `NOTICE`, add trademark/Mojang disclaimers in `AboutAppModal` & `README.{md,ja.md}`, fix Python `renderBundled()` display parity, add missing `asyncssh` GPL-2.0 text & `audioop-lts` to `python-licenses.json`, and remove unused `react-icons` (`CC-BY-SA-3.0`) in **Phase 1**.

### R-LEG-04: Wrong Live Copyright String `"Shimarisu"` (`B-10`)
- **Description**: [`data/lang/en_US.json`](../../../data/lang/en_US.json#L3825), [`data/lang/ja_JP.json`](../../../data/lang/ja_JP.json#L3825), and [`i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts#L1201) previously rendered `© 2026 Shimarisu All Rights Reserved.`, conflicting with SSOT `SectorSky`.
- **Mitigation & Status (`2026-11-28`)**: Fixed to `© 2026 SectorSky` in **Phase 1** and enforced dynamically in [`scripts/check_app_info_sync.py`](../../../scripts/check_app_info_sync.py). **Resolved.**

---

## 4. Technical & Migration Risks

### R-TEC-01: Mass SPDX Header Injection Colliding with Shebangs, `'use client'`, or `check_comments.py`
- **Mitigation & Status (`2026-11-28`)**: Inserted SPDX after `#!` shebangs on line 2, above `'use client'` or JSX comments in `.tsx`, and inside `REM` blocks for `.bat`, verified 100% by [`scripts/check_comments.py`](../../../scripts/check_comments.py) `--strict` + `check_spdx.py`. **Resolved.**

### R-TEC-02: Updater Silently Deleting Custom User Language Files or Installing Unverified ZIPs
- **Mitigation & Status (`2026-11-28`)**: Enforced mandatory SHA-256 verification before extraction in `update_service.py` (**Phase 4**) and exempted non-built-in `data/lang/*.json` from pruning in `update_archive.py` and `rollback_update.py` (verified via Clean-ZIP E2E & CLI rollback). **Resolved.**

### R-TEC-03: Docker Container Stop Corrupting Active Minecraft Worlds
- **Mitigation & Status (`2026-11-28`)**: Wired `tini` -> `startup_supervisor.py` graceful shutdown on `SIGTERM` with `stop_grace_period: 90s` in `docker-compose.yml`, and blocked in-app ZIP self-updates (`409`) inside container mode (**Phase 5**; compose syntax & `409` verified, container daemon `[Unverified]`).

### R-TEC-04: Lowering Ruff `target-version` to `py311` Exposing Newer Python Syntax
- **Mitigation & Status (`2026-11-28`)**: Updated [`pyproject.toml`](../../../pyproject.toml) to `requires-python = ">=3.11"` / `py311` in **Phase 4** and verified `ruff check` passes cleanly across CI `3.11` & `3.13`. **Resolved.**

### R-TEC-05: Concurrent Backup Progress Notification Corrupting Caller `AsyncSession` (Phase 8 Finding)
- **Description**: Clean-ZIP end-to-end backup testing in **Phase 8** revealed that worker-thread `_SubReporter` / ticker updates shared the request/caller `AsyncSession`, raising `IllegalStateChangeError` and leaving SQLAlchemy in `'prepared'` state before backup completion.
- **Mitigation**: Fixed in [`backend/services/notification_service.py`](../../../backend/services/notification_service.py) and [`backend/services/backup_runtime.py`](../../../backend/services/backup_runtime.py) via `_update_notification_isolated()`, `asyncio.Lock`, and tracked task draining in `_SubReporter.finish()`; guarded by `test_sub_reporter_isolates_async_session_during_concurrent_updates` and live Clean-ZIP backup -> preview -> restore verification (`2026-11-27`).

---

## 5. QA, Platform & Operational Release Risks

### R-QA-01: Native Windows & Android Termux Behavior Partially `[Unverified]` in Linux Environment
- **Description**: Local workstation runs Linux only; Termux startup crash (`Pillow`) & raw `psutil` bugs were confirmed statically (`B-09`), and actual runtime execution on Windows and physical Android Termux devices cannot run locally here.
- **Mitigation**: Add Windows `windows-latest` CI matrix (**Phase 6**), test mocked Termux `PermissionError` paths in `pytest`, and document explicit native verification checklists in [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) (never marking unexecuted OS checks as passed).

### R-QA-02: Python Dependency CVEs (`pip-audit`) — Resolved
- **Status**: `pip-audit` executed in Phase 8 against both `backend/requirements.txt` and `backend/requirements-termux.txt` plus `npm audit --audit-level=high` (`0` vulnerabilities); automated checks enforced in `.github/workflows/ci.yml`.

### R-QA-03: Adding Vitest / Playwright Alters `node-licenses.json` — Resolved
- **Status**: MIT/Apache-2.0 dev packages added, `data/license/node-licenses.json` regenerated (`npm run licenses`), and `validate-licenses.js` verified (`0 error(s) / 0 warning(s)`).

### R-OPS-01: Accidental Deletion of Live Workspace Data During Phase 9 Cleanup — Resolved
- **Description**: Live workspace holds active `.env`, `data/sector_tail.db*`, `servers/`, `backups/`, `java_runtimes/`, and `logs/` alongside stale leftover directories.
- **Resolution**: Executed explicit user-approved 9-target allowlist cleanup on `2026-11-28` after pre-deletion manifest verification; zero wildcards used near live data; tightened `.env`, `data/sftp_host_key`, and `data/sector_tail.db*` permissions to `0600` and verified live directories intact.

### R-OPS-02: Incomplete GitHub Security Settings or Public Page Rendering Issues
- **Mitigation**: Explicit Gate 7–8 manual items in [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) verify Secret scanning, Push protection, Private vulnerability reporting, `main` branch protection, remote branch cleanup, and unauthenticated incognito browsing of README & Release assets.
