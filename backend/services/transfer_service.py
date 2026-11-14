"""
EN: Server instance migration and transfer service packaging configurations, worlds, and files.
JA: 設定、ワールド、およびファイルをパッケージ化してインスタンス移行を行うサーバー転送サービス。
"""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import time
from dataclasses import dataclass, field
from urllib.parse import quote

from sqlalchemy.ext.asyncio import AsyncSession

from services import file_service
from services.notification_service import NotificationService

logger = logging.getLogger(__name__)

# 進捗通知の DB 更新スロットル間隔 (秒)。
_PROGRESS_FLUSH_INTERVAL = 0.4

VALID_OPERATIONS = ("copy", "move")
VALID_CONFLICT_STRATEGIES = ("overwrite_delete", "overwrite", "skip")


def format_bytes(num: int) -> str:
    """
    EN: Format raw byte count into human-readable unit string for progress presentation.
    JA: 進捗表示用にバイト数数値を人間可読な単位文字列へフォーマットする。
    """
    value = float(max(0, num))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


@dataclass
class TransferItemResult:
    """
    EN: Result container describing transfer execution state for single selected item path.
    JA: 選択された単一のパスに対する転送処理結果を格納するコンテナクラス。
    """

    path: str
    ok: bool
    error: str = ""


@dataclass
class TransferJobResult:
    """転送ジョブ全体の結果。"""

    total_items: int = 0
    succeeded: list[TransferItemResult] = field(default_factory=list)
    failed: list[TransferItemResult] = field(default_factory=list)
    total_bytes: int = 0
    transferred_bytes: int = 0

    @property
    def success(self) -> bool:
        return not self.failed


def _walk_source_size(src_abs: str) -> int:
    """
    EN: Calculate total uncompressed byte size across specified source files and directories.
    JA: 指定されたソースファイルおよびディレクトリツリーの合計バイトサイズを算出する。
    """
    if os.path.isfile(src_abs):
        try:
            return os.path.getsize(src_abs)
        except OSError:
            return 0
    total = 0
    for root, _dirs, files in os.walk(src_abs):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                continue
    return total


def _build_file_plan(
    src_abs: str,
    dst_abs: str,
    strategy: str,
) -> list[tuple[str, str, int]]:
    """
    EN: Build copy execution plan list of (source_path, destination_path, byte_size) tuples.
    JA: コピー対象ファイルの (元パス, 先パス, バイトサイズ) タプルリストを構築する。
    """
    plan: list[tuple[str, str, int]] = []
    if os.path.isfile(src_abs):
        if strategy == "skip" and os.path.exists(dst_abs):
            return plan
        try:
            size = os.path.getsize(src_abs)
        except OSError:
            size = 0
        plan.append((src_abs, dst_abs, size))
        return plan

    for root, _dirs, files in os.walk(src_abs):
        rel_root = os.path.relpath(root, src_abs)
        for name in files:
            s = os.path.join(root, name)
            d = os.path.join(dst_abs, rel_root, name) if rel_root != "." else os.path.join(dst_abs, name)
            if strategy == "skip" and os.path.exists(d):
                continue
            try:
                size = os.path.getsize(s)
            except OSError:
                size = 0
            plan.append((s, d, size))
    return plan


def _delete_target(path: str) -> None:
    """
    EN: Safely delete target file or directory tree recursively during rollback or overwrite.
    JA: ロールバックまたは上書き時に対象ファイルまたはディレクトリツリーを再帰的に削除する。
    """
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    elif os.path.lexists(path):
        os.remove(path)


def _delete_copied_sources(src_abs: str, copied_src_files: list[str]) -> None:
    """
    EN: Delete source files after successful copy during move operations.
    JA: 移動操作において、コピーが成功した転送元ファイルを安全に削除する。
    """
    for src_file in copied_src_files:
        try:
            if os.path.lexists(src_file):
                os.remove(src_file)
        except OSError as exc:
            logger.warning("failed to remove moved source file %s: %s", src_file, exc)

    if os.path.isdir(src_abs):
        # 下層から順に空ディレクトリだけを消す (中身があると OSError → 無視)。
        for root, dirs, _files in os.walk(src_abs, topdown=False):
            for d in dirs:
                try:
                    os.rmdir(os.path.join(root, d))
                except OSError:
                    pass
        try:
            os.rmdir(src_abs)
        except OSError:
            pass


def _copy_file(src: str, dst: str) -> None:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


async def detect_conflicts(
    dst_base: str,
    dst_dir: str,
    names: list[str],
) -> list[str]:
    """
    EN: Check whether conflicting files or directories with identical names exist at destination.
    JA: 転送先ディレクトリ内に同名のファイルまたはディレクトリが存在するか競合を検査する。
    """

    def _check() -> list[str]:
        _base = file_service.safe_path(dst_base, dst_dir)
        found = []
        for name in names:
            # 名前そのものもパストラバーサル対策で検証する
            target = file_service.safe_path(dst_base, os.path.join(dst_dir, name))
            if os.path.lexists(target):
                found.append(name)
            # base 変数は safe_path 検証のために計算済み (存在しなくても良い)
        return found

    return await asyncio.to_thread(_check)


async def execute_transfer_job(
    db: AsyncSession,
    *,
    notification_id: str,
    src_base: str,
    dst_base: str,
    paths: list[str],
    dst_dir: str,
    operation: str,
    conflict_strategy: str,
) -> TransferJobResult:
    """
    EN: Execute background server-to-server file transfer job with progress tracking and safety guards.
    JA: 進捗追跡および安全ガードを伴い、サーバー間ファイル転送バックグラウンドジョブを実行する。
    """
    result = TransferJobResult(total_items=len(paths))

    # ── 1. 計画段階: 容量ベース進捗の分母 (総バイト数) を先に確定する ──
    #    各トップレベルアイテムについて (削除要否, ファイル計画) を作る。
    plans: list[dict] = []
    for rel in paths:
        name = os.path.basename(rel.rstrip("/")) or rel
        try:
            src_abs = file_service.safe_path(src_base, rel)
            dst_abs = file_service.safe_path(dst_base, os.path.join(dst_dir, name))
        except ValueError as exc:
            result.failed.append(TransferItemResult(path=rel, ok=False, error=str(exc)))
            continue
        if not os.path.lexists(src_abs):
            result.failed.append(TransferItemResult(path=rel, ok=False, error="source-not-found"))
            continue
        try:
            delete_first = conflict_strategy == "overwrite_delete" and os.path.lexists(dst_abs)
            file_plan = await asyncio.to_thread(_build_file_plan, src_abs, dst_abs, conflict_strategy)
        except Exception as exc:  # noqa: BLE001
            result.failed.append(TransferItemResult(path=rel, ok=False, error=str(exc)))
            continue
        plans.append(
            {
                "rel": rel,
                "name": name,
                "src_abs": src_abs,
                "dst_abs": dst_abs,
                "delete_first": delete_first,
                "files": file_plan,
            }
        )
        result.total_bytes += sum(size for _s, _d, size in file_plan)

    # 全件計画失敗 (= 転送対象ゼロかつ全て失敗) でも処理は継続し、結果通知で報告する。
    await NotificationService.update(
        db,
        notification_id,
        progress=0,
        message=(
            f"i18n:transfer.notif_progress"
            f"?transferred={quote(format_bytes(0))}"
            f"&total={quote(format_bytes(result.total_bytes))}"
        ),
    )

    # ── 2. 転送実行処理 ────────────────────────────────────────────────
    transferred = 0
    last_flush = 0.0

    async def _flush_progress(current_name: str, force: bool = False) -> None:
        nonlocal last_flush
        now = time.monotonic()
        if not force and (now - last_flush) < _PROGRESS_FLUSH_INTERVAL:
            return
        last_flush = now
        percent = min(100, int(transferred * 100 / result.total_bytes)) if result.total_bytes > 0 else 100
        try:
            await NotificationService.update(
                db,
                notification_id,
                progress=percent,
                message=(
                    f"i18n:transfer.notif_progress"
                    f"?transferred={quote(format_bytes(transferred))}"
                    f"&total={quote(format_bytes(result.total_bytes))}"
                ),
                # 現在処理中のファイル/ディレクトリ名を通知バーに表示する。
                sub_label_key="transfer.notif_current_item",
                sub_label_params={"name": current_name},
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("transfer progress update failed: %s", exc)

    for plan in plans:
        item_ok = True
        item_error = ""
        await _flush_progress(plan["name"], force=True)

        # 「削除して上書き」: 転送先を先に完全削除する。
        # ディレクトリの場合は配下の非重複ファイルも含めて削除対象となる。
        if plan["delete_first"]:
            try:
                await asyncio.to_thread(_delete_target, plan["dst_abs"])
            except Exception as exc:  # noqa: BLE001
                item_ok = False
                item_error = str(exc)

        if item_ok:
            # ディレクトリの受け皿を先に作る (空ディレクトリも再現する)。
            if os.path.isdir(plan["src_abs"]):
                try:
                    await asyncio.to_thread(os.makedirs, plan["dst_abs"], exist_ok=True)
                except Exception as exc:  # noqa: BLE001
                    item_ok = False
                    item_error = str(exc)

        # EN: Source file paths verified as successfully copied for this item; move mode removes only these paths.
        # JA: 本アイテムでコピー成功を確認した転送元ファイルパス一覧。移動モード時もこのリストのみを削除対象とする。
        copied_src_files: list[str] = []
        if item_ok:
            for src_file, dst_file, size in plan["files"]:
                try:
                    await asyncio.to_thread(_copy_file, src_file, dst_file)
                    transferred += size
                    result.transferred_bytes = transferred
                    copied_src_files.append(src_file)
                except Exception as exc:  # noqa: BLE001
                    # 一部ファイルの失敗でも残りは継続する。
                    item_ok = False
                    item_error = str(exc)
                    logger.error("transfer file failed: %s -> %s: %s", src_file, dst_file, exc)
                # イベントループに制御を返し、通知ポーリング等を詰まらせない。
                await asyncio.sleep(0)
                await _flush_progress(os.path.basename(dst_file))

        if item_ok:
            result.succeeded.append(TransferItemResult(path=plan["rel"], ok=True))
            # 移動: コピーに成功した個別ファイルのみを転送元から削除する。
            # "skip" でコピー対象外になったファイルを残し、copied_src_files のみを安全に削除する。
            if operation == "move":
                try:
                    await asyncio.to_thread(_delete_copied_sources, plan["src_abs"], copied_src_files)
                except Exception as exc:  # noqa: BLE001
                    item_ok = False
                    item_error = str(exc)
                    result.succeeded.pop()
                    result.failed.append(TransferItemResult(path=plan["rel"], ok=False, error=item_error))
        else:
            result.failed.append(TransferItemResult(path=plan["rel"], ok=False, error=item_error))

    # ── 3. 結果通知 ───────────────────────────────────────────────────
    # 失敗があれば対象名を識別できるよう通知メッセージに含める。
    success_count = len(result.succeeded)
    failed_count = len(result.failed)
    await _flush_progress("", force=True)
    if failed_count == 0:
        await NotificationService.update(
            db,
            notification_id,
            progress=100,
            status="success",
            message=(f"i18n:transfer.notif_completed?count={success_count}"),
            clear_sub=True,
        )
    else:
        failed_names = ", ".join(item.path for item in result.failed)[:512]
        await NotificationService.update(
            db,
            notification_id,
            progress=100,
            status="failed",
            message=(
                f"i18n:transfer.notif_partial?success={success_count}&failed={failed_count}&names={quote(failed_names)}"
            ),
            clear_sub=True,
        )
    return result
