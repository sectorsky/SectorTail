# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Foundational unit tests for UUID v7 generation, table schemas, and configuration defaults.
JA: UUID v7生成、テーブルスキーマ検証、および設定既定値の基盤単体テスト。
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
    """
    EN: Verify that generated UUID conforms to UUID v7 specification.
    JA: 生成されたUUIDがUUID v7仕様に準拠していることを検証する。
    """
    from core.ids import new_uuid7

    value = new_uuid7()
    parsed = uuid.UUID(value)
    assert str(parsed) == value
    assert parsed.version == 7
    # variant は 0b10 (RFC 4122)
    assert (parsed.int >> 62) & 0b11 == 0b10


def test_new_uuid7_monotonic():
    """
    EN: Verify that sequentially generated UUID v7 instances are monotonically increasing.
    JA: 連続生成されたUUID v7が単調増加し重複しないことを検証する。
    """
    from core.ids import new_uuid7

    ids = [new_uuid7() for _ in range(2000)]
    assert len(set(ids)) == len(ids)
    assert ids == sorted(ids)


def test_new_uuid7_timestamp_is_unix_ms():
    """
    EN: Verify that high 48 bits of UUID v7 encode Unix millisecond timestamps.
    JA: UUID v7の上位48ビットがUnixミリ秒時刻をエンコードしていることを検証する。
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
    """
    EN: Helper to create import tables in temporary SQLite and verify required columns.
    JA: 一時SQLiteにインポートテーブルを作成し必須カラムを検証するヘルパー。
    """
    import models  # noqa: F401  (メタデータ登録)
    from database import _IMPORT_REQUIRED_COLUMNS, Base, _set_sqlite_pragma, _verify_import_tables
    from sqlalchemy import event
    from sqlalchemy.ext.asyncio import create_async_engine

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
    """
    EN: Verify that table schema verification raises RuntimeError on missing columns.
    JA: 必須カラム欠落時にテーブル検証がRuntimeErrorを送出することを検証する。
    """
    from database import _verify_import_tables
    from sqlalchemy.ext.asyncio import create_async_engine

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
# Settings (core/config.py) IMPORT_* 変数
# ──────────────────────────────────────────────

_IMPORT_DEFAULTS = {
    "IMPORT_CHUNK_SIZE_BYTES": 8388608,
    "IMPORT_FOLDER_PARALLEL": 3,
    "IMPORT_MAX_EXTRACT_BYTES": 214748364800,
    "IMPORT_MAX_COMPRESSION_RATIO": 100,
    "IMPORT_MAX_ENTRIES": 1000000,
    "IMPORT_DECLARE_TOLERANCE_PERCENT": 110,
    "IMPORT_INTERRUPT_MINUTES": 30,
    "IMPORT_COMPLETED_RETENTION_DAYS": 7,
    "IMPORT_GC_INTERVAL_SECONDS": 60,
    "IMPORT_PORT_SCAN_LIMIT": 200,
}


def test_settings_import_defaults():
    """
    EN: Verify that default import settings match configuration specification.
    JA: インポート設定の既定値が仕様定義と一致することを検証する。
    """
    from core.config import Settings

    # EN: Read the declared defaults, because a developer's .env may override the loaded values.
    # JA: 開発者の .env が読み込み後の値を上書きすることがあるため、宣言された既定値を調べる。
    for key, expected in _IMPORT_DEFAULTS.items():
        assert Settings.model_fields[key].default == expected, key


def test_settings_import_env_override(monkeypatch):
    """
    EN: Verify that environment variables correctly override import configuration defaults.
    JA: 環境変数によるインポート設定の上書きが正しく反映されることを検証する。
    """
    from core.config import Settings

    monkeypatch.setenv("IMPORT_FOLDER_PARALLEL", "5")
    overridden = Settings()
    assert overridden.IMPORT_FOLDER_PARALLEL == 5
