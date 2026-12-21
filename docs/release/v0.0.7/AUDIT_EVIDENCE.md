# SectorTail v0.0.7 Release Audit & Verification Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.7 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Audit Scope & Integrity Policy

- **Target Branch State**: `dev` (comparing against `origin/main` for the `v0.0.7` release candidate).
- **Evidence Standard**: All pass counts, hashes, timings, and results below come strictly from commands executed directly against the `0.0.7` working tree. Environments requiring Windows CI runners, a live Docker daemon, Android Termux runtime, live Discord/Mojang/GeyserMC external traffic, live `/opt/sectortail` restarts, or GitHub release triggers remain explicitly tracked under `[Unverified]`.

---

## 2. Directly Observed Verification Evidence (`[Verified]`)

| Audit Check / Suite | Command Executed | Observed Result |
|---|---|---|
| **SSOT Metadata Sync & Idempotency** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` + `git diff --exit-code` on 5 synced manifests | Exit `0` — All `9` targets match `data/app-info.json` (`name=SectorTail`, `version=0.0.7`, `license=GPL-3.0-or-later`); repeat run produced 0 additional diffs |
| **Backend Ruff Lint** | `.venv/bin/ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **Backend Pytest Full Suite & Low-Uptime Parity** | `.venv/bin/python -m pytest -W default backend/tests`, clean-room Python `3.12.16` (`uv`), and `test_protocol_ping_and_capabilities.py` on Python `3.11.7`/`3.12.16`/`3.13.16`/`3.15.0` | Exit `0` — `786 passed, 100 warnings in 83.91s` on `.venv` Python `3.15.0`, `786 passed, 9 warnings in 82.24s` on clean-room Python `3.12.16`, and `6 passed` on all four Python versions simulating `time.monotonic() < 300s` |
| **Python Dependency Vulnerability Audit** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache` on `backend/requirements.txt` & `backend/requirements-termux.txt` | Exit `0` — `No known vulnerabilities found` for both manifests |
| **Config & Comment Governance** | `python3 scripts/check_config.py && python3 scripts/check_comments.py --strict` | Exit `0` — `check_config` passed; `check_comments` audited `866` files with zero violations |
| **SPDX, i18n & Design Tokens** | `python3 scripts/check_spdx.py && python3 scripts/check_i18n.py && python3 scripts/check_design.py` | Exit `0` — `check_spdx` `891` files; `check_i18n` `en_US=6943` / `ja_JP=6943` keys (`1227` paired fallbacks, `0` missing); `check_design` passed |
| **Bilingual Doc & PR Diff Sync** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` & `check_docs_sync.py --check-git-diff origin/main` | Exit `0` — All `77` active EN/JA documentation pairs (`v0.0.1`–`v0.0.7` and all `20` permanent guides) pass with zero issues and zero one-sided PR diffs |
| **Shell Syntax, Stdlib CLI & Compose** | `bash -n *.sh deploy/*.sh`, `python3 -S scripts/rollback_update.py --help`, `docker compose config --quiet` | Exit `0` (`12` POSIX scripts verified) |
| **Frontend Build, Unit & License Suite** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `607` packages (`608` audited), `0` high/critical CVEs (`1` low in `minimatch`, `2` moderate in `semver`/`@serwist/next`), `tsc` & `eslint` passed, Vitest `23` files / `80` tests passed, Next.js build (`40` route entries / `29` static pages generated + `/sw.js`), `validate-licenses.js` `0 error(s) / 0 warning(s)`, CycloneDX `1.6` SBOM generated |
| **Playwright Browser E2E** | `cd frontend && npm run test:e2e` (`0.0.7`) | Exit `0` — `4 passed (22.6s)` |
| **Release Archive, SBOM & Checksum Dry-Run** | Exact `release.yml` packaging: `build_release_archive` + `inspect_archive_file` + `cyclonedx-py --sv 1.6 --validate` + `cyclonedx-npm --sv 1.6` + `sha256sum -c` | Exit `0` — `SectorTail-v0.0.7.zip` (`879` files, root `SectorTail-v0.0.7/`, `version=0.0.7`, mandatory files present, dev/`backend/tests/`/`docs/release/` excluded, `sha256=29dd0a0387bc677ee54d729ac562b233b3f77e85a987b95225f946629465cee4`), Python SBOM (`80` components), Node SBOM (`670` components), `SHA256SUMS.txt` & `.sha256` verified `OK`, cleaned up afterward (`rm -rf dist`) |

---

## 3. Unverified Environment & Infrastructure Boundaries (`[Unverified]`)

- `[Unverified: Full Docker image build (docker build -t sectortail:ci-test .), reason: local Docker daemon socket is not running in this environment (DOCKER_DAEMON=DOWN), how to verify: check security-and-container in GitHub Actions after dev push or build on a Docker host]`
- `[Unverified: Windows CI matrix (windows-latest Python 3.11/3.13, windows-latest Node 20.18/22, setup-windows.ps1, start-windows-*.bat) and Android Termux hardware run (setup-termux.sh, start-termux-prod.sh), reason: workspace OS is Linux without Windows or Termux hardware, how to verify: observe CI matrix after dev push/PR and run on Termux]`
- `[Unverified: Live external Mojang Bedrock download API, mc-heads.net / GeyserMC avatar lookups, Discord Bot/Webhook REST delivery, staging /admin/update (v0.0.6 -> v0.0.7), and GitHub Actions release.yml execution on tag v0.0.7, reason: automated tests mock external HTTP calls, host services are untouched, and commit/push/PR/tag are performed manually by the maintainer, how to verify: confirm CI + PR checks, merge dev -> main, tag v0.0.7, confirm 5 release assets, and smoke-test staging]`
