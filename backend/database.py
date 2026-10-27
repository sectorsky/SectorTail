import logging
import os

from core.config import settings
from sqlalchemy import event, text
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


# [今回追加: インポート刷新 Part 01 / REQ-030] SQLite 接続 PRAGMA。
#   新規接続ごとに外部キー制約と busy timeout を有効化する〔補完 C-06〕。
#   SQLite 以外のバックエンドでは登録しない (PRAGMA は SQLite 固有)。
def _set_sqlite_pragma(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        # [Fix] 頻繁なポーリングとチャンク受信の並行処理による
        # sqlite3.OperationalError: database is locked を防ぐため WAL モードを有効化
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
    finally:
        cursor.close()


if engine.sync_engine.url.get_backend_name() == "sqlite":
    event.listen(engine.sync_engine, "connect", _set_sqlite_pragma)


class Base(DeclarativeBase):
    pass


async def _run_migrations(conn):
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
        # [改修④] Bedrock の server-portv6 / Java の query.port を個別管理するための
        # サブポートカラム。NULL = 未設定 (Bedrock は port+1 / Java は port と同値で同期)。
        "ALTER TABLE minecraft_servers ADD COLUMN port_secondary INTEGER",
        # [既存] サーバー最終起動日時。NULL = 未起動。
        "ALTER TABLE minecraft_servers ADD COLUMN last_started_at DATETIME",
        # [改修①] サーバー単位の起動ファイル名。
        "ALTER TABLE minecraft_servers ADD COLUMN launch_file VARCHAR(256) NOT NULL DEFAULT 'server.jar'",
        # [改修③] Fabric loader / installer バージョンを jvm_args から分離。
        "ALTER TABLE minecraft_servers ADD COLUMN fabric_loader_version VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE minecraft_servers ADD COLUMN fabric_installer_version VARCHAR(64) NOT NULL DEFAULT ''",
        # [今回追加] サーバー単位の指定 Java バージョン (NULL / 空 = デフォルト自動解決)。
        "ALTER TABLE minecraft_servers ADD COLUMN java_version VARCHAR(32)",
        # [既存] ユーザー管理基盤の拡張カラム。
        "ALTER TABLE users ADD COLUMN permission_level INTEGER NOT NULL DEFAULT 100",
        "ALTER TABLE users ADD COLUMN updated_at DATETIME",
        "ALTER TABLE users ADD COLUMN token_invalid_before DATETIME",
        # 既存 admin は最上位レベル 1 に引き上げる。
        "UPDATE users SET permission_level = 1 WHERE role = 'admin'",
        # [今回追加: MFA / 再認証] TOTP シークレット (暗号化) と有効フラグ。
        "ALTER TABLE users ADD COLUMN mfa_secret TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE users ADD COLUMN mfa_enabled BOOLEAN NOT NULL DEFAULT 0",
        # [今回追加: MFA 運用区分] required (必須) / optional (任意) / disabled (不要)。
        "ALTER TABLE users ADD COLUMN mfa_policy VARCHAR(16) NOT NULL DEFAULT 'optional'",
        # [今回追加: MFA 案内の再表示制御] ログイン時の MFA 設定案内を表示しない選択。
        "ALTER TABLE users ADD COLUMN mfa_setup_dismissed BOOLEAN NOT NULL DEFAULT 0",
        # [今回追加: アクティブセッション管理拡張] 端末 / OS / ブラウザ / 概算地域。
        "ALTER TABLE user_sessions ADD COLUMN device_info VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE user_sessions ADD COLUMN os_info VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE user_sessions ADD COLUMN browser_info VARCHAR(64) NOT NULL DEFAULT ''",
        "ALTER TABLE user_sessions ADD COLUMN geo_region VARCHAR(64) NOT NULL DEFAULT ''",
        # [今回追加: 期限付き権限] 失効前通知の二重送信防止カラム。
        "ALTER TABLE user_permission_grants ADD COLUMN notified_expiry_at DATETIME",
        "ALTER TABLE group_permission_grants ADD COLUMN notified_expiry_at DATETIME",
        # [今回追加: セッション管理] user_sessions テーブルは
        # Base.metadata.create_all で作成される (新設テーブルのため ALTER 不要)。
        # [今回改修: 残骸削除] 未使用モデル StorageConfig の削除に伴い、
        # 既存 DB に残存する storage_configs テーブルを起動時に削除する。
        # SQLite / 他 DB ともに IF EXISTS 付きで冪等。BackupProfile.storage_id は
        # 外部キー制約なしのプレーン文字列カラムへ変更済みのため参照先不存在で問題ない。
        "DROP TABLE IF EXISTS storage_configs",
        # [今回追加: 監査 Phase0 / 改修1〜4] server_metrics スキーマ拡張。
        # SQLite の ALTER TABLE ADD COLUMN は非破壊で、Windows / Ubuntu / Termux
        # (aiosqlite) いずれの環境でも冪等に動作する。既存の全カラム (timestamp,
        # cpu_percent, memory_mb, player_count, tps) はそのまま残し、追加分のみ
        # 新設する。既存行 (旧スキーマ) は sampled_at NULL のまま残るため、
        # 追加後に UPDATE で timestamp をコピーする既存データ移行を行う。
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
        # 既存データ移行: sampled_at 未設定行は旧 timestamp をコピーする (冪等)。
        "UPDATE server_metrics SET sampled_at = timestamp WHERE sampled_at IS NULL",
        # 一意制約: 同一サーバー・同一 sampled_at を重複させない (F-07)。
        # 既存 DB に対しても再作成される (IF NOT EXISTS で冪等)。
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_server_metrics_sampled ON server_metrics(server_id, sampled_at)",
        "CREATE INDEX IF NOT EXISTS ix_server_metrics_server_id ON server_metrics(server_id)",
        # [今回追加: 監査 Phase1 / ダッシュボード改修] 拡張指標カラム。
        # ALTER TABLE ADD COLUMN は非破壊かつ冪等 (重複時は下の例外捕捉でスキップ)。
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
        # [第7回追加: 監査 F-14/F-16] JVM / ワールド高度指標カラム。
        # ALTER ADD COLUMN は非破壊・冪等 (重複時は例外捕捉でスキップ)。
        "ALTER TABLE server_metrics ADD COLUMN jvm_heap_used_mb REAL",
        "ALTER TABLE server_metrics ADD COLUMN jvm_heap_max_mb REAL",
        "ALTER TABLE server_metrics ADD COLUMN gc_time_ms REAL",
        "ALTER TABLE server_metrics ADD COLUMN world_load_time_ms REAL",
        "ALTER TABLE server_metrics ADD COLUMN jvm_status VARCHAR(16) NOT NULL DEFAULT 'not_measured'",
        "ALTER TABLE server_metrics ADD COLUMN jvm_error_code VARCHAR(32)",
        # [第5回追加: 監査 F-37/F-09 系] server_metric_events の監査カラム。
        # ALTER ADD COLUMN は非破壊・冪等 (重複時は例外捕捉でスキップ)。
        # 新規テーブル metric_rollups / saved_views は Base.metadata.create_all で作成。
        "ALTER TABLE server_metric_events ADD COLUMN created_by VARCHAR(64) NOT NULL DEFAULT 'system'",
        "ALTER TABLE server_metric_events ADD COLUMN source VARCHAR(16) NOT NULL DEFAULT 'auto'",
        "CREATE INDEX IF NOT EXISTS ix_metric_rollups_lookup ON metric_rollups(server_id, granularity, bucket_start)",
        # [今回追加: 監査 F-17/F-42] player_session_hashes インデックス。
        # テーブルは Base.metadata.create_all で作成され、インデックス作成は IF NOT EXISTS で冪等。
        "CREATE INDEX IF NOT EXISTS ix_player_session_hashes_server_time ON player_session_hashes(server_id, sampled_at)",
        "CREATE INDEX IF NOT EXISTS ix_player_session_hashes_lookup ON player_session_hashes(server_id, player_hash, sampled_at)",
        # [今回追加: F-33] 監査ログの server_id カラム追加とイベント紐付けの厳密化
        "ALTER TABLE audit_logs ADD COLUMN server_id VARCHAR",
        "CREATE INDEX IF NOT EXISTS ix_audit_logs_server_id ON audit_logs(server_id)",
        # 既存監査ログの server_id を target (サーバー名) に基づき補正更新
        "UPDATE audit_logs SET server_id = (SELECT id FROM minecraft_servers WHERE minecraft_servers.name = audit_logs.target) WHERE server_id IS NULL AND target IN (SELECT name FROM minecraft_servers)",
        # 既存イベント (server_metric_events) の server_id を label に基づき補正更新
        "UPDATE server_metric_events SET server_id = (SELECT id FROM minecraft_servers WHERE minecraft_servers.name = server_metric_events.label) WHERE server_id IS NULL AND label IN (SELECT name FROM minecraft_servers)",
        # [TSK-02] Bedrock の launch_file / jar_file に Java 用既定値 'server.jar' が
        # 保存されてしまった既存レコードを空文字へ補正する (冪等・全 OS 共通)。
        # 空文字に戻すと services/launch_command.py の _normalize_launch_file が
        # OS 既定の bedrock_server[.exe] を自動選択する設計と整合する。
        "UPDATE minecraft_servers SET launch_file='', jar_file='' WHERE server_type='bedrock' AND (launch_file='server.jar' OR jar_file='server.jar')",
        # [TSK-06] RCON 連携のサーバー単位設定カラム (Java 版のみ使用)。
        # rcon_password は Fernet 暗号化済み文字列を格納する (平文保存禁止)。
        # ALTER TABLE ADD COLUMN は非破壊かつ重複時は下の例外捕捉でスキップ (冪等)。
        "ALTER TABLE minecraft_servers ADD COLUMN rcon_enabled BOOLEAN NOT NULL DEFAULT 1",
        "ALTER TABLE minecraft_servers ADD COLUMN rcon_port INTEGER",
        "ALTER TABLE minecraft_servers ADD COLUMN rcon_password VARCHAR(128) NOT NULL DEFAULT ''",
    ]
    # [今回追加: ロール管理基盤]
    # roles / permissions / role_permissions / user_roles の 4 テーブルと、
    # [今回追加: サーバー単位アクセス制御] role_server_scopes テーブル、
    # [今回追加: ユーザー単位個別権限] user_permission_grants テーブルは
    # models.Base.metadata.create_all で作成される (init_db 初回時)。
    # 既存 DB 向けにはここで純粋な ALTER の追加は不要 (新設テーブルのみのため)。
    # 追加カラム / インデックス変更が将来必要になったらここに追記する。
    for stmt in migrations:
        try:
            await conn.execute(text(stmt))
            logger.info("Migration applied: %s...", stmt[:60])
        except Exception:  # noqa: BLE001
            pass


# [今回追加: インポート刷新 Part 01 / REQ-001 / REQ-030] import 基盤テーブルの
#   必須カラム一覧 (指示書 全体編 §F-1 / 契約 §H-2 の確定スキーマ)。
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
    """[今回追加 / 判断 H-02] import 関連テーブルの必須カラムを検証する。

    create_all 直後に PRAGMA table_info で全必須カラムの存在を確認し、
    欠落時は RuntimeError を送出して起動を継続しない。
    既存 _run_migrations の例外吸収挙動とは分離し、
    検証対象は import_sessions / import_tasks の 2 テーブルのみに限定する。
    """
    for table, required in _IMPORT_REQUIRED_COLUMNS.items():
        result = await conn.exec_driver_sql(f"PRAGMA table_info({table})")
        existing = {row[1] for row in result.fetchall()}
        missing = required - existing
        if missing:
            raise RuntimeError(f"import 基盤テーブル '{table}' に必須カラムがありません: {sorted(missing)}")


async def init_db():
    import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _run_migrations(conn)
        # [今回追加 / 判断 H-02] import 基盤テーブルの検証。
        #   失敗時は例外が伝播し、起動を継続しない。
        await _verify_import_tables(conn)
    logger.info("Database initialized")


async def create_default_admin():
    from core.security import hash_password
    from models import User
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.username == "admin"))
        if result.scalar_one_or_none() is None:
            admin = User(
                username="admin",
                hashed_password=hash_password("admin"),
                display_name="管理者",
                role="admin",
                is_active=True,
                # [既存] 初期 admin は最上位の権限レベル。
                permission_level=1,
            )
            db.add(admin)
            await db.commit()
            logger.info("Default admin user created (admin/admin)")


async def create_default_roles_and_permissions():
    """[今回追加] 初期 permission 一覧とシステムロールをシード投入する。

    - permissions.INITIAL_PERMISSIONS を全件 upsert (存在するものはスキップ)。
    - システムロール "admin" (全 permission 保持) と "user" (最小 permission) を
      作成し、既存 admin ユーザーに "admin" ロールを紐付けする。
    - 既存 DB / 新規 DB 双方で冪等に動作するようにする。
    """
    from services import permission_service  # 局所 import (循環回避)

    async with AsyncSessionLocal() as db:
        await permission_service.seed_initial_permissions(db)
        await permission_service.seed_system_roles(db)
        await permission_service.assign_admin_role_to_admin_users(db)
        # [今回追加] システムロールの「アクセス可能なサーバー」を
        # 全サーバー許可 (allow_all) で初期化する (既に設定済みなら触らない / 冪等)。
        # これにより、新規作成ユーザーに自動割り当てされる "user" ロール経由で
        # 従来通り全サーバーへのアクセスが確保される (後方互換)。
        await permission_service.seed_role_server_scopes(db)
        # [今回追加] サーバー系 permission の追加シードと admin ロールへの補充付与。
        await permission_service.seed_server_permissions(db)
        # [今回追加] 機能単位 / メニュー系 permission のシードと admin ロールへの補充付与。
        await permission_service.seed_feature_permissions(db)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


async def migrate_metrics_retention_days():
    """Add the optional retention column for installations created before F-007."""
    async with engine.begin() as conn:
        cols = await conn.run_sync(
            lambda c: [r[1] for r in c.exec_driver_sql("PRAGMA table_info(minecraft_servers)").fetchall()]
        )
        if "metrics_retention_days" not in cols:
            await conn.exec_driver_sql("ALTER TABLE minecraft_servers ADD COLUMN metrics_retention_days INTEGER")
