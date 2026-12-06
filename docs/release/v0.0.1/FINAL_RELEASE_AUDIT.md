# SectorTail v0.0.1 Final Release Audit Report

**Language / 言語**: **English** | [日本語](FINAL_RELEASE_AUDIT.ja.md)

**v0.0.1 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [README Improvement Plan](README_IMPROVEMENT_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Doc Audit](DOCUMENTATION_FINAL_AUDIT.md) | [README Report](README_IMPROVEMENT_REPORT.md) | [Final Doc Index](FINAL_DOCUMENTATION_INDEX.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md) | [Final Cleanup Report](FINAL_CLEANUP_REPORT.md)

---

## 1. Overall Release Decision & Audit Overview

- **Overall Release Decision**: **`NOT READY`**
  - **Code & Documentation State**: All executable working-tree checks pass cleanly on Ubuntu (`pytest 717 passed, 3 skipped` [host lacks `_lzma`], `ruff`, `tsc`, `eslint`, `Vitest 10/26`, `next build`, Playwright E2E `4/4`, `pip-audit 0 CVEs`, `npm audit --audit-level=high 0 high/critical`, OSS license validator `713 packages / 0 errors / 0 warnings`, all 7 static checks across `39` doc pairs, release ZIP dry-run `820` files + CycloneDX 1.6 SBOM).
  - **Why `NOT READY` for Immediate Public Release**:
    1. **`[FAIL]` Existing `dev` `.git` History (`250` commits, `110 MiB`)**: Still contains `B-02` historical SFTP private keys (`6d188ecb`, `cbf55f01`), `6,842` `.venv/` files (`cbf55f01`), and proprietary Mojang client JSONs (`e2a7ea6b`). Public `main` **MUST** be created via the approved clean `orphan` initial commit + 100% Git object re-scan prior to making the repository public.
    2. **`[NOT VERIFIED]` Human Legal Reviews (`R-LEG-02`, `R-LEG-03`)**: Maintainer legal comfort confirmation on runtime Mojang `client.jar`/texture streaming, `vanilla_lang.py` minimal vocabulary, `server_properties_fields` provenance, SVG trademark usage, and `BlueOak-1.0.0` / `caniuse-lite` (`CC-BY-4.0`) remains pending.
    3. **`[NOT VERIFIED]` Host-Restricted Runtimes & GitHub Public Settings**: Docker daemon (`/var/run/docker.sock` / desktop socket absent), native Windows 10/11, physical Android Termux, external NAS/cloud/Discord/SMTP credentials, and live `github.com` security/branch-protection settings require human execution.
- **Audit Target & Policy**: Current working tree on `dev` (`HEAD 636241d`, `2026-11-28`), verified read-only without any unauthorized Git mutations, GitHub changes, or modifications to application code, scripts, `.env*`, dependencies, or live runtime data. No real secret values are printed in this report.

---

## 2. Detailed Audit Verdicts (Sections 3.1–3.7)

### 3.1 Functionality & Compatibility

| Sub-Item | Verdict | Verified Evidence & Basis |
|---|---|---|
| Core features implemented | **PASS** | `47` routers (`54` mounts / `456` decorated endpoints + `/api/health`), `43` ORM models (`backend/models.py`), `16` server types, Passkeys/WebAuthn + OIDC/OAuth2 SSO login, Hangar/SpigotMC catalogs + Datapacks UI, UPnP/NAT-PMP/PCP + `playit.gg`/`cloudflared`/`frpc` tunnels, shared `/api/events/ws` bus, `10` backup adapters, `4` import flows, Cron scheduler v2, alerts/incidents, PDF reports, Discord/SMTP, RBAC, SFTP, updater/rollback verified. |
| Partial / unimplemented clear | **PASS** | All `6` previously deferred features (`Passkeys/WebAuthn`, `User Login OIDC/OAuth2 SSO`, `UPnP/NAT-PMP & Tunnels`, `Hangar/SpigotMC`, `Datapacks UI`, and shared non-console `WS /api/events/ws`) are now implemented and documented; platform limits (HTTPS/`localhost` for WebAuthn, non-CGNAT router for UPnP) and unenforced `IMPORT_MAX_SESSIONS` / `IMPORT_UPLOAD_RATE_LIMIT_BYTES` & `AppSetting` telemetry retention are disclosed accurately. |
| No regression in existing features | **PASS** | `pytest` (`717 passed, 3 skipped`), Vitest (`10 files / 26 tests passed`), Playwright (`4 passed`), and Next.js production build exit `0` after all changes. |
| Windows / Ubuntu / Termux compatibility | **WARN / NOT VERIFIED** | Ubuntu `PASS` (`pyproject.toml` `py311`, `setup-ubuntu.sh`, `platform_utils` tests pass); Docker `config --quiet` `PASS` (`docker info` unreachable `NOT VERIFIED`); Windows 10/11 & Android Termux native hardware execution `NOT VERIFIED`; host Anaconda Python `3.15` lacks `_lzma` causing `3` `py7zr`/XZ import skips (`WARN`). |
| Minecraft server build & process control | **PASS** | Server creation/lifecycle/upgrade/console/properties tests pass in `pytest`; EULA/JVM/stdio isolation (`logs/instances/`) verified in source. *(Windows/Termux live child-process runs remain `[Unverified]`.)* |
| API / DB / WebSocket consistency | **PASS** | `test_console_websocket.py`, `test_events_websocket.py`, async SQLite WAL `_run_migrations` (`43` models), single-use `30s` console & event WS tickets, HTTP polling fallback, and `same-origin` `/api/*` proxy behavior verified. |
| Backup / restore / import / update / rollback | **PASS** | `LocalStorageAdapter`, `STENC1` AES-256-GCM + Argon2id, `BackupProfile`, `4` import flows, `.sha256` mandatory update check (`400`), `PROTECTED_REL_*` (including `data/tunnels/`), and CLI rollback verified in source and `pytest`. *(Live external cloud/NAS targets `NOT VERIFIED`.)* |
| PWA / UI / i18n operation | **PASS** | `next build` bundles `@serwist/next` `sw.js` + `27` static + `10` dynamic App Router paths; Playwright verifies auth routing, Passkey button, `/api/events/ws`, `/admin/network`, Hangar/SpigotMC + Datapacks tab, `AboutAppModal`, password gate & mobile/desktop overflow `= 0`; `check_i18n.py` (`6367` keys, `1165` fallbacks, `0` missing) & `check_design.py` exit `0`. |

### 3.2 Security

| Sub-Item | Verdict | Verified Evidence & Basis |
|---|---|---|
| Authentication, authorization & RBAC | **PASS** | Argon2id (`argon2-cffi`), `joserfc` JWT, role/group/delegation escalation guards & `RoleServerScope` enforcement verified in source & `pytest`. |
| Initial administrator account | **PASS** | Random high-entropy bootstrap password written with `0600` perms to `data/initial_admin_password.txt` (zero hardcoded `admin/admin`). |
| Initial password change & setup | **PASS** | `must_change_password` gate enforced across REST, WebSocket, and SFTP until `/security` update unlinks bootstrap file (verified in `pytest` & Playwright). |
| Sessions & tokens | **PASS** | `HttpOnly; SameSite=Lax` `st_access_token`, CSRF double-submit `X-CSRF-Token`, single-use `mfa_pending` cache, `X-Reauth-Token`, `UserSession` revocation verified. |
| Path traversal | **PASS** | `resolve_within` confinement across file manager, logs, backups (`BACKUP_DIR` + `BACKUP_ALLOWED_LOCAL_ROOTS`), `files.py` `global` admin restriction verified. |
| Archive extraction | **PASS** | Pre-extraction inspection, ZipSlip `..`/drive checks, `200000` entry / `100x` ratio / byte limits (`2 GiB` updater, `IMPORT_MAX_EXTRACT_BYTES`) verified. |
| Symlinks | **PASS** | `ensure_no_symlink_ancestors` and unpackers reject symlinks/hardlinks cleanly across ZIP/TAR/7z/RAR/Bedrock/Import (`test_security_containment_and_ssrf.py`, `test_security_defects_regression.py`). |
| SSRF | **PASS** | Loopback/metadata/CGNAT unconditionally blocked on remote backups + `BACKUP_ALLOW_PRIVATE_NETWORK=false` default; `mod_download_guard.py` enforces HTTPS + trusted CDNs + fail-closed DNS. *(Live remote NAS/cloud endpoints `NOT VERIFIED`.)* |
| Command execution | **PASS** | `FORBIDDEN_JVM_ARG_PREFIXES`, `@argfile` rejection, admin-only protected launch files, `executable_allowlist.default.json`, zero raw shell user expansion verified. |
| WebSocket authentication | **PASS** | Single-use `30s` ticket, `Origin` check, rejects raw/revoked/`mfa_pending` JWTs, enforces `must_change_password` & `server.console.read`/`write` (`test_console_websocket.py`). |
| SFTP & file operations | **PASS** | `SFTP_ENABLED=false`, `127.0.0.1` bind, `0600` Ed25519 key (`data/sftp_host_key`), `LoginLockout`, `mfa_policy`, `build_sftp_server_scopes` verified. |
| CORS & HTTPS | **PASS** | Rejects wildcard `CORS_ORIGINS=*` in production (`APP_DEBUG=false`), proxy/trusted hosts, Next.js CSP/`no-store`/nosniff/`DENY` + FastAPI conditional HSTS. |
| Secrets / PII in logs | **PASS** | Zero raw `print()` / unmasked tokens verified by `regex` masking (`***MASKED***`), URL userinfo redaction, `logs/instances/` separation, `DEBUG` file gating. |
| Env vars & config files | **WARN** | `check_config.py` passes & `.env` has `0600` perms; however `docker-compose.yml` `env_file` `.env` placeholder `SECRET_KEY` overrides `data/.env` auto-generation if copied blindly, and `IMPORT_MAX_SESSIONS` / `IMPORT_UPLOAD_RATE_LIMIT_BYTES` are un-enforced (`WARN`, documented). |
| Temp files & uploads | **PASS** | Chunked upload streaming & safe temp cleanup in `import_upload_service`; local temp caches cleaned in Step 2 (`FINAL_CLEANUP_REPORT.md`). |
| Python & Node dependency CVEs | **PASS** | `pip-audit` (`requirements.txt` & `requirements-termux.txt`: **0 vulnerabilities**) and `npm audit --audit-level=high` (**0 high/critical vulnerabilities**; `1` low dev-dependency advisory in `minimatch`). |
| Secrets in Git history | **FAIL** | Re-scan of all `250` commits in `dev` confirms historical OpenSSH key blobs (`6d188ecb` `backend/data/sftp_host_key`, deleted `f5244af`; `cbf55f01` `data/sftp_host_key`, deleted `2752cba`, SHA-256 distinct from live `data/sftp_host_key`) + `.venv/` (`6,842` files) + Mojang JSONs (`e2a7ea6b`). **Working tree clean (`0` real keys), but public release BLOCKED until clean orphan `main` reset.** |

### 3.3 Licensing & Copyright

| Sub-Item | Verdict | Verified Evidence & Basis |
|---|---|---|
| `GPL-3.0-or-later` notice | **PASS** | Verified in `LICENSE`, `NOTICE`, `data/app-info.json`, `frontend/package.json`, `pyproject.toml`, `README*`, and `check_spdx.py` (`814` files). |
| Python & Node dependencies | **PASS** | Evaluated by `frontend/scripts/validate-licenses.js` across `713` entries with `0` errors and `0` warnings. |
| LGPL / Apache / MPL / BSD terms | **PASS / WARN** | Apache-2.0 notices preserved in root `NOTICE` and full texts stored in `data/license/*.json`; `BlueOak-1.0.0` (13 pkgs) & `caniuse-lite` (`CC-BY-4.0`) flagged in `R-LEG-03` for human legal confirmation (`WARN`). |
| `NOTICE` & copyright notices | **PASS** | Root `NOTICE` includes GPL header, Mojang unofficial disclaimer, Nunito SIL OFL 1.1, and Apache-2.0 attributions; `check_app_info_sync.py` verifies `© 2026 SectorSky`. |
| UI license display | **PASS** | Playwright E2E verifies `AboutAppModal` displays `SectorSky`, `GPL-3.0-or-later`, Mojang disclaimer, and loads Frontend & Backend OSS tabs with `0` console errors. |
| License inventory generation & validation | **PASS** | `data/license/{node,python}-licenses.json` & `validation-report.json` validated cleanly (`713` packages, `0` errors, `0` warnings; `validateNodeLockfileSync` & `validatePythonRequirementsSync` pass). |
| Third-party assets (images/icons/fonts) | **WARN / NOT VERIFIED** | Google Font `Nunito` (`OFL-1.1`) documented in `NOTICE`; `41` SVG/PNG icons in `frontend/public/images/` and `5` screenshots verified present; SVG third-party label trademarks (`XBOX`, `NEO`, `PURPUR`) awaiting human Gate 1 check (`R-LEG-03`). |
| Minecraft / language files redistribution | **PASS / NOT VERIFIED** | Legacy Mojang JSONs `en_us.json` / `ja_jp.json` absent from working tree and excluded from ZIP; runtime `vanilla_downloader.py` Mojang acquisition/streaming & `vanilla_lang.py` `185` fallback entries pending human legal sign-off (`R-LEG-02`, `R-LEG-03`). |
| Rights of files inside distribution ZIP | **PASS** | `SectorTail-v0.0.1.zip` (`774` files) contains only GPLv3+ SectorTail sources/docs plus `LICENSE`, `NOTICE`, `data/license/*.json`, excluding Mojang JSONs and dev tests. |

### 3.4 QA & CI/CD

| Check / Area | Verdict | Observed Fresh Execution Output (`2026-11-28`) |
|---|---|---|
| Python tests (`pytest`, API/DB/Security/Update) | **PASS / WARN** | `.venv/bin/python -m pytest -W default backend/tests`: **`717 passed, 3 skipped, 99 warnings`** in `79.69s`. Exact skips: `test_import_execution.py` (host Python 3.15 lacks `_lzma`). Covers API, DB, Passkeys/SSO, Hangar/SpigotMC, Datapacks, UPnP/Tunnels, Console/Events WebSockets, security regressions, update/rollback, mocked OS checks. |
| Frontend lint (`eslint`) | **PASS** | `(cd frontend && npm run lint)`: Exit `0`. *(Note: `eslint.config.mjs` relaxes select React/TS rules.)* |
| TypeScript typecheck (`tsc`) | **PASS** | `(cd frontend && npx tsc --noEmit)`: Exit `0`. |
| Production build (`next build`) | **PASS** | `(cd frontend && npm run build)`: Compiled webpack + TS (`8.3s` + `3.8s`), bundled `sw.js`, prerendered/built `37` App Router pages cleanly, Exit `0`. |
| Design lint (`check_design.py`) | **PASS** | Exit `0` (`All components strictly adhere to SectorTail design tokens`). |
| Comments & custom static checks | **PASS** | `ruff check backend scripts` (`All checks passed!`), `check_comments.py --strict` (`792` files), `check_spdx.py` (`814` files), `check_config.py`, `check_app_info_sync.py`: ALL Exit `0`. |
| i18n keys & placeholder parity (`check_i18n.py`) | **PASS** | `en_US=6367 keys, ja_JP=6367 keys, fallbacks=1165 paired keys, 0 missing static code references` (Exit `0`). |
| Dependency CVEs (`pip-audit`, `npm audit`) | **PASS** | `pip-audit` (`requirements.txt` & `requirements-termux.txt`): `No known vulnerabilities found`; `npm audit --audit-level=high`: `0` high/critical vulnerabilities (`1` low dev advisory in `minimatch`). |
| Browser E2E (`playwright`) | **PASS** | `(cd frontend && npm run test:e2e)`: **`4 passed (18.2s)`** (unauthenticated redirect + Passkey button, `AboutAppModal` OSS check, bootstrap password forced change + `/api/events/ws` + `/security` + `/admin/security` + `/admin/network` + Hangar/SpigotMC + Datapacks tab + desktop/mobile overflow). |
| OS-specific runtime verification | **NOT VERIFIED** | Ubuntu `PASS` locally. Docker daemon (`connect: no such file or directory`), native Windows 10/11 (`setup-windows.ps1`), and Android Termux (`setup-termux.sh`) runtime execution: **`NOT VERIFIED`**. |
| CI/CD workflows (`.github/workflows/*`) | **PASS / NOT VERIFIED** | `ci.yml`, `lint.yml`, `design-lint.yml`, `release.yml`, and `.github/dependabot.yml` inspected and valid on disk; live GitHub Actions execution after push is **`NOT VERIFIED`**. |

### 3.5 Version & Distribution Artifacts

| Sub-Item | Verdict | Verified Evidence & Basis |
|---|---|---|
| `data/app-info.json` | **PASS** | Exists; `name="SectorTail"`, `version="0.0.1"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `year=2026`. |
| `frontend/package.json` & `pyproject.toml` | **PASS** | Both exist and match `version = "0.0.1"`. |
| Version sync script (`sync-app-info.js`, `check_app_info_sync.py`) | **PASS / WARN** | Both exit `0` across all `10` synced targets (`WARN`: CLI summary prints `"All 9 target files"` for 10 checked targets when `package-lock.json` is present). |
| README & documentation version labels | **PASS** | `README.{md,ja.md}`, `CHANGELOG.{md,ja.md}`, `SECURITY.{md,ja.md}`, `docs/{en,ja}/*`, and `docs/release/v0.0.1/*` consistently cite `0.0.1`. |
| Release procedure (`release.yml`, `updating-and-rollback.md`) | **PASS** | Verified workflow steps and documented manual/container update procedures match implementation. |
| Release archive contents (`SectorTail-v0.0.1.zip`) | **PASS** | `/tmp` dry-run produced `SectorTail-v0.0.1.zip` (`3,946,345` bytes, `820` files, root `SectorTail-v0.0.1/`), containing all `REQUIRED_ARCHIVE_FILES` + `README.ja.md`. |
| Unwanted files / secrets exclusion | **PASS** | Confirmed **0** leaked `.env`, DB, `sftp_host_key`, `data/tunnels/`, `servers/`, `backups/`, `.venv`, `tests/`, `e2e/`, `docs/release/`, `docs/assets/screenshots/`, `AGENTS*.md`, `DESIGN*.md`, `sw*.js*`, or Mojang files inside ZIP. |
| SHA-256 checksums | **PASS** | `SectorTail-v0.0.1.zip.sha256` (`66a81d3cbaf3ae748ba65053690c894d5d53fdc915ac583a55b968bccb422783`) and `SHA256SUMS.txt` generated & verified (`sha256sum -c` OK). |
| CycloneDX 1.6 SBOMs | **PASS / WARN** | Generated valid CycloneDX 1.6 JSON SBOMs (`node.sbom.cdx.json`: `690` components; `python.sbom.cdx.json`: `131` `.venv` components / `python.reqs.sbom.cdx.json`: `31` `requirements.txt` components) passing `sha256sum -c`. *(`WARN`: `cyclonedx-npm` printed `ELSPROBLEMS` on local `node_modules` `ajv`/`@napi-rs/wasm-runtime`, bypassed cleanly by `--ignore-npm-errors`.)* |
| Update & rollback alignment | **PASS** | `update_archive.py`, `rollback.sh`/`rollback.bat`, `PROTECTED_REL_*`, and `is_custom_lang_file` verified against updater/rollback tests & docs. |

### 3.6 Documentation

| Sub-Item | Verdict | Verified Evidence & Basis |
|---|---|---|
| `README.md` -> EN human docs | **PASS** | Reaches all `docs/en/*`, governance files, `FINAL_DOCUMENTATION_INDEX.md`, and `FINAL_RELEASE_AUDIT.md`. |
| `README.ja.md` -> JA human docs | **PASS** | Reaches all `docs/ja/*`, governance files, `FINAL_DOCUMENTATION_INDEX.ja.md`, and `FINAL_RELEASE_AUDIT.ja.md`. |
| `AGENTS.md` / `AGENTS.ja.md` reachability | **PASS** | Both reach `backend/` & `frontend/` sub-guides, all 13 engineering domains, `glossary.{md,ja.md}`, and release audit indexes. |
| Bilingual EN/JA correspondence | **PASS** | `check_docs_sync.py --strict --require-full-tree` verifies **`39` bilingual pairs (`78` files) with `0` issues**. |
| Alignment with current source & zero stale refs | **PASS** | Cross-audited and reconciled against source in `DOCUMENTATION_FINAL_AUDIT.{md,ja.md}`; legacy broken refs replaced with inline code spans. |
| Zero broken links / anchors | **PASS** | Automated scan of all **`77` formal Markdown files** reports **`BROKEN_LINKS=0`, `BROKEN_ANCHORS=0`**. |
| Model / vendor / IDE agnostic & human readability | **PASS** | `0` AI vendor/IDE hits across all 6 `AGENTS*.md` files; structured 15-section README verified in `README_IMPROVEMENT_REPORT.{md,ja.md}`. |

### 3.7 GitHub Public Readiness

| Sub-Item | Verdict | Verified Evidence & Basis |
|---|---|---|
| Local governance & community files (`README*`, logos/images/links, `SECURITY`, `CODE_OF_CONDUCT`, `CONTRIBUTING`, Issue Templates, `CHANGELOG`, `GitHub Actions` YAML) | **PASS** | All files exist on disk, pass local syntax/link/SSOT checks, and `.github/ISSUE_TEMPLATE/config.yml` + `bug_report.yml` use full `https://github.com/sectorsky/SectorTail/...` URLs. |
| Remote GitHub rendering (README, images, links, release notes, logged-out incognito page) | **NOT VERIFIED** | Prohibited from pushing/publishing until user approval. Verify post-push in an unauthenticated incognito browser window. |
| GitHub repo settings (`Secret scanning`, `Push protection`, `Dependabot` live alerts, `Private vulnerability reporting`, branch protection on `main`) | **NOT VERIFIED** | Cannot query GitHub web settings from local offline audit; user must enable & confirm in Repository **Settings** before or immediately upon making the repo public. |

---

## 3. Fresh Verification & QA Evidence (Executed `2026-12-06`)

| Verification Command | Result Summary |
|---|---|
| `ruff check backend scripts` | `All checks passed!` (Exit `0`) |
| `.venv/bin/python -m pytest -W default backend/tests` | **`717 passed, 3 skipped, 99 warnings`** in `79.69s` (skips due to missing `_lzma` in host Python 3.15) |
| `(cd frontend && npx tsc --noEmit && npm run lint && npm run test:unit)` | `tsc` Exit `0`, `eslint src` Exit `0`, Vitest `10 files / 26 tests passed` (`2.31s`) |
| `(cd frontend && npm run build && npm run test:e2e)` | `next build` Exit `0` (webpack + Serwist `sw.js` + `27` static + `10` dynamic pages), Playwright **`4 passed (18.2s)`** |
| `.venv/bin/pip-audit -r backend/requirements{,-termux}.txt` & `(cd frontend && npm audit --audit-level=high)` | **0** Python CVEs (`requirements.txt` & `requirements-termux.txt`), **0** high/critical Node CVEs (`1` low `minimatch`) |
| `(cd frontend && node scripts/validate-licenses.js)` | `713 packages, 0 errors, 0 warnings` |
| All 7 static compliance scripts (`check_*`) | ALL Exit `0` (`docs_sync`: **39 pairs, 0 issues**; `comments`: `792` files; `spdx`: `814` files; `i18n`: `6367/6367`, `1165` fallbacks) |
| Release ZIP dry-run + `docker compose config --quiet` | `SectorTail-v0.0.1.zip` (`820` files, `3,946,345` B, `0` leaks including `data/tunnels/`), `docker compose config` Exit `0` |

---

## 4. Residual Issues & Unverified Items

1. **`[BLOCKER / FAIL]` Legacy Git History (`dev` `.git` `110 MiB`)**: Contains `B-02` historical SFTP private keys (`6d188ecb`, `cbf55f01`), `.venv/` (`6,842` files), and Mojang JSONs (`e2a7ea6b`). Resolved only by human-executed orphan `main` commit before public release.
2. **`[WARN / Human Legal]` `R-LEG-02` & `R-LEG-03`**: Pending maintainer legal confirmation on runtime Mojang `client.jar`/texture streaming, `vanilla_lang.py` (`185` fallback items), `server_properties_fields` provenance, SVG product labels, and `BlueOak-1.0.0` / `caniuse-lite` (`CC-BY-4.0`).
3. **`[WARN]` Minor Deferred Code/Env Observations**: Host Python lacks `_lzma` (`3` skipped tests); Docker `.env` copy placeholder `SECRET_KEY` overrides `data/.env` keygen; `IMPORT_MAX_SESSIONS` / `IMPORT_UPLOAD_RATE_LIMIT_BYTES` validated without runtime limits; `metrics_retention` reads `AppSetting` instead of `.env` `METRICS_RETENTION_DAYS`; `check_app_info_sync.py` prints `"9 target files"` for 10 checked targets; `cyclonedx-npm` reports `ELSPROBLEMS` on local `node_modules`.
4. **`[Unverified]` Platform & External Integrations**:
   - Docker image build & live container (`/var/run/docker.sock` / desktop socket missing on host)
   - Native Windows 10/11 & physical Android Termux device smoke runs
   - Live external S3 / Google Drive / OneDrive / Dropbox / FTP(S) / SFTP / SMB / WebDAV / Discord Bot / SMTP credentials
   - Live `github.com` rendering, Actions workflows, Secret scanning, Push protection, and `v0.0.1` release upload verification

---

## 5. Mandatory Pre-Release User Operations & GitHub Verification Steps

No Git commits, tags, history rewrites, or GitHub actions were executed by the agent. Execute these steps explicitly in order once ready:

```bash
# 1. Preserve a local backup tag/branch of full development history
git branch backup/dev-pre-release-v0.0.1 dev

# 2. Verify/commit audited changes on dev if desired, then build clean orphan release branch for public main
git checkout --orphan release-main
git rm -rf --cached . 2>/dev/null || true
# Stage clean tracked files respecting .gitignore (verify `git status` excludes .env, data/*.db*, data/sftp_host_key, servers/, backups/, logs/, .venv/, node_modules/)
git add -A
git status --short
git commit -m "chore: initial public release v0.0.1"

# 3. MANDATORY 100% object re-scan of orphan main (must return 0 hits before pushing!)
git rev-list --objects --all | grep -E "sftp_host_key|\.env$|item_assets/lang/|\.venv/|node_modules/" || echo "CLEAN_HISTORY"
git branch -f main release-main
```

After verifying `CLEAN_HISTORY` and confirming Gate 1 legal review + Docker/OS smoke checks (`docker compose up -d --build`, Windows, Termux if targeted):
1. Open GitHub Repository **Settings -> Security & analysis** and enable **Secret scanning**, **Push protection**, **Dependabot alerts / security updates**, and **Private vulnerability reporting**.
2. Set `main` branch protection rules (require PR + `ci.yml` / `design-lint.yml` status checks, disable force-push) and prune obsolete remote dev branches (`Develop`, `Pre-Release`, `feature/*`).
3. Push clean `main` (`git push origin main`) and annotated tag (`git tag -a v0.0.1 -m "SectorTail v0.0.1" && git push origin v0.0.1`) so `.github/workflows/release.yml` publishes `SectorTail-v0.0.1.zip`, `.sha256`, `SHA256SUMS.txt`, and both CycloneDX SBOMs.
4. Open the repository in a **logged-out incognito browser** to confirm `README.md`, `README.ja.md`, SVG logo, all 5 screenshots, Mermaid architecture diagram, links, `SECURITY.md`, `LICENSE`, and Release asset links render cleanly.

---

## 6. Workspace Cleanup & Final Repository State Summary

Temporary build caches and empty legacy directories (`backend/java_runtimes/`, `backend/servers/`, `frontend/tsconfig.tsbuildinfo`, `.pytest_cache/`, `.ruff_cache/`, `frontend/test-results/`, and `/tmp/st_*` temp outputs) were safely removed while preserving 100% of source code, tests, formal docs (`38` pairs), and `0600` live runtime data. Full details live in [FINAL_CLEANUP_REPORT.md](FINAL_CLEANUP_REPORT.md).
