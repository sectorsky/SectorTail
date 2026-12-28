# SectorTail Engineering & AI Agent Guide (`AGENTS.md`)

> **Language / 言語**: **English** | [日本語 (AGENTS.ja.md)](AGENTS.ja.md)

This document is the primary repository-wide specification for contributors and AI coding assistants working on **SectorTail**. It is completely model-agnostic and editor-agnostic.

**Precedence**: Root `AGENTS.md` and `AGENTS.ja.md` take precedence over subdirectory guides ([backend/AGENTS.md](backend/AGENTS.md), [frontend/AGENTS.md](frontend/AGENTS.md)) if any rule appears to conflict.

---

## 1. First-Read Order, Reference Map & 13 Knowledge Areas

### Mandatory First-Read Order
1. Read this root guide (`AGENTS.md` / [`AGENTS.ja.md`](AGENTS.ja.md)) first.
2. Read the subdirectory guide matching your work: [`backend/AGENTS.md`](backend/AGENTS.md) or [`frontend/AGENTS.md`](frontend/AGENTS.md).
3. Read target source files, existing tests, and the task-specific reference below (plus the [Documentation Index](docs/en/index.md)) before planning or editing.
4. Consult [`docs/en/glossary.md`](docs/en/glossary.md) ([日本語](docs/ja/glossary.md)) whenever adding terms, routes, `.env` keys, or UI copy.

### Task-to-Reference Quick Map

| Task Type | Authoritative Docs to Read | Required Verification |
|---|---|---|
| **UI, Layout & Styling** | [`DESIGN.md`](DESIGN.md), [`frontend/AGENTS.md`](frontend/AGENTS.md), [`globals.css`](frontend/src/app/globals.css) | `check_design.py`, `tsc`, `eslint`, `vitest`, `next build` |
| **Backend API, DB, Auth & SFTP** | [`backend/AGENTS.md`](backend/AGENTS.md), [`api-and-websocket.md`](docs/en/api-and-websocket.md), [`database.md`](docs/en/database.md), [`security-model.md`](docs/en/security-model.md) | `ruff`, `pytest`, `check_config.py` |
| **Backup, Import, Scheduler & Monitoring, Update** | [`import-and-backup.md`](docs/en/import-and-backup.md), [`automation-and-monitoring.md`](docs/en/automation-and-monitoring.md), [`updating-and-rollback.md`](docs/en/updating-and-rollback.md) | `pytest`, `check_config.py` |
| **UI Strings & Lang Packs** | [`Development Guide — i18n`](docs/en/development.md#internationalization-i18n), [`data/lang/en_US.json`](data/lang/en_US.json) | `check_i18n.py` |
| **Docs & Governance** | [`Documentation Index`](docs/en/index.md), [`check_docs_sync.py`](scripts/check_docs_sync.py) | `check_docs_sync.py --strict --require-full-tree` |
| **Dependencies, Version & Release** | [`data/app-info.json`](data/app-info.json), [`Release Guide`](docs/en/release-guide.md), [`testing-and-licensing.md`](docs/en/testing-and-licensing.md), [`FINAL_RELEASE_AUDIT.md`](docs/release/v0.0.15/FINAL_RELEASE_AUDIT.md), [`NOTICE`](NOTICE) | `sync-app-info.js`, `check_app_info_sync.py`, `validate-licenses.js` |

### Domain Map (13 Required Knowledge Areas)

| # | Area | Authoritative Documentation |
|---|---|---|
| 1 | **Project Purpose & Structure** | [README.md](README.md), [Architecture Guide](docs/en/architecture.md) |
| 2 | **Mandatory Rules & Prohibitions** | Sections 2–4 below, [`.env.example`](.env.example) |
| 3 | **Architecture** | [Architecture Guide](docs/en/architecture.md) |
| 4 | **Functional Specifications** | [User Guide](docs/en/user-guide.md), [Import & Backup](docs/en/import-and-backup.md), [Automation & Monitoring](docs/en/automation-and-monitoring.md) |
| 5 | **API & Database** | [API & WebSocket](docs/en/api-and-websocket.md), [Database Schema](docs/en/database.md) |
| 6 | **Development Environment** | [Development Guide](docs/en/development.md) |
| 7 | **Testing & Quality Gates** | [Testing & Licensing](docs/en/testing-and-licensing.md) |
| 8 | **Security Rules** | [Security Model](docs/en/security-model.md), [SECURITY.md](SECURITY.md) |
| 9 | **Internationalization (i18n)** | [Development Guide — Internationalization](docs/en/development.md#internationalization-i18n) |
| 10 | **UI & Design Tokens** | [DESIGN.md](DESIGN.md), [docs/design-tokens.json](docs/design-tokens.json), [Globals CSS](frontend/src/app/globals.css) |
| 11 | **Licensing & SPDX Attribution** | [Testing & Licensing](docs/en/testing-and-licensing.md), [LICENSE](LICENSE), [NOTICE](NOTICE) |
| 12 | **Bilingual Doc Sync** | [Documentation Index](docs/en/index.md), [check_docs_sync.py](scripts/check_docs_sync.py) |
| 13 | **Release & Update Whitelist** | [Release Guide](docs/en/release-guide.md), [Updating & Rollback](docs/en/updating-and-rollback.md), [update_archive.py](backend/services/update_archive.py) |

---

## 2. Core Non-Negotiable Engineering Rules

1. **Single Source of Truth (`data/app-info.json`)**:
   - Application name, version (`0.0.15`), copyright, and license metadata are defined solely in [data/app-info.json](data/app-info.json).
   - Never hand-edit version strings in `frontend/package.json` or `frontend/src/lib/appInfo.generated.json`. Whenever updating `data/app-info.json`, run `node frontend/scripts/sync-app-info.js` and verify with `python3 scripts/check_app_info_sync.py`.
2. **UI Design Guidelines Compliance (`DESIGN.md`)**:
   - Read [DESIGN.md](DESIGN.md) and [frontend/src/app/globals.css](frontend/src/app/globals.css) before changing any UI code.
   - Never hardcode raw HEX/color classes (use `@theme` tokens such as `bg-pastel-blue` / `dark:bg-dream-surface` / `text-dream-neon-pink`, or `.card-puffy` / `.btn-puffy*`; external Minecraft/Discord brand colors require explicit comment justification per [check_design.py](scripts/check_design.py)).
   - Never introduce flat elements (`rounded-xl`+ and subtle shadow/gradient required), always provide `dark:` variants, indicate disabled states via `opacity` reduction rather than flat gray fills, use `LoadingSpinner` / `.loading-dot`, and keep components at or under 300 lines by extracting hooks/subcomponents (`check_design.py` enforces this; existing files in its `OVERSIZED_COMPONENT_BASELINE` must not grow).
   - Updating `globals.css` tokens requires updating `DESIGN.md`, `DESIGN.ja.md`, and `docs/design-tokens.json` in the same change.
3. **Strict Bilingual i18n Parity**:
   - Never hardcode user-facing UI strings; add matching keys to both `data/lang/en_US.json` and `data/lang/ja_JP.json`, use `t('key')`, return `i18n:` keys from backend errors where translated, and verify with `python3 scripts/check_i18n.py`.
   - Protect user-added custom `data/lang/*.json` files (`is_custom_lang_file` in `backend/services/update_archive.py`).
4. **Security & Isolation**:
   - Backend uses Pydantic v2, `joserfc` (JWT), and `argon2-cffi` (Argon2id). Never use `python-jose` or `passlib`.
   - Enforce path confinement (`resolve_within`), archive entry/symlink/decompression guards, SSRF IP/host checks, CSRF (`X-CSRF-Token`) + `HttpOnly` cookies, `X-Reauth-Token` for high-risk actions, and zero secret logging.
   - Never log raw `print()` in backend or `console.*` in frontend outside `@/lib/logger`; never forward Minecraft server stdout/stderr into system loggers (keep separated under `logs/instances/<server_id>.log`).
   - Classify every `.env` setting in [setting_registry.py](backend/core/setting_registry.py) as changeable in the app or `.env` only with a reason, and verify with `python3 scripts/check_config.py`. Keep a setting in `.env` when a wrong value could stop startup, lock users out, weaken a security boundary, or redirect updates; mark secrets and settings that widen exposure `protected=True`. The app never rewrites `.env`.
5. **Bilingual Source Comments, SPDX Headers & Clean Codebase**:
   - New or modified source/script files require the `Copyright (C) 2026 SectorSky` and `SPDX-License-Identifier: GPL-3.0-or-later` header (`python3 scripts/check_spdx.py`).
   - Write docstrings and non-obvious inline comments in both `EN:` and `JA:`, explaining **why** rather than syntax restatement. Never leave work-phase numbers, pre-release changelog phrasing, or commented-out dead code (`python3 scripts/check_comments.py --strict`).
6. **Cross-Platform & Update Whitelist Protection**:
   - Preserve runtime compatibility across **Ubuntu / Linux**, **Windows 10/11**, **Docker**, and **Android Termux (Experimental)**. Read ports and runtime paths from `.env` / `backend/core/config.py`.
   - Never add `servers/`, `backups/`, `data/java/`, `data/tunnels/`, `java_runtimes/`, `.env`, `.venv/`, or `node_modules/` to release/update archive sync paths (`APP_CODE_TARGETS` / `CLEAN_SYNC_DIRS`), and preserve `RELEASE_EXCLUDED_REL_*` / `PROTECTED_REL_*` definitions in [update_archive.py](backend/services/update_archive.py).
7. **Synchronized Bilingual Documentation**:
   - Modifying any paired English document requires updating its Japanese counterpart (`*.ja.md` or `docs/ja/*.md`) with matching structure in the same change set (`python3 scripts/check_docs_sync.py --strict --require-full-tree`).
8. **Existing-Feature & Compatibility Preservation**:
   - Read existing tests and cross-OS entrypoints before modifying code; never regress the 16 server types, RBAC/`must_change_password` gates, idempotent `_run_migrations`, or documented API and CLI contracts without explicit instruction.
9. **Third-Party Licenses & Mojang Asset Isolation**:
   - Never bundle proprietary Mojang assets (`client.jar`, vanilla `en_us.json`/`ja_jp.json`) in Git or release archives. For any Python or Node dependency change, verify `GPL-3.0-or-later` compatibility, update `data/license/{node,python}-licenses.json` / `NOTICE`, and run `node frontend/scripts/validate-licenses.js`.
10. **CI Matrix & Clean-Room Parity**:
    - Every change must pass on clean checkouts (no pre-existing `.env`, `./data/`, or `./servers/` asset caches) across **Ubuntu** & **Windows**, Python **3.11 / 3.12 / 3.13** (including Python `3.12` used by `release.yml`), Node.js **20.18 / 22** (`20.9+` is only the installer floor), and Docker **`node:22-bookworm-slim`**.
    - Preserve Python 3.11 stdlib compatibility (guard Python 3.12+ arguments such as `shutil.rmtree(..., onexc=...)` behind `sys.version_info >= (3, 12)` with `onerror=`), specify `encoding="utf-8"` on all Python text file I/O (`open`, `.read_text`, `.write_text`), reconfigure `sys.stdout`/`sys.stderr` to UTF-8 in CLI scripts, initialize SQLite schemas lazily before querying and close `sqlite3` handles via `contextlib.closing`, open/close `ZipFile` handles per read on Windows (`os.name == "nt"`) to avoid `[WinError 32]` locks, use `SO_EXCLUSIVEADDRUSE` + loopback probing for Windows port checks while separating TCP connect failures from post-connect I/O timeouts, normalize CRLF/CR when hashing dependency manifests before/after updates, resolve `database.AsyncSessionLocal` dynamically in background services, pass active request `db` sessions to `get_app_setting*` helpers, use ORM `update(Model)` / `delete(Model)` instead of Core `Table.update()` / `Table.delete()` on shared `expire_on_commit=False` sessions, and pass `str(exc)` (not raw `exc`) in non-`exc_info` `logger.*` calls.
    - Keep `frontend/package.json` (`overrides`) and `frontend/package-lock.json` (`lockfileVersion: 3`) compatible with Node.js `20.18` / `22` (`engines`, `npm ci`, `npm audit --audit-level=high`) with minimal lockfile diffs (avoiding unintended newer-npm `inBundle` churn or `22.13+`-only transitive upgrades) and synchronized `data/license/node-licenses.json` (`validate-licenses.js` with zero errors/warnings). Isolate Windows CI `npm ci` runs from shared `actions/setup-node` `cache: 'npm'` via per-attempt `RUNNER_TEMP` `--cache`, `--maxsockets=4`, and clean `node_modules` retries rather than falling back to `npm install` or `--force`.
    - Run all quality gates in Section 4 after your final edit, revert any incidental tool-generated working tree changes (`frontend/next-env.d.ts`, untouched `data/license/python-licenses.json`, timestamp-only `data/license/validation-report.json`), and verify `git status -s` before committing or pushing.

---

## 3. Standard Agent Verification & Reporting Protocols

### Pre-Work Verification Checklist

Before writing code or documentation:
1. Read the relevant target files and tests directly to establish exact existing symbols, signatures, routes, and OS behaviors.
2. Confirm whether directory-specific rules apply ([backend/AGENTS.md](backend/AGENTS.md), [frontend/AGENTS.md](frontend/AGENTS.md)) and resolve conflicts in favor of this root file.
3. Identify every downstream sync artifact required by your change (`data/app-info.json` -> `sync-app-info.js`, `globals.css` -> `DESIGN.{md,ja.md}` + `docs/design-tokens.json`, dependencies -> `data/license/*.json`, docs -> EN/JA counterparts), using the map below.

### Change-Driven Update Map

These facts go stale whenever their source changes. Update every listed place in the same change set; the listed check fails when one is missed.

| Source Change | Must Be Updated Together | Enforced By |
|---|---|---|
| **Version bump** (`data/app-info.json`) | Everything in [Release Guide](docs/en/release-guide.md) Section 2, including version strings and latest-release links in `README`, `AGENTS`, `docs/{en,ja}/{index,configuration,user-guide,updating-and-rollback}.md`, and `bug_report.yml` | `check_app_info_sync.py` |
| **ORM models, routers/mounts, pages, hooks, image assets, guides, mandatory archive files, licensed packages** | Counts in `README`, `backend/AGENTS`, `DESIGN` Section 8, and `docs/{en,ja}/{architecture,api-and-websocket,database,index,release-guide,testing-and-licensing}.md` | `check_docs_sync.py --require-full-tree` (`scripts/doc_facts.py`) |
| **CI matrix, Docker base images, supported Node.js/Python** | `pyproject.toml` classifiers, NodeSource version in `setup-ubuntu.sh` and `install-ubuntu-service.sh`, rule 10 above, `README` requirements, `getting-started.md` Section 1, `development.md` Section 6, `testing-and-licensing.md` Section 2 | `check_docs_sync.py --require-full-tree` |
| **`.env` settings added, renamed, or removed** | `backend/core/config.py`, `.env.example`, `backend/core/setting_registry.py`, and `docs/{en,ja}/configuration.md`; for settings changeable in the app, also the label, input, and search entry. Steps: [Development Guide](docs/en/development.md#adding-an-env-setting) | `check_config.py` (including labels in both languages and the names and ranges in the configuration tables); `runtimeSettings.test.tsx` for search entries, inputs, and units |
| **`pip-audit` exemption** (`--ignore-vuln` in `ci.yml`) | Every documented `pip-audit` command. Remove the flag everywhere once a patched release exists | `check_docs_sync.py --require-full-tree` |
| **Any paired document** | Its row and `Last Sync Verified` date in both `docs/{en,ja}/index.md` | Row coverage and EN/JA date equality are checked; date freshness is a manual step |

When adding a new derived number or version string to a document, register it in `scripts/doc_facts.py` or `scripts/check_app_info_sync.py` too, or omit the number.

### No-Guessing Rule

- Never fabricate file paths, API endpoints, environment variables, configuration defaults, or command results from memory.
- If a file path, schema, or behavior cannot be verified from source files or tool output, inspect it directly or ask concise clarifying questions when user policy confirmation is required.

### Unverified Item Reporting Format

Whenever a check, platform runtime, external service, or hardware environment cannot be verified directly due to missing tools, permissions, credentials, or OS access, report it explicitly using this exact structure instead of claiming a pass:

```text
[Unverified: <what could not be verified>, reason: <missing tool / permission / OS / credential>, how to verify: <exact command or manual check>]
```

### Standard Completion Report Template

Use this structure when reporting completed work:

```markdown
## Summary
- Files created / modified / deleted (exact paths)
- Concise description of verified changes

## Verification Executed
- Commands run **after the final edit** and exact observed results/counts (zero extrapolation)

## Compliance Checks
- Bilingual source & doc sync (`check_comments.py --strict`, `check_docs_sync.py --strict --require-full-tree`)
- i18n, SPDX, SSOT, Design, Config (`check_i18n.py`, `check_spdx.py`, `check_app_info_sync.py`, `check_design.py`, `check_config.py`)

## Unverified / Residual Items
- `[Unverified: ...]` entries if applicable, or `None`
```

---

## 4. Subdirectory Guides & Mandatory Quality Commands

Subdirectory AI guides cover local module details and defer to this root specification on any conflict:
- [backend/AGENTS.md](backend/AGENTS.md) ([日本語](backend/AGENTS.ja.md))
- [frontend/AGENTS.md](frontend/AGENTS.md) ([日本語](frontend/AGENTS.ja.md))

```bash
# Backend checks & tests (run from repository root)
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements.txt --progress-spinner=off
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements-termux.txt --progress-spinner=off

# Repository static compliance checks
python3 scripts/check_app_info_sync.py
python3 scripts/check_config.py
python3 scripts/check_comments.py --strict
python3 scripts/check_spdx.py
python3 scripts/check_i18n.py
python3 scripts/check_design.py
python3 scripts/check_docs_sync.py --strict --require-full-tree

# Container definition check (run from repository root)
docker compose config --quiet

# Frontend checks (run inside frontend/)
npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null
```

**Gate tiers**: Run everything above after the final edit of every change. Before pushing to `dev`/`main` or releasing, also run `docker build -t sectortail:ci-test .` and `(cd frontend && npm run test:e2e)`; run the E2E suite after navigation, auth, or startup changes as well. The full ordered sequence is in [Testing & Licensing](docs/en/testing-and-licensing.md) Section 5. Report any gate your environment cannot run as `[Unverified: ...]`.
