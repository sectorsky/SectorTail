# Developer Setup, Code Standards & i18n Guide (`docs/en/development.md`)

> **Language / 言語**: **English** | [日本語](../ja/development.md)

This guide walks developers through local environment setup, debugging workflows, SectorTail's bilingual commenting & SPDX standards, internationalization (`i18n`), and UI design rules.

---

## 1. Local Development Environment Setup

SectorTail uses a **single unified Python `.venv`** at the repository root (installed from `backend/requirements.txt`, or `backend/requirements-termux.txt` on Android Termux Experimental) alongside Node.js `20.9+` inside `frontend/` (`20.9` is the installer floor; develop against the CI-verified `20.18` or `22`).

```bash
# Ubuntu / Linux quick dev bootstrap
bash setup-ubuntu.sh
.venv/bin/python -m pip install -r backend/requirements-dev.txt
bash start-ubuntu-dev.sh
```

```bat
REM Windows quick dev bootstrap (after PowerShell setup-windows.ps1)
.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
start-windows-dev.bat
```

- Start scripts create `.env` automatically from `.env.example` using `scripts/init_env.py` without overwriting existing `.env` configurations.
- Never maintain duplicate `backend/.venv` environments; all tooling (`pytest`, `ruff`, dev scripts) runs against the repository-root `.venv`.

---

## 2. Debugging Workflows

- **Backend API Reload & Interactive Docs**: In isolated development environments only, set `APP_DEBUG=true` in `.env` to enable FastAPI `/api/docs` (Swagger UI), `/api/redoc`, `/openapi.json`, and Uvicorn auto-reload when launching `backend/main.py` directly; keep `APP_DEBUG=false` in staging/production.
- **Structured Log Inspection**: Backend debug logs appear under `logs/app/api_YYYY-MM-DD.log` when `LOG_LEVEL=DEBUG`, and browser errors logged via `@/lib/logger` aggregate into `logs/client/frontend_YYYY-MM-DD.log`.
- **Logging Rules**: Never add raw `print()` in Python or raw `console.*` in TypeScript components (use `get_logger(...)` in backend and `@/lib/logger` in frontend). Never mix Minecraft server stdout/stderr into system logs.

---

## 3. Source Code Commenting & SPDX Policy

Every tracked source and script file must preserve SectorTail's open-source licensing and bilingual maintainability standards:

- **Copyright & SPDX Header**: Include `Copyright (C) 2026 SectorSky` and `SPDX-License-Identifier: GPL-3.0-or-later` within the first 15 lines of new/modified code files (`python3 scripts/check_spdx.py`).
- **Bilingual (`EN:` / `JA:`) Documentation**:
  - Add bilingual `EN:` / `JA:` module headers, class docstrings, key function/hook JSDoc/docstrings, and non-obvious inline comments.
  - Document **why** a check, lock, fallback, or OS branch exists in clear present tense—avoid repeating obvious syntax.
- **Forbidden Patterns (Enforced at Commit / CI)**:
  - Never leave internal task/phase tracking labels, pre-release comparison prose describing past rewrites, or commented-out dead code in source files.
- Verify strictly across the codebase:

```bash
python3 scripts/check_comments.py --strict
python3 scripts/check_spdx.py
```

---

<a id="internationalization-i18n"></a>
## 4. Internationalization (i18n) Rules

SectorTail ships built-in dictionaries at [en_US.json](../../data/lang/en_US.json) and [ja_JP.json](../../data/lang/ja_JP.json), plus runtime fallbacks in [i18nFallbacks.ts](../../frontend/src/contexts/i18nFallbacks.ts):

- **No Hardcoded UI Copy**: Add identical dot-separated keys to both `data/lang/en_US.json` and `data/lang/ja_JP.json` simultaneously and reference them via `t('section.key')`.
- **Backend Translatable Errors**: Return structured `i18n:` keys (with parameter payloads where needed) so the frontend translates messages accurately for each user's selected locale (`language_preference`).
- **Custom User Language Safety**: Only `en_US.json` and `ja_JP.json` are managed built-ins (`BUILTIN_LANG_FILES`). Avoid assumptions that assume only two JSON files exist under `data/lang/`.
- **Automated Parity & Leak Gate**: Verify key symmetry, placeholder consistency, fallback parity, static/dynamic code key usage, `extractErrorMessage(..., t)` translator arguments, and localized `.last_error` rendering before finishing work:

```bash
python3 scripts/check_i18n.py
```

---

## 5. UI Design & Component Architecture Rules

- **Authoritative Spec**: Always review [DESIGN.md](../../DESIGN.md), [docs/design-tokens.json](../../docs/design-tokens.json), and [globals.css](../../frontend/src/app/globals.css) before writing UI code.
- **Rules Summary**: Never write raw HEX colors or `bg-[#...]` classes (verified by `python3 scripts/check_design.py`), always include `dark:` variants, use `.card-puffy` / `.btn-puffy*` / `LoadingSpinner` / `.loading-dot`, indicate disabled states via `opacity`, keep component files <= 300 lines by extracting custom hooks in `frontend/src/hooks/` (`check_design.py` enforces this and blocks growth of the files listed in `OVERSIZED_COMPONENT_BASELINE`), and sync `DESIGN.{md,ja.md}` + `docs/design-tokens.json` whenever changing `globals.css`.

---

## 6. Cross-Platform & Clean-CI Portability Checklist

Before committing code or documentation, verify these portability invariants so GitHub Actions (clean Ubuntu/Windows runners, Python `3.11`/`3.12`/`3.13`, Node.js `20.18`/`22`, Docker `node:22-bookworm-slim`) behaves identically to your local machine:

- **Clean-Checkout State Independence**: Never depend on pre-populated `./data/`, `./servers/`, cached Mojang JARs, `.env`, or local databases during tests; initialize SQLite tables lazily (`ensure_server_indexed` / `init_db`), keep Stage 4 item model inference accurate between 2D sprites and 3D blocks without cached vanilla packs, resolve `database.AsyncSessionLocal` dynamically in background services, and keep auxiliary notification progress updates fault-tolerant.
- **Windows UTF-8, NTFS, Socket & Python 3.11 Parity**: Guard Python 3.12+ stdlib parameters (`shutil.rmtree(..., onexc=...)`) behind `sys.version_info >= (3, 12)` (`onerror=` on 3.11), pass `encoding="utf-8"` explicitly on all text `open()` / `.read_text()` / `.write_text()` calls, reconfigure `sys.stdout` / `sys.stderr` to UTF-8 in CLI scripts, close `sqlite3` handles via `contextlib.closing(...)`, open/close `ZipFile` handles immediately per read on Windows (`os.name == "nt"`) to prevent `[WinError 32]` locks, use `SO_EXCLUSIVEADDRUSE` + loopback probing for port occupancy checks, classify TCP handshake failures separately from post-connect RCON I/O timeouts, normalize CRLF/CR when hashing dependency manifests across updates, sanitize Win32 reserved device names (`CON`, `NUL`, etc.) and `:` during archive extraction, and guard POSIX permission checks (`0o600` / `0o755`) via `if os.name != "nt":` in tests.
- **Node.js `20.18` / `22` & Minimal Lockfile Sync**: Verify `engines` compatibility across all `frontend/package.json` dependencies, `devDependencies`, and `overrides` (never pull in `22.13+`-only majors), keep `frontend/package-lock.json` diffs minimal (`lockfileVersion: 3`, without extraneous `inBundle` churn from newer `npm` CLIs), use async config factories (`await import(...)`) when loading ESM-only packages from CommonJS configuration files, validate `npm ci` + `npm audit --audit-level=high` (0 high/critical vulnerabilities) + `npm run sbom`, and synchronize `data/license/node-licenses.json` (`node scripts/validate-licenses.js` with 0 errors/warnings).
- **Windows CI npm Cache Isolation & Pre-Push Verification**: In `.github/workflows/ci.yml`, keep `actions/setup-node` `cache` disabled on Windows (`runner.os == 'Windows'`) and isolate each retry attempt with its own `RUNNER_TEMP` `--cache`, `--maxsockets=4`, and clean `robocopy` `node_modules` teardown without relaxing `npm ci` to `npm install` or `--force`. Before committing or pushing, run the full backend, frontend, container syntax, and all 7 static compliance checks (`check_comments.py --strict`, `check_docs_sync.py --strict --require-full-tree`, etc.) and verify `git status -s` contains zero leftover build edits (`frontend/next-env.d.ts`) or untracked artifacts. For cutting versioned releases to GitHub Releases, follow [Release Guide](release-guide.md).
- **Zero Pre-Release Comment Artifacts**: Write `EN:` / `JA:` comments purely in the present tense explaining rationale (`why`), with zero commented-out dead code or history/step markers:

```bash
python3 scripts/check_comments.py --strict
python3 scripts/check_docs_sync.py --strict --require-full-tree
```

---

<a id="adding-an-env-setting"></a>
## 7. Adding or Changing an `.env` Setting

Most settings that start from `.env` can also be changed in the app. [setting_registry.py](../../backend/core/setting_registry.py) decides which ones, and [runtime_settings.py](../../backend/services/runtime_settings.py) puts saved changes into effect on top of the values from `.env`.

### Choose where it can be changed

- **Changeable in the app (`APP_SETTINGS`)**: A wrong value can be corrected on the same screen, and the new value can take effect without a restart. Set `protected=True` for secrets and for anything that widens exposure, which then requires an administrator and re-authentication.
- **`.env` only (`ENV_ONLY_SETTINGS`)**: A wrong value could stop startup, lock users out, weaken a security boundary, or redirect updates. Choose the reason shown on the settings screen.

### Steps

1. Define the setting with its default and validation in [config.py](../../backend/core/config.py). For a variable read only by the frontend, add it to `FRONTEND_KNOWN_ENV_VARS` in [check_config.py](../../scripts/check_config.py) instead.
2. Add it to [`.env.example`](../../.env.example) with `EN:` / `JA:` comments. If the app can change it, put `# [app: <screen> / <画面>]` directly above.
3. Classify it in `setting_registry.py`. The range there applies to changes made in the app only, and it must include the default.
4. If the app can change it, also add:
   - the label and hint under `runtime_settings.fields.<NAME>` in both language files
   - the unit in [runtimeSettings.ts](../../frontend/src/lib/runtimeSettings.ts), if the number has one
   - `<RuntimeSettingField name="<NAME>" />` on the screen where people would look for it
   - an entry in [adminSettingsIndex.ts](../../frontend/src/lib/adminSettingsIndex.ts), so the search finds it
5. Read `settings.<NAME>` at the moment it is needed. A copy kept in a module constant or taken before a loop does not follow changes made in the app. If a running service has to be restarted, do so in `update_runtime_settings` ([settings.py](../../backend/routers/settings.py)), as SFTP does.
6. Describe it in [Configuration](configuration.md) in both languages: once with its default in Section 2 or 3, and once in the tables of what can be changed where, including the range.

To remove a setting, delete it from all of these places. A line left in a user's `.env` is ignored and does not affect startup.

### Checks

```bash
python3 scripts/check_config.py
python3 scripts/check_i18n.py
.venv/bin/python -m pytest -W default backend/tests/test_runtime_settings.py backend/tests/test_config.py
(cd frontend && npm run test:unit -- src/__tests__/runtimeSettings.test.tsx)
```

Together they cover every step above:

| Forgotten or left over | Reported by |
|---|---|
| Entry in `.env.example`, its `[app: ...]` mark, or the classification | `check_config.py` |
| Label, name of a choice, or text of a reason in either language | `check_config.py` |
| Description, table row, or range in either configuration reference | `check_config.py` |
| Code that reads a setting that does not exist | `check_config.py` |
| Default outside the range offered in the app | `test_runtime_settings.py` |
| Search entry, input on a page, or unit of a number | `runtimeSettings.test.tsx` |

They cannot judge whether the wording is clear or the place is the right one, so look at the screen as well.
