"""
バックアップ用ステージング (一時退避コピー) サービス。

不具合① の根本対策:
  従来は ``zipfile.ZipFile.write(file)`` を Minecraft が稼働中の
  ``world/region/r.0.0.mca`` 等に直接かけていたため、Windows では共有違反
  (PermissionError / WinError 32)、Linux でも mmap 中ファイルへの稀な競合で
  進捗が止まり、結果としてジョブが終端遷移しない不具合が発生していた。

  ``save-off`` / ``save-all flush`` だけではすべてのケースを救えない:
    - RCON 未実装 / stdin 経由のコマンド受信が遅延する
    - mod / プラグインによっては独自スレッドからファイルを掴み続ける
    - サーバー停止状態でも別プロセス (ウィルススキャナ等) がロックしうる

  そのため本モジュールでは「ライブバックアップ用の一時ステージングコピー」を
  提供する。流れは下記:

    1) ``freeze_world_writes`` で短時間 save-off / save-all flush を試行
       (ベストエフォート — 効かなくても続行)
    2) 対象ファイルを ``staging_dir`` へ ``shutil.copy2`` でコピー
       Windows / Linux いずれでも「読み取り」は基本的に許可されているため
       ロックされた書き込みハンドルがあってもコピーは成功するケースが大半。
    3) PermissionError / OSError が出たファイルは短い sleep を挟んで最大 N 回
       リトライ。それでも失敗した場合は ``missing`` として記録し、最終的に
       完全性検証で「対象ファイル欠損」として failed 扱いにする
       (= ``PermissionError 起こしたファイルだけ除外して続行`` を禁止)。
    4) コピー完了後 ``save-on`` で復帰し、その後はサーバーが書き込みを再開しても
       staging 側のスナップショットには影響しない。
    5) アーカイブは staging_dir をルートとして生成する。
       これにより Minecraft の動作中でも完全な静止点アーカイブを取得できる。

  併せて manifest を生成する。manifest は
    [{rel, size, mtime}, ...]
  形式で、後段 ``verify_archive_contents`` がアーカイブと突き合わせ、
  欠損・サイズ不一致を検出する。

  クロスプラットフォーム対応:
    - Windows: VSS は別ライブラリ (pywin32) が必要なので採用しない。
      shutil ベースで両 OS で動く実装に統一する。
    - Linux/Ubuntu: rsync 等の外部コマンドは前提にしない。標準ライブラリのみ。

  キャンセル協調:
    - 各ファイルのコピー開始前に ``cancel_check()`` を呼び、True を返したら
      ``BackupCancelled`` を投げて即座に中断する。これによりアーカイブ作成前
      でもキャンセルが効く。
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
    ステージング段階で対象ファイルの完全な取得に失敗したことを示す例外。
    ``PermissionError`` 等が一定回数のリトライでも解消しなかった場合などに発生する。
    呼び出し側はこの例外を捕捉し、バックアップを **success ではなく failed** として
    終端させること。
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
    1 ファイルをコピーする。失敗時は呼び出し側でリトライさせるため例外を再送出する。
    成功時はコピーしたバイト数を返す (= src の元サイズ)。
    """
    _ensure_dir(os.path.dirname(dst))
    # copy2 はメタデータ (mtime/permissions) も保持する。
    # Minecraft world は mtime も保持したい (差分バックアップ系の判定に効く)。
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
    ``collect_backup_items`` の結果 (= [(absolute_path, rel_path), ...]) を、
    ``staging_dir`` へコピーし、manifest を生成して返す。

    Args:
        server_dir: 元のサーバーディレクトリ (manifest の rel 基準。今回は使わないが
            将来の整合性チェック用に保持)。
        items: ``services.backup_archiver.collect_backup_items`` の戻り値。
        staging_dir: コピー先の一時ディレクトリ (呼び出し側で作って渡す)。
        progress_cb: バイト単位の進捗コールバック。worker thread から呼ばれる想定。
        cancel_check: True を返したらコピー中断 → ``BackupCancelled`` を raise。
            実装は ``services.backup_state.is_cancelled`` 経由を想定。
        max_retries: PermissionError 等を踏んだ場合のリトライ回数。
        retry_sleep: リトライ間の待機秒数。

    Raises:
        BackupCancelled: cancel_check が True を返した場合。
        StagingIntegrityError: 一部ファイルがリトライしても完全に取得できなかった場合。

    Returns:
        StagingResult: staging_dir / manifest / total_bytes / missing。
    """
    # 遅延 import で循環参照回避 (backup_state は backup_runtime/staging 両方から使う)
    from services.backup_state import BackupCancelled

    _ensure_dir(staging_dir)
    manifest: List[StagingManifestEntry] = []
    missing: List[str] = []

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
                    # 元ファイルが収集後に消えた = 整合性違反
                    last_err = FileNotFoundError(src)
                    break
                copied_bytes = _copy_one_file(src, dst)
                last_err = None
                break
            except (PermissionError, OSError) as exc:
                last_err = exc
                logger.info(
                    "staging: copy retry %d/%d for %s due to %s",
                    attempt + 1, max_retries, rel, exc.__class__.__name__,
                )
                # リトライ前に微小スリープ。ファイルロックは数百 ms で抜けることが多い。
                time.sleep(retry_sleep)

        if last_err is not None:
            # 例外がリトライ尽くしても解消しなかった: 欠損として記録。
            # ここで raise しないのは、UI に「複数ファイル欠損」を表示するため
            # 全件試行したい意図 (= ただし最終的には StagingIntegrityError で fail させる)。
            logger.error(
                "staging: persistent copy failure for %s: %s",
                rel, last_err,
            )
            missing.append(rel)
            # 進捗だけは進める (UI が止まらないように)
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
        # これにより「PermissionError 起こしたファイルだけ除外して続行」を禁止できる。
        raise StagingIntegrityError(missing)

    return result


def cleanup_staging(staging_dir: str) -> None:
    """ステージング用ディレクトリを最善努力で削除する。"""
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
    ``create_archive`` が期待する ``items`` 形式 ``[(abs_path, rel_path), ...]``
    を staging_dir + manifest から再構築する。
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
