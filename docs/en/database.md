# Database Architecture & ORM Schema (`docs/en/database.md`)

> **Language / 言語**: **English** | [日本語](../ja/database.md)

SectorTail persists state in **SQLite** accessed asynchronously through SQLAlchemy 2.x and `aiosqlite`, without requiring an external database service or manual migration CLI steps.

---

## 1. SQLite Engine Configuration & Concurrency Settings

Configured in [backend/database.py](../../backend/database.py):
- **Connection URL**: `DATABASE_URL` (default `sqlite+aiosqlite:///./data/sector_tail.db`; plain `sqlite:///` or `sqlite+pysqlite:///` values auto-normalize to `sqlite+aiosqlite:///`).
- **Mandatory SQLite Pragmas** (applied on every DBAPI connection via `_set_sqlite_pragma`):
  - `PRAGMA foreign_keys=ON` — enforces cascading and relational integrity across all tables.
  - `PRAGMA busy_timeout=5000` — waits up to 5 seconds under concurrent write contention before returning lock errors.
  - `PRAGMA journal_mode=WAL` — enables non-blocking concurrent reads during writes.
  - `PRAGMA synchronous=NORMAL` — balances WAL durability and write performance.

---

## 2. Complete Inventory of All 48 ORM Models (`backend/models.py`)

Defined in [backend/models.py](../../backend/models.py):

| Domain | ORM Classes (`Table Names`) | Count |
|---|---|---|
| **Identity, Sessions, Passkeys, SSO & Lockout** | `User` (`users`), `UserSession` (`user_sessions`), `LoginLockout` (`login_lockouts`), `UserPasskey` (`user_passkeys`), `SsoProvider` (`sso_providers`), `UserSsoLink` (`user_sso_links`) | 6 |
| **RBAC, Scopes, Groups & Delegation** | `Role` (`roles`), `Permission` (`permissions`), `RolePermission` (`role_permissions`), `UserRole` (`user_roles`), `RoleServerScope` (`role_server_scopes`), `UserPermissionGrant` (`user_permission_grants`), `Usergroup` (`usergroups`), `GroupMember` (`group_members`), `GroupRole` (`group_roles`), `GroupPermissionGrant` (`group_permission_grants`), `DelegationRule` (`delegation_rules`) | 11 |
| **Minecraft Servers & Tags & Crash History & World Resets** | `MinecraftServer` (`minecraft_servers`), `ServerGroup` (`server_groups`, name, wait limit, and revision; members and their order are `minecraft_servers.group_id` / `group_position`), `ServerTag` (`server_tags`), `ServerCrashRecord` (`server_crash_records`, latest 50 per server), `WorldResetJob` (`world_reset_jobs`, reservations and results; a partial unique index allows one reserved or running job per server) | 5 |
| **Network Exposure & Tunneling** | `ServerPortMapping` (`server_port_mappings`), `TunnelEndpoint` (`tunnel_endpoints`) | 2 |
| **External Credentials & Discord Templates** | `DiscordCredentialSet` (`discord_credential_sets`), `DiscordMessageTemplate` (`discord_message_templates`), `OAuthClientSecret` (`oauth_client_secrets`) | 3 |
| **Backups** | `BackupProfile` (`backup_profiles`), `Backup` (`backups`; `local_state` tells whether a local file exists), `RetainedBackupConnection` (`retained_backup_connections`, encrypted connection details that are no longer part of any settings but are still needed to reach backups) | 3 |
| **Automation** | `AutomationProfile` (`automation_profiles`; `server_id` or `group_id` names where it belongs, and neither means SectorTail as a whole), `AutomationConfirmation` (`automation_confirmations`), `AutomationExecutionLog` (`automation_execution_logs`), `ScheduledTask` (`scheduled_tasks`) | 4 |
| **Metrics & Analytics Views** | `ServerMetric` (`server_metrics`), `ServerMetricEvent` (`server_metric_events`), `MetricRollup` (`metric_rollups`), `SavedView` (`saved_views`) | 4 |
| **Players & Alerts / Incidents** | `PlayerSessionHash` (`player_session_hashes`), `AlertRule` (`alert_rules`), `AlertIncident` (`alert_incidents`), `AlertIncidentEntry` (`alert_incident_entries`) | 4 |
| **Server Import Pipeline** | `ImportSession` (`import_sessions`), `ImportTask` (`import_tasks`) | 2 |
| **Notifications, Settings & Audit** | `Notification` (`notifications`), `NotificationRead` (`notification_reads`), `AuditLog` (`audit_logs`), `AppSetting` (`app_settings`) | 4 |

**Total**: **48 SQLAlchemy ORM models**.

---

## 3. Idempotent Startup Migrations

Rather than requiring separate manual migration CLI commands that self-hosted users might skip or misrun, SectorTail executes idempotent schema creation (`Base.metadata.create_all`) followed by additive `_run_migrations` steps at every backend startup (`init_db()`):
- Missing columns (`must_change_password`, `recovery_password_expires_at`, `mfa_last_used_step` / `users.ui_preferences_json`, `minecraft_servers.upnp_enabled`, `minecraft_servers.discord_config_json`, `minecraft_servers.discord_bot_credential_id`, `minecraft_servers.{group_id,group_position}`, `automation_profiles.group_id`, `automation_execution_logs.group_id`, `minecraft_servers.crash_guard_{state,reason,tripped_at,reset_at}`, `automation_profiles.schedule_checked_at`, `backup_profiles.{keep_local,write_mode,direct_server_mode,freeze_limit_minutes,verify_readback}`, `backups.{local_state,purpose,leftovers_json}`, `minecraft_servers.incomplete_restore_json` via `_ensure_column`, plus additive `ALTER TABLE` / `CREATE INDEX` / table reconciliation checks inside `_run_migrations`) and runtime `AppSetting` defaults (`webauthn.*`, `network.upnp_auto_enabled`, `alert_discord_template_json`) are applied safely without failing on already-migrated databases.
- Default RBAC permissions/roles and initial bootstrap admin creation run idempotently after schema readiness.

---

## 4. Backup & Integrity Verification

Because WAL stores pending transactions in `-wal` alongside `sector_tail.db`, always use SQLite's online backup API (used automatically by pre-update snapshots) or `sqlite3 ... ".backup"` when copying a live database:

```bash
sqlite3 data/sector_tail.db ".backup '/tmp/sectortail-db-check.db'"
sqlite3 /tmp/sectortail-db-check.db "PRAGMA integrity_check;"
```
