"""サーバー間転送エンジン (バックグラウンド実行用)。

ファイル管理機能へのサーバー間転送統合に伴い新設。

要件対応:
  - 転送種別: コピー (copy) / 移動 (move)。
  - 複数選択・ファイル/ディレクトリ混在に対応 (paths: list[str])。
  - 重複時の競合解決 (conflict_strategy):
      "overwrite_delete" : 削除して上書き。
          重複対象がディレクトリの場合、転送先をディレクトリ単位で一度削除してから
          転送元を書き込む。転送先配下の非重複ファイルも保持せず削除対象に含める。
      "overwrite"        : 上書き。
          既存ディレクトリは削除せず、同名ファイル/ディレクトリにそのまま上書き。
          転送元に含まれないファイル/ディレクトリは転送先に残す。
      "skip"             : 重複ファイルを除外。
          転送先に存在しないファイル/ディレクトリのみ書き込み、
          既存の同名ファイルは転送対象から除外する。
  - 進捗表示: 容量ベース (転送済みバイト数 / 総バイト数) で notification.progress を更新し、
    現在処理中のファイル/ディレクトリ名を sub_label として通知に載せる。
  - 失敗時: 一部失敗でも残りを継続し、失敗した対象名を結果通知に表示する。
  - 移動時: 転送先への書き込みに失敗した対象の転送元は削除しない
    (アイテム単位で「全ファイル書き込み成功時のみ」転送元を削除)。

[AUDIT-02 修正] move + skip 時のデータロスト防止:
  旧実装は移動完了後にトップレベルの転送元 (plan["src_abs"]) を丸ごと削除して
  いたため、競合解決 "skip" で転送先に同名があってコピーされなかったファイルまで
  フォルダごと消えていた (= データロスト)。
  本修正では「実際にコピーに成功した個別ファイルのみ」を削除対象にし、
  スキップされたファイルは転送元に残す。空になった中間ディレクトリは
  下層から os.rmdir (中身が空のときだけ成功する安全な削除) で掃除する。

実行方式:
  FastAPI BackgroundTasks から呼ばれる想定で、DB セッションは呼び出し側が
  AsyncSessionLocal で新規発行して渡す。進捗更新は DB 負荷を抑えるため
  0.4 秒間隔でスロットルする (最終状態は必ず書き込む)。

プラットフォーム互換:
  Windows / Ubuntu / Termux 共通で動くよう、パス操作は os.path / pathlib のみ使用し、
  重いファイル I/O は asyncio.to_thread に逃がしてイベントループをブロックしない。
"""
from __future__ import annotations

import asyncio
import logging
import os
import shutil
import time
from dataclasses import dataclass, field
from typing import Optional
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
    """容量を人間可読な文字列に整形する (進捗表示用。言語非依存の表記)。"""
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
    """トップレベル 1 件 (選択されたファイル/ディレクトリ) の結果。"""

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
    """ファイル/ディレクトリの総容量を計算する (同期。to_thread から呼ぶ)。"""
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
    """コピーすべきファイルの (src, dst, size) リストを構築する (同期)。

    - strategy == "skip": 転送先に既に存在するファイルは計画から除外する。
      (転送先に存在しないファイル/ディレクトリのみ書き込む要件)
    - それ以外: 全ファイルを計画に含める (上書き系)。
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
    """ファイル/ディレクトリを完全削除する (同期。to_thread から呼ぶ)。"""
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    elif os.path.lexists(path):
        os.remove(path)


def _delete_copied_sources(src_abs: str, copied_src_files: list[str]) -> None:
    """[AUDIT-02] move 時の転送元削除 (成功ファイル単位。同期。to_thread から呼ぶ)。

    実際に転送先へコピーできたファイルだけを os.remove で削除する。
    競合解決 "skip" などでコピー対象から外れたファイルは削除せず残すため、
    「転送先に既に存在するのに転送元からも消える」データロストを防ぐ。

    削除後、転送元の空ディレクトリは os.rmdir を下層から順に試行する。
    os.rmdir は中身が空の場合のみ成功するため、残ファイルがある
    ディレクトリは誤って消えない (= 安全な掃除)。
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
    """転送先ディレクトリ内に同名のファイル/ディレクトリが存在するかを返す。

    競合解決モーダル表示の判定に使う (存在する名前の一覧を返す)。
    """

    def _check() -> list[str]:
        base = file_service.safe_path(dst_base, dst_dir)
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
    """サーバー間転送ジョブ本体 (バックグラウンド実行)。

    Returns:
        TransferJobResult — 呼び出し側で監査ログ記録などに利用する。
    """
    result = TransferJobResult(total_items=len(paths))

    # ── 1. 計画フェーズ: 容量ベース進捗の分母 (総バイト数) を先に確定する ──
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
            result.failed.append(
                TransferItemResult(path=rel, ok=False, error="source-not-found")
            )
            continue
        try:
            delete_first = (
                conflict_strategy == "overwrite_delete" and os.path.lexists(dst_abs)
            )
            file_plan = await asyncio.to_thread(
                _build_file_plan, src_abs, dst_abs, conflict_strategy
            )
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

    # ── 2. 実行フェーズ ────────────────────────────────────────────────
    transferred = 0
    last_flush = 0.0

    async def _flush_progress(current_name: str, force: bool = False) -> None:
        nonlocal last_flush
        now = time.monotonic()
        if not force and (now - last_flush) < _PROGRESS_FLUSH_INTERVAL:
            return
        last_flush = now
        percent = (
            min(100, int(transferred * 100 / result.total_bytes))
            if result.total_bytes > 0
            else 100
        )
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
                    await asyncio.to_thread(
                        os.makedirs, plan["dst_abs"], exist_ok=True
                    )
                except Exception as exc:  # noqa: BLE001
                    item_ok = False
                    item_error = str(exc)

        # [AUDIT-02] このアイテムで実際にコピー成功した転送元ファイルの一覧。
        # move 時の削除はこのリストだけを対象にする (skip で除外された
        # ファイルは含まれないため、転送元に正しく残る)。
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
            # [AUDIT-02] 移動: コピーに成功した個別ファイルのみを転送元から削除する。
            # 旧実装はトップレベル (plan["src_abs"]) を丸ごと削除していたため、
            # "skip" でコピー対象外になったファイルもフォルダごと消えていた。
            # 削除対象は copied_src_files (= plan["files"] のうち成功したもの) のみ。
            if operation == "move":
                try:
                    await asyncio.to_thread(
                        _delete_copied_sources, plan["src_abs"], copied_src_files
                    )
                except Exception as exc:  # noqa: BLE001
                    item_ok = False
                    item_error = str(exc)
                    result.succeeded.pop()
                    result.failed.append(
                        TransferItemResult(path=plan["rel"], ok=False, error=item_error)
                    )
        else:
            result.failed.append(
                TransferItemResult(path=plan["rel"], ok=False, error=item_error)
            )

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
            message=(
                f"i18n:transfer.notif_completed?count={success_count}"
            ),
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
                f"i18n:transfer.notif_partial"
                f"?success={success_count}&failed={failed_count}"
                f"&names={quote(failed_names)}"
            ),
            clear_sub=True,
        )
    return result
