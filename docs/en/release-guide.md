# Release Guide (`docs/en/release-guide.md`)

> **Language / 言語**: **English** | [日本語](../ja/release-guide.md)

This guide is the authoritative SectorTail release runbook. Following this single document covers the full workflow from locking a version number and preparing required documentation through verification gates, GitHub Releases publishing, asset verification, Release Notes curation, and post-release checks.

---

## 1. Release Lifecycle Overview & Built-in Updater Contract

SectorTail distributes updates for native installations (Ubuntu, Windows, Android Termux) through **GitHub Releases**. Because deployed user hosts may not have `.git` metadata or the `git` CLI installed, both the built-in online updater (`/admin/update`) and offline manual ZIP uploads inspect the repository's GitHub Release metadata and archive structure directly.

```mermaid
flowchart LR
    V["1. Finalize Version & SSOT"] --> D["2. Update Docs & Licenses"]
    D --> Q["3. Quality Gates & ZIP Dry-Run"]
    Q --> T["4. Push main & vX.Y.Z Tag"]
    T --> W["5. release.yml Auto-Build (5 Assets)"]
    W --> N["6. Curate Release Notes"]
    N --> P["7. Post-Release Verification"]
```

### Built-in Updater Compatibility Contract

To guarantee that deployed instances detect and apply each new release cleanly, every published release must satisfy the runtime expectations of [`update_service.py`](../../backend/services/update_service.py) and [`update_archive.py`](../../backend/services/update_archive.py):

- **Latest Release Endpoint**: Online checks query `GET {GITHUB_API_BASE_URL}/repos/{GITHUB_REPO}/releases/latest` (default `sectorsky/SectorTail`, cached for `UPDATE_CHECK_CACHE_TTL=7200` seconds; optional `GITHUB_TOKEN` mitigates API rate limits).
- **Published Standard Release Required**: Only a **published, non-draft, non-prerelease ("Latest")** GitHub Release is returned by `/releases/latest`. Drafts and Pre-releases are ignored.
- **SemVer & Tag Match**: The Git tag must use `v<MAJOR>.<MINOR>.<PATCH>` (e.g., `v0.0.1`), and its stripped version must strictly match `"version"` inside [`data/app-info.json`](../../data/app-info.json).
- **Archive & Checksum Priority (`_select_release_assets`)**:
  - Archive selection priority: `SectorTail-v<version>.zip` -> `SectorTail-<tag>.zip` -> `SectorTail-<version>.zip` -> first `.zip` asset -> `zipball_url` fallback. Never rely on GitHub's auto-generated `Source code (zip)` (`zipball_url`), because it includes development/test directories and lacks `.sha256` sidecars.
  - Checksum selection priority: `<archive>.sha256` (`SectorTail-v<version>.zip.sha256`) -> `SHA256SUMS.txt` / `SHA256SUM.txt`. Online updates fail closed (`HTTP 400`, `i18n:update.checksum_missing`) if no valid checksum asset is attached.
- **Size Limits & Mandatory Entries**: Both online downloads and manual uploads enforce `UPDATE_MAX_ZIP_SIZE_MB=250` MB compressed size, a `2 GiB` decompression cap, and zero symlinks/ZipSlip traversal. Every archive must contain all 13 `REQUIRED_ARCHIVE_FILES` (8 core files: `backend/main.py`, `frontend/package.json`, `data/app-info.json`, `LICENSE`, `NOTICE`, `README.md`, `data/license/node-licenses.json`, `data/license/python-licenses.json`; plus 5 `REQUIRED_FRONTEND_ROUTE_FILES`: `frontend/src/app/page.tsx`, `frontend/src/app/dashboard/page.tsx`, `frontend/src/app/servers/page.tsx`, `frontend/src/app/admin/logs/page.tsx`, `frontend/src/app/admin/update/page.tsx`), `README.ja.md` (when present), and must exclude dev/test paths (`backend/tests/`, `frontend/src/__tests__/`, `frontend/e2e/`, `docs/release/`, `docs/assets/screenshots/`, `AGENTS*.md`, `DESIGN*.md`, generated `sw*.js*`). `.github/workflows/release.yml` additionally verifies all repository `frontend/src/app/**/page.tsx` routes and `frontend/src/components/logs/*.tsx` components exist in the ZIP and emit cleanly from an extracted-archive production `next build`.

---

## 2. Version Finalization & Documents/Files to Update or Create

### SemVer Policy & Release Scope

Follow Semantic Versioning (`MAJOR.MINOR.PATCH` in [`data/app-info.json`](../../data/app-info.json), tagged as `vMAJOR.MINOR.PATCH`):
- **Initial public baseline (`0.0.1`)**: Complete feature set, full audit/checklist snapshot, and initial `CHANGELOG` entry.
- **Patch (`0.0.x`) / Minor (`0.x.0`) / Major (`x.0.0`)**: Bump [`data/app-info.json`](../../data/app-info.json), synchronize derived manifests via `sync-app-info.js`, update release docs below, and tag cleanly.

### Artifacts to Update or Create Upon Version Finalization

| Artifact / Directory | Trigger | What to Update or Create |
|---|---|---|
| [`data/app-info.json`](../../data/app-info.json) & SSOT targets | Every release | Update `"version"` (and copyright year if changed), then run `node frontend/scripts/sync-app-info.js` to sync `frontend/src/lib/appInfo.generated.json`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/public/manifest.json`, and `pyproject.toml`. Verify via `python3 scripts/check_app_info_sync.py`. Never hand-edit synced files. |
| [`CHANGELOG.md`](../../CHANGELOG.md) & [`CHANGELOG.ja.md`](../../CHANGELOG.ja.md) | Every release (Mandatory) | Move implemented entries out of `## [Unreleased]` into a dated `## [X.Y.Z] - YYYY-MM-DD` section across both languages. |
| [`README.md`](../../README.md) & [`README.ja.md`](../../README.ja.md) | Every release (Mandatory) | Update version badge URL/alt text (`Version-<ver>`), current version references (`v<ver>` headings), latest release links, known limitations, and feature summaries consistently in EN and JA. |
| [`docs/en/index.md`](index.md) & [`docs/ja/index.md`](../ja/index.md) | Every release (Mandatory) | Update the header version string (`SectorTail vX.Y.Z`), documentation correspondence table entries, and last-verified dates in both languages. |
| [`AGENTS.md`](../../AGENTS.md) / [`AGENTS.ja.md`](../../AGENTS.ja.md), `docs/{en,ja}/{configuration,user-guide,updating-and-rollback}.md`, [`bug_report.yml`](../../.github/ISSUE_TEMPLATE/bug_report.yml) | Every release (Mandatory) | Update the current version string and latest-release links. In `updating-and-rollback.md`, also rewrite the upgrade notice for the new source versions, and review the limitations listed in `user-guide.md`. `python3 scripts/check_app_info_sync.py` fails on any stale version string or link. |
| `pip-audit` exemptions in [`ci.yml`](../../.github/workflows/ci.yml) and documented commands | Every release (Review) | Re-run `pip-audit` without `--ignore-vuln`. Once a patched release exists, upgrade the dependency and remove the flag from `ci.yml` and every document. Also review whether the supported Node.js and Python versions are still maintained upstream. |
| Affected `docs/{en,ja}/*.md`, `.env.example`, `DESIGN.{md,ja.md}` | When features, routes, env vars, or tokens change | Update affected paired topic guides (`configuration.md`, `api-and-websocket.md`, `database.md`, `updating-and-rollback.md`, `glossary.md`, etc.) symmetrically. Always verify with `check_docs_sync.py --strict --require-full-tree`. |
| `data/license/*.json`, [`NOTICE`](../../NOTICE), [`testing-and-licensing.md`](testing-and-licensing.md) | Whenever Python or npm dependencies change | Install `backend/requirements-dev.txt` in `.venv`, run `(cd frontend && npm run licenses)` to update `node-licenses.json`, `python-licenses.json`, and `validation-report.json` (`0 error(s) / 0 warning(s)`), and update `NOTICE` / package counts in `testing-and-licensing.md`. |
| `docs/release/vX.Y.Z/*` | Every feature / minor / patch release (standardized 6-pair suite) | Create the standardized 6-pair EN/JA release engineering suite (`IMPLEMENTATION_PLAN`, `TEST_PLAN`, `RELEASE_CHECKLIST`, `RISK_REGISTER`, `AUDIT_EVIDENCE`, `FINAL_RELEASE_AUDIT`, each `.md` + `.ja.md`), link them from [`docs/{en,ja}/index.md`](index.md), `README.{md,ja.md}`, and `AGENTS.{md,ja.md}`, and preserve prior version folders (only broken links and factual typos may be corrected; never rewrite measurements recorded at the time). Every file under `docs/release/` is automatically excluded from production `.zip` archives. |

```bash
# Synchronize version SSOT and OSS licenses after updating data/app-info.json
node frontend/scripts/sync-app-info.js
python3 scripts/check_app_info_sync.py

# Run only when Python or Node.js dependencies changed:
.venv/bin/python -m pip install -r backend/requirements-dev.txt
(cd frontend && npm run licenses)
```

---

## 3. Pre-Release Verification Gates & Archive Dry-Run

Run every CI and release gate from a clean workspace **before** committing release bumps or pushing a tag:

```bash
# 1. Verify SSOT sync leaves zero unexpected diffs
node frontend/scripts/sync-app-info.js
git diff --exit-code \
  frontend/package.json \
  frontend/package-lock.json \
  frontend/src/lib/appInfo.generated.json \
  frontend/public/manifest.json \
  pyproject.toml

# 2. Backend lint, warning-strict test suite, and Python dependency vulnerability audit
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements.txt --progress-spinner=off
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements-termux.txt --progress-spinner=off

# 3. All 7 repository static compliance checks + Docker Compose check
python3 scripts/check_app_info_sync.py
python3 scripts/check_config.py
python3 scripts/check_comments.py --strict
python3 scripts/check_spdx.py
python3 scripts/check_i18n.py
python3 scripts/check_design.py
python3 scripts/check_docs_sync.py --strict --require-full-tree
git fetch origin "main" --depth=50 || true
python3 scripts/check_docs_sync.py --check-git-diff origin/main
docker compose config --quiet
docker build -t sectortail:ci-test .

# 4. Frontend reproducible install, vulnerability scan, build, license validation, SBOM, and E2E
(cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e)
```

> [!TIP]
> Running `next build` or `validate-licenses.js` may touch `frontend/next-env.d.ts` or update only the timestamp in `data/license/validation-report.json`. Inspect `git status -s` after verification and restore unintended tool noise (`git checkout -- frontend/next-env.d.ts`) while re-running `npx tsc --noEmit` if `next-env.d.ts` was reverted.

### Clean-Room `release.yml` Parity Verification

Local development repositories often contain an initialized `data/sector_tail.db` or populated caches that hide bugs triggered on fresh `.github/workflows/release.yml` runners (Python `3.12`). Before merging into `main`, verify backend tests against an isolated uninitialized temporary database using Python `3.12`:

```bash
CLEAN_DB_TMP="$(mktemp -d)"
DATABASE_URL="sqlite+aiosqlite:///${CLEAN_DB_TMP}/clean_room.db" \
  uv run --no-project --python 3.12 --with-requirements backend/requirements.txt --with pytest --with pytest-asyncio \
  -- python -m pytest -W default backend/tests
rm -rf "${CLEAN_DB_TMP}"
```

### Local Release Archive Dry-Run

Verify that `build_release_archive` builds a valid, clean ZIP locally (and delete `dist/` once checked so build outputs are never committed):

```bash
mkdir -p dist
PYTHONPATH=backend .venv/bin/python - <<'PY'
import json, pathlib, zipfile
from services.update_archive import build_release_archive, inspect_archive_file

root = pathlib.Path(".").resolve()
version = json.loads((root / "data" / "app-info.json").read_text(encoding="utf-8-sig"))["version"]
out_zip = root / "dist" / f"SectorTail-v{version}.zip"
count, digest = build_release_archive(root, out_zip, version)
info = inspect_archive_file(out_zip)
with zipfile.ZipFile(out_zip, "r") as zf:
    names = set(zf.namelist())
assert f"SectorTail-v{version}/LICENSE" in names
assert not any(n.startswith(f"SectorTail-v{version}/backend/tests/") for n in names)
print(f"OK: {out_zip.name} files={count} root={info['root_prefix']} sha256={digest}")
PY
rm -rf dist
```

---

## 4. Publishing to GitHub Releases

### Branch Model (`main` & `dev`) & GitHub Desktop Workflow

SectorTail uses a simple two-branch model aligned with [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml):
- **`main` (GitHub Default Branch)**: Stable release branch. Never commit unverified work directly here; always merge from `dev` via Pull Request after CI passes, and create `vX.Y.Z` release tags on `main`.
- **`dev`**: Day-to-day development branch. Commit and push changes here to run CI checks. Do **not** delete `dev` after merging a release Pull Request into `main`.

```mermaid
flowchart LR
    DEV["dev (Daily commits & CI)"] --> PR["Pull Request (base: main <- compare: dev)"]
    PR --> MAIN["main (Default stable branch)"]
    MAIN --> TAG["Create & push tag vX.Y.Z"]
    TAG --> REL["release.yml -> GitHub Release (5 Assets)"]
```

If you use **GitHub Desktop** together with the GitHub web UI, follow this step-by-step release sequence:
1. **Commit & push on `dev` (GitHub Desktop)**: Confirm **Current branch** is `dev`, enter your commit summary, click **Commit to dev**, and click **Push origin**. Wait for all checks in GitHub **Actions** to turn green.
2. **Merge `dev` into `main` (GitHub Web UI)**: Open **Pull requests -> New pull request**, set **`base: main` <- `compare: dev`**, click **Create pull request**, wait until `CI gate` passes, and click **Merge pull request -> Confirm merge** (leave the `dev` branch intact—do not delete it).
3. **Sync `main` locally (GitHub Desktop)**: Switch **Current branch** to `main`, click **Fetch origin**, and then click **Pull origin** so the newly merged commit appears at the top of `main`.
4. **Create and push the `vX.Y.Z` tag (GitHub Desktop)**: Open the **History** tab on `main`, right-click the top merge commit, choose **Create Tag...**, enter `v<version>` (for example `v0.0.1`, matching `data/app-info.json`), click **Create Tag**, and click **Push origin**.
5. **Return to `dev` (GitHub Desktop)**: Immediately switch **Current branch** back to `dev` so future work does not accidentally modify `main`.
6. **Watch Actions & edit Release Notes (GitHub Web UI)**: Confirm **Actions -> release** completes with green checks, then follow steps 3–4 in the Automated Workflow below to polish the Release Notes and verify the **Latest** flag.

### Standard Automated Workflow (`.github/workflows/release.yml`)

Pushing any annotated tag matching `v*.*.*` triggers [`.github/workflows/release.yml`](../../.github/workflows/release.yml), which requires the full CI to pass (reusing a full run of the same files from the last hour), validates version parity, packages the clean ZIP + digests + CycloneDX SBOMs, and creates the GitHub Release via `softprops/action-gh-release@v2`.

1. **Confirm release branch readiness**: Ensure `main` has the finalized `data/app-info.json`, synchronized manifests, `CHANGELOG.{md,ja.md}`, `docs/release/v<version>/`, and docs, and confirm all CI checks (`CI gate` of `ci`, including `--check-git-diff origin/main`) are green on `main`. (Check baseline repository settings in [`docs/release/v0.0.1/RELEASE_CHECKLIST.md`](../release/v0.0.1/RELEASE_CHECKLIST.md) and release gate sign-offs in the target version checklist.)
2. **Create and push the matching annotated tag**:
   ```bash
   git checkout main
   git pull --ff-only
   VERSION="$(python3 -c 'import json; print(json.load(open("data/app-info.json", encoding="utf-8-sig"))["version"])')"
   git tag -a "v${VERSION}" -m "Release v${VERSION}"
   git push origin "v${VERSION}"
   ```
3. **Monitor Actions execution**: In GitHub Actions -> **release**, confirm that `verify / CI gate` passes and then every step of the `build-and-release` job (`Verify version SSOT & tag consistency`, `Verify generated metadata is committed`, `Build clean release archive`, `Generate CycloneDX SBOMs & SHA256SUMS.txt`, and `Publish GitHub Release`).
4. **Finalize Release Notes & Latest Flag**: Open **Releases -> `v<version>` -> Edit release**, replace or structure the auto-generated draft notes using Section 6, ensure **"Set as a pre-release"** and **"Save draft"** are unchecked, ensure **"Set as the latest release"** is checked, and click **Update release**.

### Manual Packaging & Upload Fallback

If manual generation or reproduction is required outside GitHub Actions, run the exact same steps locally and attach all 5 files via the GitHub Releases Web UI or `gh release create`:

```bash
VERSION="$(python3 -c 'import json; print(json.load(open("data/app-info.json", encoding="utf-8-sig"))["version"])')"
ARCHIVE="SectorTail-v${VERSION}.zip"
PY_SBOM="SectorTail-v${VERSION}.python.sbom.cdx.json"
NODE_SBOM="SectorTail-v${VERSION}.node.sbom.cdx.json"

mkdir -p dist
PYTHONPATH=backend .venv/bin/python - <<PY
import pathlib
from services.update_archive import build_release_archive
root = pathlib.Path(".").resolve()
_, digest = build_release_archive(root, root / "dist" / "${ARCHIVE}", "${VERSION}")
(root / "dist" / "${ARCHIVE}.sha256").write_text(f"{digest}  ${ARCHIVE}\n", encoding="utf-8")
PY

python3 -m venv /tmp/prod-sbom-venv
/tmp/prod-sbom-venv/bin/pip install --upgrade pip
/tmp/prod-sbom-venv/bin/pip install -r backend/requirements.txt cyclonedx-bom
/tmp/prod-sbom-venv/bin/cyclonedx-py environment /tmp/prod-sbom-venv --pyproject pyproject.toml --of JSON --sv 1.6 --validate -o "dist/${PY_SBOM}"
rm -rf /tmp/prod-sbom-venv

(cd frontend && npm run sbom > "../dist/${NODE_SBOM}")
(cd dist && sha256sum "${ARCHIVE}" "${PY_SBOM}" "${NODE_SBOM}" > SHA256SUMS.txt && sha256sum -c SHA256SUMS.txt && sha256sum -c "${ARCHIVE}.sha256")
```

### Tag & Asset Immutability Policy

- **Pre-publication workflow failure**: If `release.yml` fails before publishing assets, do **not** fix directly on `main`. Recover safely using GitHub Desktop + Git CLI:
  1. Switch to `dev`, implement and verify the fix across all clean-room checks, then **Commit to dev** -> **Push origin**.
  2. Open and merge a Pull Request (`base: main` <- `compare: dev`) after every CI check (including `Backend (ubuntu-latest, Python 3.12)`) turns green. Leave `dev` intact.
  3. Delete the failed tag on both remote and local (`git push origin --delete vX.Y.Z && git tag -d vX.Y.Z`).
  4. In GitHub Desktop, switch to `main`, click **Fetch origin** -> **Pull origin**, right-click the newly merged top commit under **History -> Create Tag...** (`vX.Y.Z`), click **Push origin**, and immediately switch **Current branch** back to `dev`.
- **Once publicly published**: Never overwrite or replace assets on an already-published tag—operators and caches compare published SHA-256 digests against [`SHA256SUMS.txt`](../../.github/workflows/release.yml). Issue a clean patch release (`vX.Y.(Z+1)`) instead.

---

## 5. Release Assets Specification & Extra Asset Policy

For standard releases, **no manual extra asset uploads are needed**. [`.github/workflows/release.yml`](../../.github/workflows/release.yml) automatically builds, validates, and attaches all 5 assets below:

| Asset Filename | Purpose | Used by In-App Updater | Generated Automatically |
|---|---|---|---|
| `SectorTail-v<version>.zip` | Production archive built by `build_release_archive` (includes code, build configs, licenses, user docs; excludes tests, `AGENTS*.md`, `DESIGN*.md`, `docs/release/`, `docs/assets/screenshots/`, generated `sw*.js*`) | Primary download & manual ZIP upload payload | Yes (`release.yml`) |
| `SectorTail-v<version>.zip.sha256` | GNU `sha256sum`-format digest for the release archive (`<64-hex>  SectorTail-v<version>.zip`) | Primary checksum verified before any file modification | Yes (`release.yml`) |
| `SHA256SUMS.txt` | Consolidated SHA-256 manifest covering the `.zip` and both `.cdx.json` SBOM files | Fallback checksum if `.zip.sha256` is absent; operator batch verification | Yes (`release.yml`) |
| `SectorTail-v<version>.python.sbom.cdx.json` | CycloneDX 1.6 JSON SBOM built from a clean production `backend/requirements.txt` environment | Supply-chain audit / compliance | Yes (`release.yml`) |
| `SectorTail-v<version>.node.sbom.cdx.json` | CycloneDX 1.6 JSON SBOM generated from `frontend/package-lock.json` | Supply-chain audit / compliance | Yes (`release.yml`) |

> [!NOTE]
> **GitHub Auto-Generated Source Archives**: GitHub automatically displays `Source code (zip)` and `Source code (tar.gz)` on every Release. These raw Git snapshots do not match the curated whitelist archive and are never preferred when `SectorTail-v<version>.zip` and `.sha256` are present.

### Policy for Optional Extra Assets

Only add extra custom assets if a deliberate signing or standalone artifact need arises, and strictly follow these rules:
- **Never upload a second `.zip` file**: `_select_release_assets` falls back to scanning `.zip` filenames; extra `.zip` assets risk ambiguity.
- **Detached PGP / Cosign signatures (optional)**: If distributing `.asc` / `.sig` / `.bundle` signatures, do not alter `SectorTail-v<version>.zip` or `SectorTail-v<version>.zip.sha256`.
- **Docker images**: Container deployments build directly from `Dockerfile` (`docker compose up -d --build`) or pull from an OCI registry (GHCR / Docker Hub); do **not** attach exported `.tar` container images to GitHub Releases.

---

## 6. Writing Release Notes

`.github/workflows/release.yml` sets `generate_release_notes: true` to scaffold commit/PR links automatically. Before announcing a release, curate the GitHub Release body cleanly from [`CHANGELOG.md`](../../CHANGELOG.md) and [`CHANGELOG.ja.md`](../../CHANGELOG.ja.md).

### Compatibility with In-App `/admin/update` Renderer

SectorTail fetches `body` from GitHub Releases and renders it directly inside [`ReleaseNotesBox.tsx`](../../frontend/src/components/admin/update/ReleaseNotesBox.tsx) (which strips raw HTML and omits `dangerouslySetInnerHTML` for XSS safety):
- **Supported Markdown**: Headings (`#`–`####`), flat bullet lists (`- `, `* `, `+ `), horizontal dividers (`---`), fenced code blocks (` ``` `), bold (`**text**`), inline code (`` `code` ``), and HTTPS links (`[label](https://...)`).
- **Avoid in Release Notes**: Markdown tables (`| col |`), raw HTML tags (`<details>`, `<br>`, `<p>`), image embeds (`![alt](url)`), nested sub-bullets, and numbered lists (`1.`) — these render as plain unformatted text inside the Admin Update card. Keep sections concise with headings and flat bullets.

### Copy-Paste Release Notes Template

````markdown
## SectorTail v0.0.1

### Highlights
- **Feature / Fix Summary**: Short, user-facing description of the main capability or fix.
- **Security & Operations**: Important hardening, configuration, or upgrade notes (if any).
- **Bug Fixes**: Concise list of resolved issues (`#issue` or plain summary).

### Upgrade & Rollback Notes
- **Native Installs (`/admin/update`)**: Online update verifies `SectorTail-v0.0.1.zip.sha256` automatically before updating and restarting under your supervisor.
- **Offline ZIP Update**: Download `SectorTail-v0.0.1.zip` and `SectorTail-v0.0.1.zip.sha256`, verify checksums, then upload at `/admin/update`.
- **Docker Compose**: Run `git pull --ff-only && docker compose up -d --build` on the host.
- **Important Compatibility Notes**: Mention any new `.env` keys, Python/Node version bumps, or dependency cache steps for air-gapped hosts.

### Checksum Verification & Artifacts
```bash
sha256sum -c SectorTail-v0.0.1.zip.sha256
sha256sum -c SHA256SUMS.txt
```
- **Documentation**: [Updating & Rollback](https://github.com/sectorsky/SectorTail/blob/main/docs/en/updating-and-rollback.md) | [更新とロールバック (日本語)](https://github.com/sectorsky/SectorTail/blob/main/docs/ja/updating-and-rollback.md)
````

---

## 7. Post-Release Verification & Incident Handling

After publishing on GitHub Releases, verify the live release from an operator perspective:

1. **Public GitHub Page Inspection (Incognito Browser)**: Open the repository and Releases page logged out; verify `README.md` and `README.ja.md` screenshots/Mermaid diagrams/mobile table readability, confirm all 5 release assets are downloadable, and verify **"Latest"** badge placement.
2. **Download & Digest Verification**:
   ```bash
   sha256sum -c SectorTail-v<version>.zip.sha256
   sha256sum -c SHA256SUMS.txt
   ```
3. **In-App Online Update Smoke Test (`/admin/update`)**: On a staging native SectorTail instance running the previous version, click **Check for Updates** and confirm:
   - `release_published: true`, `latest_version` matches the new release, and `has_update: true` (when testing from an older version).
   - `release_notes` renders cleanly in `ReleaseNotesBox` with no broken formatting.
   - `download_url` resolves to `SectorTail-v<version>.zip` and `checksum_url` resolves to `SectorTail-v<version>.zip.sha256`.
   - Applying the update completes snapshot creation (`data/update_backups/`), build, and exit code `42` restart cleanly, and `rollback.sh` / `rollback.bat` remains functional.
4. **Incident Recovery After Release**: If a critical regression is discovered post-publication:
   - Temporarily remove the **Latest** designation (or mark as pre-release) on GitHub Releases with a clear warning banner so auto-checks stop offering the affected build.
   - Direct native users to [`updating-and-rollback.md`](updating-and-rollback.md) (`/admin/update` snapshot restore or `bash rollback.sh` / `rollback.bat`).
   - Ship the fix cleanly under a new patch version (`vX.Y.(Z+1)`) following Sections 2–6.
