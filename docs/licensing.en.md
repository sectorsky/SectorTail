# OSS License Automatic Extraction & Integration System (Developer Guide)

> [日本語版はこちら](./licensing.md)

This document describes how SectorTail automatically extracts license information
for the open-source software (OSS) it depends on and writes it as integrated JSON
files under `data/license/`.

> [!NOTE]
> SectorTail itself is licensed under the **GNU General Public License version 3 or later (GPL-3.0-or-later)** (see the root `LICENSE` file for details). This document specifically covers license attribution procedures for third-party OSS dependencies and bundled libraries.

---

## 1. Purpose and Legal Background

The goal is to automatically satisfy the license-text attribution obligations that
apply when publishing the project on a public repository such as GitHub.
The system guarantees the following compliance requirements:

- **Attribution**: preservation of copyright notices (Copyright lines) and license
  texts for MIT / BSD / Apache and similar licenses
- **NOTICE preservation**: retention and output of attribution files (NOTICE) as
  required by Apache-2.0 §4(d)
- **Multiple-license completeness**: for packages declared as `A OR B` / `A AND B`,
  all license texts including alternatives and additional terms are emitted
- **Bundled library disclosure**: when a package vendors / bundles third-party
  libraries, their license information is also listed
- **Truncation prevention**: post-generation validation detects accidentally
  truncated license texts

## 2. System Architecture

| Target | Working directory | Extraction tool | Scope |
|---|---|---|---|
| Frontend | `frontend/` | license-checker-rseidelsohn (pinned in devDependencies) | Direct dependencies in `node_modules/` |
| Backend (PC & Termux) | `backend/` | pip-licenses (pinned in `requirements-dev.txt`) | All packages installed in the virtualenv |
| Orchestration | `frontend/scripts/` | `generate-licenses.js` | Runs both tools, reads texts, sanitizes output |
| Validation | `frontend/scripts/` | `validate-licenses.js` | Verifies completeness of the generated JSON |

### Termux Package Extraction Approach

pip-licenses scans "all packages installed in the runtime environment". Therefore,
on the PC development environment, both the standard requirements and the
Termux-specific requirements are installed into a single virtualenv before
extraction (Approach A). This lets Termux-only packages appear in the same JSON
without any code changes.

## 3. Prerequisites

- Node.js 20+ / npm
- Python 3.11+
- `npm ci` completed in `frontend/`
- A virtualenv created in `backend/` with the development dependencies installed

## 4. How to Run

### Step 1: Create the backend virtualenv and install dependencies

**Ubuntu / Termux:**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

**Windows (PowerShell):**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

> `requirements-dev.txt` references `requirements.txt` and
> `requirements-termux.txt`, and pins `pip-licenses`.
> **When working on Termux**, comment out the `-r requirements.txt` line in
> `requirements-dev.txt` (it contains packages that cannot be installed on Termux).

### Step 2: Generate and validate the license JSON

```bash
cd frontend
npm run licenses
```

`npm run licenses` runs `generate-licenses` (generation) followed by
`validate-licenses` (validation). Each step can also be run individually:

```bash
npm run generate-licenses   # generation only
npm run validate-licenses   # validation only
```

### Step 3: Commit

The JSON files under `data/license/` are regenerated. Whenever dependencies are
added, updated, or removed, include these files in your commit (see Operations
Rules).

### Switching the output language

Console output from the scripts can be switched via the `LICENSE_TOOL_LANG`
environment variable or the `--lang` argument (default: English).

```bash
# Environment variable (Ubuntu / Termux)
LICENSE_TOOL_LANG=ja npm run licenses

# Environment variable (Windows PowerShell)
$env:LICENSE_TOOL_LANG = "ja"; npm run licenses

# Argument
node scripts/generate-licenses.js --lang ja
```

## 5. Output Schema

### 5.1 `data/license/node-licenses.json` (object form)

An object keyed by `package-name@version`.

| Field | Type | Description |
|---|---|---|
| `licenses` | string | License name (e.g. `MIT`, `(MPL-2.0 OR Apache-2.0)`) |
| `repository` | string | Repository URL |
| `publisher` | string | Publisher / author name |
| `email` | string | Contact email address |
| `licenseText` | string \| null | License text (verbatim). Multiple files are joined with `===== <filename> =====` separators. **null when missing** |
| `licenseTextMissing` | boolean | (optional) Missing-text flag; emitted only when the text is missing |
| `licenseFiles` | string[] | (optional) Names of license files read (file names only, never paths) |
| `noticeText` | string | (optional) NOTICE file content; emitted only when present |
| `bundledLicenses` | object[] | (optional) Bundled libraries `[{ name, licenseText }]`; emitted only when detected |
| `copyrightHolder` | string | (optional) Supplemented copyright holder for LGPL/GPL packages whose text lacks a notice |
| `copyrightMissing` | boolean | (optional) `true` when the holder could not be resolved even via supplementation |

> Per security requirements, `path` / `licenseFile` (local absolute paths) are
> never included in the output.

### 5.2 `data/license/python-licenses.json` (array form)

| Field | Type | Description |
|---|---|---|
| `Name` | string | Package name |
| `Version` | string | Version |
| `License` | string | License name (e.g. `Apache-2.0 OR BSD-3-Clause`) |
| `URL` | string | Project URL |
| `LicenseText` | string \| null | License text (verbatim). All files including the PEP 639 `licenses/` directory are joined. **null when missing** |
| `licenseTextMissing` | boolean | (optional) Missing-text flag; emitted only when the text is missing |
| `LicenseFiles` | string[] | (optional) Names of license files read inside dist-info |
| `NoticeText` | string | (optional) NOTICE content per Apache-2.0 §4(d); emitted only when present (never an empty string) |
| `bundledLicenses` | object[] | (optional) Bundled libraries `[{ name, licenseText }]` (scans vendor/ _vendor/ etc.) |
| `CopyrightHolder` | string | (optional) Supplemented copyright holder for LGPL/GPL packages (from dist-info `METADATA` Author/Maintainer) |
| `copyrightMissing` | boolean | (optional) `true` when the holder could not be resolved even via supplementation |

> Per security requirements, `LicenseFile` / `NoticeFile` (local absolute paths)
> are removed after their contents are read and never appear in the output.

### 5.3 `data/license/validation-report.json` (machine-readable report)

```json
{
  "generatedAt": "ISO-8601 timestamp",
  "summary": { "packages": 685, "errors": 0, "warnings": 0 },
  "issues": [
    {
      "ecosystem": "node | python",
      "package": "package name",
      "severity": "ERROR | WARN",
      "code": "detection code",
      "detail": "details (language-neutral, machine-readable text)"
    }
  ]
}
```

### 5.4 i18n key for UI display

For packages whose license text is missing (`licenseText: null` +
`licenseTextMissing: true`), resolve the display message via the
`licenses.missing_text` key in `data/lang/ja_JP.json` / `en_US.json`
(UI implementation is a separate task). No display wording is embedded in the
generated JSON.

## 6. Validation

`npm run validate-licenses` checks the following:

| Check | Severity |
|---|---|
| Text is null / empty / shorter than 50 characters | ERROR |
| `UNLICENSED` / `UNKNOWN` license | ERROR |
| MIT/BSD/Apache family without `copyright` in text | WARN |
| No disclaimer keyword (`WARRANTY` / `LIABILITY` / `保証`) for the same family | WARN |
| Suspected truncation (tail 200 chars match no known license ending) | WARN |
| `copyrightMissing: true` | WARN |
| Collected file count insufficient for a multi-license declaration | WARN |

The exit code is **1 when one or more ERRORs exist**, otherwise **0**
(warnings only or all pass). To embed it in CI, run `npm run licenses`.

- **On ERROR**: check whether the target package actually ships a license file.
  If it does not (e.g. `client-only`), that is an upstream packaging choice; the
  UI should display `licenses.missing_text` instead.
- **On WARN**: inspect `code` / `detail` in `validation-report.json` and verify
  the completeness of the affected text.

## 7. Troubleshooting

### `ENOBUFS` error

This occurs when the `execSync` buffer limit (64 MB) is exceeded. The script
automatically falls back to redirecting output to a temporary file under
`os.tmpdir()`, so it normally completes without any action. If it still fails,
update Node.js to the latest LTS.

### "Required tool not found"

- Node side: run `npm ci` in `frontend/`
  (`license-checker-rseidelsohn` is pinned in devDependencies).
- Python side: run `pip install -r requirements-dev.txt` in the `backend/`
  virtualenv (it includes `pip-licenses`).

### "Backend virtualenv not found"

`backend/.venv` does not exist. Create it following Step 1 above.
Windows resolves `.venv/Scripts/python.exe`; Ubuntu / Termux resolve
`.venv/bin/python` automatically. Without a virtualenv, the script falls back to
the global `python3` / `python`.

### Garbled output or JSON parse failure on Windows

The script forces `PYTHONIOENCODING=utf-8` and `PYTHONUTF8=1` on child processes,
so this should not occur. When running pip-licenses manually, run `chcp 65001`
first and invoke it as `python -m piplicenses ...`.

## 8. Operations Rules

1. Whenever dependencies are added, updated, or removed, always run
   `npm run licenses` and include the updated `data/license/*.json` in the commit.
2. Avoid committing while `validate-licenses` still reports ERRORs.
3. Ensure the generated JSON contains no local absolute paths and no display
   wording (Japanese/English) — the scripts remove them automatically.
4. When changing `license_tool.*` / `licenses.*` keys in `data/lang/ja_JP.json` /
   `en_US.json`, always keep the 1:1 symmetry between both files.
