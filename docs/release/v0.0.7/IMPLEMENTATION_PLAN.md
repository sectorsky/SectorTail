# SectorTail v0.0.7 Release Implementation Plan

**Language / 言語**: **English** | [日本語](IMPLEMENTATION_PLAN.ja.md)

**v0.0.7 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Release Scope & Objectives

SectorTail **`v0.0.7`** delivers centralized 16-type server monitoring capabilities with log-free SLP/RakNet probing, unified Bedrock/cross-core upgrade resolution, accurate Bedrock and Java player join/leave detection (including the 2000-line ring-buffer fix), direct Discord Bot REST API v10 delivery with credential test sends and condition-bypass `run-now`, a unified 42-placeholder Discord engine with 2D/3D player avatars, local `server-icon.png` multipart attachments, 17 built-in and DB-backed custom message templates (`DiscordMessageTemplate`, 44th ORM model), cross-app operator tooltips/presets, per-field `+ Var` portal pickers, responsive Discord live preview workspaces, and a streamlined Scheduler task editor layout across **Ubuntu / Linux**, **Windows 10/11**, **Docker**, and **Android Termux (Experimental)**:

- **Target SSOT ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.7"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`.
- **Base Comparison**: `origin/main` (`v0.0.6` baseline) -> `dev` (`v0.0.7` release candidate).
- **Upgrade Boundary**: Existing **`v0.0.6`** installations upgrade directly via Web UI **`/admin/update`** (Online or Manual ZIP). Installations still running **`v0.0.4`–`v0.0.5` under Ubuntu `systemd` (`/opt/sectortail`)**, **Android Termux (`start-termux-prod.sh`)**, or global **`NODE_ENV=production`**, as well as legacy **`v0.0.1`–`v0.0.3`** installations on any platform, must perform a one-time CLI/installer/Docker upgrade to reach `v0.0.7`.

---

## 2. Delivered Technical Changes

### 2.1 Centralized Monitoring, Protocol Ping & Core Upgrade Reliability
1. **16-Type Capability Registry & Log-Free Hybrid Player Monitoring ([`server_capabilities.py`](../../../backend/services/server_capabilities.py), [`server_protocol_ping.py`](../../../backend/services/server_protocol_ping.py), [`metrics_service.py`](../../../backend/services/metrics_service.py), [`metrics_probe.py`](../../../backend/services/metrics_probe.py))**:
   - Added pure-stdlib Java SLP (TCP) and Bedrock RakNet Unconnected Ping (UDP) probes paired with join/leave log tracking and a shared in-memory snapshot.
   - Added admin settings `metrics_player_probe_mode` (`auto` | `log_only` | `console_list`) and `metrics_console_probe_interval_seconds` (default `60`s), `GET /api/players/{server_id}/online?refresh=true`, proxy/`mc_xbox_broadcast` `list` guards, and 5-minute cooldown RCON-first drift sync.
2. **Unified Bedrock & Cross-Core Upgrade Resolution ([`server_download.py`](../../../backend/services/server_download.py), [`server_upgrade.py`](../../../backend/services/server_upgrade.py), [`routers/servers.py`](../../../backend/routers/servers.py))**:
   - Unified `resolve_bedrock_download_target` / `normalize_bedrock_version` using Mojang's official download links API (`Bedrock-OSS` fallback) with Stable/Preview channel switching, safe warning-logged fallback to the active channel latest release on non-4-segment inputs (preserving strict SSRF validation on manual URLs), `mc_version` DB persistence on create/download and upgrade, config snapshot/`.bak` executable rollback, `geyser_standalone` `target_build` naming, 10-minute upgrade client timeout, and 4-segment `compareMcVersions`.
   - Fixed `/mc-versions` mount race, added already-up-to-date banner with **Reinstall (Repair)** mode, and added dev-only `Cache-Control: no-store, must-revalidate` for `/_next/static/:path*`.

### 2.2 Player Join/Leave Detection & Scheduler Discord Bot REST Delivery
1. **Anchored Log Parsers & Ring-Buffer Cursor Fix ([`log_event_bridge.py`](../../../backend/services/scheduler_engine/log_event_bridge.py), [`state_tracker.py`](../../../backend/services/scheduler_engine/state_tracker.py), [`condition_eval.py`](../../../backend/services/scheduler_engine/condition_eval.py))**:
   - Added anchored Bedrock `Player connected:` / `Player Spawned:` (120s dedup) / `Player disconnected:` and strict Java server-header log parsers (ANSI/`§` stripping, chat spoof prevention), fixed the 2000-line ring-buffer freeze via monotonic `total_lines` cursor, eliminated duplicate condition evaluation (`skip_conditions=True`), enabled event-sequence consumption for rapid joins, and implemented `player.specific_player` evaluation.
2. **Discord REST API v10 Delivery, Test Send & Run-Now Bypass ([`task_handler_discord.py`](../../../backend/services/scheduler_engine/task_handler_discord.py), [`discord_credentials.py`](../../../backend/routers/discord_credentials.py), [`routers/scheduler.py`](../../../backend/routers/scheduler.py))**:
   - Replaced ephemeral Gateway connections with direct `httpx` REST API v10 calls (`POST /channels/{channel_id}/messages`), normalized Bot tokens, made task `channel_id` override credential `default_channel_id`, enforced 17–20 digit Snowflake validation, classified HTTP `401`/`403`/`404`/`429`/timeout errors, added `POST .../discord/credentials/{id}/test` (`DISCORD_CREDENTIAL_TEST` audit), added `bypass_conditions` to `run-now`, persisted `skipped` entries, normalized `send_command` → `command`, and aligned `countdown_restart` cron to `0 5 * * *`.

### 2.3 Unified Discord Engine, Custom Templates & Responsive Operator UX
1. **42-Placeholder Engine, Avatars, Local Icon Attachments & Template Library ([`discord_placeholder_service.py`](../../../backend/services/discord_placeholder_service.py), [`discord_avatar_service.py`](../../../backend/services/discord_avatar_service.py), [`discord_delivery_service.py`](../../../backend/services/discord_delivery_service.py), [`discord_template_catalog.py`](../../../backend/services/discord_template_catalog.py), [`discord_templates.py`](../../../backend/routers/discord_templates.py))**:
   - Implemented single-pass 42-placeholder resolution with safe-by-default `allowed_mentions` (`{"parse": []}`), 2D/3D player avatars (`mc-heads.net` + Mojang/GeyserMC lookups with bounded TTL caches), local `server-icon.png` multipart `attachment://server-icon.png` delivery, 17 built-in presets, and DB-backed global/server templates (`DiscordMessageTemplate` / `discord_message_templates`).
   - Integrated per-server bidirectional chat relay (`plain`/`embed`/`webhook_persona`, Discord→MC formatting/colors/`tellraw|say`), 6 per-event notification overrides (`minecraft_servers.discord_config_json`), and severity-colored alert Embeds (`alert_discord_template_json`).
2. **Cross-App Tips/Presets, Per-Field Variable Picker, Responsive Preview & Scheduler Layout**:
   - Added contextual tooltips, guidance cards, and starter presets across Scheduler, Alerts, Security (WebAuthn/SSO), Network (Tunnels/UPnP), Backups (modularized editors), Server Runtime/MOTD/`server.properties`, and Admin/Java settings.
   - Unified all 4 Discord editing surfaces on `DiscordPlaceholderInsertButton` / `DiscordPlaceholderPicker` (desktop Popover, mobile Bottom Sheet with search, bilingual descriptions/samples, URL-field filtering, caret insertion, 1-tap close) and `DiscordResponsiveWorkspace` (2-column desktop sticky preview, mobile `Edit / Preview` tabs, fullscreen preview modal) with tightened `DiscordMessagePreview` wrapping.
   - Reworked Scheduler task editing with full-width collapsible cards (multi-task default collapse with 1-line summaries and Expand/Collapse All), full-width `Tasks` tab, 2-column compact field grid, hidden redundant legacy `template` dropdown, single-border `TaskCommonMetaEditor`, responsive `ConditionRow`, and `SchedulerProfileCard` task pipeline chips.

---

## 3. Target Repository Artifacts Summary

| Component / Area | Action | Purpose in `v0.0.7` |
|---|---|---|
| [`server_capabilities.py`](../../../backend/services/server_capabilities.py), [`server_protocol_ping.py`](../../../backend/services/server_protocol_ping.py), [`metrics_service.py`](../../../backend/services/metrics_service.py), [`metrics_probe.py`](../../../backend/services/metrics_probe.py) | Created / Modified | 16-type registry, pure-stdlib SLP/RakNet probes, hybrid monitoring, proxy/`mc_xbox_broadcast` `list` guards |
| [`server_download.py`](../../../backend/services/server_download.py), [`server_upgrade.py`](../../../backend/services/server_upgrade.py), [`routers/servers.py`](../../../backend/routers/servers.py) | Modified | Unified Bedrock resolution & channel switching, safe non-4-segment fallback, `.bak` config/binary rollback |
| `backend/services/scheduler_engine/*`, [`discord_credentials.py`](../../../backend/routers/discord_credentials.py), [`routers/scheduler.py`](../../../backend/routers/scheduler.py) | Modified | Bedrock/Java join/leave parsers, 2000-line cursor fix, Discord REST v10, test-send, `bypass_conditions`, `send_command` alias |
| `discord_{placeholder,avatar,delivery}_service.py`, [`discord_template_catalog.py`](../../../backend/services/discord_template_catalog.py), [`discord_templates.py`](../../../backend/routers/discord_templates.py), [`models.py`](../../../backend/models.py) | Created / Modified | 42-placeholder engine, 2D/3D avatars, `attachment://server-icon.png`, 17 built-in + custom `DiscordMessageTemplate` (44th model) |
| `frontend/src/components/{discord,scheduler,alerts,backup,network,security,server,admin}/**` | Created / Modified | Per-field `+ Var` portal picker, `DiscordResponsiveWorkspace`, mobile preview, Scheduler collapsible layout, cross-app tooltips/presets |
| [`data/app-info.json`](../../../data/app-info.json) + synced manifests + EN/JA docs + `docs/release/v0.0.7/*` | Created / Modified | `0.0.7` SSOT metadata, `CHANGELOG` promotion, permanent guide updates, and 6-pair `v0.0.7` release engineering suite |
