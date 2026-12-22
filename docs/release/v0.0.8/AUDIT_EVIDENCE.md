# SectorTail v0.0.8 Release Audit & Verification Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.8 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Audit Scope & Integrity Policy

- **Target Branch State**: `dev` (comparing against `origin/main` `v0.0.7` baseline for the `v0.0.8` release candidate).
- **Evidence Standard**: All pass counts, hashes, timings, and results below come strictly from commands executed directly against the `0.0.8` working tree. Windows CI runners, a live Docker daemon build, Android Termux runtime checks, live staging CLI upgrades, and post-tag GitHub Actions release publishing remain explicitly tracked under `[Unverified]`.

---

## 2. Directly Observed Verification Evidence (`[Verified]`)

| Audit Check / Suite | Command Executed | Observed Result |
|---|---|---|
| **SSOT Metadata Sync & Idempotency** | `node frontend/scripts/sync-app-info.js` (twice) + `python3 scripts/check_app_info_sync.py` + `git diff frontend/package-lock.json` | Exit `0` — All `9` targets match `data/app-info.json` (`name=SectorTail`, `version=0.0.8`, `license=GPL-3.0-or-later`); `package-lock.json` updated root `"version"` fields only (`2` lines) |
| **Backend Ruff Lint** | `.venv/bin/ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **Backend Pytest Full Suite & Multi-Python Parity** | `.venv/bin/python -m pytest -W default backend/tests`, clean-room Python `3.12.16` (`uv`), and targeted `40`-test subset (`test_system_update.py`, `test_core_reliability_platform_and_updater.py`, `test_qa_audit_scripts.py`, `test_app_info.py`) on Python `3.11.7` / `3.13.16` | Exit `0` — `790 passed, 100 warnings in 72.55s` (`.venv` Python `3.15.0`), `790 passed, 9 warnings in 77.83s` (clean-room Python `3.12.16`), `40 passed, 1 warning in 2.18s` (Python `3.11.7`), `40 passed, 1 warning in 2.12s` (Python `3.13.16`) |
| **Python Dependency Vulnerability Audit** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache` on `backend/requirements.txt` & `backend/requirements-termux.txt` | Exit `0` — `No known vulnerabilities found` for both manifests |
| **Config, Comment, SPDX, i18n & Design Governance** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py` | Exit `0` — `check_config` passed; `check_comments` `867` files; `check_spdx` `893` files; `check_i18n` `en_US=6943` / `ja_JP=6943` keys (`1227` paired fallbacks, `0` missing); `check_design` passed |
| **Bilingual Doc & PR Diff Sync** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` & `--check-git-diff origin/main` + combined working-tree parity check | Exit `0` — All `83` active EN/JA documentation pairs (`v0.0.1`–`v0.0.8` and all `20` permanent guides) pass with zero issues and zero one-sided diffs |
| **Shell Syntax, Stdlib CLI & Compose** | `bash -n *.sh deploy/*.sh`, `python3 -S scripts/rollback_update.py --help`, `docker compose config --quiet` | Exit `0` (`12` POSIX scripts verified) |
| **Frontend CI, Unit, Build & License Suite** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `607` packages (`608` audited), `0` high/critical CVEs (`1` low `minimatch`, `2` moderate `semver`/`@serwist/next`), `tsc` & `eslint` passed with `0` errors/warnings, Vitest `24` files / `83` tests passed, Next.js build (`29/29` static pages in `518ms`), `validate-licenses.js` `0 error(s) / 0 warning(s)`, CycloneDX `1.6` SBOM generated |
| **Playwright Browser E2E** | `cd frontend && npm run test:e2e` (`0.0.8`) | Exit `0` — `5 passed (1.6m)` (includes client nav, 29 direct GET HTTP `200` routes, and 3 F5 reloads without Next.js 404 or raw `i18n:` keys) |
| **Release Archive, Extracted Build, SBOM & Checksum Dry-Run** | Exact `release.yml` logic: `build_release_archive` + `inspect_archive_file` + extracted-archive `next build` + `cyclonedx-py --sv 1.6 --validate` + `cyclonedx-npm --sv 1.6` + `sha256sum -c` | Exit `0` — `SectorTail-v0.0.8.zip` (`897` files, `14` mandatory (`13` `REQUIRED_ARCHIVE_FILES` + `README.ja.md`), `39` pages, `5` log components, root `SectorTail-v0.0.8/`, `sha256=74401f556be76af9bc2729199466561c9f8b1825853fac53ed1df3234a3a317d`); extracted `next build` emitted `39` routes (`29/29` static pages in `348ms`); Python SBOM (`106` components in combined local dry-run venv containing `backend/requirements.txt` + `cyclonedx-bom`); Node SBOM (`670` components); `SHA256SUMS.txt` & `.sha256` verified `OK`; temp dirs removed |

---

## 3. Unverified Environment & Infrastructure Boundaries (`[Unverified]`)

- `[Unverified: Full Docker image build (docker build -t sectortail:ci-test .), reason: local Docker daemon socket is not running in this environment (DOCKER_DAEMON=DOWN), how to verify: check security-and-container in GitHub Actions after dev push or build on a Docker host]`
- `[Unverified: Windows CI matrix (windows-latest Python 3.11/3.13, windows-latest Node 20.18/22, setup-windows.ps1, start-windows-*.bat) and Android Termux hardware run (setup-termux.sh, start-termux-prod.sh), reason: workspace OS is Linux without Windows or Termux hardware, how to verify: observe CI matrix after dev push/PR and run on Termux]`
- `[Unverified: Live staging v0.0.7 -> v0.0.8 CLI upgrade, subsequent Web UI /admin/update smoke test, and GitHub Actions release.yml execution on tag v0.0.8, reason: commit/push/PR/tag are performed manually by the maintainer, how to verify: confirm CI + PR checks, merge dev -> main, tag v0.0.8, confirm 5 release assets, and smoke-test staging]`
