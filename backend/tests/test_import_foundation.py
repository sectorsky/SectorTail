"""[今回追加: インポート刷新 Part 01 基盤] 基盤ユニットテスト。

検証対象 (P4-6):
  ・new_uuid7() の形式 (UUID として parse 可能・version=7) と単調性
  ・一時 SQLite への import_sessions / import_tasks テーブル作成と必須カラム検証
  ・接続 PRAGMA (foreign_keys=ON / busy_timeout=5000) が接続に効くこと
  ・Settings の IMPORT_* 11 既定値と .env / 環境変数からの上書き
"""

import asyncio
import os
import sys
import uuid

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)


# ──────────────────────────────────────────────
# UUID v7 (core/ids.py)
# ──────────────────────────────────────────────


def test_new_uuid7_format_and_version():
    """UUID として parse 可能で、version=7 / variant=RFC 4122 であること。"""
    from core.ids import new_uuid7

    value = new_uuid7()
    parsed = uuid.UUID(value)
    assert str(parsed) == value
    assert parsed.version == 7
    # variant は 0b10 (RFC 4122)
    assert (parsed.int >> 62) & 0b11 == 0b10


def test_new_uuid7_monotonic():
    """連続生成で単調増加 (文字列比較で時刻順になる) し、重複しないこと。"""
    from core.ids import new_uuid7

    ids = [new_uuid7() for _ in range(2000)]
    assert len(set(ids)) == len(ids)
    assert ids == sorted(ids)


def test_new_uuid7_timestamp_is_unix_ms():
    """上位 48bit が Unix 時刻 (ms) であり、時計逆行しないこと。

    注: 同一ミリ秒内の大量生成では単調性保証のためタイムスタンプが
    意図的に +1ms ずつ繰り上がる (設計どおり)。そのため上限ではなく
    「現在時刻以降である」ことだけを検証する。
    """
    import time

    from core.ids import new_uuid7

    before = int(time.time() * 1000)
    parsed = uuid.UUID(new_uuid7())
    ts_ms = parsed.int >> 80
    assert ts_ms >= before


# ──────────────────────────────────────────────
# テーブル作成・必須カラム検証・PRAGMA (database.py / models.py)
# ──────────────────────────────────────────────


async def _create_and_verify(db_path):
    """一時 SQLite に import 2 テーブルを作成し、必須カラム検証と PRAGMA を確認する。"""
    from sqlalchemy import event
    from sqlalchemy.ext.asyncio import create_async_engine

    from database import Base, _IMPORT_REQUIRED_COLUMNS, _set_sqlite_pragma, _verify_import_tables
    import models  # noqa: F401  (メタデータ登録)

    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    event.listen(engine.sync_engine, "connect", _set_sqlite_pragma)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(
                Base.metadata.create_all,
                tables=[models.ImportSession.__table__, models.ImportTask.__table__],
            )
            # 必須カラム検証 (成功時は例外なし)
            await _verify_import_tables(conn)
            # 必須カラムがすべて存在することを明示的に確認
            for table, required in _IMPORT_REQUIRED_COLUMNS.items():
                result = await conn.exec_driver_sql(f"PRAGMA table_info({table})")
                existing = {row[1] for row in result.fetchall()}
                assert required <= existing, f"{table}: missing {required - existing}"
            # PRAGMA が接続に効いていること
            fk = (await conn.exec_driver_sql("PRAGMA foreign_keys")).fetchone()[0]
            busy = (await conn.exec_driver_sql("PRAGMA busy_timeout")).fetchone()[0]
            assert fk == 1
            assert busy == 5000
    finally:
        await engine.dispose()


def test_import_tables_created_and_pragma(tmp_path):
    db_path = tmp_path / "import_foundation.db"
    asyncio.run(_create_and_verify(str(db_path)))


async def _verify_missing_column_raises(db_path):
    """必須カラムが欠落したテーブルに対し _verify_import_tables が RuntimeError を送出すること。"""
    from sqlalchemy.ext.asyncio import create_async_engine

    from database import _verify_import_tables

    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    try:
        async with engine.begin() as conn:
            # 必須カラムが不足した import_sessions / import_tasks を作成
            await conn.exec_driver_sql("CREATE TABLE import_sessions (id VARCHAR(36) PRIMARY KEY)")
            await conn.exec_driver_sql("CREATE TABLE import_tasks (task_id VARCHAR(36) PRIMARY KEY)")
            try:
                await _verify_import_tables(conn)
            except RuntimeError as exc:
                assert "import_sessions" in str(exc)
            else:
                raise AssertionError("RuntimeError が送出されませんでした")
    finally:
        await engine.dispose()


def test_verify_import_tables_missing_columns_raise(tmp_path):
    db_path = tmp_path / "import_missing.db"
    asyncio.run(_verify_missing_column_raises(str(db_path)))


# ──────────────────────────────────────────────
# Settings (core/config.py) IMPORT_* 11 変数
# ──────────────────────────────────────────────

_IMPORT_DEFAULTS = {
    "IMPORT_CHUNK_SIZE_BYTES": 8388608,
    "IMPORT_FOLDER_PARALLEL": 6,
    "IMPORT_MAX_SESSIONS": 3,
    "IMPORT_MAX_EXTRACT_BYTES": 214748364800,
    "IMPORT_MAX_COMPRESSION_RATIO": 100,
    "IMPORT_DECLARE_TOLERANCE_PERCENT": 110,
    "IMPORT_INTERRUPT_MINUTES": 30,
    "IMPORT_COMPLETED_RETENTION_DAYS": 7,
    "IMPORT_GC_INTERVAL_SECONDS": 60,
    "IMPORT_PORT_SCAN_LIMIT": 200,
    "IMPORT_UPLOAD_RATE_LIMIT_BYTES": 0,
}


def test_settings_import_defaults():
    """IMPORT_* 11 変数が既定値 (全体編 §F-4) どおりであること。"""
    from core.config import settings

    for key, expected in _IMPORT_DEFAULTS.items():
        assert getattr(settings, key) == expected, f"{key}: {getattr(settings, key)} != {expected}"


def test_settings_import_env_override(monkeypatch):
    """環境変数 IMPORT_MAX_SESSIONS=5 が Settings 読込に反映されること (受入基準)。"""
    from core.config import Settings

    monkeypatch.setenv("IMPORT_MAX_SESSIONS", "5")
    overridden = Settings()
    assert overridden.IMPORT_MAX_SESSIONS == 5
