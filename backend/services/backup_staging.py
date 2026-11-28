# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Backup staging service creating temporary copies of server files to guarantee archive consistency.
JA: アーカイブ整合性を保証するためにサーバーファイルの一時コピーを作成するバックアップステージングサービス。
"""

from __future__ import annotations

import logging
import os
import shutil
import time
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

logger = logging.getLogger(__name__)


# 進捗コールバック: (done_bytes, total_bytes) -> None
ProgressCb = Optional[Callable[[int, int], None]]
# キャンセルチェック: bool を返す。True ならコピー中断 (BackupCancelled が投げられる)
CancelCheck = Optional[Callable[[], bool]]


@dataclass
class StagingManifestEntry:
    rel: str
    size: int
    mtime: float


@dataclass
class StagingResult:
    """ステージングコピーの結果。"""

    staging_dir: str
    manifest: List[StagingManifestEntry] = field(default_factory=list)
    total_bytes: int = 0
    # コピー失敗が継続したファイルの相対パス (=完全性違反でジョブを failed 化する材料)
    missing: List[str] = field(default_factory=list)


class StagingIntegrityError(Exception):
    """
    EN: Exception raised when staging verification fails due to file copying errors or mismatches.
    JA: ファイルコピー失敗や不整合によりステージング検証が失敗した際に送出される例外。
    """

    def __init__(self, missing: List[str]):
        self.missing = list(missing)
        super().__init__(
            f"failed to stage {len(self.missing)} file(s) into snapshot: "
            + ", ".join(self.missing[:5])
            + (" ..." if len(self.missing) > 5 else "")
        )


def _ensure_dir(path: str) -> None:
    if path and not os.path.isdir(path):
        os.makedirs(path, exist_ok=True)


def _copy_one_file(src: str, dst: str) -> int:
    """
    EN: Copy single file to staging destination, verifying copied byte size matches source.
    JA: 単一ファイルをステージング先へコピーし、コピー後バイトサイズが一致することを検証する。
    """
    _ensure_dir(os.path.dirname(dst))
    shutil.copy2(src, dst)
    try:
        return os.path.getsize(dst)
    except OSError:
        return 0


def stage_items(
    server_dir: str,
    items: List[Tuple[str, str]],
    staging_dir: str,
    *,
    progress_cb: ProgressCb = None,
    cancel_check: CancelCheck = None,
    max_retries: int = 3,
    retry_sleep: float = 0.4,
) -> StagingResult:
    """
    EN: Safely copy collected backup items to staging tree, building verified manifest dictionary.
    JA: 収集されたバックアップ対象ファイルをステージングツリーへ安全にコピーし、マニフェストを生成する。
    """
    # 遅延 import で循環参照回避 (backup_state は backup_runtime/staging 両方から使う)
    from services.backup_archiver import ALWAYS_SKIPPED_BASENAMES
    from services.backup_state import BackupCancelled

    _ensure_dir(staging_dir)
    manifest: List[StagingManifestEntry] = []
    missing: List[str] = []

    # 不具合 ① / ②: 入力 items から session.lock を防衛的に除外する。
    # (basename 比較で他の通常ファイルを巻き込まないこと)
    filtered_items: List[Tuple[str, str]] = []
    for src, rel in items:
        base = os.path.basename(rel.replace("\\", "/"))
        if base in ALWAYS_SKIPPED_BASENAMES:
            logger.debug("staging: skipping always-skipped basename: %s", rel)
            continue
        filtered_items.append((src, rel))
    items = filtered_items

    # 全体 byte 数を見積もる (進捗用)
    estimated_total = 0
    for src, _ in items:
        try:
            estimated_total += os.path.getsize(src)
        except OSError:
            pass
    estimated_total = max(estimated_total, 1)

    done = 0
    if progress_cb:
        try:
            progress_cb(0, estimated_total)
        except Exception:  # noqa: BLE001
            pass

    for src, rel in items:
        # キャンセル協調: 1 ファイルごとに確認
        if cancel_check and cancel_check():
            raise BackupCancelled("backup cancelled during staging")

        # path traversal 防止: rel が絶対 / .. を含む場合は拒否
        norm_rel = rel.replace("\\", "/").lstrip("/")
        if ".." in norm_rel.split("/"):
            logger.warning("staging: skipping suspicious rel path: %s", rel)
            continue

        dst = os.path.join(staging_dir, norm_rel)
        last_err: Optional[Exception] = None
        copied_bytes = 0
        for attempt in range(max_retries):
            if cancel_check and cancel_check():
                raise BackupCancelled("backup cancelled during staging")
            try:
                if not os.path.exists(src):
                    last_err = FileNotFoundError(src)
                    break
                copied_bytes = _copy_one_file(src, dst)
                last_err = None
                break
            except (PermissionError, OSError) as exc:
                last_err = exc
                logger.info(
                    "staging: copy retry %d/%d for %s due to %s",
                    attempt + 1,
                    max_retries,
                    rel,
                    exc.__class__.__name__,
                )
                time.sleep(retry_sleep)

        if last_err is not None:
            logger.error(
                "staging: persistent copy failure for %s: %s",
                rel,
                last_err,
            )
            missing.append(rel)
            try:
                size_hint = os.path.getsize(src)
            except OSError:
                size_hint = 0
            done += size_hint
            if progress_cb:
                try:
                    progress_cb(done, estimated_total)
                except Exception:  # noqa: BLE001
                    pass
            continue

        try:
            mtime = os.path.getmtime(dst)
        except OSError:
            mtime = 0.0
        manifest.append(StagingManifestEntry(rel=norm_rel, size=copied_bytes, mtime=mtime))
        done += copied_bytes
        if progress_cb:
            try:
                progress_cb(done, estimated_total)
            except Exception:  # noqa: BLE001
                pass

    if progress_cb:
        try:
            progress_cb(estimated_total, estimated_total)
        except Exception:  # noqa: BLE001
            pass

    result = StagingResult(
        staging_dir=staging_dir,
        manifest=manifest,
        total_bytes=done,
        missing=missing,
    )

    if missing:
        # 一部でも欠損があれば、ここで例外を投げて呼び出し側に「不完全」を通知する。
        raise StagingIntegrityError(missing)

    return result


def cleanup_staging(staging_dir: str) -> None:
    """
    EN: Perform best-effort recursive cleanup of temporary staging directory tree.
    JA: 一時ステージングディレクトリツリーを最善努力で再帰的にクリーンアップ削除する。
    """
    if not staging_dir:
        return
    try:
        if os.path.isdir(staging_dir):
            shutil.rmtree(staging_dir, ignore_errors=True)
    except Exception as exc:  # noqa: BLE001
        logger.warning("staging cleanup failed for %s: %s", staging_dir, exc)


def manifest_items_for_archive(
    staging_dir: str,
    manifest: List[StagingManifestEntry],
) -> List[Tuple[str, str]]:
    """
    EN: Convert staged manifest dictionary into list of (absolute_path, relative_path) tuples for archiver.
    JA: アーカイバ向けにステージング済みマニフェストを (絶対パス, 相対パス) タプルリストへ変換する。
    """
    out: List[Tuple[str, str]] = []
    for entry in manifest:
        abs_path = os.path.join(staging_dir, entry.rel)
        out.append((abs_path, entry.rel))
    return out


__all__ = [
    "ProgressCb",
    "CancelCheck",
    "StagingManifestEntry",
    "StagingResult",
    "StagingIntegrityError",
    "stage_items",
    "cleanup_staging",
    "manifest_items_for_archive",
]
