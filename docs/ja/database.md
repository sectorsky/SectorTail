# データベース設計・全 ORM モデル仕様 (`docs/ja/database.md`)

> **Language / 言語**: [English](../en/database.md) | **日本語**

SectorTail は **SQLite** を非同期 SQLAlchemy 2.x と `aiosqlite` 経由で運用し、外部 DB サーバー構築や手動マイグレーション操作なしで動作する設計を採用しています。

---

## 1. SQLite エンジン構成と Pragma 設定

[backend/database.py](../../backend/database.py) にて以下の接続構成を強制しています:
- **接続 URI**: `DATABASE_URL`（既定 `sqlite+aiosqlite:///./data/sector_tail.db`。`sqlite:///` や `sqlite+pysqlite:///` 指定も自動的に `sqlite+aiosqlite:///` へ正規化）。
- **接続時自動 Pragma (`_set_sqlite_pragma`)**:
  - `PRAGMA foreign_keys=ON` — 全テーブル間の外部キー参照整合性を厳格化。
  - `PRAGMA busy_timeout=5000` — 並行書込時の即時ロックエラーを防ぐため最大 5 秒待機。
  - `PRAGMA journal_mode=WAL` — 書込中も読み取りをブロックしない WAL モードを有効化。
  - `PRAGMA synchronous=NORMAL` — WAL モード下での永続性と書込性能を両立。

---

## 2. 全 48 ORM モデル一覧 (`backend/models.py`)

[backend/models.py](../../backend/models.py) に定義された 48 個のエンティティ一覧です:

| ドメイン | ORM クラス名 (`テーブル名`) | 件数 |
|---|---|---|
| **認証・セッション・Passkeys・SSO・ロックアウト** | `User` (`users`), `UserSession` (`user_sessions`), `LoginLockout` (`login_lockouts`), `UserPasskey` (`user_passkeys`), `SsoProvider` (`sso_providers`), `UserSsoLink` (`user_sso_links`) | 6 |
| **RBAC・グループ・権限委任** | `Role` (`roles`), `Permission` (`permissions`), `RolePermission` (`role_permissions`), `UserRole` (`user_roles`), `RoleServerScope` (`role_server_scopes`), `UserPermissionGrant` (`user_permission_grants`), `Usergroup` (`usergroups`), `GroupMember` (`group_members`), `GroupRole` (`group_roles`), `GroupPermissionGrant` (`group_permission_grants`), `DelegationRule` (`delegation_rules`) | 11 |
| **Minecraft サーバー・タグ・クラッシュ履歴・ワールドリセット** | `MinecraftServer` (`minecraft_servers`), `ServerGroup` (`server_groups`、名前・待ち時間の上限・版番号。所属と起動順は `minecraft_servers.group_id` / `group_position` に保存), `ServerTag` (`server_tags`), `ServerCrashRecord` (`server_crash_records`、サーバーごとに直近 50 件), `WorldResetJob` (`world_reset_jobs`、予約と結果。予約中・実行中は部分一意インデックスでサーバーごとに 1 件に制限) | 5 |
| **ネットワーク公開・トンネリング** | `ServerPortMapping` (`server_port_mappings`), `TunnelEndpoint` (`tunnel_endpoints`) | 2 |
| **外部サービス暗号化資格情報・Discord テンプレート** | `DiscordCredentialSet` (`discord_credential_sets`), `DiscordMessageTemplate` (`discord_message_templates`), `OAuthClientSecret` (`oauth_client_secrets`) | 3 |
| **バックアップ** | `BackupProfile` (`backup_profiles`), `Backup` (`backups`、ローカルのファイルの有無は `local_state` に保存), `RetainedBackupConnection` (`retained_backup_connections`、設定からは外れたが、バックアップを取り出すために必要な接続情報。暗号化して保存) | 3 |
| **オートメーション** | `AutomationProfile` (`automation_profiles`、`server_id` と `group_id` で所属先を表し、どちらも空なら全体用), `AutomationConfirmation` (`automation_confirmations`), `AutomationExecutionLog` (`automation_execution_logs`), `ScheduledTask` (`scheduled_tasks`) | 4 |
| **メトリクス・分析ビュー** | `ServerMetric` (`server_metrics`), `ServerMetricEvent` (`server_metric_events`), `MetricRollup` (`metric_rollups`), `SavedView` (`saved_views`) | 4 |
| **プレイヤー・アラート・インシデント** | `PlayerSessionHash` (`player_session_hashes`), `AlertRule` (`alert_rules`), `AlertIncident` (`alert_incidents`), `AlertIncidentEntry` (`alert_incident_entries`) | 4 |
| **サーバーインポート基盤** | `ImportSession` (`import_sessions`), `ImportTask` (`import_tasks`) | 2 |
| **通知・システム設定・監査ログ** | `Notification` (`notifications`), `NotificationRead` (`notification_reads`), `AuditLog` (`audit_logs`), `AppSetting` (`app_settings`) | 4 |

**合計**: **48 SQLAlchemy ORM モデル**。

---

## 3. 冪等な起動時マイグレーション方式

セルフホスト利用者が手動マイグレーション用 CLI を実行し忘れる事故を防ぐため、起動時 `init_db()` 内で `Base.metadata.create_all` に続けて増分・冪等な `_run_migrations` を自動実行します:
- 新規カラムやインデックスの追加（`must_change_password` / `recovery_password_expires_at` / `mfa_last_used_step` / `users.ui_preferences_json` / `minecraft_servers.upnp_enabled` / `minecraft_servers.discord_config_json` / `minecraft_servers.discord_bot_credential_id` / `minecraft_servers.{group_id,group_position}` / `automation_profiles.group_id` / `automation_execution_logs.group_id` / `minecraft_servers.crash_guard_{state,reason,tripped_at,reset_at}` / `automation_profiles.schedule_checked_at` / `backup_profiles.{keep_local,write_mode,direct_server_mode,freeze_limit_minutes,verify_readback}` / `backups.{local_state,purpose,leftovers_json}` / `minecraft_servers.incomplete_restore_json` に対する `_ensure_column` の既存スキーマ検査および `_run_migrations` 内の冪等な `ALTER TABLE` / `CREATE INDEX` / 整合性補正）と `AppSetting` 構成キー（`webauthn.*`, `network.upnp_auto_enabled`, `alert_discord_template_json`）を既存 DB を壊さず安全に適用します。
- 続けて標準権限・ロールおよび初回管理者ブートストラップが冪等に投入されます。

---

## 4. バックアップおよび整合性検査

WAL モードでは未反映トランザクションが `-wal` ファイルに存在する場合があるため、稼働中のバックアップ取得には更新基盤と同じオンライン `backup()` API または SQLite CLI の `.backup` コマンドを使用してください:

```bash
sqlite3 data/sector_tail.db ".backup '/tmp/sectortail-db-check.db'"
sqlite3 /tmp/sectortail-db-check.db "PRAGMA integrity_check;"
```
