# SectorTail v0.0.3 Release Audit & Verification Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.3 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Audit Scope & Integrity Policy

- **Target Branch State**: `dev` (comparing against `origin/main` for the `v0.0.2` -> `v0.0.3` release candidate).
- **Evidence Standard**: All counts, hashes, timings, and statuses below come strictly from commands executed directly against the `0.0.3` working tree. Checks requiring Windows, Termux, Docker daemon, privileged host restarts, or GitHub release infrastructure are explicitly documented under `[Unverified]`.

---

## 2. Directly Observed Verification Evidence (`[Verified]`)

| Audit Check / Suite | Command Executed | Observed Result |
|---|---|---|
| **SSOT Metadata Sync** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0` — All `9` targets match `data/app-info.json` (`name=SectorTail`, `version=0.0.3`, `license=GPL-3.0-or-later`) |
| **Backend Ruff Lint** | `ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **Backend Pytest Full Suite** | `.venv/bin/python -m pytest -W default backend/tests` & clean-room Python `3.12.16` | Exit `0` — `753 passed, 96 warnings in 71.27s` on `.venv` Python `3.15.0`, and `753 passed, 9 warnings in 90.16s` on clean-room Python `3.12.16` (fresh temp DB + default `CORS_ORIGINS`) |
| **Python Dependency Vulnerability Audit** | `pip-audit --cache-dir /tmp/pip-audit-cache` on `backend/requirements.txt` & `backend/requirements-termux.txt` | Exit `0` — `No known vulnerabilities found` for both manifests |
| **Config & Comment Governance** | `python3 scripts/check_config.py && python3 scripts/check_comments.py --strict` | Exit `0` — `check_config` passed; `check_comments` verified `815` files with zero violations |
| **SPDX, i18n & Design Tokens** | `python3 scripts/check_spdx.py && python3 scripts/check_i18n.py && python3 scripts/check_design.py` | Exit `0` — `check_spdx` `840` files; `check_i18n` `6452`/`6452` keys (`1210` paired fallbacks, `0` missing); `check_design` passed |
| **Bilingual Doc & PR Diff Sync** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` & `check_docs_sync.py --check-git-diff origin/main` | Exit `0` — All active EN/JA documentation pairs (`v0.0.1`, `v0.0.2`, `v0.0.3`, and permanent/ops docs) pass with zero structural mismatches, zero broken links, and zero one-sided PR diffs |
| **Shell Syntax & Docker Compose** | `bash -n` on all `9` shell scripts + `docker compose config --quiet` | Exit `0` — Verified [`recover-admin.sh`](../../../recover-admin.sh), [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh), [`rollback.sh`](../../../rollback.sh), all `start-{ubuntu,termux}-*` scripts, and [`deploy/docker-entrypoint.sh`](../../../deploy/docker-entrypoint.sh) |
| **Frontend Build, Unit & License Suite** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `607` packages, `0` high/critical CVEs (`1` low), `tsc` & `eslint` passed, Vitest `16` files / `43` tests passed, Next.js build (`38` routes), `validate-licenses.js` `0 error(s) / 0 warning(s)`, CycloneDX `1.6` SBOM generated |
| **Playwright Browser E2E** | `cd frontend && npm run test:e2e` (`/usr/bin/google-chrome`) | Exit `0` — `4 passed (24.0s)` |
| **Release Archive Dry-Run** | `services.update_archive.build_release_archive(..., "0.0.3")` | Exit `0` — `SectorTail-v0.0.3.zip` (`838` files, root `SectorTail-v0.0.3/`, `sha256=8cb0ad01528e7544a4efcc0ca6f5e0e55c4643548422306f168530f237dffb49`), cleaned up afterward (`rm -rf dist`) |

---

## 3. Unverified Environment & Infrastructure Boundaries (`[Unverified]`)

- `[Unverified: Full Docker image build (docker build -t sectortail:ci-test .) with node:22-bookworm-slim, reason: local Docker Desktop daemon socket (/home/sectorsky-server/.docker/desktop/docker.sock) is not running in this environment, how to verify: observe security-and-container job in GitHub Actions after dev push or run 'docker build -t sectortail:ci-test .' on a Docker host]`
- `[Unverified: Windows runner CI execution (windows-latest Python 3.11/3.13, windows-latest Node 20.18/22, recover-admin.bat) and Android Termux hardware run, reason: workspace OS is Linux without Windows or Termux hardware, how to verify: run CI matrix on dev/PR and smoke-test native Windows/Termux launchers]`
- `[Unverified: Live host systemd service restart, live multi-instance port routing smoke test, and live GitHub Actions release.yml execution on v0.0.3 tag, reason: active host services must remain untouched and commit/push/PR/tag are performed manually by the maintainer, how to verify: complete the release runbook steps, confirm all CI checks and release.yml 5 artifacts, then smoke-test an updated instance]`
