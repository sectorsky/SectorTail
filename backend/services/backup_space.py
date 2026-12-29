# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Free space checks and temporary folders for backups. Everything temporary stays inside BACKUP_DIR, because the
    system folder for temporary files is often a small memory disk.
JA: バックアップの空き容量の確認と作業用フォルダ。システムの一時フォルダは小さなメモリ上のディスクであることが多いため、
    一時的なファイルはすべて BACKUP_DIR の中に置く。
"""

from __future__ import annotations

import errno
import shutil
import tempfile
import uuid
from pathlib import Path

from core.config import settings
from core.logging import get_logger
from core.platform_utils import is_termux, termux_disk_usage

from services.backup_scope import STAGING_DIR_NAME
from services.path_safety import resolve_within

logger = get_logger("tasks.backup")

MARGIN_BYTES = 64 * 1024 * 1024
_PARTIAL_PREFIX = ".sectortail-"


class InsufficientSpaceError(ValueError):
    """
    EN: The volume cannot hold the files. The message is an i18n key with both sizes.
    JA: ボリュームにファイルが収まらない。メッセージは、必要な量と空き容量を含む i18n キー。
    """

    def __init__(self, needed: int, free: int):
        self.needed = needed
        self.free = free
        super().__init__(f"i18n:backup.error_insufficient_space?needed={_gib(needed)}&free={_gib(free)}")


def _gib(size: int) -> str:
    return f"{max(0, size) / 1024**3:.2f}"


def free_bytes(path: Path | str) -> int:
    """
    EN: Return the free space of the volume that holds path, which need not exist yet.
    JA: path があるボリュームの空き容量を返す。path はまだ存在しなくてもよい。
    """
    if is_termux():
        return int(termux_disk_usage().get("free_gb", 0.0) * 1024**3)
    folder = Path(path).absolute()
    while not folder.exists():
        folder = folder.parent
    return int(shutil.disk_usage(folder).free)


def ensure_space(path: Path | str, needed: int) -> None:
    free = free_bytes(path)
    if free < needed + MARGIN_BYTES:
        raise InsufficientSpaceError(needed + MARGIN_BYTES, free)


def is_disk_full(exc: BaseException) -> bool:
    return isinstance(exc, OSError) and exc.errno in {errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC)}


def staging_root(server_id: str) -> Path:
    root = resolve_within(Path(settings.BACKUP_DIR).resolve(), str(server_id)) / STAGING_DIR_NAME
    root.mkdir(parents=True, exist_ok=True)
    return root


def make_work_dir(server_id: str, prefix: str) -> str:
    return tempfile.mkdtemp(prefix=f"{prefix}_", dir=str(staging_root(server_id)))


def partial_archive_path(folder: Path, extension: str) -> Path:
    """
    EN: Return the hidden name an archive has until it is complete and verified.
    JA: 完成と検証が終わるまでアーカイブに使う、隠しファイルの名前を返す。
    """
    return folder / f"{_PARTIAL_PREFIX}{uuid.uuid4().hex[:8]}.partial.{extension}"


def remove_abandoned_files(extra_folders: list[Path] | None = None) -> int:
    """
    EN: Delete work folders and unfinished archives of jobs that ended with the previous process. Call it only at
        startup, when no job can be running.
    JA: 前回のプロセスとともに終わったジョブの、作業用フォルダと作りかけのアーカイブを削除する。実行中のジョブがない
        起動時にだけ呼び出す。
    """
    root = Path(settings.BACKUP_DIR)
    own = [entry for entry in root.iterdir() if entry.is_dir() and not entry.is_symlink()] if root.is_dir() else []
    removed = 0
    for folder in [*own, *(extra_folders or [])]:
        leftovers = list(folder.glob(f"{_PARTIAL_PREFIX}*.partial.*")) if folder.is_dir() else []
        # EN: Work folders exist only below BACKUP_DIR. One of the same name elsewhere belongs to the user.
        # JA: 作業用フォルダがあるのは BACKUP_DIR の中だけ。ほかの場所にある同じ名前のものは、利用者のフォルダである。
        staging = folder / STAGING_DIR_NAME
        if folder in own and staging.is_dir() and not staging.is_symlink():
            leftovers += staging.iterdir()
        for entry in leftovers:
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry, ignore_errors=True)
            else:
                entry.unlink(missing_ok=True)
            removed += 1
    if removed:
        logger.info("Removed %d unfinished backup file(s) of the previous run", removed)
    return removed


__all__ = [
    "InsufficientSpaceError",
    "MARGIN_BYTES",
    "ensure_space",
    "free_bytes",
    "is_disk_full",
    "make_work_dir",
    "partial_archive_path",
    "remove_abandoned_files",
    "staging_root",
]
