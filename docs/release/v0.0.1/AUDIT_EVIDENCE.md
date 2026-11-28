# SectorTail v0.0.1 Read-Only Audit Baseline & Evidence Index

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.1 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [README Improvement Plan](README_IMPROVEMENT_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Doc Audit](DOCUMENTATION_FINAL_AUDIT.md) | [README Report](README_IMPROVEMENT_REPORT.md) | [Final Doc Index](FINAL_DOCUMENTATION_INDEX.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md) | [Final Cleanup Report](FINAL_CLEANUP_REPORT.md)

> [!NOTE]
> **Historical Phase 0 Snapshot (`2026-11-25`)**: This document records the pre-implementation read-only baseline audit against `HEAD 636241d`. Links to legacy files deleted or renamed in Phases 1–7 have been converted to inline code spans (`...`). For verified post-implementation status and the full inventory, see [DOCUMENTATION_FINAL_AUDIT.md](DOCUMENTATION_FINAL_AUDIT.md) and [FINAL_DOCUMENTATION_INDEX.md](FINAL_DOCUMENTATION_INDEX.md).

---

## 1. Audit Snapshot, Scope & Integrity Guarantees

- **Audited Commit**: `dev` branch, `HEAD 636241d` (250 total commits, 819 git-tracked files, working tree clean at audit start)
- **Audit Date**: `2026-11-25`
- **Audit Mode**: Strictly read-only inspection of source files, configurations, scripts, CI workflows, dependency manifests, documentation, and local git metadata. **Zero real secret literals are printed anywhere in this document.**
- **Classification Labels**:
  - `[Verified]`: Directly observed in files, git metadata, or read-only checks executed during this audit.
  - `[Needs Confirmation]`: Underlying files inspected directly, but provenance or external license/EULA terms require maintainer/legal judgment.
  - `[Unverified]`: Not executable under local read-only/OS/tool constraints (never conflated with passing).

---

## 2. Read-Only Automated Baseline Evidence (`[Verified]`)

| Check / Tool | Executed Scope | Observed Result (`[Verified]`) | Baseline Notes / Findings Discovered |
|---|---|---|---|
| **Backend `pytest`** | `.venv/bin/python -m pytest -o cache_dir=/tmp/sectortail_audit_pytest_cache -q backend/tests` (63 files, `26,186` lines) | **651 passed, 3 skipped, 32 warnings** in `53.81s` | `conftest.py` lacked `engine.dispose()` cleanup; live `data/cache/item_assets/` test writes |
| **Backend Ruff Lint** | `ruff check backend scripts --no-cache` | **Exit 0 (`All checks passed!`)** | — |
| **Frontend TypeScript & ESLint** | `cd frontend && npx tsc --noEmit && npm run lint` | **Exit 0** | `eslint.config.mjs` suppresses `react/*` & `no-explicit-any`; `tsc` dirties tracked `tsconfig.tsbuildinfo` |
| **Frontend `npm audit`** | `cd frontend && npm audit --audit-level=low` | **0 vulnerabilities** | Clean across both prod-only and full audit |
| **Config & SSOT Scripts** | `python3 scripts/check_config.py`, `python3 scripts/check_app_info_sync.py` | **Exit 0** | `version=0.0.1` synced across 7 SSOT targets (`footer` `"Shimarisu"` undetected at baseline) |
| **Comment & Design Scripts** | `python3 scripts/check_comments.py --strict` (717 files), `python3 scripts/check_design.py` | **Exit 0** | `check_comments.py --strict` did not exit non-zero on `missing_bilingual_files` at baseline |
| **UI/Backend i18n Parity** | `data/lang/ja_JP.json` vs `en_US.json` + static `t()` & `i18n:` scan | **6,053 / 6,053** matching leaf keys; `0` missing static `t()` keys (`3,087` checked) | `i18nFallbacks.ts` drifted (`1,089` JA vs `1,134` EN) |
| **TODO / Stub Scan** | Non-test code in `backend/`, `frontend/src/`, `scripts/` | **0** | `0` `TODO` / `FIXME` / `XXX` / `HACK` / stub markers |

---

## 3. Release Blockers & Security Evidence (`B-01`–`B-10`, `H-1`–`H-7`, `M-1`–`M-8`, `L-1`–`L-8`) `[Verified]`

### 3.1 Release Blockers (`P0`)
| ID | Summary | Verified Evidence Locations |
|---|---|---|
| **B-01** | Mojang official client localization files tracked & bundled in releases (`"Copyright Mojang AB. Do not distribute!"`) | Legacy deleted `backend/services/item_assets/lang/en_us.json` (`#L8477`), `ja_jp.json` (`#L8680`), commit `e2a7ea6b`, [`.github/workflows/release.yml`](../../../.github/workflows/release.yml#L82), [`backend/services/update_archive.py`](../../../backend/services/update_archive.py#L29) |
| **B-02** | Masked secrets & `.venv/` in past git commits *(distinct SHA-256 from workspace runtime `sftp_host_key`)* | `6d188ec` (`backend/data/sftp_host_key` `PRIVATE_KEY_BLOCK`, deleted `f5244af`), `cbf55f0` (`data/sftp_host_key` `PRIVATE_KEY_BLOCK` + `6,842` `.venv/` files, deleted `2752cba`) |
| **B-03** | Standard `user` (`menu.files.read`) can list/read/download across all `SERVERS_DIR` via `server_id="global"` | [`backend/routers/files.py`](../../../backend/routers/files.py#L38-L58), [`backend/services/permission_service.py`](../../../backend/services/permission_service.py) |
| **B-04** | Unvalidated `path` deletion (`os.remove`) & arbitrary host read/write (RCE) via `LocalStorageAdapter` & backup preview/restore | [`backend/routers/backup.py`](../../../backend/routers/backup.py), [`backend/services/backup_service.py`](../../../backend/services/backup_service.py#L71-L72), [`backend/services/storage/local.py`](../../../backend/services/storage/local.py#L28-L85), [`backend/services/backup_restore.py`](../../../backend/services/backup_restore.py), [`backend/services/backup_runtime.py`](../../../backend/services/backup_runtime.py) |
| **B-05** | Modpack install SSRF (`file_url` & `.mrpack` downloads) + CurseForge `manifest["overrides"]` arbitrary host file copy | [`backend/routers/server_mods_updates.py`](../../../backend/routers/server_mods_updates.py#L287), [`backend/services/modpack_worker.py`](../../../backend/services/modpack_worker.py) |
| **B-06** | Console WebSocket calls `decode_access_token()` instead of `authenticate_token()`, accepting `mfa_pending` / `reauth` / revoked tokens | [`backend/routers/console.py`](../../../backend/routers/console.py#L24-L91), [`backend/core/security.py`](../../../backend/core/security.py#L93-L140) |
| **B-07** | Hardcoded initial `admin`/`admin` with no `must_change_password` enforcement gate across REST, WS, or SFTP | [`backend/database.py`](../../../backend/database.py), [`backend/routers/auth.py`](../../../backend/routers/auth.py), [`backend/main.py`](../../../backend/main.py#L216-L282) |
| **B-08** | JVM `@<argfile>` bypass in `FORBIDDEN_JVM_ARG_PREFIXES` + user-writable `run.sh`/`run.bat`/`*_args.txt` RCE | [`backend/services/launch_command.py`](../../../backend/services/launch_command.py), [`backend/services/minecraft.py`](../../../backend/services/minecraft.py), [`backend/routers/servers.py`](../../../backend/routers/servers.py) |
| **B-09** | Termux guaranteed boot crash (`ModuleNotFoundError: PIL`) + unguarded `psutil.cpu_percent()` calls | [`backend/main.py`](../../../backend/main.py#L50), [`backend/services/item_asset_service.py`](../../../backend/services/item_asset_service.py), [`backend/requirements-termux.txt`](../../../backend/requirements-termux.txt), [`setup-termux.sh`](../../../setup-termux.sh#L12), [`backend/routers/player_item_icons.py`](../../../backend/routers/player_item_icons.py), [`backend/services/item_icon_queue.py`](../../../backend/services/item_icon_queue.py), [`backend/services/metrics_probe.py`](../../../backend/services/metrics_probe.py) |
| **B-10** | Wrong live footer copyright (`© 2026 Shimarisu All Rights Reserved.`) + missing Mojang unofficial disclaimer | [`data/lang/en_US.json`](../../../data/lang/en_US.json#L3825), [`data/lang/ja_JP.json`](../../../data/lang/ja_JP.json#L3825), [`frontend/src/contexts/i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts#L1201), [`frontend/src/components/layout/AppLayout.tsx`](../../../frontend/src/components/layout/AppLayout.tsx) |

### 3.2 High, Medium & Low Security Citations
- **High (`H-1`–`H-7`)**:
  - `H-1`: [`backend/routers/server_mods_updates.py`](../../../backend/routers/server_mods_updates.py) (`update_install_mod` unvalidated `file_url` SSRF).
  - `H-2`: [`backend/routers/roles.py`](../../../backend/routers/roles.py), [`groups.py`](../../../backend/routers/groups.py), [`delegation.py`](../../../backend/routers/delegation.py), [`delegation_service.py`](../../../backend/services/delegation_service.py) (privilege escalation & empty allowlist fail-open).
  - `H-3`: [`backend/services/server_clone_service.py`](../../../backend/services/server_clone_service.py), [`backend/routers/scheduler.py`](../../../backend/routers/scheduler.py), [`task_handlers.py`](../../../backend/services/scheduler_engine/task_handlers.py).
  - `H-4`: [`backend/services/import_engine/safety.py`](../../../backend/services/import_engine/safety.py), [`archives.py`](../../../backend/services/import_engine/archives.py) (TAR chained-symlink ZipSlip).
  - `H-5`: [`backend/main.py`](../../../backend/main.py#L211-L282), [`backend/services/sftp_service.py`](../../../backend/services/sftp_service.py), [`security_notification_service.py`](../../../backend/services/security_notification_service.py) (always-on `0.0.0.0:2222`, no lockout, `required` MFA bypass, `notify_mfa_recovery_used` arg mismatch, `0664` RSA key).
  - `H-6`: [`backend/services/file_service.py`](../../../backend/services/file_service.py), [`transfer_service.py`](../../../backend/services/transfer_service.py), [`sevenzip.py`](../../../backend/services/sevenzip.py), [`server_download.py`](../../../backend/services/server_download.py) (decompression bombs & symlink following).
  - `H-7`: [`backend/services/storage/remote.py`](../../../backend/services/storage/remote.py), [`url_guard.py`](../../../backend/services/storage/url_guard.py), [`webhook_guard.py`](../../../backend/services/webhook_guard.py) (remote backup SSRF, DNS fail-open/rebinding).
- **Medium / Low (`M-1`–`M-8`, `L-1`–`L-8`)**:
  - `M-1`: Unauthenticated [`item_assets.py`](../../../backend/routers/item_assets.py) & [`player_item_icons.py`](../../../backend/routers/player_item_icons.py).
  - `M-2`: JS-readable JWT cookie in [`frontend/src/lib/api.ts`](../../../frontend/src/lib/api.ts#L153-L189), no CSP/HSTS in [`backend/main.py`](../../../backend/main.py#L384-L395).
  - `M-3`: WS `?token=` query string & missing `Origin` check in [`console.py`](../../../backend/routers/console.py#L84-L109) & [`consoleConnectionUtils.ts`](../../../frontend/src/hooks/consoleConnectionUtils.ts).
  - `M-4`: 6-char password min ([`user_service.py`](../../../backend/services/user_service.py)), enumeration/in-memory lockout/TOTP replay ([`auth.py`](../../../backend/routers/auth.py), [`mfa_service.py`](../../../backend/services/mfa_service.py)).
  - `M-5`: Backup password query param, unvalidated OAuth `state`, command hook timeout/reauth ([`backup.py`](../../../backend/routers/backup.py), [`backup_destinations.py`](../../../backend/services/backup_destinations.py)).
  - `M-6`: `delete_path(".")` ([`file_service.py`](../../../backend/services/file_service.py)), `delete_java(".")` ([`java_manager.py`](../../../backend/services/java_manager.py)), `scheduler.py:524-525` runtime error, `metrics_admin.py` scoping, `discord_credentials.py` inherit validation.
  - `M-7`: Weak `SECRET_KEY`/`JWT_ALGORITHM` checks ([`config.py`](../../../backend/core/config.py)), unsalted Fernet SHA-256 ([`crypto.py`](../../../backend/core/crypto.py)), Swagger enabled when `APP_DEBUG=false` ([`main.py`](../../../backend/main.py#L347-L348)), host perms (`.env` `0744`, `data/sftp_host_key` `0664`, `data/sector_tail.db` `0644`).
  - `M-8`: RAM upload/archive buffering in [`servers.py`](../../../backend/routers/servers.py) & [`server_download.py`](../../../backend/services/server_download.py).
  - `L-1`–`L-8`: Client logs noise, unauthenticated `/api/licenses`, [`notifications.py`](../../../backend/routers/notifications.py#L35-L36) scope edge case, non-essential JWT `jti`, Mod search interpolation, proxy trust guidance.

---

## 4. Functional, Documentation, QA & License Evidence (`[Verified]`)

1. **Functional & PWA Defects**:
   - [`server_upgrade.py`](../../../backend/services/server_upgrade.py): ignores `False` from `_download_jar_for_server()`.
   - [`server_download.py`](../../../backend/services/server_download.py): `forge_version` initializes to `server.jvm_args`.
   - [`java_manager.py`](../../../backend/services/java_manager.py): downloads full JDK twice (~200MB RAM `GET` + stream).
   - [`minecraft.py`](../../../backend/services/minecraft.py#L287-L715): `"Failed to open"` kills live server; keyword crash skips `_auto_restart_after_crash()`; 64KB `stdout.readline()` limit kills reader loop.
   - [`frontend/src/app/sw.ts`](../../../frontend/src/app/sw.ts#L152): `NetworkOnly({ networkTimeoutSeconds: 10 })` aborts slow GET exports/downloads.
   - [`world_manager.py`](../../../backend/services/world_manager.py#L26-L80), [`item_icon_queue.py`](../../../backend/services/item_icon_queue.py#L20), [`item_asset_service.py`](../../../backend/services/item_asset_service.py#L30): hardcoded relative dirs instead of `settings.BACKUP_DIR` / `DATA_DIR`.
   - [`backend/services/update_service.py`](../../../backend/services/update_service.py): ignores `.zip.sha256` on online updates.
   - [`backend/services/update_archive.py`](../../../backend/services/update_archive.py#L137) & [`rollback_update.py`](../../../scripts/rollback_update.py): clean-sync deletes user-uploaded custom `data/lang/*.json`.
   - [`.env.example`](../../../.env.example#L27-L28): commented `NEXT_PUBLIC_*` examples cause `/api/api` & `/ws/api` double paths if uncommented.
   - [`setup-ubuntu.sh`](../../../setup-ubuntu.sh#L32) & [`setup-windows.ps1`](../../../setup-windows.ps1#L21): allow Node `18+` despite `next@16.4.6` requiring `>=20.9.0`; [`pyproject.toml`](../../../pyproject.toml) requires Python `3.14`/`3.15` vs scripts' `3.11+`.
2. **Release Workflow & CI Gaps**:
   - [`.github/workflows/release.yml`](../../../.github/workflows/release.yml#L54): checks nonexistent `frontend/src/generated/app-info.json`; fails to verify `LICENSE`/`data/license/*`; omits `pytest`, `tsc`, `eslint`, `next build`, `validate-licenses.js`, SBOM.
   - [`data/license/node-licenses.json`](../../../data/license/node-licenses.json) (`592` pkgs) vs `package-lock.json` (`664` pkgs — `72` cross-OS optionals omitted); [`data/license/python-licenses.json`](../../../data/license/python-licenses.json) (`91` pkgs — misses Python 3.13+ `audioop-lts`, lacks GPL-2.0 text for `asyncssh`).
   - [`frontend/package.json`](../../../frontend/package.json): unused `react-icons@5.6.0` (CC-BY-SA-3.0 icons), `@xterm/xterm`, `@xterm/addon-fit`; `0` SPDX headers across `734` tracked source files; missing root `NOTICE`.
3. **Documentation & Hygiene Gaps**:
   - Bilingual, vendor-coupling, broken link, and token-name findings documented completely in [DOCUMENTATION_PLAN.md](DOCUMENTATION_PLAN.md) Section 5 and [README_IMPROVEMENT_PLAN.md](README_IMPROVEMENT_PLAN.md) Section 1.

---

## 5. Needs Confirmation (`[Needs Confirmation]`) & Unverified (`[Unverified]`) Registry

### 5.1 Legal & Provenance Items Requiring Maintainer Confirmation (`[Needs Confirmation]`)
- Legal posture of unauthenticated runtime `client.jar` / `assetIndex` downloads & browser texture serving ([`vanilla_downloader.py`](../../../backend/services/item_assets/vanilla_downloader.py), [`item_assets.py`](../../../backend/routers/item_assets.py)).
- Provenance of `185` bundled entries in [`vanilla_lang.py`](../../../backend/services/item_assets/vanilla_lang.py#L53-L256) and `server_properties_fields.*` summaries in `data/lang/*.json`.
- Origin/attribution of custom SVGs ([`frontend/public/images/`](../../../frontend/public/images)) & third-party product text tags, indirect npm licenses `BlueOak-1.0.0` (13 pkgs) & `caniuse-lite` (`CC-BY-4.0`), Google Font `Nunito` (`OFL-1.1`), and BDS download EULA acceptance ordering ([`server_download.py`](../../../backend/services/server_download.py)).

### 5.2 Unverified Scope Due to Read-Only / Host Constraints (`[Unverified]`)
| Unverified Item | Reason Not Verified in Baseline | Planned Resolution / Method |
|---|---|---|
| Python dependency CVEs (`pip-audit`) | Tool not installed in current venv | Install/run `pip-audit` on `requirements.txt` & `requirements-termux.txt` in **Phase 6** & CI |
| Native Windows 10/11 & Android Termux runtime | Host environment is Ubuntu Linux only | CI `windows-latest` matrix (**Phase 6**) + human hardware smoke tests (**Gate 3**) |
| Docker container build & Compose E2E | Docker assets not yet created | Implement & verify in **Phase 5**, CI (**Phase 6**), and **Phase 8** |
| Real cloud/NAS backup transports | No external cloud credentials in sandbox | Sandbox/human verification (**Phase 8**) or explicitly mark outside sandbox scope |
| GitHub repository settings & incognito public UI | Read-only local session without remote Web actions | Verified manually via Gate 7–8 in [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) |
