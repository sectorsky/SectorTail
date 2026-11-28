# Developer Setup, Code Standards & i18n Guide (`docs/en/development.md`)

> **Language / 言語**: **English** | [日本語](../ja/development.md)

This guide walks developers through local environment setup, debugging workflows, SectorTail's bilingual commenting & SPDX standards, internationalization (`i18n`), and UI design rules.

---

## 1. Local Development Environment Setup

SectorTail uses a **single unified Python `.venv`** at the repository root (installed from `backend/requirements.txt`, or `backend/requirements-termux.txt` on Android Termux Experimental) alongside Node.js `20.9+` inside `frontend/`.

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
- **Automated Parity Gate**: Verify key symmetry, placeholder consistency, and code key usage before finishing work:

```bash
python3 scripts/check_i18n.py
```

---

## 5. UI Design & Component Architecture Rules

- **Authoritative Spec**: Always review [DESIGN.md](../../DESIGN.md), [docs/design-tokens.json](../../docs/design-tokens.json), and [globals.css](../../frontend/src/app/globals.css) before writing UI code.
- **Rules Summary**: Never write raw HEX colors or `bg-[#...]` classes (verified by `python3 scripts/check_design.py`), always include `dark:` variants, use `.card-puffy` / `.btn-puffy*` / `LoadingSpinner` / `.loading-dot`, indicate disabled states via `opacity`, keep component files <= 300 lines by extracting custom hooks in `frontend/src/hooks/`, and sync `DESIGN.{md,ja.md}` + `docs/design-tokens.json` whenever changing `globals.css`.
