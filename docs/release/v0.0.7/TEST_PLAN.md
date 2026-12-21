# SectorTail v0.0.7 Quality Assurance & Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.7 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose & Evidence Policy

This Test Plan defines the automated and manual verification gates for **SectorTail `v0.0.7`**. Every claim strictly separates directly executed verification outputs (`[Verified]`) from Windows CI runners, live Docker daemon builds, Android Termux runtime checks, live Discord/Mojang/GeyserMC external traffic, live host `/opt/sectortail` upgrades, and post-tag GitHub Actions release infrastructure (`[Unverified]` / `[Human]`).

---

## 2. Automated Test Coverage Added or Updated for `v0.0.7`

### 2.1 Backend Test Suites (`backend/tests/`)
1. **[`test_protocol_ping_and_capabilities.py`](../../../backend/tests/test_protocol_ping_and_capabilities.py)** (`6` tests): Covers 16-type capability definitions, Java SLP (TCP) and Bedrock RakNet Unconnected Ping (UDP) parsing, proxy/`mc_xbox_broadcast` `list` suppression, and cooldown-throttled drift reconciliation.
2. **[`test_bedrock_and_core_upgrade.py`](../../../backend/tests/test_bedrock_and_core_upgrade.py)** (`4` tests): Covers Mojang official links API resolution, Stable/Preview channel switching, safe warning-logged fallback on non-4-segment inputs, `mc_version` DB persistence, config protection, and `.bak` executable rollback.
3. **[`test_scheduler_player_join_and_discord_bot.py`](../../../backend/tests/test_scheduler_player_join_and_discord_bot.py)** (`5` tests): Covers anchored Bedrock/Java join/leave parsing, ANSI/`§` stripping, chat spoof blocking, 2000-line ring-buffer cursor continuity, `edge="rising"` single evaluation, Discord REST API v10 delivery, token normalization, channel override precedence, and HTTP error classification.
4. **[`test_scheduler_v2_complete.py`](../../../backend/tests/test_scheduler_v2_complete.py)** (`14` tests): Expanded coverage for `bypass_conditions`, `skipped` history persistence, `send_command` → `command` alias normalization, and `countdown_restart` cron alignment.
5. **[`test_discord_placeholders_and_delivery.py`](../../../backend/tests/test_discord_placeholders_and_delivery.py)** (`5` tests): Covers single-pass 42-placeholder resolution, safe `allowed_mentions`, 2D/3D avatar URLs + bounded caches, local `server-icon.png` multipart `attachment://server-icon.png`, and SSRF guards.
6. **[`test_discord_chat_relay_events_and_templates.py`](../../../backend/tests/test_discord_chat_relay_events_and_templates.py)** (`4` tests): Covers `discord_config_json` chat relay (`plain`/`embed`/`webhook_persona`), 6 event notification overrides, alert Embed delivery, built-in 17 templates, and DB custom template CRUD (`DiscordMessageTemplate`).
7. **[`test_console_websocket.py`](../../../backend/tests/test_console_websocket.py)** (`3` tests) & **[`test_cpu_quota_and_discord.py`](../../../backend/tests/test_cpu_quota_and_discord.py)** (`5` tests): Updated assertions matching shared presence snapshot and REST delivery behavior.

### 2.2 Frontend Unit Test Suites (`frontend/src/__tests__/`)
1. **[`DiscordPlaceholdersTemplatesAndPreview.test.tsx`](../../../frontend/src/__tests__/DiscordPlaceholdersTemplatesAndPreview.test.tsx)** (`8` tests): Covers per-field `+ Var` portal popover/bottom-sheet search, URL-field filtering, caret insertion, template overwrite confirmation, and live message/Embed previews.
2. **[`NonDiscordTipsAndPresets.test.tsx`](../../../frontend/src/__tests__/NonDiscordTipsAndPresets.test.tsx)** (`6` tests): Covers operator tooltips, presets, and starter cards across Scheduler, Alerts, Security, Network, Backups, Server, and Admin/Java settings.
3. **[`SchedulerTaskLayoutAndResponsiveUx.test.tsx`](../../../frontend/src/__tests__/SchedulerTaskLayoutAndResponsiveUx.test.tsx)** (`5` tests): Covers collapsible multi-task cards, 1-line summaries, Expand/Collapse All, hidden legacy `template` dropdown, `DiscordResponsiveWorkspace` tab/fullscreen preview, and `SchedulerProfileCard` task chips.

---

## 3. Mandatory Pre-Release Verification Matrix

| Gate Category | Command | Required Outcome | Target Platform |
|---|---|---|---|
| **SSOT Sync & Idempotency** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`, `version=0.0.7`, 9 targets synced, repeat run causes 0 diff | Cross-platform |
| **Backend Lint & Clean-Room Suite** | `ruff check backend scripts`, `.venv` Python, & clean-room Python `3.12` `pytest -W default backend/tests` | Exit `0`, all backend tests pass cleanly | Linux & Windows CI |
| **Python Vulnerability Audit** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements*.txt` | Exit `0`, `No known vulnerabilities found` | Cross-platform |
| **Static Compliance & Stdlib Check** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `--check-git-diff origin/main`, `python3 -S scripts/rollback_update.py --help` | All Exit `0`, `77` EN/JA pairs, zero broken links or one-sided PR diffs | Repository-wide |
| **Shell Syntax & Compose** | `bash -n *.sh deploy/*.sh` + `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend CI, E2E & Licenses** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`, `0` high/critical CVEs, `0` license errors/warnings | Linux & Windows CI |
| **Archive Dry-Run** | Build `SectorTail-v0.0.7.zip` via `services.update_archive.build_release_archive` | Valid root prefix (`SectorTail-v0.0.7/`), `version=0.0.7`, `backend/tests/` & `docs/release/` excluded | Linux / Windows |

---

## 4. Host & Post-Release Unverified Boundaries

- Full container image build (`docker build -t sectortail:ci-test .`) on a live Docker daemon (verified via GitHub Actions `security-and-container` when daemon unavailable locally).
- Native Windows CI (`windows-latest` Python `3.11`/`3.13`, Node `20.18`/`22`, `setup-windows.ps1`, `start-windows-*.bat`) and Android Termux runtime checks (`setup-termux.sh`, `start-termux-prod.sh`).
- Live external Mojang Bedrock download API, `mc-heads.net` / GeyserMC avatar lookup, Discord Bot/Webhook delivery, live staging `/admin/update` (`v0.0.6` -> `v0.0.7`), and `.github/workflows/release.yml` 5-asset publishing on tag `v0.0.7`.
