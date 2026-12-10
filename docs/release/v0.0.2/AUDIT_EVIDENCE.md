# SectorTail v0.0.2 Release Audit & Verification Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.2 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope & Integrity Guarantees

- **Release Branch State**: `dev` targeting `origin/main` (`v0.0.1` baseline -> `v0.0.2`).
- **Audit Standard**: All passing counts below reflect directly observed tool executions on the `0.0.2` working tree; checks requiring privileged host access, Windows runners, or GitHub release triggers are marked `[Unverified]` rather than extrapolated.

---

## 2. Observed Verification Evidence (`[Verified]`)

| Check / Suite | Exact Command | Observed Output |
|---|---|---|
| **SSOT Metadata Sync** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0` — `All 9 target files are perfectly synchronized with data/app-info.json (name=SectorTail, version=0.0.2, license=GPL-3.0-or-later)` |
| **Backend Ruff Lint** | `ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **Backend Pytest Suite** | `.venv/bin/python -m pytest -W default backend/tests` & clean-room Python `3.12.16` | Exit `0` — `736 passed` on both `.venv` (Python `3.15`) and clean-room `3.12.16` (`6 warnings in 84.02s`; includes 8 tests in [`test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py) and `6` tests in [`test_dashboard.py`](../../../backend/tests/test_dashboard.py)) |
| **Python Dep Audit** | `uvx pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements.txt --progress-spinner=off` (& `requirements-termux.txt`) | Exit `0` — `No known vulnerabilities found` (both manifests) |
| **Config & Comment Checks** | `python3 scripts/check_config.py && python3 scripts/check_comments.py --strict` | Exit `0` — `check_config` unified/secure; `check_comments` audited `806` files with 0 violations |
| **SPDX, i18n & Design** | `python3 scripts/check_spdx.py && python3 scripts/check_i18n.py && python3 scripts/check_design.py` | Exit `0` — `check_spdx` `829` files; `check_i18n` `6424`/`6424` keys (`1184` fallback pairs, `0` missing); `check_design` clean |
| **Bilingual Doc Sync & PR Diff** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` & PR diff check vs `origin/main` | Exit `0` — `45` EN/JA pairs (`12` `v0.0.1` + `6` `v0.0.2` + `27` permanent/governance), `0` broken links, `0` one-sided diffs (includes Python `3.12` CI parity updates in `ci.yml`, `AGENTS`, and `release-guide.md`) |
| **Shell Syntax & Compose** | `bash -n install-ubuntu-service.sh start-ubuntu-prod.sh setup-ubuntu.sh rollback.sh && docker compose config --quiet` | Exit `0` |
| **Frontend Suite** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `607` packages, `0` high/critical CVEs (`1` low), `13` Vitest files / `35` tests passed (`2.22s`), Next.js `16.4.6` build ok, `0 error(s) / 0 warning(s)` licenses |
| **Release Archive Dry-Run** | `services.update_archive.build_release_archive(..., "0.0.2")` | Exit `0` — `SectorTail-v0.0.2.zip` (`830` files, root `SectorTail-v0.0.2/`, excludes `backend/tests/`, `docs/release/`, and legacy two-unit `.service` files) |

---

## 3. Unverified Runtime Boundaries (`[Unverified]`)

- `[Unverified: End-to-end execution of sudo bash install-ubuntu-service.sh creating OS user sectortail and starting sectortail.service under PID 1 systemd, reason: workspace lacks non-interactive root sudo / systemd service mutation access, how to verify: Run 'sudo bash install-ubuntu-service.sh' on Ubuntu 22.04/24.04 and inspect 'sudo systemctl status sectortail.service' and 'sudo journalctl -u sectortail.service -n 50']`
- `[Unverified: Full Docker image build ('docker build -t sectortail:ci-test .') and Playwright E2E ('npm run test:e2e') on v0.0.2 working tree, reason: deferred to GitHub Actions CI pipeline for the v0.0.2 release PR/tag run, how to verify: Run 'docker build -t sectortail:ci-test .' and '(cd frontend && npm run test:e2e)' or verify green CI checks on PR]`
- `[Unverified: Native Windows CI run and live GitHub Actions release.yml 5-asset generation for v0.0.2, reason: requires pushing dev, merging to main, and pushing tag v0.0.2 via GitHub Desktop/Web UI, how to verify: Inspect GitHub Actions PR & release workflow runs after push]`
