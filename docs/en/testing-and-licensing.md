# Testing, Quality Gates & OSS Licensing (`docs/en/testing-and-licensing.md`)

> **Language / 言語**: **English** | [日本語](../ja/testing-and-licensing.md)

This guide defines SectorTail's automated testing suites, static compliance checkers, CI/Release workflows, and open-source (`GPL-3.0-or-later`) license inventory governance.

---

## 1. Automated Test Suites & Static Quality Gates

Run backend and repository-wide audits from the project root, and frontend checks inside `frontend/`:

| Layer / Gate | Command | Scope |
|---|---|---|
| **Backend Linter** | `ruff check backend scripts` | Python style, imports, AST safety checks |
| **Backend Unit & Integration** | `.venv/bin/python -m pytest -W default backend/tests` | FastAPI APIs, auth/CSRF, archives, RBAC, logging, updater, script tests |
| **Frontend Types & ESLint** | `cd frontend && npx tsc --noEmit && npm run lint` | Strict TypeScript & Next.js ESLint compliance |
| **Frontend Unit Tests** | `cd frontend && npm run test:unit` | Vitest suite for helpers, contexts, and client logic |
| **Frontend Production Build** | `cd frontend && npm run build` | App Router compilation, CSS bundle, `@serwist/next` SW bundling |
| **Playwright E2E Smoke** | `cd frontend && npm run test:e2e` | Chromium headless boot, redirect/login smoke flow |
| **Metadata SSOT Check** | `python3 scripts/check_app_info_sync.py` | Verifies `data/app-info.json` matches 10 metadata targets plus every version string and latest-release link in the docs |
| **Config Parity Check** | `python3 scripts/check_config.py` | Verifies `.env.example`, `Settings`, `NEXT_PUBLIC_*` hygiene, and that every setting is classified, labelled, and documented |
| **Bilingual Comments** | `python3 scripts/check_comments.py --strict` | Verifies `EN:`/`JA:` docstrings and blocks forbidden phase/history comments |
| **SPDX Header Check** | `python3 scripts/check_spdx.py` | Enforces `Copyright (C) 2026 SectorSky` + `SPDX-License-Identifier: GPL-3.0-or-later` |
| **i18n Parity Check** | `python3 scripts/check_i18n.py` | Enforces symmetric `en_US.json` / `ja_JP.json` keys and placeholders, and finds texts defined twice |
| **UI Design Token Check** | `python3 scripts/check_design.py` | Rejects raw HEX/arbitrary color classes outside annotated external brand lines, text smaller than `text-xs` (13px), and component files over 300 lines |
| **Bilingual Docs Check** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` | Enforces EN/JA pair parity, switchers, relative links, H1/H2/fence counts, and code-derived facts in docs (`scripts/doc_facts.py`) |

---

## 2. CI & Release Automation (`.github/workflows/`)

- **[ci.yml](../../.github/workflows/ci.yml)**: Executes with `PYTHONUTF8=1` across clean-checkout backend matrix runs (`ubuntu-latest`, `windows-latest`; Python `3.11`, `3.13`, plus `3.12` on Ubuntu, which stays serial while the others use `pytest-xdist` — enforcing zero reliance on local `./servers/` or vanilla caches, Python 3.11 stdlib parity, Windows `SO_EXCLUSIVEADDRUSE`/loopback sockets, immediate NTFS `ZipFile` closing, TCP connect-vs-I/O timeout separation, and CRLF-normalized manifest checks), matrix frontend checks (`ubuntu-latest`, `windows-latest`; Node `20.18`, `22`; unit tests on `happy-dom`; types and ESLint on Ubuntu only), Chromium Playwright E2E smoke tests, `pip-audit` (`backend/requirements.txt` and `backend/requirements-termux.txt`, with temporary `--ignore-vuln CVE-2026-137940` for unpatched upstream `Pillow 13.0.0` unused `PIL.ImageMath` path), `npm audit --audit-level=high`, `docker compose config --quiet`, `docker build`, Ruff with all 7 static checks, and PR one-sided doc diff enforcement (`--check-git-diff`). `CI gate` is the only required status check and passes only when every job passed.
- **Reusing a result**: On pull requests, `main`, and release tags, the backend, frontend, E2E, and Docker jobs are skipped only when a push run of `ci.yml` fully verified exactly the same files (equal git tree hash) and started within the last hour. Static checks, `pip-audit`, and `npm audit` always run. Pushes to `dev` and manual runs always execute everything, and so does any run whose lookup fails ([find_verified_run.py](../../.github/scripts/find_verified_run.py)).
- **[release.yml](../../.github/workflows/release.yml)**: Triggers on `v*.*.*` tags, enforces exact tag parity against `data/app-info.json`, requires `ci.yml` to pass first, runs `sync-app-info` + `git diff --exit-code`, packages `SectorTail-v<version>.zip` via `build_release_archive`, generates `SectorTail-v<version>.zip.sha256` and `SHA256SUMS.txt`, produces validated Python (`cyclonedx-py environment ... --pyproject pyproject.toml --of JSON --sv 1.6 --validate`) and Node.js CycloneDX 1.6 SBOMs, and publishes the GitHub Release (complete maintainer workflow: [Release Guide](release-guide.md)).

---

## 3. Project Licensing, SPDX & Third-Party Inventories

SectorTail itself is licensed under **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)** — see [LICENSE](../../LICENSE) and [NOTICE](../../NOTICE).

Third-party dependency attributions are maintained inside `data/license/` and rendered in-app via [AboutAppModal.tsx](../../frontend/src/components/about/AboutAppModal.tsx):
- [`data/license/node-licenses.json`](../../data/license/node-licenses.json): Node.js dependency attributions (`555` recorded packages, extracted via `license-checker-rseidelsohn`).
- [`data/license/python-licenses.json`](../../data/license/python-licenses.json): Python dependency attributions covering standard + Termux manifests (`127` recorded packages, extracted via `pip-licenses` from unified `.venv`).

When updating any Python or npm dependency, regenerate and validate both attribution files cleanly without embedding absolute filesystem paths (`path` / `LicenseFile` are stripped for host privacy):

```bash
# Ensure backend dev dependencies (including pip-licenses) are installed in root .venv first:
.venv/bin/python -m pip install -r backend/requirements-dev.txt

cd frontend
npm run licenses           # Runs generate-licenses.js + validate-licenses.js
npm run validate-licenses  # Or: node scripts/validate-licenses.js
```

Two bundled assets have their own terms, recorded in [NOTICE](../../NOTICE):
- **Rounded M+ 1c** ([frontend/src/app/fonts/](../../frontend/src/app/fonts/OFL.txt)): SIL Open Font License 1.1. Rebuild the subsets with [scripts/build_ui_fonts.py](../../scripts/build_ui_fonts.py).
- **Mascot artwork** ([frontend/public/images/cast/](../../frontend/public/images/cast/LICENSE.md)): not licensed under the GPL. Modified distributions must remove or replace it; the app then shows its logo.

---

## 4. License Validator Rules & SBOM Generation

[frontend/scripts/validate-licenses.js](../../frontend/scripts/validate-licenses.js) enforces GPL-3.0-or-later compatibility (`evaluateGpl3Compatibility`), flags `UNLICENSED` / `UNKNOWN` (`LICENSE_UNKNOWN`), missing/short texts (`TEXT_MISSING`, `TEXT_TOO_SHORT` < 50 chars -> `ERROR` exiting `1`), missing compound SPDX clauses (`LICENSE_COMPONENT_MISSING`), and Node/Python lockfile sync checks (`validateNodeLockfileSync`, `validatePythonRequirementsSync`), while emitting `WARN` notices for suspected truncation (`TEXT_SUSPECTED_TRUNCATED`, skipped for trusted bundled or SPDX-supplemented sources). It emits `data/license/validation-report.json` and supports UI fallback display via `licenses.missing_text`.

To generate CycloneDX 1.6 JSON SBOMs manually:

```bash
# Node.js SBOM (run inside frontend/)
cd frontend && npm run sbom > ../node.sbom.cdx.json

# Python SBOM (run against production .venv after pip install cyclonedx-bom)
cyclonedx-py environment .venv --pyproject pyproject.toml --of JSON --sv 1.6 --validate -o python.sbom.cdx.json
```

---

## 5. Pre-Push CI Parity Verification

The gates in [AGENTS.md](../../AGENTS.md) Section 4 apply to every change. Before pushing to `dev` or `main`, also run `docker build` and the E2E suite, as in the complete sequence below (install `backend/requirements-dev.txt` into `.venv` first; it provides `pip-audit`), so backend, frontend, compliance linters, security audits, container config, and browser smoke tests match GitHub Actions:

```bash
# 1. Backend lint, full warning-strict test suite, and vulnerability audits (repo root)
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements.txt --progress-spinner=off
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements-termux.txt --progress-spinner=off

# 2. All 7 repository static compliance checks (repo root)
.venv/bin/python scripts/check_app_info_sync.py
.venv/bin/python scripts/check_config.py
.venv/bin/python scripts/check_comments.py --strict
.venv/bin/python scripts/check_spdx.py
.venv/bin/python scripts/check_i18n.py
.venv/bin/python scripts/check_design.py
.venv/bin/python scripts/check_docs_sync.py --strict --require-full-tree

# 3. Docker Compose validation and build (repo root)
docker compose config --quiet
docker build -t sectortail:ci-test .

# 4. Frontend reproducible install, vulnerability scan, build, SBOM, license validation & E2E (inside frontend/)
cd frontend
npm ci
npm audit --audit-level=high
npm run sync-app-info
npx tsc --noEmit
npm run lint
npm run test:unit
npm run build
npm run sbom > /dev/null
node scripts/validate-licenses.js
npm run test:e2e
```
