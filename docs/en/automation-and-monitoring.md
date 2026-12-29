# Automation, Telemetry, Alerts & Notifications (`docs/en/automation-and-monitoring.md`)

> **Language / 言語**: **English** | [日本語](../ja/automation-and-monitoring.md)

SectorTail automates repetitive server maintenance, captures real-time and historical performance telemetry, evaluates anomaly alert rules, and dispatches notifications via in-app channels, Discord, and SMTP email.

---

## 1. Automation (Trigger, Conditions, Actions)

Global automations (`/admin/automation`) and per-server automations (`/servers/[id]/automation`) consist of three parts (`AutomationProfile`, `AutomationService`).

| Part | Role | Options |
|---|---|---|
| **Trigger** | What starts a run | A **schedule** (`cron` / `interval` / `once` / manual-only `manual`), or up to 20 **events**, running once each time any of them occurs |
| **Conditions** | Checked when it fires (optional) | AND / OR / NOT combinations of states such as player count, play time since the last success, server status, maintenance mode, time of day, CPU, and TPS, and of "event occurred / did not occur within the last N seconds" |
| **Actions** | Actions run in order | `server_{start,stop,restart,force_stop,force_restart}`, `world_reset`, `backup_run_profile`, `clone_server`, `command`, `script`, `wait`, `notify`, `webhook`, `http_request`, `discord_send`, `automation_{enable,disable}` |

### How Events Behave

- Each occurrence starts exactly one run. Events from before an automation was saved or enabled never start one.
- **State changes (`state.changed`)** run once when a condition such as "CPU is at least 90%" becomes true. They do not run if the condition is already true when saved or at startup. Set a repeat interval to run again while it stays true.
- **Play time since the last success (`player.played_minutes`)** is the total number of minutes with someone online since that automation last succeeded. It is counted from the stored player samples (`server_metrics`), so it survives restarts, and play time not covered by a failed run stays counted until one succeeds. The "Back Up After Playing" template uses it.
- To run when events A and B have both happened, register A and B as triggers, and add "A occurred within N seconds" and "B occurred within N seconds" as conditions.
- Automations can trigger each other. A chain stops after 8 runs so it cannot loop forever.
- External systems can push events with `POST /api/automations/events`, for example `{"kind": "webhook", "value": "ci-passed"}`.

### Variables in Discord Messages

Variables such as `{player}` or the backup file name can be selected only if the chosen trigger provides them. A variable that only some of the registered events provide is marked "Empty for some events".

### Display in Notifications

Each automation has a `notification_center_mode`.

| Value | Results shown | Default for |
|---|---|---|
| `always` (Always) | Success, failure, and skipped runs | New schedules, and automations migrated from v0.0.9 or earlier |
| `on_error` (Failures only) | Failures only | New event automations |
| `none` (Never) | None | - |

- Only the display in Notifications changes. Run history (`AutomationExecutionLog`), logs, and Discord or other deliveries are unaffected.
- Approval requests and notifications from the in-app notification (`notify`) action are always shown.
- When an event fires but the conditions are not met, the skipped run appears only in the history.
- A backup that reached no destination is recorded as a failure even if it is held locally. If only some destinations failed, it counts as a success.
- With `on_error` and `none`, backup progress is hidden too, so a running backup cannot be cancelled from Notifications.
- "Needs attention" on Home also reads notifications, so failures hidden by `none` do not appear there.

### Automated World Resets (`world_reset`)

Reset resource worlds and event servers on any schedule. Start from **Set up automated reset** in the World tab of the server settings, or from an automation template.

| Setting | Choices |
|---|---|
| **When to reset** | **At the scheduled time**: If the server is running, warns players (from 5 minutes before by default, 0–60), stops it, backs up, resets, and starts it again. A server that was stopped stays stopped.<br>**Right before the next start**: Only makes a reservation at the scheduled time, and resets the world the next time the server starts. |
| **Reset method** | **Terrain only** (default): Erases terrain, builds, and entities in the selected targets and regenerates them with the same seed.<br>**Recreate the world**: Also resets game rules and other world data. You choose the seed (random every time, same as now, or a value) and whether to keep player data and data packs. |
| **Targets** (terrain only) | Overworld, Nether, End, and any plugin worlds or mod dimensions found in the server |
| **Backup** | Saves the parts being reset to a ZIP file and verifies it before erasing anything. Only backups made by automated resets are pruned, keeping the newest ones (3 by default). The backup can be turned off after a confirmation. |
| **If the reset before start fails** (advanced) | **Do not start** (default): Keeps the reservation and notifies you of the cause.<br>**Cancel the reservation and start**: Starts with the existing world. The problem is still there, so for example a full disk can prevent the world from being saved. |

**Reservations**

- Each server has at most one reservation. It survives a restart of SectorTail, and you can check or cancel it on the world management screen.
- Manual starts, restarts, auto-start at SectorTail boot, automations, and Discord all trigger the reset. Automatic restarts after a crash do not, and the reservation stays.
- If the scheduled time passes while SectorTail is not running, **Right before the next start** makes one reservation for all missed times. **At the scheduled time** is skipped, and you are notified.

**Safety**

- If anything fails, or SectorTail crashes partway, the original world is put back. If that is not possible, the server is not started, whatever the setting says.
- An automated reset is skipped if the last one on that server succeeded less than an hour ago. **Run now** is not limited.
- If there is no terrain data to erase, the reset finishes without changing anything and does not keep the server from starting.
- During a reset, the server cannot be started or backed up, and manual resets, world imports, and restores are refused.
- Failures and skipped resets are always notified, whatever the notification display setting is.
- Creating, changing, duplicating, importing, enabling, running, and approving a reset requires `server.settings.write` and reauthentication.

**Edition differences**

- **Bedrock Edition**: Terrain and player data share one database, so targets cannot be selected and player data cannot be kept.
- **Java Edition before 26.1**: Whether the Ender Dragon was defeated is stored in `level.dat`, so a terrain-only reset of the End does not bring it back. Use **Recreate the world** instead.
- **Plugin servers on Java Edition 26.1 or later**: Additional worlds are kept when the world is recreated. `paper-world.yml` of the Nether and End returns to its defaults.
- **Recreating with player data kept**: Players appear at their previous coordinates and may end up inside new terrain.
- Worlds that contain symbolic links, or that mix the old and new storage formats, cannot be reset.

### Testing, Approval, and Reuse

- **Test pages (`/admin/automation/test`, `/servers/[id]/automation/test`)**: Choose virtual events and server states to see whether an automation would fire and what it would do, without side effects (`POST /api/automations/{automation_id}/dry-run`, `POST /api/automations/dry-run/draft`). `POST /api/automations/preview` returns upcoming runs.
- **Run now (`POST /api/automations/{automation_id}/run-now`)**: `bypass_conditions=true` ignores the conditions. Approval and exclusive groups still apply.
- **Approval before running (`AutomationConfirmation`)**: High-impact work can wait for an administrator (`/api/automations/confirmations`). Requests expire after 30 minutes.
- **Duplicate, JSON import/export, and templates**: Templates are offered per trigger type. The JSON format version is 2; files from v0.0.9 or earlier (format version 1) cannot be imported.

### Automations of a Server Group

`/server-groups/[groupId]/automation` holds automations that act on a whole group. The engine, conditions, approvals, history, and test page (`/server-groups/[groupId]/automation/test`) are the same as for other automations. They never appear in the lists, history, or approvals of single servers or of SectorTail as a whole.

| Item | Details |
|---|---|
| **Extra actions** | Start (`group_start`), stop (`group_stop`), and restart (`group_restart`) the group. The order and the handling of failures match "Start all" and the other buttons |
| **Actions to combine** | Commands to a member, backups of a member, wait, notify, webhook and HTTP, Discord |
| **Extra conditions** | Players in the group in total (`server_group.player_count`) and servers running (`server_group.running_count`). People behind a proxy are counted once, on the server they play on. If the number on any server is not known, the condition is not met |
| **Templates** | Restart every morning (announced 5 minutes ahead), start at a set time, stop when nobody has played for 30 minutes |
| **Permissions** | Reading takes `server.automation.read` on every member. Changing takes `server.automation.write` on every member and the permissions of the actions used. Running and approving also take `server.automation.execute` on every member |

- When a group action fails and is retried, it carries on with the servers that are left.
- When something does not finish, the notification names the servers and the reason. A restart waits up to 30 seconds when something keeps using the ports of the stopped servers.
- When only connections of a stopped server are left on a port, the start waits until it is free, which can take about a minute on Linux. No other app uses the port, so this is not an error. Starting or restarting a single server works the same way.
- When a server that an automation names leaves the group, the automation is turned off and a notification says why.
- Removing the group deletes its automations. The confirmation names them, and they can be saved as JSON first. The history stays and is shown in the administrators' full history.

### When Starts and Stops Overlap

A server is started or stopped by one operation at a time, whether it comes from a person, an automation, Discord, or a server group.

| Already in Progress | What Happens to the Later One |
|---|---|
| A manual start or stop, or a group operation | An automation that starts, stops, or restarts the server, and a world reset, wait up to 10 minutes. If the server is still busy, the automation is recorded as skipped and the world reset as failed |
| A group operation | Starting or stopping a member by hand is refused. Only a forced stop is accepted, and it ends the group operation |
| A start, stop, restart, or group operation | A backup waits up to 10 minutes before it begins, because its pre and post tasks can stop and start the server |
| A backup or world reset of the server | A group operation waits up to 10 minutes. If it has not finished, that server counts as failed |

A group operation begun by a person can start a server whose automatic starts are blocked after crashes, just like a manual start. Stopping cancels an automatic restart that is due after a crash. Before SectorTail updates itself, it cancels group operations and then stops the servers.

---

## 2. Resource Metrics, Rollups, Player Telemetry & Reports

Background workers collect and aggregate operational metrics continuously:

- **Live Sampling (`METRICS_INTERVAL_SECONDS=10`)**: Collects host and server process CPU, RAM, disk footprint, and player counts into `ServerMetric` (with Android Termux handling SELinux per-PID CPU limits gracefully).
- **Log-Friendly Hybrid Player Monitoring & 16-Type Capability Registry (`server_capabilities.py`, `server_protocol_ping.py`)**: By default (`metrics_player_probe_mode="auto"`), SectorTail queries Java servers/proxies over TCP Server List Ping (SLP) and Bedrock servers/proxies over UDP RakNet Unconnected Ping, pairing counts with real-time join/leave log tracking (`log_event_bridge.py`) and serving `/status`, the dashboard `online_players` widget, `/api/players/{id}/*`, and Discord slash commands from a shared in-memory snapshot. For `list`-capable game servers, sustained count drift or orphan adoption triggers at most one rate-limited RCON-first `list` sync per 5 minutes. Proxies never receive console `list` commands, and non-listening auxiliary apps such as `mc_xbox_broadcast` record CPU/RAM only (`collection_status="ok"` without false `data_missing` alerts). Console TPS/MSPT/entity probes prefer RCON and throttle stdin execution to `metrics_console_probe_interval_seconds` (default `60`s). Raw console logs are never filtered.
- **Rollups, Retention & Exports**: `metrics_downsample.rollup_loop` aggregates samples into `MetricRollup` buckets (`5m`, `1h`, `1d`) and prunes aged rollups, while **`metrics_retention.retention_cleanup_loop`** enforces daily raw `ServerMetric` and `PlayerSessionHash` cleanup (`METRICS_RETENTION_DAYS` in `.env`, default `30`; overridden by the number saved under Shared settings > Basics, stored as `AppSetting["metrics_retention_days_default"]`, and by a server's own number). Export time-series metrics cleanly via `GET /api/metrics/{server_id}/export` (CSV, JSON, XLSX) alongside `aggregate`, `baseline`, `forecast`, `anomalies`, and `heatmap` endpoints.
- **Event Markers & Saved Views**: Annotate performance charts with `ServerMetricEvent` lifecycle events and persist custom dashboard layouts in `SavedView`.
- **Privacy-Safe Player Telemetry**: Player activity statistics aggregate hashed player identifiers (`PlayerSessionHash`) to avoid exposing raw PII unnecessarily.
- **HTML & PDF Reports (`/api/metrics/{server_id}/report`, `/api/metrics/{server_id}/report/pdf`, `/api/reports/{daily,weekly}/pdf`)**: Export HTML/printable server reports or scheduled PDF daily/weekly summaries.

---

## 3. Anomaly Alert Rules & Incident Lifecycle

Under `/alerts` and `/alerts/incidents`:

- **Configurable Rules (`AlertRule`)**: Define threshold conditions and automated remediation proposals with 7 one-click starter presets (`high_cpu`, `high_memory`, `low_tps`, `low_disk`, `high_mspt`, `low_uptime`, `player_spike`), metric/advanced field tooltips, optional rule silence windows (`/rules/{id}/silence`), and dry-run simulation (`POST /api/alerts/rules/{id}/dry-run`, `POST /api/alerts/rules/dry-run`). The page describes each rule in one sentence. Active hours are entered in the displayed time zone and stored by the API as minutes in UTC (`start_minute` / `end_minute`).
- **Incident Tracking (`AlertIncident` & `AlertIncidentEntry`)**: Triggered rules open tracked incidents capturing timeline entries, alert acknowledgements, and resolution status updates.
- **Guarded Remediation Execution**: Proposed automated or one-click incident responses support explicit operator approval (`/incidents/{id}/approve`) and execution (`/incidents/{id}/execute`), both enforcing `X-Reauth-Token` and audit logging before running actions.

### Crash Analysis and Blocking of Automatic Starts

When a server terminates unexpectedly, SectorTail looks for evidence written since the current start: `crash-reports/`, the JVM's `hs_err_pid*.log`, then the console output. It records a probable cause and up to three suspected mods or plugins. The analysis runs locally and never sends logs anywhere. Results appear on the server page, the log viewer, notifications, and the Discord `crash` event.

| Likelihood | Evidence |
|---|---|
| High | The loader named the mod, or it is the first mod in the innermost exception and is identified by `modid@version` or a JAR name |
| Medium | The mod appears in an outer exception, or its JAR contains the class of the innermost exception |
| Low | Any other match, such as code injected by a mixin |

Suspects are inferred from the log and may not be the cause. Mods are never disabled automatically. Out-of-memory crashes list no suspects because the failing code does not indicate the cause.

Automatic starts and restarts are blocked when any of these applies:

- Consecutive crashes, or crashes within 30 minutes, exceed "Max restarts after crashes" (3 by default).
- The detected cause cannot be resolved by restarting: a Java version mismatch, an invalid JVM argument, or a missing required mod.
- The server crashes again after a manual start, before staying up for about 3 minutes.
- An automatic restart could not launch the process.

While blocked, SectorTail skips restarts after crashes, boot auto-start, and starts or restarts requested by automations and backup tasks. The automation history shows why a run was skipped. Manual starts from the web UI or Discord still work and remove the block. To remove it without starting the server, use "Unblock without starting" on the server page. The block does not expire over time.

An exit code of 0 still counts as a crash if the server logged a saved crash report just before exiting. Player chat and commands are never used as evidence.

---

## 4. Notifications, Discord Integration & SMTP

- **In-App Notifications**: Real-time unread/read tracking (`Notification`, `NotificationRead`) across backup completions, expiring permission grants (`GRANT_EXPIRY_NOTIFY_MINUTES=60`), security alerts (MFA recovery usage), and incidents (`/notifications`).
- **Discord Bot & Webhooks (`/api/discord/...`, `/api/discord/credentials`, `/api/discord/placeholders`, `/api/discord/templates`, `/api/servers/{server_id}/discord/...`)**: Manage multiple Discord bot or webhook connections (`DiscordCredentialSet`, secrets encrypted with `SECRET_KEY`), link per-server Discord Bots either to a saved bot connection (`minecraft_servers.discord_bot_credential_id` with `default_channel_id` fallback, `409 Conflict` delete guard, disable auto-stop, and active-only restart on token rotation) or legacy direct tokens, toggle bots per server (`start` / `stop`), run customizable bidirectional chat relay (`plain` / `embed` / `webhook_persona` MC→Discord modes with `2d`/`3d` avatars and customizable Discord→MC format/color/Bedrock `tellraw|say` with `clean_content` / custom emoji normalization) and per-event notifications (`start`, `stop`, `crash`, `restart`, `force_kill`, `backup`) stored in `minecraft_servers.discord_config_json`, use interactive slash commands (`/status`, `/players`, `/server`), send legacy server webhook tests (`/webhook-test`), and test individual connections directly via `POST .../credentials/{credential_id}/test`. All Discord surfaces (server events, chat relay, automation `discord_send`, and alerts) share a unified single-pass 42-placeholder engine with safe-by-default `allowed_mentions` (`{"parse": []}`), event-scoped `trigger_meta` propagation (FIFO-serialized for rapid consecutive player events), multi-tier 2D/3D player avatars (shared volatile player identity cache, Floodgate UUID→XUID, Mojang/GeyserMC/`mcprofile.io`/verified `mc-api.io` lookups with `MHF_Steve` fallback and bounded TTL caches), empty Markdown-wrapper Embed field pruning, local `server-icon.png` multipart `attachment://server-icon.png` attachments, 17 built-in presets, DB-backed global/server custom templates (`DiscordMessageTemplate`), per-field searchable `+ Var` pickers (desktop popover / mobile bottom sheet with URL-field auto-filtering), and responsive live preview (`DiscordResponsiveWorkspace`: sticky 2-column desktop, `Edit / Preview` mobile tabs, fullscreen modal). Automation `discord_send` Bot tasks deliver messages directly over Discord REST API v10 (`POST /channels/{channel_id}/messages`), allowing task-level `channel_id` inputs to override a connection's `default_channel_id` while surfacing HTTP `401` / `403` / `404` / `429` diagnostics inside `AutomationExecutionLog` history. Unlike Web UI components, Discord message templates permit Unicode emojis for native Discord readability.
- **SMTP Email, Alert Discord Embeds & Channel Testing (`/api/alerts/channels/test`, `/alerts`)**: Configure SMTP delivery settings (with quick presets) and customizable severity-colored Alert Discord Embed templates (`alert_discord_template_json`) inside the `/alerts` channel settings panel (persisted via `PATCH /api/settings`), and verify outbound `"email"`, `"webhook"`, or `"discord"` delivery cleanly.
