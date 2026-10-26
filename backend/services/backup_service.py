"""
バックアップサービスのファサード。

==============================================================================
今回 (バックアップ履歴の上書き・重複表示問題) の修正点
==============================================================================

旧ファイルが持っていた「履歴集約 (``_aggregate_key`` ベース)」ロジックを
削除し、 ``services.backup_history`` に責務を移譲した。

  * 旧仕様の問題:
    ``checksum_sha256`` を集約キーとして使っていたため、 Minecraft が
    停止状態などで連続バックアップ → 同一バイト列となり sha256 が一致した
    ケースで、新規バックアップ row が古いカードに **マージ** され、
    最新カードが上書きされたように見える + リストア候補に複数の
    バックアップ実体が混在する不具合が発生していた。

  * 新仕様 (今回):
    1 ``Backup`` row = 1 履歴カード。集約は行わない。
    各カードの ``sources`` はその row 自身のローカル実体と、
    その row が属する ``BackupProfile.storage_targets`` のみで構成され、
    他のバックアップ row のソースが混入しない。
    並びは ``created_at DESC`` (最新が一番上)。

このファイル自体は API ルーター (``backend/routers/backup.py``) や
他サービスからインポートされるため、後方互換のシムとして
``list_backups`` / ``refresh_source_existence`` を再 export している。
"""

from __future__ import annotations

import os

from core.logging import get_logger
from sqlalchemy import select

from services.backup_history import (
    list_backups,
    refresh_source_existence,
)
from services.backup_restore import (
    check_server_running,
    preview_backup,
    restore_backup,
)
from services.backup_runtime import cleanup_old_backups, execute_profile_backup

logger = get_logger("tasks.backup")


async def delete_backup(db, backup_path: str) -> bool:
    """
    指定パスのバックアップを物理ファイル + DB レコードの両方から削除する。

    UI からの「削除」ボタンや、保持件数 / 保持日数 / 保持容量超過時の
    自動削除 (= ``cleanup_old_backups``) で利用される。
    """
    from models import Backup

    result = await db.execute(select(Backup).where(Backup.path == backup_path))
    backup = result.scalar_one_or_none()
    try:
        if os.path.exists(backup_path):
            os.remove(backup_path)
        if backup:
            await db.delete(backup)
            await db.commit()
        return True
    except Exception as exc:  # noqa: BLE001
        logger.error("Delete backup error: %s", exc)
        return False


__all__ = [
    "check_server_running",
    "cleanup_old_backups",
    "delete_backup",
    "execute_profile_backup",
    "list_backups",
    "preview_backup",
    "refresh_source_existence",
    "restore_backup",
]
