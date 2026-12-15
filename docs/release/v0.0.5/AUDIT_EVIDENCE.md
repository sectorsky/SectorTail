# SectorTail v0.0.5 Release Audit & Verification Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.5 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Audit Scope & Integrity Policy

- **Target Branch State**: `dev` (comparing against `origin/main` `v0.0.4` for the `v0.0.5` release candidate).
- **Evidence Standard**: All pass counts, hashes, timings, and results below come strictly from commands executed directly against the `0.0.5` working tree. Environments requiring Windows CI runners, a live Docker daemon, live host restarts, or GitHub release triggers remain explicitly tracked under `[Unverified]`.

---

## 2. Directly Observed Verification Evidence (`[Verified]`)

| Audit Check / Suite | Command Executed | Observed Result |
|---|---|---|
| **SSOT Metadata Sync** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0` — All `9` targets match `data/app-info.json` (`name=SectorTail`, `version=0.0.5`, `license=GPL-3.0-or-later`) |
| **Backend Ruff Lint** | `.venv/bin/ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **Backend Pytest Full Suite** | `.venv/bin/python -m pytest -W default backend/tests` & clean-room Python `3.12` | Exit `0` — `758 passed` on `.venv` Python and `758 passed, 10 warnings in 74.22s` on clean-room Python `3.12` |
| **Python Dependency Vulnerability Audit** | `uv run --no-project --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache` on `backend/requirements.txt` & `backend/requirements-termux.txt` | Exit `0` — `No known vulnerabilities found` for both manifests |
| **Config & Comment Governance** | `python3 scripts/check_config.py && python3 scripts/check_comments.py --strict` | Exit `0` — `check_config` passed; `check_comments` audited `818` files with zero violations |
| **SPDX, i18n & Design Tokens** | `python3 scripts/check_spdx.py && python3 scripts/check_i18n.py && python3 scripts/check_design.py` | Exit `0` — `check_spdx` `843` files; `check_i18n` `6465`/`6465` keys (`1223` paired fallbacks, `0` missing); `check_design` passed |
| **Bilingual Doc & PR Diff Sync** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` & `check_docs_sync.py --check-git-diff origin/main` | Exit `0` — All `65` active EN/JA documentation pairs (`v0.0.1`–`v0.0.5` and all `20` permanent guides) pass with zero issues and zero one-sided PR diffs |
| **Shell Syntax & Docker Compose** | `bash -n` on `12` POSIX scripts + `docker compose config --quiet` | Exit `0` |
| **Frontend Build, Unit & License Suite** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `607` packages, `0` high/critical CVEs (`1` low), `tsc` & `eslint` passed, Vitest `18` files / `52` tests passed (`TriageAndNotificationCleanup.test.tsx` `3` tests included), Next.js build (`38` routes / `29` static pages), `validate-licenses.js` `0 error(s) / 0 warning(s)`, CycloneDX `1.6` SBOM generated |
| **Playwright Browser E2E** | `cd frontend && npm run test:e2e` (`0.0.5`) | Exit `0` — `4 passed (18.8s)` |
| **Release Archive Dry-Run** | `services.update_archive.build_release_archive(..., "0.0.5")` | Exit `0` — `SectorTail-v0.0.5.zip` (`841` files, root `SectorTail-v0.0.5/`, `sha256=67da197d8f3080697ca296b12f9760e41548f48ebd704f0c97e9b39eca8091e1`), cleaned up afterward (`rm -rf dist`) |

---

## 3. Unverified Environment & Infrastructure Boundaries (`[Unverified]`)

- `[Unverified: Full Docker image build (docker build -t sectortail:ci-test .), reason: local Docker Desktop daemon socket is not running in this environment, how to verify: check security-and-container in GitHub Actions after dev push or build on a Docker host]`
- `[Unverified: Windows CI matrix (windows-latest Python 3.11/3.13, windows-latest Node 20.18/22, start-windows-*.bat, recover-admin.bat) and Android Termux hardware run, reason: workspace OS is Linux without Windows or Termux hardware, how to verify: observe CI matrix after dev push and PR creation]`
- `[Unverified: End-to-end live browser Web UI /admin/update upgrade (v0.0.4 -> v0.0.5), live GitHub Actions release.yml execution on v0.0.5 tag, and post-release runtime verification on staging, reason: active host services are untouched and commit/push/PR/tag are executed manually by the maintainer, how to verify: push dev, merge PR after all checks pass, tag v0.0.5, confirm 5 release assets, and smoke-test /admin/update + incomplete server deletion/retry on staging]`
