# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Database engine configuration, session management, and startup migrations.
JA: データベースエンジンの設定、セッション管理、および起動時マイグレーション。
"""

import json
import logging
import os
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

from core.config import settings
from sqlalchemy import event, text
from sqlalchemy.engine.url import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

logger = logging.getLogger(__name__)

os.makedirs(settings.DATA_DIR, exist_ok=True)
os.makedirs(settings.SERVERS_DIR, exist_ok=True)
os.makedirs(settings.BACKUP_DIR, exist_ok=True)
os.makedirs(settings.JAVA_DIR, exist_ok=True)

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.APP_DEBUG,
    connect_args={"check_same_thread": False},
)

AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def _resolve_sqlite_db_path(database_url: str | None = None) -> Path | None:
    """
    EN: Resolve the physical SQLite database file path from a database URL when using file storage.
    JA: ファイルストレージ利用時にデータベース URL から物理 SQLite データベースファイルパスを解決する。
    """
    if database_url is not None:
        raw_url = database_url.strip()
        if not raw_url:
            return None
        try:
            parsed = make_url(raw_url)
        except (ArgumentError, ValueError):
            return None
    else:
        parsed = engine.sync_engine.url if engine is not None else None
        if parsed is None:
            raw_url = (settings.DATABASE_URL or "").strip()
            if not raw_url:
                return None
            try:
                parsed = make_url(raw_url)
            except (ArgumentError, ValueError):
                return None

    if parsed.get_backend_name() != "sqlite":
        return None
    db_name = (parsed.database or "").strip()
    if not db_name or db_name == ":memory:" or db_name.startswith("file::memory:"):
        return None
    return Path(db_name)


def _enforce_sqlite_file_permissions(db_path: Path | None = None) -> None:
    """
    EN: Clamp local SQLite database, WAL, and SHM files to owner-only 0600 permissions on POSIX hosts.
    JA: POSIX 環境においてローカル SQLite 本体および WAL/SHM ファイルの権限を 0600 に制限する。
    """
    if os.name == "nt":
        return
    target = db_path if db_path is not None else _resolve_sqlite_db_path()
    if target is None:
        return
    # EN: Ignore transient FileNotFoundError or OSError races caused by SQLite WAL/SHM creation and removal.
    # JA: SQLite の WAL/SHM 動的生成・削除に伴う一時的な FileNotFoundError/OSError は安全に無視する。
    for candidate in (target, Path(f"{target}-wal"), Path(f"{target}-shm")):
        try:
            os.chmod(candidate, 0o600)
        except OSError:
            pass


def _set_sqlite_pragma(dbapi_connection, _connection_record):
    """
    EN: Enable foreign keys, busy timeout, and WAL mode for SQLite database connections.
    JA: SQLite 接続に対して外部キー制約、ビジータイムアウト、および WAL モードを有効化する。
    """
    main_db_file: str | None = None
    cursor = dbapi_connection.cursor()
    try:
        # EN: Enforce relational integrity across tables.
        # JA: テーブル間のリレーション整合性を保証する。
        cursor.execute("PRAGMA foreign_keys=ON")
        # EN: Set busy timeout to prevent immediate locked errors under concurrency.
        # JA: 並行アクセス時の即時ロックエラーを防止するためタイムアウトを設定。
        cursor.execute("PRAGMA busy_timeout=5000")
        # EN: Enable Write-Ahead Logging (WAL) to support concurrent reads during writes.
        # JA: 書き込み中の並行読み取りを可能にするため WAL モードを有効化。
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA database_list")
        for _seq, name, file_path in cursor.fetchall():
            if name == "main" and file_path:
                main_db_file = str(file_path)
                break
    finally:
        cursor.close()
    if main_db_file:
        _enforce_sqlite_file_permissions(Path(main_db_file))


if engine.sync_engine.url.get_backend_name() == "sqlite":
    event.listen(engine.sync_engine, "connect", _set_sqlite_pragma)


class Base(DeclarativeBase):
    """
    EN: Declarative base class for all SQLAlchemy ORM models.
    JA: すべての SQLAlchemy ORM モデルの宣言的基底クラス。
    """

    pass


async def _run_migrations(conn):
    """
    EN: Apply incremental idempotent schema migrations to existing database tables.
    JA: 既存データベーステーブルに対して増分かつ冪等なスキーママイグレーションを適用する。
    """
    migrations = [
        "ALTER TABLE users ADD COLUMN language_preference VARCHAR(16) NOT NULL DEFAULT ''",
        "ALTER TABLE backups ADD COLUMN profile_id VARCHAR",
        "ALTER TABLE backup_profiles ADD COLUMN compression_mode VARCHAR(16) NOT NULL DEFAULT 'preset'",
        "ALTER TABLE backup_profiles ADD COLUMN compression_preset VARCHAR(16) NOT NULL DEFAULT 'medium'",
        "ALTER TABLE backup_profiles ADD COLUMN storage_path VARCHAR(512) NOT NULL DEFAULT ''",
        "ALTER TABLE backup_profiles ADD COLUMN storage_targets TEXT NOT NULL DEFAULT '[]'",
        "ALTER TABLE backup_profiles ADD COLUMN retry_limit INTEGER NOT NULL DEFAULT 2",
        "ALTER TABLE backups ADD COLUMN profile_name VARCHAR(128) NOT NULL DEFAULT ''",
        "ALTER TABLE backups ADD COLUMN format VARCHAR(16) NOT NULL DEFAULT 'zip'",
        "ALTER TABLE backups ADD COLUMN checksum_md5 VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE backups ADD COLUMN checksum_sha256 VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE backups ADD COLUMN checksum_verified BOOLEAN NOT NULL DEFAULT 0",
        "ALTER TABLE backups ADD COLUMN verification_log TEXT NOT NULL DEFAULT '{}'",
        # EN: Secondary port for Bedrock server-portv6 or Java query.port.
        # JA: Bedrock の server-portv6 または Java の query.port を個別管理するためのサブポートカラム。
        "ALTER TABLE minecraft_servers ADD COLUMN port_secondary INTEGER",
        # EN: Timestamp when the server was last started. NULL if never started.
        # JA: サーバー最終起動日時。未起動時は NULL。
        "ALTER TABLE minecraft_servers ADD COLUMN last_started_at DATETIME",
        # EN: Configurable launch file name per server instance.
        # JA: サーバー単位の起動ファイル名。
        "ALTER TABLE minecraft_servers ADD COLUMN launch_file VARCHAR(256) NOT NULL DEFAULT 'server.jar'",
        # EN: Isolated version fields for Fabric loader and installer.
        # JA: JVM 引数から分離された Fabric loader および installer のバージョン定義。
        "ALTER TABLE minecraft_servers ADD COLUMN fabric_loader_version VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE minecraft_servers ADD COLUMN fabric_installer_version VARCHAR(64) NOT NULL DEFAULT ''",
        # EN: Designated Java runtime version per server instance.
        # JA: サーバー単位で指定された Java ランタイムバージョン (NULL は自動解決)。
        "ALTER TABLE minecraft_servers ADD COLUMN java_version VARCHAR(32)",
        # EN: User permission hierarchy level (1 = system admin, 100 = default user).
        # JA: ユーザー権限階層レベル (1 = 最上位管理者, 100 = 一般ユーザー)。
        "ALTER TABLE users ADD COLUMN permission_level INTEGER NOT NULL DEFAULT 100",
        "ALTER TABLE users ADD COLUMN updated_at DATETIME",
        "ALTER TABLE users ADD COLUMN token_invalid_before DATETIME",
        # EN: Ensure admin accounts maintain highest permission level.
        # JA: admin アカウントの権限レベルを最上位に設定。
        "UPDATE users SET permission_level = 1 WHERE role = 'admin'",
        # EN: Encrypted TOTP secret and activation flag for Multi-Factor Authentication.
        # JA: 多要素認証 (MFA) 用の暗号化済み TOTP シークレットおよび有効化フラグ。
        "ALTER TABLE users ADD COLUMN mfa_secret TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE users ADD COLUMN mfa_enabled BOOLEAN NOT NULL DEFAULT 0",
        # EN: Operational MFA policy (required, optional, disabled).
        # JA: MFA 運用ポリシー (required, optional, disabled)。
        "ALTER TABLE users ADD COLUMN mfa_policy VARCHAR(16) NOT NULL DEFAULT 'optional'",
        # EN: Dismissal flag for MFA setup guidance prompts.
        # JA: ログイン時の MFA 設定案内プロンプトの非表示フラグ。
        "ALTER TABLE users ADD COLUMN mfa_setup_dismissed BOOLEAN NOT NULL DEFAULT 0",
        # EN: User session metadata columns (device, OS, browser, geographic region).
        # JA: ユーザーセッション管理用メタデータカラム (端末、OS、ブラウザ、概算地域)。
        "ALTER TABLE user_sessions ADD COLUMN device_info VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE user_sessions ADD COLUMN os_info VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE user_sessions ADD COLUMN browser_info VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE user_sessions ADD COLUMN geo_region VARCHAR(64) NOT NULL DEFAULT ''",
        # EN: Columns preventing duplicate advance expiration notices for temporary grants.
        # JA: 期限付き権限における失効前通知の二重送信を防止するカラム。
        "ALTER TABLE user_permission_grants ADD COLUMN notified_expiry_at DATETIME",
        "ALTER TABLE group_permission_grants ADD COLUMN notified_expiry_at DATETIME",
        # EN: Clean up legacy unused table if present.
        # JA: 未使用の旧テーブルが存在する場合はクリーンアップ。
        "DROP TABLE IF EXISTS storage_configs",
        # EN: Expanded metric fields for performance profiling.
        # JA: パフォーマンスプロファイリング用の拡張メトリクス定義。
        "ALTER TABLE server_metrics ADD COLUMN sampled_at DATETIME",
        "ALTER TABLE server_metrics ADD COLUMN collected_at DATETIME",
        "ALTER TABLE server_metrics ADD COLUMN duration_ms INTEGER",
        "ALTER TABLE server_metrics ADD COLUMN mspt REAL",
        "ALTER TABLE server_metrics ADD COLUMN tick_lag_ms REAL",
        "ALTER TABLE server_metrics ADD COLUMN server_state VARCHAR(16) NOT NULL DEFAULT 'running'",
        "ALTER TABLE server_metrics ADD COLUMN collection_status VARCHAR(16) NOT NULL DEFAULT 'ok'",
        "ALTER TABLE server_metrics ADD COLUMN error_code VARCHAR(32)",
        "ALTER TABLE server_metrics ADD COLUMN error_message VARCHAR(255) NOT NULL DEFAULT ''",
        "ALTER TABLE server_metrics ADD COLUMN tps_status VARCHAR(16) NOT NULL DEFAULT 'not_measured'",
        # EN: Backfill sampled_at from timestamp if null.
        # JA: sampled_at が未設定の行について timestamp から補完。
        "UPDATE server_metrics SET sampled_at = timestamp WHERE sampled_at IS NULL",
        # EN: Unique index ensuring deduplicated metric samples per server and timestamp.
        # JA: サーバーおよびサンプリング日時単位でメトリクス重複を防止する一意インデックス。
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_server_metrics_sampled ON server_metrics(server_id, sampled_at)",
        "CREATE INDEX IF NOT EXISTS ix_server_metrics_server_id ON server_metrics(server_id)",
        # EN: Extended dashboard hardware and system telemetry metrics.
        # JA: ダッシュボード向けホストおよびシステムハードウェアメトリクス。
        "ALTER TABLE server_metrics ADD COLUMN player_max INTEGER",
        "ALTER TABLE server_metrics ADD COLUMN host_cpu_percent REAL",
        "ALTER TABLE server_metrics ADD COLUMN host_memory_percent REAL",
        "ALTER TABLE server_metrics ADD COLUMN disk_used_percent REAL",
        "ALTER TABLE server_metrics ADD COLUMN disk_free_mb REAL",
        "ALTER TABLE server_metrics ADD COLUMN disk_read_kbps REAL",
        "ALTER TABLE server_metrics ADD COLUMN disk_write_kbps REAL",
        "ALTER TABLE server_metrics ADD COLUMN net_sent_kbps REAL",
        "ALTER TABLE server_metrics ADD COLUMN net_recv_kbps REAL",
        "ALTER TABLE server_metrics ADD COLUMN io_wait_percent REAL",
        "ALTER TABLE server_metrics ADD COLUMN entity_count INTEGER",
        "ALTER TABLE server_metrics ADD COLUMN tile_entity_count INTEGER",
        "ALTER TABLE server_metrics ADD COLUMN world_size_mb REAL",
        "ALTER TABLE server_metrics ADD COLUMN loaded_chunks_count INTEGER",
        "ALTER TABLE server_metrics ADD COLUMN host_status VARCHAR(16) NOT NULL DEFAULT 'not_measured'",
        "ALTER TABLE server_metrics ADD COLUMN disk_status VARCHAR(16) NOT NULL DEFAULT 'not_measured'",
        "ALTER TABLE server_metrics ADD COLUMN io_status VARCHAR(16) NOT NULL DEFAULT 'not_measured'",
        "ALTER TABLE server_metrics ADD COLUMN net_status VARCHAR(16) NOT NULL DEFAULT 'not_measured'",
        "ALTER TABLE server_metrics ADD COLUMN iowait_status VARCHAR(16) NOT NULL DEFAULT 'not_measured'",
        "ALTER TABLE server_metrics ADD COLUMN world_probe_status VARCHAR(16) NOT NULL DEFAULT 'not_measured'",
        # EN: Advanced JVM memory and garbage collection telemetry fields.
        # JA: JVM ヒープメモリおよびガベージコレクション高度テレメトリ指標。
        "ALTER TABLE server_metrics ADD COLUMN jvm_heap_used_mb REAL",
        "ALTER TABLE server_metrics ADD COLUMN jvm_heap_max_mb REAL",
        "ALTER TABLE server_metrics ADD COLUMN gc_time_ms REAL",
        "ALTER TABLE server_metrics ADD COLUMN world_load_time_ms REAL",
        "ALTER TABLE server_metrics ADD COLUMN jvm_status VARCHAR(16) NOT NULL DEFAULT 'not_measured'",
        "ALTER TABLE server_metrics ADD COLUMN jvm_error_code VARCHAR(32)",
        # EN: Provenance and audit metadata for recorded metric events.
        # JA: 記録されたメトリクスイベントの発行元および監査メタデータ。
        "ALTER TABLE server_metric_events ADD COLUMN created_by VARCHAR(64) NOT NULL DEFAULT 'system'",
        "ALTER TABLE server_metric_events ADD COLUMN source VARCHAR(16) NOT NULL DEFAULT 'auto'",
        "CREATE INDEX IF NOT EXISTS ix_metric_rollups_lookup ON metric_rollups(server_id, granularity, bucket_start)",
        # EN: Lookup indexes for anonymized player session privacy tracking.
        # JA: 匿名化されたプレイヤーセッションの高速照会インデックス。
        "CREATE INDEX IF NOT EXISTS ix_player_session_hashes_server_time ON player_session_hashes(server_id, sampled_at)",
        "CREATE INDEX IF NOT EXISTS ix_player_session_hashes_lookup ON player_session_hashes(server_id, player_hash, sampled_at)",
        # EN: Associate audit logs with target server ID.
        # JA: 監査ログを対象サーバー ID に紐付けるカラムとインデックス。
        "ALTER TABLE audit_logs ADD COLUMN server_id VARCHAR",
        "CREATE INDEX IF NOT EXISTS ix_audit_logs_server_id ON audit_logs(server_id)",
        # EN: Backfill server_id for audit logs matching known server names.
        # JA: サーバー名と一致する監査ログの server_id を自動補正更新。
        "UPDATE audit_logs SET server_id = (SELECT id FROM minecraft_servers WHERE minecraft_servers.name = audit_logs.target) WHERE server_id IS NULL AND target IN (SELECT name FROM minecraft_servers)",
        # EN: Backfill server_id for metric events matching known server names.
        # JA: サーバー名と一致するメトリクスイベントの server_id を自動補正更新。
        "UPDATE server_metric_events SET server_id = (SELECT id FROM minecraft_servers WHERE minecraft_servers.name = server_metric_events.label) WHERE server_id IS NULL AND label IN (SELECT name FROM minecraft_servers)",
        # EN: Reset inadvertent Java default launch files on Bedrock server records.
        # JA: Bedrock サーバーに設定された Java 既定ファイル名を空文字へ補正。
        "UPDATE minecraft_servers SET launch_file='', jar_file='' WHERE server_type='bedrock' AND (launch_file='server.jar' OR jar_file='server.jar')",
        # EN: Server-specific RCON configuration settings (Java Edition).
        # JA: Java 版向けのサーバー単位 RCON 設定カラム。
        "ALTER TABLE minecraft_servers ADD COLUMN rcon_enabled BOOLEAN NOT NULL DEFAULT 1",
        "ALTER TABLE minecraft_servers ADD COLUMN rcon_port INTEGER",
        "ALTER TABLE minecraft_servers ADD COLUMN rcon_password VARCHAR(128) NOT NULL DEFAULT ''",
        # EN: Server auto-start on boot, crash auto-restart policy, and retry tuning columns.
        # JA: サーバー起動時自動起動、クラッシュ時自動再起動ポリシー、および再試行設定カラム。
        "ALTER TABLE minecraft_servers ADD COLUMN auto_start_on_boot BOOLEAN NOT NULL DEFAULT 0",
        "ALTER TABLE minecraft_servers ADD COLUMN auto_restart_on_crash BOOLEAN NOT NULL DEFAULT 0",
        "ALTER TABLE minecraft_servers ADD COLUMN max_crash_restarts INTEGER NOT NULL DEFAULT 3",
        "ALTER TABLE minecraft_servers ADD COLUMN crash_restart_delay_sec INTEGER NOT NULL DEFAULT 10",
        # EN: Process-level physical memory and CPU quota limit columns.
        # JA: プロセス単位の物理メモリ上限および CPU クォータ上限設定カラム。
        "ALTER TABLE minecraft_servers ADD COLUMN memory_max_mb INTEGER",
        "ALTER TABLE minecraft_servers ADD COLUMN cpu_quota_percent INTEGER",
        "UPDATE minecraft_servers SET auto_restart_on_crash = auto_restart WHERE auto_restart IS NOT NULL AND auto_restart = 1",
        # EN: Hashed MFA recovery codes storage on user accounts.
        # JA: ユーザーアカウントにおけるハッシュ化 MFA リカバリコード保存カラム。
        "ALTER TABLE users ADD COLUMN mfa_recovery_codes_json TEXT NOT NULL DEFAULT '[]'",
        # EN: Soft-expiration audit retention columns on user and group permission grants.
        # JA: ユーザーおよびグループ個別権限の論理失効状態・履歴保持カラム。
        "ALTER TABLE user_permission_grants ADD COLUMN is_expired BOOLEAN NOT NULL DEFAULT 0",
        "ALTER TABLE user_permission_grants ADD COLUMN expired_at DATETIME",
        "ALTER TABLE group_permission_grants ADD COLUMN is_expired BOOLEAN NOT NULL DEFAULT 0",
        "ALTER TABLE group_permission_grants ADD COLUMN expired_at DATETIME",
        # EN: Maintenance mode and persistent per-server Discord integration columns.
        # JA: メンテナンスモード状態および永続化されたサーバー単位 Discord 連携設定カラム。
        "ALTER TABLE minecraft_servers ADD COLUMN maintenance_mode BOOLEAN NOT NULL DEFAULT 0",
        "ALTER TABLE minecraft_servers ADD COLUMN discord_webhook_url VARCHAR(512) NOT NULL DEFAULT ''",
        "ALTER TABLE minecraft_servers ADD COLUMN discord_auto_start_mode VARCHAR(32) NOT NULL DEFAULT 'backend_boot'",
        "ALTER TABLE minecraft_servers ADD COLUMN discord_chat_relay_enabled BOOLEAN NOT NULL DEFAULT 1",
        "ALTER TABLE minecraft_servers ADD COLUMN discord_allowed_role_ids TEXT NOT NULL DEFAULT ''",
        # EN: Backup encryption tracking, remote artifact tracking, and remote retention policy columns.
        # JA: バックアップ暗号化識別、リモート実ファイル追跡、およびリモート世代保持ポリシーカラム。
        "ALTER TABLE backup_profiles ADD COLUMN remote_retention_enabled BOOLEAN NOT NULL DEFAULT 1",
        "ALTER TABLE backups ADD COLUMN is_encrypted BOOLEAN NOT NULL DEFAULT 0",
        "ALTER TABLE backups ADD COLUMN remote_artifacts_json TEXT NOT NULL DEFAULT '[]'",
        # EN: Persisted OS process ID and creation timestamp for abrupt-shutdown orphan recovery.
        # JA: 強制終了後の孤立プロセス安全回収に向けた OS プロセス ID および生成時刻カラム。
        "ALTER TABLE minecraft_servers ADD COLUMN last_pid INTEGER",
        "ALTER TABLE minecraft_servers ADD COLUMN last_pid_create_time FLOAT",
        # EN: Persistent server card display order index across management views.
        # JA: サーバー管理画面および関連画面全体で共有される表示順インデックスカラム。
        "ALTER TABLE minecraft_servers ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0",
        # EN: Per-user dashboard widget layout configuration column.
        # JA: ユーザー個別ダッシュボード配置設定を保存するカラム。
        "ALTER TABLE users ADD COLUMN dashboard_layout_json TEXT NOT NULL DEFAULT ''",
        # EN: Delegation rule pause toggle, expiration deadline, and alert rule silencing columns.
        # JA: 委任ルールの一時停止・有効期限およびアラートルールのサイレンス期限カラム。
        "ALTER TABLE delegation_rules ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1",
        "ALTER TABLE delegation_rules ADD COLUMN expires_at DATETIME",
        "ALTER TABLE alert_rules ADD COLUMN silenced_until DATETIME",
        # EN: Automatic UPnP/NAT-PMP exposure flag and lookup indexes for network tables.
        # JA: サーバー別 UPnP 自動開放フラグおよびネットワーク管理テーブル用検索インデックス。
        "ALTER TABLE minecraft_servers ADD COLUMN upnp_enabled BOOLEAN NOT NULL DEFAULT 0",
        "CREATE INDEX IF NOT EXISTS ix_server_port_mappings_server_id ON server_port_mappings(server_id)",
        "CREATE INDEX IF NOT EXISTS ix_tunnel_endpoints_server_id ON tunnel_endpoints(server_id)",
    ]
    for stmt in migrations:
        try:
            await conn.execute(text(stmt))
            logger.info("Migration applied: %s...", stmt[:60])
        except Exception:  # noqa: BLE001
            pass

    await _ensure_column(conn, "users", "must_change_password", "BOOLEAN NOT NULL DEFAULT 0")
    await _ensure_column(conn, "users", "recovery_password_expires_at", "DATETIME DEFAULT NULL")
    await _ensure_column(conn, "users", "mfa_last_used_step", "INTEGER DEFAULT NULL")
    await _ensure_column(conn, "users", "ui_preferences_json", "TEXT NOT NULL DEFAULT ''")
    await _ensure_column(conn, "minecraft_servers", "upnp_enabled", "BOOLEAN NOT NULL DEFAULT 0")
    await _ensure_column(conn, "minecraft_servers", "discord_config_json", "TEXT NOT NULL DEFAULT ''")
    await _ensure_column(conn, "minecraft_servers", "discord_bot_credential_id", "VARCHAR(64)")
    await _ensure_column(conn, "minecraft_servers", "crash_guard_state", "VARCHAR(16) NOT NULL DEFAULT 'closed'")
    await _ensure_column(conn, "minecraft_servers", "crash_guard_reason", "VARCHAR(32) NOT NULL DEFAULT ''")
    await _ensure_column(conn, "minecraft_servers", "crash_guard_tripped_at", "DATETIME")
    await _ensure_column(conn, "minecraft_servers", "crash_guard_reset_at", "DATETIME")
    await _ensure_column(conn, "automation_profiles", "schedule_checked_at", "DATETIME")
    await _ensure_column(
        conn, "minecraft_servers", "group_id", "VARCHAR REFERENCES server_groups(id) ON DELETE SET NULL"
    )
    await _ensure_column(conn, "minecraft_servers", "group_position", "INTEGER NOT NULL DEFAULT 0")
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_minecraft_servers_group_id ON minecraft_servers(group_id)"))
    await _ensure_column(
        conn, "automation_profiles", "group_id", "VARCHAR REFERENCES server_groups(id) ON DELETE CASCADE"
    )
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_automation_profiles_group_id ON automation_profiles(group_id)"))
    await _ensure_column(conn, "automation_execution_logs", "group_id", "VARCHAR")
    # EN: The defaults keep existing profiles and backups exactly as they were: stored locally, built locally.
    # JA: 既定値により、既存の設定とバックアップは「ローカルに保存し、ローカルで作る」従来の動作のままになる。
    await _ensure_column(conn, "backup_profiles", "keep_local", "BOOLEAN NOT NULL DEFAULT 1")
    await _ensure_column(conn, "backup_profiles", "write_mode", "VARCHAR(16) NOT NULL DEFAULT 'staged'")
    await _ensure_column(conn, "backup_profiles", "direct_server_mode", "VARCHAR(16) NOT NULL DEFAULT 'live'")
    await _ensure_column(conn, "backup_profiles", "freeze_limit_minutes", "INTEGER NOT NULL DEFAULT 15")
    await _ensure_column(conn, "backup_profiles", "verify_readback", "BOOLEAN NOT NULL DEFAULT 0")
    await _ensure_column(conn, "backups", "local_state", "VARCHAR(16) NOT NULL DEFAULT 'kept'")
    await _ensure_column(conn, "backups", "purpose", "VARCHAR(16) NOT NULL DEFAULT ''")
    await _ensure_column(conn, "backups", "leftovers_json", "TEXT NOT NULL DEFAULT ''")
    await _ensure_column(conn, "minecraft_servers", "incomplete_restore_json", "TEXT NOT NULL DEFAULT ''")
    await conn.execute(
        text("CREATE INDEX IF NOT EXISTS ix_automation_execution_logs_group_id ON automation_execution_logs(group_id)")
    )
    try:
        await conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_minecraft_servers_discord_bot_credential_id "
                "ON minecraft_servers(discord_bot_credential_id)"
            )
        )
    except Exception:  # noqa: BLE001
        pass


async def _ensure_column(conn, table: str, column: str, ddl: str) -> None:
    """
    EN: Add a missing SQLite column after checking PRAGMA table_info so schema errors are never masked.
    JA: PRAGMA table_info で既存カラム有無を確認した上で未存在の列を追加するマイグレーションヘルパー。
    """
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", column):
        raise ValueError(f"Unsafe identifier for schema migration: {table}.{column}")
    res = await conn.execute(text(f"PRAGMA table_info({table})"))
    existing = {row[1] for row in res.fetchall()}
    if column not in existing:
        await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
        logger.info("Migration applied: %s.%s added", table, column)


# EN: Required schema columns for server import sessions and tasks.
# JA: サーバーインポートセッションおよびタスクの必須スキーマカラム定義。
_IMPORT_REQUIRED_COLUMNS: dict[str, frozenset] = {
    "import_sessions": frozenset(
        {
            "id",
            "user_id",
            "import_type",
            "status",
            "target_server_name",
            "display_name",
            "assigned_port",
            "port_secondary",
            "total_bytes",
            "received_bytes",
            "total_files",
            "received_files",
            "next_chunk_index",
            "commit_requested",
            "config_json",
            "error_code",
            "error_detail",
            "last_heartbeat",
            "server_id",
            "created_at",
            "updated_at",
            "completed_at",
            "cancelled_at",
            "failed_at",
            "deleted_at",
        }
    ),
    "import_tasks": frozenset(
        {
            "task_id",
            "session_id",
            "phase",
            "status",
            "progress_percent",
            "error_code",
            "detail_json",
            "created_at",
            "updated_at",
            "completed_at",
        }
    ),
}


async def _verify_import_tables(conn):
    """
    EN: Validate mandatory schema columns for import tables and fail fast if columns are missing.
    JA: インポート基盤テーブルの必須カラムを検証し、欠落時はフェイルファストとして例外を送出する。
    """
    for table, required in _IMPORT_REQUIRED_COLUMNS.items():
        result = await conn.exec_driver_sql(f"PRAGMA table_info({table})")
        existing = {row[1] for row in result.fetchall()}
        missing = required - existing
        if missing:
            raise RuntimeError(f"import 基盤テーブル '{table}' に必須カラムがありません: {sorted(missing)}")


async def _migrate_java_version_nullability(conn) -> None:
    """
    EN: Ensure minecraft_servers.java_version column is nullable across SQLite databases.
    JA: SQLite データベースにおいて minecraft_servers.java_version が NULL 許容であることを保証する。
    """
    if conn.dialect.name == "sqlite":
        try:
            result = await conn.exec_driver_sql("PRAGMA table_info(minecraft_servers)")
            cols = result.fetchall()
            jv_col = next((c for c in cols if c[1] == "java_version"), None)
            if jv_col and jv_col[3] == 1:
                await conn.exec_driver_sql("ALTER TABLE minecraft_servers RENAME COLUMN java_version TO _legacy_jv")
                await conn.exec_driver_sql("ALTER TABLE minecraft_servers ADD COLUMN java_version VARCHAR(32)")
                await conn.exec_driver_sql("UPDATE minecraft_servers SET java_version = NULLIF(_legacy_jv, '')")
                await conn.exec_driver_sql("ALTER TABLE minecraft_servers DROP COLUMN _legacy_jv")
                logger.info("Migrated minecraft_servers.java_version column to nullable")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to migrate java_version nullability: %s", exc)


async def _reconcile_stuck_one_shot_notifications(conn) -> None:
    """
    EN: Reconcile lingering one-shot notifications left in running state at 0% progress into terminal states on startup.
    JA: 起動時に実行中・進捗 0% のまま滞留しているワンショット通知を整合する完了ステータスへ修復する。
    """
    now = datetime.now(timezone.utc)
    try:
        # EN: Instant skip/crash/suppression events never report incremental progress and settle as failed.
        # JA: 自動起動スキップ・クラッシュ上限・オートメーションの見送りは即時終了イベントのため failed / 100% へ修復する。
        await conn.execute(
            text(
                "UPDATE notifications "
                "SET status = 'failed', progress = 100, completed_at = COALESCE(completed_at, :now) "
                "WHERE status = 'running' AND type IN ('server_auto_start', 'server_crash', 'automation_skipped')"
            ),
            {"now": now},
        )
        # EN: Post-restore port resync notices represent a completed informational sync.
        # JA: リストア後のポート再同期通知は完了済みの成功通知として修復する。
        await conn.execute(
            text(
                "UPDATE notifications "
                "SET status = 'success', progress = 100, completed_at = COALESCE(completed_at, :now) "
                "WHERE status = 'running' AND type = 'backup' AND title = 'i18n:backup.notif_port_resynced_title'"
            ),
            {"now": now},
        )
        res = await conn.execute(
            text("SELECT id, detail FROM notifications WHERE status = 'running' AND type = 'automation_confirmation'")
        )
        pending_notifs = res.fetchall()
        if not pending_notifs:
            return
        conf_res = await conn.execute(text("SELECT id, status FROM automation_confirmations"))
        conf_statuses = {row[0]: row[1] for row in conf_res.fetchall()}
        for notif_id, raw_detail in pending_notifs:
            try:
                detail_obj = json.loads(raw_detail or "{}")
                if not isinstance(detail_obj, dict):
                    detail_obj = {}
            except Exception:  # noqa: BLE001
                detail_obj = {}
            conf_id = detail_obj.get("confirmation_id")
            if not isinstance(conf_id, str) or not conf_id:
                continue
            conf_status = conf_statuses.get(conf_id)
            if conf_status == "pending":
                continue
            if conf_status == "approved":
                target_status, decision = "success", "approved"
            elif conf_status == "rejected":
                target_status, decision = "cancelled", "rejected"
            else:
                target_status, decision = "failed", "expired"
            detail_obj["decision"] = decision
            await conn.execute(
                text(
                    "UPDATE notifications "
                    "SET status = :status, progress = 100, "
                    "completed_at = COALESCE(completed_at, :now), detail = :detail "
                    "WHERE id = :id AND status = 'running'"
                ),
                {
                    "status": target_status,
                    "now": now,
                    "detail": json.dumps(detail_obj, ensure_ascii=False),
                    "id": notif_id,
                },
            )
    except Exception as exc:  # noqa: BLE001
        logger.debug("One-shot notification reconciliation skipped: %s", exc)


async def _reconcile_orphaned_job_notifications(conn) -> None:
    """
    EN: Reconcile long-running job notifications left in running/cancelling state across an unclean restart.
    JA: 再起動や異常終了で running / cancelling のまま取り残された長時間ジョブ通知を起動時に failed へ修復する。
    """
    now = datetime.now(timezone.utc)
    try:
        res = await conn.execute(
            text(
                "SELECT id, type, server_id, detail FROM notifications "
                "WHERE status IN ('running', 'cancelling') AND type IN ('server', 'backup', 'restore')"
            )
        )
        rows = res.fetchall()
        for notif_id, notif_type, server_id, raw_detail in rows:
            try:
                detail_obj = json.loads(raw_detail or "{}")
                if not isinstance(detail_obj, dict):
                    detail_obj = {}
            except Exception:  # noqa: BLE001
                detail_obj = {}
            for k in ("sub_progress", "sub_label_key", "sub_label_params", "sub_eta_seconds"):
                detail_obj.pop(k, None)
            if notif_type == "server" and server_id:
                detail_obj["retry_endpoint"] = f"/servers/{server_id}/download-jar"
            await conn.execute(
                text(
                    "UPDATE notifications "
                    "SET status = 'failed', message = 'i18n:notifications.interrupted_by_restart', "
                    "completed_at = COALESCE(completed_at, :now), detail = :detail "
                    "WHERE id = :id AND status IN ('running', 'cancelling')"
                ),
                {
                    "now": now,
                    "detail": json.dumps(detail_obj, ensure_ascii=False),
                    "id": notif_id,
                },
            )
        if rows:
            logger.info("Reconciled %d orphaned running/cancelling job notification(s).", len(rows))
    except Exception as exc:  # noqa: BLE001
        logger.debug("Orphaned job notification reconciliation skipped: %s", str(exc))


async def _initialize_server_sort_order(conn) -> None:
    """
    EN: Assign deterministic sequential sort_order values when existing servers all retain default zero order.
    JA: 既存サーバーの並び順がすべて既定値 0 のままの場合に限り、作成順で連番の sort_order を初期設定する。
    """
    try:
        rows = (
            await conn.execute(
                text(
                    "SELECT id, sort_order FROM minecraft_servers "
                    "ORDER BY created_at ASC, name ASC, id ASC"
                )
            )
        ).fetchall()
        if len(rows) >= 2 and all((row[1] or 0) == 0 for row in rows):
            for idx, row in enumerate(rows):
                await conn.execute(
                    text("UPDATE minecraft_servers SET sort_order = :idx WHERE id = :id"),
                    {"idx": idx, "id": row[0]},
                )
            logger.info("Initialized sort_order for %d server(s).", len(rows))
    except Exception as exc:  # noqa: BLE001
        logger.debug("Server sort_order initialization skipped: %s", exc)


async def init_db():
    """
    EN: Initialize database schema, apply migrations, and verify import table contracts.
    JA: データベーススキーマを初期化し、マイグレーションを適用した上でインポートテーブル規約を検証する。
    """
    import models  # noqa: F401
    from services.automation_migration import migrate_scheduler_tables

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # EN: Runs before permission seeding so renamed keys keep their existing grants.
        # JA: 権限キーの改名で既存の付与を引き継げるよう、権限シードより前に実行する。
        await migrate_scheduler_tables(conn)
        await _run_migrations(conn)
        await _migrate_java_version_nullability(conn)
        await _verify_import_tables(conn)
        await _reconcile_stuck_one_shot_notifications(conn)
        await _reconcile_orphaned_job_notifications(conn)
        await _initialize_server_sort_order(conn)
    _enforce_sqlite_file_permissions()
    logger.info("Database initialized")


def initial_admin_password_path() -> Path:
    """
    EN: Return filesystem path for the one-time initial administrator password notice file.
    JA: 初回管理者ランダムパスワードを書き出すワンタイムファイルパスを返す。
    """
    return Path(settings.DATA_DIR) / "initial_admin_password.txt"


def remove_initial_admin_password_file() -> None:
    """
    EN: Remove the one-time initial administrator password file cleanly once credentials have been updated.
    JA: 初期管理者パスワードの変更完了後にワンタイム認証情報ファイルを安全に削除する。
    """
    pw_path = initial_admin_password_path()
    try:
        pw_path.unlink()
    except FileNotFoundError:
        return
    except OSError as exc:
        logger.warning("Failed to delete initial admin password file %s: %s", pw_path, exc)


def admin_recovery_password_path(data_dir: Path | str | None = None) -> Path:
    """
    EN: Return filesystem path for the temporary emergency recovery administrator password file.
    JA: 緊急回復用の一時管理者パスワードを書き出すワンタイムファイルパスを返す。
    """
    base = Path(data_dir) if data_dir is not None else Path(settings.DATA_DIR)
    return base / "admin_recovery_password.txt"


def remove_admin_recovery_password_file(data_dir: Path | str | None = None) -> None:
    """
    EN: Remove any leftover emergency recovery password file once credentials have been rotated or expired.
    JA: パスワード変更完了または失効時に、残存している緊急回復用仮パスワードファイルを安全に削除する。
    """
    pw_path = admin_recovery_password_path(data_dir)
    try:
        pw_path.unlink()
    except FileNotFoundError:
        return
    except OSError as exc:
        logger.warning("Failed to delete admin recovery password file %s: %s", pw_path, str(exc))


def _generate_initial_admin_password() -> str:
    """
    EN: Generate a high-entropy random initial administrator password meeting strength policy requirements.
    JA: パスワード強度ポリシーを満たす高エントロピーな初期管理者ランダムパスワードを生成する。
    """
    candidate = secrets.token_urlsafe(18)
    if not (any(ch.isalpha() for ch in candidate) and any(ch.isdigit() for ch in candidate)):
        candidate = f"{candidate}A1"
    return candidate


async def create_default_admin():
    """
    EN: Seed initial administrator with a random bootstrap password or mark legacy default credentials for forced rotation.
    JA: 初期管理者が存在しない場合はランダム初期パスワードで作成し、既存既定パスワード残存時は強制変更を要求する。
    """
    from core.security import hash_password, verify_password
    from models import User
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.username == "admin"))
        admin = result.scalar_one_or_none()
        if admin is None:
            initial_password = _generate_initial_admin_password()
            admin = User(
                username="admin",
                hashed_password=hash_password(initial_password),
                display_name="管理者",
                role="admin",
                is_active=True,
                permission_level=1,
                must_change_password=True,
            )
            db.add(admin)
            await db.commit()

            pw_path = initial_admin_password_path()
            pw_path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(pw_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            try:
                os.write(fd, (initial_password + "\n").encode("utf-8"))
            finally:
                os.close(fd)
            try:
                os.chmod(pw_path, 0o600)
            except OSError:
                pass

            sys.stdout.write(
                "\n"
                "========================================================================\n"
                "SectorTail Initial Administrator Account Created\n"
                "  Username : admin\n"
                f"  Password : saved with 0600 permissions to {pw_path}\n"
                "  Action   : Sign in and set a new password immediately.\n"
                "========================================================================\n"
            )
            sys.stdout.flush()
            logger.warning(
                "Initial administrator account 'admin' created with a random bootstrap password stored in %s. "
                "Password change is required on first sign-in.",
                pw_path,
            )
        else:
            if verify_password("admin", admin.hashed_password):
                if not getattr(admin, "must_change_password", False):
                    admin.must_change_password = True
                    await db.commit()
                logger.warning(
                    "SECURITY WARNING: Default admin password ('admin') is still active! "
                    "Password change is now enforced before accessing management features."
                )


async def create_default_roles_and_permissions():
    """
    EN: Seed initial permissions and default system roles in an idempotent manner.
    JA: 初期権限一覧および既定のシステムロールを冪等にシード投入する。
    """
    from services import permission_service

    async with AsyncSessionLocal() as db:
        await permission_service.seed_initial_permissions(db)
        await permission_service.seed_system_roles(db)
        await permission_service.cleanup_user_role_legacy_admin_permissions(db)
        await permission_service.assign_admin_role_to_admin_users(db)
        # EN: Ensure default system roles default to allow_all for server scopes.
        # JA: システムロールのサーバーアクセス範囲を全許可 (allow_all) で初期化。
        await permission_service.seed_role_server_scopes(db)
        await permission_service.seed_server_permissions(db)
        await permission_service.seed_feature_permissions(db)


async def get_db():
    """
    EN: FastAPI dependency yielding an asynchronous SQLAlchemy database session.
    JA: 非同期 SQLAlchemy データベースセッションを提供する FastAPI 依存性。
    """
    async with AsyncSessionLocal() as session:
        yield session


async def migrate_metrics_retention_days():
    """
    EN: Ensure metrics_retention_days column exists on minecraft_servers table.
    JA: minecraft_servers テーブルに metrics_retention_days カラムが存在することを保証する。
    """
    async with engine.begin() as conn:
        cols = await conn.run_sync(
            lambda c: [r[1] for r in c.exec_driver_sql("PRAGMA table_info(minecraft_servers)").fetchall()]
        )
        if "metrics_retention_days" not in cols:
            await conn.exec_driver_sql("ALTER TABLE minecraft_servers ADD COLUMN metrics_retention_days INTEGER")
