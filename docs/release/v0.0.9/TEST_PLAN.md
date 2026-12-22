# SectorTail v0.0.9 Quality Assurance & Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.9 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose & Evidence Policy

This Test Plan defines the automated and manual verification gates for **SectorTail `v0.0.9`**. Every recorded result strictly separates directly executed outputs (`[Verified]`) from Windows CI runners, live Docker daemon builds, Android Termux runtime checks, live Bedrock/Java/Discord runtime smoke checks, and post-tag GitHub Actions release publishing (`[Unverified]` / `[Human]`).

---

## 2. Automated Test Coverage Added or Updated for `v0.0.9`

### 2.1 Backend Test Suites (`backend/tests/`)
1. **[`test_v009_discord_placeholders_and_credentials.py`](../../../backend/tests/test_v009_discord_placeholders_and_credentials.py)** (`5` tests): Verifies Bedrock end-to-end placeholder propagation & FIFO ordering across consecutive joins, Java 9-edition + 4-proxy log parsing & `read_server_max_players_for_type`, pure-BDS secondary avatar lookups & allowlisting, `_LATEST_METRICS` / 0-online no-stale-leak / `backup_run_profile` detail / empty Markdown Embed pruning / `alert_notify` formatting & test `server_name`, and Bot credential linking (migration, 400/403 rejection, legacy token clearing, `default_channel_id` fallback, 409 delete guard, disable stop, active-only token rotation restart, dashboard count, FK-safe delete).
2. **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: Added `test_v008_to_v009_upgrade_migration_legacy_token_and_rollback` verifying `SectorTail-v0.0.9.zip` contents (all 39 pages, 5 log components, `DiscordBotTokenSourceField.tsx`, `useBotCredentialOptions.ts`, zero dev leaks), `v0.0.8` -> `v0.0.9` clean sync preserving `data/lang/custom_XX.json` & runtime data, idempotent `discord_bot_credential_id` DB migration with legacy token compatibility, and snapshot rollback.

### 2.2 Frontend Unit & Browser E2E Suites (`frontend/`)
1. **[`DiscordBotTokenSourceAndSettings.test.tsx`](../../../frontend/src/__tests__/DiscordBotTokenSourceAndSettings.test.tsx)** (`3` tests): Verifies mode toggle, channel fallback hint, disabled/missing warnings (even when `options.length === 0`), empty-state shortcut, dirty tracking & payload builders, "In use" badges on `DiscordCredentialsPanel`, and `bedrock_version` live-preview forwarding across all 3 preview components.
2. **Runtime Migration to `happy-dom`** ([`vitest.config.ts`](../../../frontend/vitest.config.ts), [`vitest.setup.ts`](../../../frontend/vitest.setup.ts)): All `25` unit test files (`86` tests) run cleanly under `happy-dom@^21.0.4` with zero unhandled rejections.
3. **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)** (`5` Playwright tests): Verifies auth redirect, AboutAppModal OSS licenses (`557` Node packages), security/layout checks, Hangar/SpigotMC/Datapacks, and client/direct/reload HTTP `200` checks across core & admin routes.

---

## 3. Mandatory Pre-Release Verification Matrix

| Gate Category | Command | Required Outcome | Target Platform |
|---|---|---|---|
| **SSOT Sync & Idempotency** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`, `version=0.0.9`, 9 targets synced, repeat run causes 0 diff | Cross-platform |
| **Backend Lint & Multi-Python Suite** | `ruff check backend scripts`, `.venv` full `pytest`, clean-room Python `3.12` full `pytest`, targeted Python `3.11`/`3.13` `pytest` | Exit `0`, all `796` tests pass cleanly (`62` targeted on `3.11`/`3.13`) | Linux & Windows CI |
| **Python Vulnerability Audit** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --ignore-vuln CVE-2026-137940 -r backend/requirements*.txt` | Exit `0`, `No known vulnerabilities found, 1 ignored` | Cross-platform |
| **Static Compliance & Stdlib Check** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `--check-git-diff origin/main`, `python3 -S scripts/rollback_update.py --help` | All Exit `0`, zero broken links or one-sided PR diffs | Repository-wide |
| **Shell Syntax & Compose** | `bash -n *.sh deploy/*.sh` + `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend CI, E2E & Licenses** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`, `0` high/critical CVEs, `0` license errors/warnings, `25` files / `86` tests, `5 passed` E2E | Linux & Windows CI |
| **Extracted-Archive Build, SBOM & Checksum Dry-Run** | Exact `release.yml` build (`SectorTail-v0.0.9.zip`), extracted `next build` verifying `.next/app-path-routes-manifest.json`, CycloneDX `1.6` Python/Node SBOMs, `sha256sum -c` | All 39 pages, 5 log components & new Discord files packaged/emitted, zero dev/test leaks, digests verified `OK` | Linux / CI |

---

## 4. Host & Post-Release Unverified Boundaries

- Full container image build (`docker build -t sectortail:ci-test .`) on a live Docker daemon (verified via GitHub Actions `security-and-container` when daemon unavailable locally).
- Native Windows CI (`windows-latest` Python `3.11`/`3.13`, Node `20.18`/`22`, `setup-windows.ps1`, `start-windows-*.bat`) and Android Termux runtime checks (`setup-termux.sh`, `start-termux-prod.sh`).
- Live staging `v0.0.8` -> `v0.0.9` Web UI `/admin/update` smoke verification, live Bedrock/Java/proxy + Discord Bot credential rotation E2E, and `.github/workflows/release.yml` 5-asset publishing on tag `v0.0.9`.
