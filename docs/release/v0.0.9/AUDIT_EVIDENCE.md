# SectorTail v0.0.9 Release Audit & Verification Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.9 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Audit Scope & Integrity Policy

- **Target Branch State**: `dev` (comparing against `origin/main` `v0.0.8` baseline for the `v0.0.9` release candidate).
- **Evidence Standard**: All pass counts, hashes, timings, and results below come strictly from commands executed directly against the `0.0.9` working tree. Windows CI runners, a live Docker daemon build, Android Termux runtime checks, live Bedrock/Java/Discord runtime E2E, and post-tag GitHub Actions release publishing remain explicitly tracked under `[Unverified]`.

---

## 2. Directly Observed Verification Evidence (`[Verified]`)

| Audit Check / Suite | Command Executed | Observed Result |
|---|---|---|
| **SSOT Metadata Sync & Idempotency** | `node frontend/scripts/sync-app-info.js` (twice) + `python3 scripts/check_app_info_sync.py` + `git diff --stat` | Exit `0` — All `9` targets match `data/app-info.json` (`name=SectorTail`, `version=0.0.9`, `license=GPL-3.0-or-later`); `package-lock.json` `inBundle` additions = `0`, `lockfileVersion: 3` |
| **Backend Ruff Lint** | `ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **Backend Pytest Full Suite & Multi-Python Parity** | `.venv/bin/python -m pytest -W default backend/tests`, clean-room Python `3.12.16` (`uv`), and targeted `62`-test subset on Python `3.11.7` / `3.13.16` | Exit `0` — `796 passed, 99 warnings in 104.21s` (`.venv` Python `3.15.0`), `796 passed, 9 warnings in 113.97s` (clean-room Python `3.12.16`), `62 passed, 1 warning in 17.88s` (Python `3.11.7`), `62 passed in 17.51s` (Python `3.13.16`) |
| **Python Dependency Vulnerability Audit** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940` on `backend/requirements.txt` & `backend/requirements-termux.txt` | Exit `0` — `No known vulnerabilities found, 1 ignored` for both manifests (unpatched upstream `Pillow 13.0.0`, unused `PIL.ImageMath` path) |
| **Config, Comment, SPDX, i18n & Design Governance** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py` | Exit `0` — `check_config` passed; `check_comments` `871` files; `check_spdx` `898` files; `check_i18n` `en_US=6959` / `ja_JP=6959` keys (`1238` paired fallbacks, `0` missing); `check_design` passed |
| **Bilingual Doc & PR Diff Sync** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` & `--check-git-diff origin/main` + working-tree parity check | Exit `0` — All `89` active EN/JA documentation pairs (`v0.0.1`–`v0.0.9` and all `20` permanent guides) pass with zero issues and zero one-sided diffs |
| **Shell Syntax, Stdlib CLI & Compose** | `bash -n *.sh deploy/*.sh`, `python3 -S scripts/rollback_update.py --help`, `docker compose config --quiet` | Exit `0` (`12` POSIX scripts verified) |
| **Frontend CI, Unit, Build & License Suite** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `577` packages (`578` audited), `0` high/critical/low CVEs (`2` moderate pre-existing `semver`/`@serwist/next`), `tsc` & `eslint` passed with `0` errors/warnings, Vitest `25` files / `86` tests passed on `happy-dom` (`4.94s`), Next.js build compiled in `7.9s` (`29/29` static pages in `474ms`), `validate-licenses.js` `0 error(s) / 0 warning(s)` (`557` Node licenses), CycloneDX `1.6` SBOM generated |
| **Playwright Browser E2E** | `cd frontend && npm run test:e2e` (standalone, `0.0.9`) | Exit `0` — `5 passed (1.4m)` (note: initial run under concurrent pytest CPU load hit a `180s` `networkidle` timeout on test #5 `/dashboard`; clean standalone rerun passed all 5 tests including 29 direct GET HTTP `200` routes and 3 F5 reloads) |
| **Release Archive, Extracted Build, SBOM & Checksum Dry-Run** | Exact `release.yml` logic: `build_release_archive` + `inspect_archive_file` + extracted-archive `next build` + `cyclonedx-py --sv 1.6 --validate` + `cyclonedx-npm --sv 1.6` + `sha256sum -c` | Exit `0` — `SectorTail-v0.0.9.zip` (`899` files, `39` pages, `5` log components, root `SectorTail-v0.0.9/`, `sha256=f0372fb02993b4225cead64eea6576d37f570868a04e5a03e7f41321e1c3f334`); extracted `next build` emitted `39` routes (`29/29` static pages in `663ms`); Python SBOM (`80` components from clean Python `3.12.16` `backend/requirements.txt` venv); Node SBOM (`642` components); `SHA256SUMS.txt` & `.sha256` verified `OK`; temp dirs removed |

---

## 3. Unverified Environment & Infrastructure Boundaries (`[Unverified]`)

- `[Unverified: Full Docker image build (docker build -t sectortail:ci-test .), reason: local Docker daemon socket is not running in this environment (DOCKER_DAEMON=DOWN), how to verify: inspect security-and-container in GitHub Actions after dev push or build on a Docker host]`
- `[Unverified: Windows CI matrix (windows-latest Python 3.11/3.13, windows-latest Node 20.18/22, setup-windows.ps1, start-windows-*.bat) and Android Termux hardware run (setup-termux.sh, start-termux-prod.sh), reason: workspace OS is Linux without Windows or Termux hardware, how to verify: observe CI matrix after dev push/PR and run on Termux]`
- `[Unverified: Live runtime E2E against real Bedrock/Java/proxy servers, Discord API, and upstream avatar APIs (GeyserMC, mcprofile.io, mc-api.io), plus live staging v0.0.8 -> v0.0.9 /admin/update and GitHub Actions release.yml execution on tag v0.0.9, reason: no live game servers/Discord tokens and commit/push/PR/tag are performed by the maintainer, how to verify: merge dev -> main, push tag v0.0.9, confirm 5 release assets, and smoke-test staging]`
