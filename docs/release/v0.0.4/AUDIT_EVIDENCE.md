# SectorTail v0.0.4 Release Audit & Verification Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.4 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Audit Scope & Integrity Policy

- **Target Branch State**: `dev` (comparing against `origin/main` `v0.0.3` for the `v0.0.4` release candidate).
- **Evidence Standard**: All pass counts, hashes, timings, and results below come strictly from commands executed directly against the `0.0.4` working tree. Environments requiring Windows CI runners, a live Docker daemon, live host restarts, or GitHub release triggers remain explicitly tracked under `[Unverified]`.

---

## 2. Directly Observed Verification Evidence (`[Verified]`)

| Audit Check / Suite | Command Executed | Observed Result |
|---|---|---|
| **SSOT Metadata Sync** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0` — All `9` targets match `data/app-info.json` (`name=SectorTail`, `version=0.0.4`, `license=GPL-3.0-or-later`) |
| **Backend Ruff Lint** | `ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **Backend Pytest Full Suite** | `.venv/bin/python -m pytest -W default backend/tests` & clean-room Python `3.12.16` | Exit `0` — `754 passed` on `.venv` Python `3.15.0` and `754 passed, 9 warnings in 74.10s` on clean-room Python `3.12.16` |
| **Python Dependency Vulnerability Audit** | `uvx pip-audit --cache-dir /tmp/pip-audit-cache` on `backend/requirements.txt` & `backend/requirements-termux.txt` | Exit `0` — `No known vulnerabilities found` for both manifests |
| **Config & Comment Governance** | `python3 scripts/check_config.py && python3 scripts/check_comments.py --strict` | Exit `0` — `check_config` passed; `check_comments` audited `816` files with zero violations |
| **SPDX, i18n & Design Tokens** | `python3 scripts/check_spdx.py && python3 scripts/check_i18n.py && python3 scripts/check_design.py` | Exit `0` — `check_spdx` `841` files; `check_i18n` `6453`/`6453` keys (`1211` paired fallbacks, `0` missing); `check_design` passed |
| **Bilingual Doc & PR Diff Sync** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` & `check_docs_sync.py --check-git-diff origin/main` | Exit `0` — All `58` active EN/JA documentation pairs (`v0.0.1`, `v0.0.2`, `v0.0.3`, `v0.0.4`, and permanent/ops docs) pass with zero structural mismatches, zero broken links, and zero one-sided PR diffs |
| **Shell Syntax & Docker Compose** | `bash -n` on all `9` POSIX scripts + `docker compose config --quiet` | Exit `0` |
| **Frontend Build, Unit & License Suite** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `607` packages, `0` high/critical CVEs (`1` low), `tsc` & `eslint` passed, Vitest `17` files / `48` tests passed (`SystemUpdateAndReauthFlow.test.tsx` `5` tests included), Next.js build (`38` routes), `validate-licenses.js` `0 error(s) / 0 warning(s)`, CycloneDX `1.6` SBOM generated |
| **Playwright Browser E2E** | `cd frontend && npm run test:e2e` (`/usr/bin/google-chrome`, `0.0.4`) | Exit `0` — `4 passed (19.6s)` |
| **Release Archive Dry-Run** | `services.update_archive.build_release_archive(..., "0.0.4")` | Exit `0` — `SectorTail-v0.0.4.zip` (`838` files, root `SectorTail-v0.0.4/`, `sha256=dd311e11e2676ceccbbf07a515f023fc572d40d46390eecbb6722fe2f1e56fd3`), cleaned up afterward (`rm -rf dist`) |

---

## 3. Unverified Environment & Infrastructure Boundaries (`[Unverified]`)

- `[Unverified: Full Docker image build (docker build -t sectortail:ci-test .), reason: local Docker Desktop daemon socket is not running in this environment, how to verify: check security-and-container in GitHub Actions after dev push or build on a Docker host]`
- `[Unverified: Windows CI matrix (windows-latest Python 3.11/3.13, windows-latest Node 20.18/22, recover-admin.bat) and Android Termux hardware run, reason: workspace OS is Linux without Windows or Termux hardware, how to verify: observe CI matrix after dev push and PR creation]`
- `[Unverified: End-to-end live browser /admin/update self-update test on a CLI-upgraded v0.0.4+ staging instance and live GitHub Actions release.yml execution on v0.0.4 tag, reason: active host services are untouched, v0.0.1-v0.0.3 cannot self-update via Web UI, and commit/push/PR/tag are performed manually by the maintainer, how to verify: upgrade staging to v0.0.4 via CLI/installer/Docker after publishing v0.0.4, confirm 5 release assets, and smoke-test /admin/update]`
