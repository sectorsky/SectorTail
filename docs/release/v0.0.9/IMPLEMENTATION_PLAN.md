# SectorTail v0.0.9 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.9 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Release Scope & Objectives

SectorTail **`v0.0.9`** resolves blank/missing dynamic Discord placeholders across **Bedrock Dedicated Server**, **9 Java editions**, and **4 proxies** (auditing all 42 Discord placeholders + 6 Discord→MC placeholders + scheduler task variables), introduces **per-server Discord Bot Credential Set reference linking** with full backward compatibility for legacy direct tokens, and hardens CI security audits (`happy-dom` replacing `jsdom`, `minimatch` override, documented temporary `Pillow` `CVE-2026-137940` ignore) across **Ubuntu / Linux**, **Windows 10/11**, **Docker**, and **Android Termux (Experimental)**:

- **Target SSOT ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.9"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`.
- **Base Comparison**: `origin/main` (`v0.0.8` baseline) -> `dev` (`v0.0.9` release candidate).
- **Upgrade Boundary**: Hosts already running **`v0.0.8`** can upgrade directly via Web UI `/admin/update` (online hosts automatically run `npm ci --include=dev` for `happy-dom`/`minimatch` and apply the idempotent `minecraft_servers.discord_bot_credential_id` migration; air-gapped offline hosts should pre-populate their npm cache). Hosts on **`v0.0.1`–`v0.0.7`** still require a one-time CLI/installer/Docker upgrade to bypass the pre-`v0.0.8` `apply_clean_sync()` source-exclusion defect.

---

## 2. Delivered Technical Changes

### 2.1 Dynamic Placeholder Propagation & Cross-Edition Audit
1. **End-to-End `trigger_meta` & FIFO Serialization ([`condition_eval.py`](../../../backend/services/scheduler_engine/condition_eval.py), [`legacy_resource_monitor.py`](../../../backend/services/scheduler_engine/legacy_resource_monitor.py), [`scheduler_service.py`](../../../backend/services/scheduler_service.py), [`task_executor.py`](../../../backend/services/scheduler_engine/task_executor.py), [`task_handler_discord.py`](../../../backend/services/scheduler_engine/task_handler_discord.py))**:
   - Propagated per-event `trigger_meta` across condition evaluation, confirmation pauses, task execution, and Discord delivery; drained oldest unconsumed events first (up to 16/tick) with `queue_if_running=True`, pre-acquiring the per-profile FIFO `asyncio.Lock` before the first `await` to eliminate `aiosqlite` reordering on rapid consecutive joins.
   - Fixed `profile.schedule_type`, non-existent `tracker.get_recent_events()`, circular imports in [`discord_placeholder_service.py`](../../../backend/services/discord_placeholder_service.py), and `inspect.signature` backward compatibility for `run_profile_tasks` callers.
2. **Bedrock, Java & Proxy Parsers + Multi-Tier Identity/Avatars ([`state_tracker.py`](../../../backend/services/scheduler_engine/state_tracker.py), [`log_event_bridge.py`](../../../backend/services/scheduler_engine/log_event_bridge.py), [`bedrock_players.py`](../../../backend/services/bedrock_players.py), [`discord_avatar_service.py`](../../../backend/services/discord_avatar_service.py))**:
   - Added bounded volatile `_player_identities` (LRU 512/server) and `_detected_versions`; hardened Bedrock `NO LOG FILE! - `, ms delimiters, `pfid`, `xuid: 0`, and `Version:` parsing; added Java `UUID of player` (Floodgate UUID→XUID), Geyser dotted/spaced names, Folia headers (preserving anti-spoofing), Velocity/BungeeCord/Geyser Standalone/WaterdogPE join/leave detection with 5s dedup, and `player.ban`/`player.whitelist_reject` regexes.
   - Added multi-tier pure-BDS XUID and avatar lookups (tracker cache → JSON → log reverse scan → GeyserMC → `mcprofile.io` / allowlisted Gamerpic → HTTP-200 `image/*`-verified `mc-api.io` FACE/HEAD → `MHF_Steve`).
3. **Full 42+6 Placeholder & Delivery Audit ([`metrics_service.py`](../../../backend/services/metrics_service.py), [`server_properties.py`](../../../backend/services/server_properties.py), [`backup_runtime.py`](../../../backend/services/backup_runtime.py), [`minecraft.py`](../../../backend/services/minecraft.py), [`discord_delivery_service.py`](../../../backend/services/discord_delivery_service.py), [`discord_service.py`](../../../backend/services/discord_service.py), [`alert_service.py`](../../../backend/services/alert_service.py), [`alert_notify.py`](../../../backend/services/alert_notify.py), [`dry_run_simulator.py`](../../../backend/services/scheduler_engine/dry_run_simulator.py))**:
   - Aligned `_LATEST_METRICS` keys, stopped 0-online `player_list` from leaking stale `player_presence` history, added `read_server_max_players_for_type`, propagated backup filename/size and crash `detail`, normalized Discord→MC `clean_content`/custom emojis, pruned empty Markdown-wrapped Embed fields, switched to `resolve_tz`, fixed `<60s` uptime formatting, and forwarded `bedrock_version` in frontend live preview cards.

### 2.2 Per-Server Discord Bot Credential Set Linking
- Added nullable indexed `minecraft_servers.discord_bot_credential_id` ([`models.py`](../../../backend/models.py), [`database.py`](../../../backend/database.py)), unified `resolve_server_bot_auth` / `validate_bot_credential_for_server` ([`discord_credentials.py`](../../../backend/services/discord_credentials.py)), `default_channel_id` fallback, HTTP `409 Conflict` delete guard (`in_use_by_servers`), disable auto-stop, active-only Bot restart on token rotation, `switched_to_cred` legacy token clearing on [`routers/servers.py`](../../../backend/routers/servers.py), clone clearing, and dashboard counting ([`dashboard_ops_builders.py`](../../../backend/services/dashboard_ops_builders.py)).
- Added [`DiscordBotTokenSourceField.tsx`](../../../frontend/src/components/discord/DiscordBotTokenSourceField.tsx) and [`useBotCredentialOptions.ts`](../../../frontend/src/hooks/useBotCredentialOptions.ts) wired into per-server settings and create-server modal (global Bot sets only on creation), "In use" badges on [`DiscordCredentialsPanel.tsx`](../../../frontend/src/components/discord/DiscordCredentialsPanel.tsx), and matching EN/JA i18n keys.

### 2.3 Security Audit & Dependency Hardening
- Replaced `jsdom` with `happy-dom@^21.0.4` (MIT, Node `>=20.0.0`, net `-30` npm packages, `557` recorded licenses) in [`frontend/package.json`](../../../frontend/package.json), [`frontend/vitest.config.ts`](../../../frontend/vitest.config.ts), and [`frontend/vitest.setup.ts`](../../../frontend/vitest.setup.ts) to eliminate high-severity `parse5` (`GHSA-wp8c-jm64-5g84`).
- Added `minimatch@^11.0.0` override (`11.0.21`) clearing low-severity `GHSA-3924-r96c-gp9w`.
- Added temporary documented `--ignore-vuln CVE-2026-137940` to [`ci.yml`](../../../.github/workflows/ci.yml) for unpatched upstream `Pillow 13.0.0` (`fix_versions: []`, unused `PIL.ImageMath` path).

---

## 3. Target Repository Artifacts Summary

| Component / Area | Action | Purpose in `v0.0.9` |
|---|---|---|
| Scheduler, Log Bridge, Avatar, Placeholder & Alert services | Modified | End-to-end `trigger_meta`, FIFO join lock, Bedrock/Java/proxy parsing, pure-BDS avatars, 42+6 placeholder fixes |
| `models.py`, `database.py`, `schemas.py`, `discord_credentials.py`, `routers/{servers,discord_credentials,discord_bot}.py`, `discord_service.py` | Modified | Bot credential set reference linking, 409 delete guard, lifecycle sync, legacy token backward compat |
| `DiscordBotTokenSourceField.tsx`, `useBotCredentialOptions.ts`, settings/create UI, `data/lang/{en_US,ja_JP}.json`, `i18nFallbacks.ts` | Created / Modified | Mode toggle UI, empty-state shortcut, "In use" badge, `bedrock_version` previews, symmetric i18n |
| `frontend/package.json`, `package-lock.json`, `vitest.config.ts`, `vitest.setup.ts`, `data/license/node-licenses.json`, `.github/workflows/ci.yml` | Created / Modified | `happy-dom` migration, `minimatch` override, `557` Node licenses, documented `Pillow` CVE ignore |
| `test_v009_discord_placeholders_and_credentials.py`, `DiscordBotTokenSourceAndSettings.test.tsx`, `test_system_update.py` | Created / Modified | End-to-end placeholder/credential coverage and `v0.0.8` -> `v0.0.9` upgrade/migration/rollback test |
| `data/app-info.json` + synced manifests + EN/JA docs + `docs/release/v0.0.9/*` | Created / Modified | `0.0.9` SSOT bump, `CHANGELOG` promotion, upgrade guidance, and 6-pair `v0.0.9` release suite |
