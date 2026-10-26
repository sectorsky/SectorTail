"""
バックアップ実行ランタイム。

==============================================================================
今回 (不具合①〜④) の主要修正点
==============================================================================

1. **進捗固着 / PermissionError 再発の根本対策**
   従来は ``zipfile.write`` を Minecraft が稼働中のワールドファイルに直接かけて
   いたため、Windows の共有違反 / Linux の稀な競合で進捗が止まり、結果として
   ジョブが終端遷移しない不具合があった。
   今回は ``services.backup_staging`` を使い、

       freeze_world_writes (短時間)
           ↓
       stage_items: 対象一覧を一時ステージングディレクトリへ shutil.copy2
           ↓ (= 静止点コピー / Linux/Windows 両対応 / 追加依存なし)
       save-on で書き込み再開
           ↓
       create_archive: ステージング側を source としてアーカイブ
           ↓
       verify_archive_contents: manifest と突き合わせて欠損 / サイズ不一致を検査
           ↓
       cleanup_staging

   という流れに切り替えた。Minecraft が動いていてもアーカイブ作成中に
   PermissionError が再発しない構成になっている。

2. **キャンセル制御**
   - API ハンドラ側でも `register_cancel_event` を呼べるようにした
   - ``mark_job_running`` / ``mark_job_terminated`` でジョブ実体の生存を追跡
   - 進捗コールバック内でキャンセル要求を検知したら ``BackupCancelled`` を送出
   - 終端 watchdog: ``request_cancel`` 後に一定時間内に終端しない場合に備え、
     finally 節で確実に通知の status を終端 (cancelled / failed) にする。

3. **不完全バックアップを success にしない**
   - ステージング段階で「対象ファイルの完全な取得」に失敗した場合は
     ``StagingIntegrityError`` を投げ、ジョブを failed として終端させる。
   - アーカイブ作成後に ``verify_archive_contents`` でアーカイブ内容と manifest を
     突き合わせ、欠損 / サイズ不一致があれば failed。

4. **i18n**
   通知メッセージはすべて ``i18n:<key>?<params>`` 形式で送り、フロント側で翻訳する。

5. **進捗通知の更新頻度向上 (今回の追加 — 不具合 ⑤)**
   - ``_SubReporter.min_interval`` を 0.4 秒 → 0.15 秒に短縮し、
     「実際は処理が進んでいるのに UI が止まって見える」状態を解消する。
   - 外部ストレージ転送の擬似進捗 (``_ticker_loop``) は wait timeout を
     1.5 秒 → 0.6 秒に短縮し、止まって見えにくくする。
   - いずれも「変化があった時だけ更新」+「完了 / 開始は即時通知」 のため、
     イベント過多にはならない (アーカイブのファイル境界でしか emit されない / ticker は
     ratio が変わったときだけ実 update を走らせるため、固定値の連投にならない)。
"""

import asyncio
import base64
import hashlib
import json
import os
import tempfile
import time as _time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from core.config import settings
from core.logging import get_logger
from sqlalchemy import select

from services.backup_archiver import (
    calculate_hashes,
    collect_backup_items,
    create_archive,
    resolve_level,
    verify_archive_contents,
    verify_archive_integrity,
)
from services.backup_staging import (
    StagingIntegrityError,
    cleanup_staging,
    manifest_items_for_archive,
    stage_items,
)
from services.backup_state import (
    BackupCancelled,
    clear_cancel_event,
    get_lock,
    is_cancelled,
    mark_job_running,
    mark_job_terminated,
    raise_if_cancelled,
    register_cancel_event,
)
from services.minecraft import MinecraftManager
from services.minecraft_save_control import freeze_world_writes
from services.notification_service import NotificationService

# [Termux修正] タイムゾーン解決を共通ヘルパーに一本化。
# Termux (Android) ではシステム tzdata が無く zoneinfo.ZoneInfo が失敗するため、
# zoneinfo → pytz (tzdata 内蔵) → UTC の順にフォールバックする。
# Windows / Ubuntu では従来どおり zoneinfo が返るため挙動は不変。
from services.scheduler_engine.timezone_resolver import resolve_tz
from services.storage_service import StorageService

logger = get_logger("tasks.backup.runtime")


# ---------------------------------------------------------------------------
# 修正 (不具合 ③): timezone ヘルパ。
# ---------------------------------------------------------------------------
_DEFAULT_TIMEZONE = "Asia/Tokyo"


# ---------------------------------------------------------------------------
# 不具合 ② / ⑤: 全体タスク進捗を組み立てるための補助。
#
# 不具合 ⑤ (今回): min_interval を 0.4s → 0.15s に短縮し、
#   「実際は進んでいるのに UI が止まって見える」現象を抑える。
#   過剰更新を避けるため、
#     - 完了 (done == total) と start (done == 0) は無条件で emit
#     - それ以外は last_emit からの経過時間が min_interval 以上
#   というガードは維持する。
#
#   また、追加で「同一 ratio (= 1% 未満の差) では emit しない」最小デルタガード
#   を入れることで、巨大ファイル 1 個を読み続ける間の重複更新を防ぐ。
# ---------------------------------------------------------------------------
class _SubReporter:
    """現在実行中タスクの内部進捗を通知センターへ送るヘルパ。"""

    # 不具合⑤: 既定更新間隔。0.15s を下回ると DB 書き込み負荷が一気に増えるため、
    # ここを下限とする。
    DEFAULT_MIN_INTERVAL: float = 0.15
    # 不具合⑤: % が同じなら emit しない (= 1% 単位での更新)。
    MIN_PCT_DELTA: int = 1

    def __init__(
        self,
        db,
        notif_id: str,
        base: int,
        span: int,
        label_key: str,
        label_params: Optional[dict[str, Any]] = None,
        task_index: Optional[int] = None,
        task_total: Optional[int] = None,
        min_interval: Optional[float] = None,
    ):
        self._db = db
        self._notif_id = notif_id
        self._base = max(0, min(100, int(base)))
        self._span = max(0, min(100 - self._base, int(span)))
        self._label_key = label_key
        self._label_params = dict(label_params or {})
        self._task_index = task_index
        self._task_total = task_total
        self._min_interval = float(self.DEFAULT_MIN_INTERVAL if min_interval is None else min_interval)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._last_emit = 0.0
        self._started_at = 0.0
        self._last_done = 0
        self._last_total = 1
        self._last_sub_pct = -1

    def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._started_at = _time.monotonic()
        self._last_done = 0
        self._last_total = 1
        self._last_sub_pct = -1
        asyncio.create_task(self._send_async(0, 0, eta=None))

    def emit(self, done: int, total: int) -> None:
        """
        worker thread から呼ばれる thread-safe な進捗通知。

        不具合②: cb 内でキャンセル要求を検知したら ``BackupCancelled`` を投げる。
        不具合⑤: min_interval / pct delta による軽量スロットリング。
        """
        # ===== キャンセル協調 (worker thread から例外 raise) =====
        if is_cancelled(self._notif_id):
            raise BackupCancelled("backup job cancelled by user")

        if self._loop is None:
            return

        ratio = 0.0 if total <= 0 else max(0.0, min(1.0, done / total))
        sub_pct = int(ratio * 100)

        is_terminal = total > 0 and done >= total
        is_first = self._last_sub_pct < 0

        now = _time.monotonic()
        if not (is_terminal or is_first):
            # 時間スロットル
            if (now - self._last_emit) < self._min_interval:
                return
            # % が変わってないなら emit しない (= 高頻度 zip.write 連投の抑制)
            if sub_pct - self._last_sub_pct < self.MIN_PCT_DELTA:
                return

        self._last_emit = now
        self._last_sub_pct = sub_pct

        elapsed = max(0.001, now - self._started_at)
        eta: Optional[int]
        if ratio <= 0.001:
            eta = None
        else:
            remain = elapsed * (1 - ratio) / ratio
            eta = max(0, int(remain))

        self._last_done = done
        self._last_total = max(1, total)

        try:
            asyncio.run_coroutine_threadsafe(
                self._send_async(sub_pct, ratio, eta=eta),
                self._loop,
            )
        except RuntimeError:
            pass

    async def finish(self) -> None:
        await self._send_async(100, 1.0, eta=0)

    async def _send_async(self, sub_pct: int, ratio: float, eta: Optional[int]) -> None:
        overall = self._base + int(self._span * max(0.0, min(1.0, ratio)))
        try:
            await NotificationService.update(
                self._db,
                self._notif_id,
                progress=overall,
                sub_progress=sub_pct,
                sub_label_key=self._label_key,
                sub_label_params=self._label_params,
                sub_eta_seconds=eta if eta is not None else 0 if sub_pct >= 100 else 0,
                task_index=self._task_index,
                task_total=self._task_total,
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("sub-progress emit failed: %s", exc)


def _tasks_total(profile) -> int:
    pre = parse_tasks(profile.pre_tasks) if profile else []
    post = parse_tasks(profile.post_tasks) if profile else []
    enabled_targets = StorageService.normalize_targets(profile.storage_targets) if profile else []
    enabled_targets = [t for t in enabled_targets if t.get("is_enabled")]
    encrypt_step = 1 if (profile and profile.encryption_password) else 0
    base = 1 + 1 + 1 + 1 + encrypt_step + max(1, len(enabled_targets) or 1) + 1 + 1
    if pre:
        base += 0
    if post:
        base += 0
    return base


async def _get_app_timezone(db) -> str:
    try:
        from models import AppSetting

        result = await db.execute(select(AppSetting).where(AppSetting.key == "timezone"))
        row = result.scalar_one_or_none()
        if row and row.value:
            return str(row.value)
    except Exception as exc:  # noqa: BLE001
        logger.warning("failed to load timezone setting: %s", exc)
    return _DEFAULT_TIMEZONE


def _stamp_in_tz(tz_name: str) -> str:
    # [Termux修正] ZoneInfo 直叩きをやめ、pytz/UTC フォールバック付きの
    # resolve_tz() 経由で解決する (Windows/Ubuntu は従来どおり zoneinfo)。
    try:
        return datetime.now(resolve_tz(tz_name)).strftime("%Y%m%d_%H%M%S")
    except Exception:  # noqa: BLE001
        return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def parse_json_list(raw: str | None) -> list[str]:
    try:
        values = json.loads(raw or "[]")
        return [str(item).strip("/") for item in values if str(item).strip()]
    except json.JSONDecodeError:
        return []


def parse_tasks(raw: str | None) -> list[dict[str, str]]:
    try:
        values = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    tasks: list[dict[str, str]] = []
    for item in values:
        if isinstance(item, str):
            tasks.append({"type": item})
        elif isinstance(item, dict):
            tasks.append({"type": str(item.get("type", "")), "command": str(item.get("command", ""))})
    return [task for task in tasks if task.get("type")]


def encrypt_file(file_path: str, password: str) -> None:
    encrypt_file_with_progress(file_path, password, None)


def encrypt_file_with_progress(
    file_path: str,
    password: str,
    progress_cb,
) -> None:
    """Fernet で暗号化する (進捗 cb 対応)。"""
    from cryptography.fernet import Fernet

    key = base64.urlsafe_b64encode(hashlib.sha256(password.encode()).digest())
    cipher = Fernet(key)
    p = Path(file_path)
    total = max(1, p.stat().st_size)
    if progress_cb:
        try:
            progress_cb(0, total)
        except Exception:  # noqa: BLE001
            pass
    raw = p.read_bytes()
    if progress_cb:
        try:
            progress_cb(int(total * 0.4), total)
        except Exception:  # noqa: BLE001
            pass
    enc = cipher.encrypt(raw)
    if progress_cb:
        try:
            progress_cb(int(total * 0.8), total)
        except Exception:  # noqa: BLE001
            pass
    p.write_bytes(enc)
    if progress_cb:
        try:
            progress_cb(total, total)
        except Exception:  # noqa: BLE001
            pass


def resolve_backup_dir(profile: Any, server_id: str) -> Path:
    base = Path(getattr(profile, "storage_path", "") or Path(settings.BACKUP_DIR) / server_id)
    base.mkdir(parents=True, exist_ok=True)
    return base


def _i18n(key: str, **params: Any) -> str:
    if not params:
        return f"i18n:{key}"
    try:
        from urllib.parse import urlencode

        return f"i18n:{key}?{urlencode({k: ('' if v is None else str(v)) for k, v in params.items()})}"
    except Exception:  # noqa: BLE001
        return f"i18n:{key}"


def _resolve_staging_root(server_id: str) -> str:
    """
    ステージング用の親ディレクトリ。
    BACKUP_DIR/<server_id>/.staging/<uuid> を使う。
    """
    root = Path(settings.BACKUP_DIR) / server_id / ".staging"
    root.mkdir(parents=True, exist_ok=True)
    return str(root)


# ---------------------------------------------------------------------------
# メイン: プロファイルバックアップの実行
# ---------------------------------------------------------------------------
async def execute_profile_backup(db, profile, server, notif_id: str) -> bool:
    """
    バックアッププロファイルを実行する本体。
    """
    from models import Backup

    register_cancel_event(notif_id)
    mark_job_running(notif_id, server.id)

    # [追加修正] スケジューライベントフック: backup.started を発火。
    # SchedulerStateTracker が backup.* イベントを記録できるように tracker に push する。
    try:
        from services.scheduler_engine.state_tracker import SchedulerStateTracker

        SchedulerStateTracker.instance().record_event(server.id, "backup.started")
    except Exception:  # noqa: BLE001
        pass

    targets_normalized = StorageService.normalize_targets(profile.storage_targets)
    enabled_targets = [t for t in targets_normalized if t.get("is_enabled")]
    upload_count = len(enabled_targets)
    encrypt_step = 1 if profile.encryption_password else 0
    task_total = 1 + 1 + 1 + 1 + 1 + encrypt_step + max(0, upload_count) + 1 + 1

    staging_dir: Optional[str] = None
    archive_path: Optional[str] = None

    async with get_lock(server.id):
        proc = MinecraftManager.get(server.id)
        record = None
        try:
            # ------------------ 1: pre tasks ------------------
            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db,
                notif_id,
                progress=3,
                message=_i18n("backup.notif.pre_tasks"),
                task_index=1,
                task_total=task_total,
                clear_sub=True,
            )
            await execute_tasks(proc, parse_tasks(profile.pre_tasks))

            # ------------------ 2: collect ------------------
            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db,
                notif_id,
                progress=8,
                message=_i18n("backup.notif.collecting"),
                task_index=2,
                task_total=task_total,
                clear_sub=True,
            )
            items = await asyncio.to_thread(
                collect_backup_items,
                server.directory,
                parse_json_list(profile.target_include),
                parse_json_list(profile.target_exclude),
            )
            if not items:
                raise ValueError("No files matched the backup target settings.")

            tz_name = await _get_app_timezone(db)
            stamp = _stamp_in_tz(tz_name)
            fmt = profile.format if profile.format in {"zip", "tar.gz", "7z"} else "zip"
            archive_name = f"{profile.name}_{stamp}"
            archive_path = str(resolve_backup_dir(profile, server.id) / f"{archive_name}.{archive_ext(fmt)}")
            level = resolve_level(profile.compression_mode, profile.compression_preset, profile.compression_level)

            # ------------------ 3: stage (with freeze) ------------------
            raise_if_cancelled(notif_id)
            staging_root = _resolve_staging_root(server.id)
            staging_dir = tempfile.mkdtemp(prefix=f"snap_{stamp}_", dir=staging_root)
            logger.info("staging directory created: %s", staging_dir)

            await NotificationService.update(
                db,
                notif_id,
                progress=12,
                message=_i18n("backup.notif.staging"),
                task_index=3,
                task_total=task_total,
                sub_progress=0,
                sub_label_key="backup.sub.live_freeze",
            )

            stage_reporter = _SubReporter(
                db,
                notif_id,
                base=12,
                span=28,
                label_key="backup.sub.staging",
                task_index=3,
                task_total=task_total,
            )
            stage_reporter.start()

            cancel_check_fn = lambda nid=notif_id: is_cancelled(nid)  # noqa: E731

            stage_result = None
            try:
                async with freeze_world_writes(proc) as freeze_state:
                    if freeze_state.get("frozen"):
                        logger.info(
                            "live freeze engaged for server=%s before staging",
                            server.id,
                        )
                    else:
                        logger.info(
                            "live freeze skipped for server=%s reason=%s",
                            server.id,
                            freeze_state.get("reason"),
                        )
                    await NotificationService.update(
                        db,
                        notif_id,
                        sub_label_key="backup.sub.staging",
                        sub_progress=0,
                        task_index=3,
                        task_total=task_total,
                    )
                    stage_result = await asyncio.to_thread(
                        stage_items,
                        server.directory,
                        items,
                        staging_dir,
                        progress_cb=stage_reporter.emit,
                        cancel_check=cancel_check_fn,
                    )
            finally:
                await stage_reporter.finish()

            # ------------------ 4: archive ------------------
            raise_if_cancelled(notif_id)
            archive_items = manifest_items_for_archive(
                staging_dir,
                stage_result.manifest,
            )
            if not archive_items:
                raise ValueError("staging produced empty manifest")

            checksums = await create_with_verification(
                db,
                notif_id,
                staging_dir,
                archive_path,
                fmt,
                level,
                archive_items,
                int(profile.retry_limit or 2),
                expected_manifest=[(e.rel, e.size) for e in stage_result.manifest],
                task_index=4,
                task_total=task_total,
            )

            # ------------------ 5 (任意): encrypt ------------------
            if profile.encryption_password:
                raise_if_cancelled(notif_id)
                enc_reporter = _SubReporter(
                    db,
                    notif_id,
                    base=72,
                    span=4,
                    label_key="backup.sub.encrypting",
                    task_index=6,
                    task_total=task_total,
                )
                enc_reporter.start()
                await NotificationService.update(
                    db,
                    notif_id,
                    progress=72,
                    message=_i18n("backup.notif.encrypting"),
                    task_index=6,
                    task_total=task_total,
                )
                try:
                    await asyncio.to_thread(
                        encrypt_file_with_progress,
                        archive_path,
                        profile.encryption_password,
                        enc_reporter.emit,
                    )
                finally:
                    await enc_reporter.finish()
                hash_reporter = _SubReporter(
                    db,
                    notif_id,
                    base=76,
                    span=2,
                    label_key="backup.sub.verifying",
                    task_index=6,
                    task_total=task_total,
                )
                hash_reporter.start()
                checksums = await asyncio.to_thread(
                    calculate_hashes,
                    archive_path,
                    hash_reporter.emit,
                )
                await hash_reporter.finish()

            # ------------------ 6: persist record ------------------
            record = Backup(
                server_id=server.id,
                profile_id=profile.id,
                profile_name=profile.name,
                name=archive_name,
                path=archive_path,
                format=fmt,
                size_bytes=os.path.getsize(archive_path),
                status="done",
                checksum_md5=checksums["md5"],
                checksum_sha256=checksums["sha256"],
                checksum_verified=True,
                verification_log=json.dumps(
                    {
                        "local": "md5+sha256 verified",
                        "manifest": {
                            "expected": len(stage_result.manifest),
                            "found": len(archive_items),
                        },
                    }
                ),
            )
            db.add(record)
            await db.commit()
            await db.refresh(record)

            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db,
                notif_id,
                progress=80,
                message=_i18n("backup.notif.local_saved"),
                clear_sub=True,
            )

            # ------------------ 7: uploads ------------------
            results = await _upload_with_progress_notifications(
                db,
                notif_id,
                archive_path,
                targets_normalized,
                checksums,
                task_total=task_total,
                base_progress=82,
                span=8,
                first_task_index=6 + encrypt_step + 1,
            )
            await _persist_refreshed_tokens(db, profile, targets_normalized)
            record.verification_log = json.dumps(
                {
                    "local": "md5+sha256 verified",
                    "manifest": {
                        "expected": len(stage_result.manifest),
                        "found": len(archive_items),
                    },
                    "storage": results,
                }
            )
            await db.commit()

            # ------------------ 8: post tasks ------------------
            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db,
                notif_id,
                progress=92,
                message=_i18n("backup.notif.post_tasks"),
                task_index=task_total - 1,
                task_total=task_total,
                clear_sub=True,
            )
            await execute_tasks(proc, parse_tasks(profile.post_tasks))

            # ------------------ 9: cleanup ------------------
            await NotificationService.update(
                db,
                notif_id,
                progress=96,
                message=_i18n("backup.notif.cleanup_old"),
                task_index=task_total,
                task_total=task_total,
                clear_sub=True,
            )
            await cleanup_old_backups(db, server.id, profile)

            failed_targets = [r for r in results if not r.get("success")]
            if results and len(failed_targets) == len(results):
                detail = "; ".join(
                    f"{r.get('name')}({r.get('storage_type')}): "
                    f"{_humanize_upload_error(r.get('storage_type', ''), r.get('detail') or '')}"
                    for r in failed_targets
                )
                await NotificationService.update(
                    db,
                    notif_id,
                    progress=100,
                    status="failed",
                    message=_i18n("backup.notif.completed_external_all_failed", detail=detail),
                    clear_sub=True,
                )
            elif failed_targets:
                detail = "; ".join(
                    f"{r.get('name')}({r.get('storage_type')}): "
                    f"{_humanize_upload_error(r.get('storage_type', ''), r.get('detail') or '')}"
                    for r in failed_targets
                )
                await NotificationService.update(
                    db,
                    notif_id,
                    progress=100,
                    status="failed",
                    message=_i18n("backup.notif.completed_external_partial", detail=detail),
                    clear_sub=True,
                )
            else:
                await NotificationService.update(
                    db,
                    notif_id,
                    progress=100,
                    status="success",
                    message=_i18n(
                        "backup.notif.completed_ok",
                        md5=checksums["md5"],
                        sha256=checksums["sha256"],
                    ),
                    clear_sub=True,
                )
            # [追加修正] backup.completed / verified_ok イベントを発火。
            try:
                from services.scheduler_engine.state_tracker import SchedulerStateTracker

                tr = SchedulerStateTracker.instance()
                tr.record_event(server.id, "backup.completed")
                if record and getattr(record, "checksum_verified", False):
                    tr.record_event(server.id, "backup.verified_ok")
            except Exception:  # noqa: BLE001
                pass
            return True

        except BackupCancelled:
            logger.info("backup cancelled by user: notif_id=%s", notif_id)
            if record:
                record.status = "cancelled"
                record.checksum_verified = False
                record.verification_log = json.dumps({"cancelled": True})
                await db.commit()
            try:
                if archive_path and os.path.exists(archive_path):
                    os.remove(archive_path)
            except Exception:  # noqa: BLE001
                pass
            await NotificationService.update(
                db,
                notif_id,
                status="cancelled",
                message=_i18n("backup.notif.cancelled"),
                clear_sub=True,
            )
            try:
                from services.scheduler_engine.state_tracker import SchedulerStateTracker

                SchedulerStateTracker.instance().record_event(server.id, "backup.aborted")
            except Exception:  # noqa: BLE001
                pass
            return False

        except StagingIntegrityError as exc:
            logger.error(
                "Profile backup failed due to staging integrity error: %s",
                exc,
            )
            if record:
                record.status = "failed"
                record.checksum_verified = False
                record.verification_log = json.dumps(
                    {
                        "error": "staging_integrity",
                        "missing": exc.missing,
                    }
                )
                await db.commit()
            try:
                if archive_path and os.path.exists(archive_path):
                    os.remove(archive_path)
            except Exception:  # noqa: BLE001
                pass
            await NotificationService.update(
                db,
                notif_id,
                status="failed",
                message=_i18n(
                    "backup.notif.staging_failed",
                    count=len(exc.missing),
                    sample="; ".join(exc.missing[:3]) + ("…" if len(exc.missing) > 3 else ""),
                ),
                clear_sub=True,
            )
            try:
                from services.scheduler_engine.state_tracker import SchedulerStateTracker

                SchedulerStateTracker.instance().record_event(server.id, "backup.failed")
            except Exception:  # noqa: BLE001
                pass
            return False

        except Exception as exc:  # noqa: BLE001
            logger.error("Profile backup failed: %s", exc, exc_info=True)
            if record:
                record.status = "failed"
                record.checksum_verified = False
                record.verification_log = json.dumps({"error": str(exc)})
                await db.commit()
            try:
                if archive_path and os.path.exists(archive_path):
                    if record is None or not record.checksum_verified:
                        os.remove(archive_path)
            except Exception:  # noqa: BLE001
                pass
            await NotificationService.update(
                db,
                notif_id,
                status="failed",
                message=_i18n("backup.notif.failed", error=str(exc)),
                clear_sub=True,
            )
            try:
                from services.scheduler_engine.state_tracker import SchedulerStateTracker

                SchedulerStateTracker.instance().record_event(server.id, "backup.failed")
            except Exception:  # noqa: BLE001
                pass
            return False
        finally:
            try:
                if staging_dir:
                    cleanup_staging(staging_dir)
            except Exception:  # noqa: BLE001
                pass
            clear_cancel_event(notif_id)
            mark_job_terminated(notif_id)


async def _upload_with_progress_notifications(
    db,
    notif_id: str,
    archive_path: str,
    targets: list[dict],
    checksums: dict,
    task_total: int,
    base_progress: int = 82,
    span: int = 8,
    first_task_index: int = 6,
) -> list[dict]:
    """外部ストレージ転送をシリアル実行する (擬似サブ進捗付き)。

    不具合⑤ (今回): ticker の wait_for timeout を 1.5s → 0.6s に短縮し、
      アップロード中の通知が「止まって見える」現象を抑える。
      pseudo % は exp ベースで滑らかに進むため、0.6s 単位で更新しても
      実際の DB 書き込み回数は急増しない (= % 変化があるときだけ実 update)。
    """
    if not targets:
        return []
    enabled = [t for t in targets if t.get("is_enabled")]
    enabled.sort(key=lambda item: (int(item.get("priority", 0)), str(item.get("name", ""))))
    if not enabled:
        return []

    total = len(enabled)
    results: list[dict] = []

    for index, target in enumerate(enabled):
        raise_if_cancelled(notif_id)
        type_name = target.get("storage_type", "")
        name = target.get("name") or type_name
        upload_key = "backup.notif.uploading_gdrive" if type_name == "google_drive" else "backup.notif.uploading"
        overall_start = base_progress + int((index / total) * span)
        overall_end = base_progress + int(((index + 1) / total) * span)
        await NotificationService.update(
            db,
            notif_id,
            progress=overall_start,
            message=_i18n(upload_key, name=name, type=type_name),
            sub_progress=0,
            sub_label_key=("backup.sub.uploading_gdrive" if type_name == "google_drive" else "backup.sub.uploading"),
            sub_label_params={"name": name, "type": type_name},
            task_index=first_task_index + index,
            task_total=task_total,
        )

        await _ensure_oauth_token(target)

        progress_task: Optional[asyncio.Task] = None
        cancel_event = asyncio.Event()

        async def _ticker_loop():
            import math

            started = _time.monotonic()
            k = 30.0
            last_pseudo = -1
            try:
                while not cancel_event.is_set():  # noqa: B023
                    elapsed = _time.monotonic() - started
                    pseudo = int(min(90.0, 90.0 * (1.0 - math.exp(-elapsed / k))))
                    # 不具合⑤: % が変わったときだけ DB へ書く (= 過剰更新の防止)。
                    if pseudo != last_pseudo:
                        last_pseudo = pseudo
                        overall = overall_start + int((overall_end - overall_start) * (pseudo / 100.0))  # noqa: B023
                        try:
                            await NotificationService.update(
                                db,
                                notif_id,
                                progress=overall,
                                sub_progress=pseudo,
                                sub_label_key=(
                                    "backup.sub.uploading_gdrive"
                                    if type_name == "google_drive"  # noqa: B023
                                    else "backup.sub.uploading"
                                ),
                                sub_label_params={"name": name, "type": type_name},  # noqa: B023
                                sub_eta_seconds=int(max(1.0, k * 2.0 - elapsed)),
                                task_index=first_task_index + index,  # noqa: B023
                                task_total=task_total,
                            )
                        except Exception:  # noqa: BLE001
                            pass
                    try:
                        # 不具合⑤: 1.5s → 0.6s に短縮 (止まって見えにくくする)。
                        await asyncio.wait_for(cancel_event.wait(), timeout=0.6)  # noqa: B023
                    except asyncio.TimeoutError:
                        continue
            except asyncio.CancelledError:
                return

        progress_task = asyncio.create_task(_ticker_loop())

        try:
            result = await StorageService.single_upload(archive_path, target, checksums)
        finally:
            cancel_event.set()
            if progress_task is not None:
                try:
                    await asyncio.wait_for(progress_task, timeout=2.0)
                except (asyncio.TimeoutError, asyncio.CancelledError):
                    progress_task.cancel()

        results.append(result)
        if result.get("success"):
            done_key = "backup.notif.uploaded_gdrive" if type_name == "google_drive" else "backup.notif.uploaded"
            await NotificationService.update(
                db,
                notif_id,
                progress=overall_end,
                message=_i18n(
                    done_key,
                    name=name,
                    type=type_name,
                    location=result.get("location") or "ok",
                ),
                sub_progress=100,
                sub_label_key=("backup.sub.uploaded_gdrive" if type_name == "google_drive" else "backup.sub.uploaded"),
                sub_label_params={"name": name, "type": type_name},
                sub_eta_seconds=0,
                task_index=first_task_index + index,
                task_total=task_total,
            )
        else:
            user_msg = _humanize_upload_error(type_name, result.get("detail") or "")
            await NotificationService.update(
                db,
                notif_id,
                progress=overall_end,
                message=_i18n(
                    "backup.notif.upload_failed",
                    name=name,
                    type=type_name,
                    detail=user_msg,
                ),
                sub_progress=100,
                sub_label_key="backup.sub.upload_failed",
                sub_label_params={"name": name, "type": type_name},
                sub_eta_seconds=0,
                task_index=first_task_index + index,
                task_total=task_total,
            )
            logger.warning(
                "backup upload failed for target=%s type=%s detail=%s",
                name,
                type_name,
                _strip_secrets_from_detail(result.get("detail")),
            )
    return results


async def _ensure_oauth_token(target: dict) -> None:
    storage_type = target.get("storage_type")
    if storage_type not in {"google_drive", "onedrive", "dropbox"}:
        return
    creds = target.get("credentials")
    if not isinstance(creds, dict):
        return
    has_token = bool(creds.get("access_token"))
    refresh = creds.get("refresh_token")
    client_id = creds.get("client_id")
    client_secret = creds.get("client_secret")  # noqa: F841
    if has_token and not _token_near_expiry(creds):
        return
    if not (refresh and client_id):
        return
    try:
        from services.storage import resolve_adapter

        adapter = resolve_adapter(storage_type, target)
        payload = await adapter.refresh_auth() or {}
        if payload.get("access_token"):
            creds["access_token"] = payload["access_token"]
            target["credentials"] = creds
            target["_token_refreshed"] = True
            if payload.get("expires_in"):
                import time as _t

                creds["expires_at"] = int(_t.time()) + int(payload["expires_in"])
            elif payload.get("expires_at"):
                creds["expires_at"] = int(payload["expires_at"])
            if payload.get("refresh_token"):
                creds["refresh_token"] = payload["refresh_token"]
    except Exception as exc:  # noqa: BLE001
        logger.warning("oauth refresh failed for %s: %s", storage_type, exc)


def _token_near_expiry(creds: dict) -> bool:
    try:
        exp = int(creds.get("expires_at") or 0)
        if not exp:
            return False
        import time as _t

        return exp - int(_t.time()) < 60
    except Exception:  # noqa: BLE001
        return False


def _humanize_upload_error(storage_type: str, detail: str) -> str:
    s = (detail or "").lower()
    if storage_type == "google_drive":
        if "access_token is not set" in s or "missing access_token" in s:
            return (
                "Google Drive の認証セッションが取得できませんでした。"
                "プロファイルを開いて「OAuth でログイン」をやり直して保存してください。"
            )
        if "folder_id is not a valid identifier" in s:
            return "Google Drive のフォルダをピッカーで選び直してください。"
        if "401" in s or "unauthorized" in s or "invalid_grant" in s:
            return "Google Drive の認証が期限切れもしくは無効です。再ログインしてください。"
    return detail or "unknown error"


def _strip_secrets_from_detail(detail: Any) -> str:
    s = str(detail or "")
    import re

    s = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1***", s)
    s = re.sub(r"(access_token\"?\s*:\s*\"?)[^,\"\s}]+", r"\1***", s)
    s = re.sub(r"(refresh_token\"?\s*:\s*\"?)[^,\"\s}]+", r"\1***", s)
    s = re.sub(r"(client_secret\"?\s*:\s*\"?)[^,\"\s}]+", r"\1***", s)
    return s[:500]


async def _persist_refreshed_tokens(db, profile, normalized_targets: list[dict]) -> None:
    refreshed = [t for t in normalized_targets if t.pop("_token_refreshed", False)]
    if not refreshed:
        return
    try:
        items = json.loads(profile.storage_targets or "[]")
        if not isinstance(items, list):
            return
        from services.storage_service import StorageService as _SS

        existing_norm = _SS.normalize_targets(profile.storage_targets)
        by_id = {str(t.get("id")): t for t in existing_norm if t.get("id")}
        for refreshed_target in refreshed:
            tid = str(refreshed_target.get("id") or "")
            if not tid or tid not in by_id:
                continue
            new_creds = dict(refreshed_target.get("credentials") or {})
            old_creds = dict(by_id[tid].get("credentials") or {})
            if not new_creds.get("refresh_token") and old_creds.get("refresh_token"):
                new_creds["refresh_token"] = old_creds["refresh_token"]
            by_id[tid]["credentials"] = new_creds
        profile.storage_targets = _SS.to_storage_json(list(by_id.values()))
        await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("failed to persist refreshed tokens: %s", exc)


async def execute_tasks(proc, tasks: list[dict[str, str]]) -> None:
    for task in tasks:
        task_type = task.get("type")
        if task_type == "stop_server" and proc and proc.status == "running":
            await proc.stop()
        elif task_type == "start_server" and proc and proc.status == "stopped":
            await proc.start()
        elif task_type == "restart_server" and proc:
            if proc.status == "running":
                await proc.stop()
            await proc.start()
        elif task_type == "command" and task.get("command"):
            await run_shell_command(task["command"])
        await asyncio.sleep(0.2)


async def run_shell_command(command: str) -> None:
    process = await asyncio.create_subprocess_shell(
        command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    _, stderr = await process.communicate()
    if process.returncode != 0:
        raise RuntimeError(stderr.decode("utf-8", errors="ignore") or f"Command failed: {command}")


async def create_with_verification(
    db,
    notif_id: str,
    server_dir: str,
    archive_path: str,
    fmt: str,
    level: int,
    items,
    retry_limit: int,
    expected_manifest: list[tuple[str, int]] | None = None,
    task_index: int = 4,
    task_total: int = 9,
) -> dict[str, str]:
    """
    アーカイブ作成 + 検証 (md5/sha256, 整合性, manifest 照合) のリトライループ。
    """
    attempts = max(1, retry_limit + 1)
    error = "verification-failed"
    for index in range(attempts):
        raise_if_cancelled(notif_id)

        archive_base = 40 + index * 8
        archive_span = 14
        await NotificationService.update(
            db,
            notif_id,
            progress=archive_base,
            message=_i18n("backup.notif.archiving", index=index + 1, total=attempts),
            task_index=task_index,
            task_total=task_total,
        )
        if os.path.exists(archive_path):
            os.remove(archive_path)

        archive_reporter = _SubReporter(
            db,
            notif_id,
            base=archive_base,
            span=archive_span,
            label_key="backup.sub.archiving",
            label_params={"index": index + 1, "total": attempts},
            task_index=task_index,
            task_total=task_total,
        )
        archive_reporter.start()
        try:
            await asyncio.to_thread(
                create_archive,
                server_dir,
                archive_path,
                fmt,
                level,
                items,
                archive_reporter.emit,
            )
        finally:
            await archive_reporter.finish()

        raise_if_cancelled(notif_id)

        verify_base = 60 + index * 4
        verify_span = 10
        await NotificationService.update(
            db,
            notif_id,
            progress=verify_base,
            message=_i18n("backup.notif.verifying"),
            task_index=task_index + 1,
            task_total=task_total,
        )
        try:
            verify_reporter = _SubReporter(
                db,
                notif_id,
                base=verify_base,
                span=verify_span,
                label_key="backup.sub.verifying",
                task_index=task_index + 1,
                task_total=task_total,
            )
            verify_reporter.start()
            try:
                first = await asyncio.to_thread(calculate_hashes, archive_path, verify_reporter.emit)
                second = await asyncio.to_thread(calculate_hashes, archive_path, None)
            finally:
                await verify_reporter.finish()

            if not (await asyncio.to_thread(verify_archive_integrity, archive_path, fmt)):
                error = "archive integrity test failed"
                continue
            if first != second:
                error = "checksum mismatch between two passes"
                continue

            if expected_manifest is not None:
                await NotificationService.update(
                    db,
                    notif_id,
                    sub_label_key="backup.sub.manifest_verifying",
                    sub_progress=0,
                    task_index=task_index + 1,
                    task_total=task_total,
                )
                contents = await asyncio.to_thread(
                    verify_archive_contents,
                    archive_path,
                    fmt,
                    expected_manifest,
                )
                if not contents.get("ok"):
                    missing = contents.get("missing") or []
                    mismatch = contents.get("size_mismatch") or []
                    detail_text = ""
                    if missing:
                        detail_text += f"missing={len(missing)} (e.g. {', '.join(missing[:3])})"
                    if mismatch:
                        if detail_text:
                            detail_text += ", "
                        detail_text += f"size_mismatch={len(mismatch)}"
                    logger.error(
                        "manifest verification failed: missing=%d mismatch=%d (expected=%d found=%d)",
                        len(missing),
                        len(mismatch),
                        contents.get("expected_count", 0),
                        contents.get("found_count", 0),
                    )
                    if os.path.exists(archive_path):
                        try:
                            os.remove(archive_path)
                        except Exception:  # noqa: BLE001
                            pass
                    raise ValueError(f"backup archive is incomplete: {detail_text}")

            return first
        except ValueError:
            raise
        except Exception as exc:  # noqa: BLE001
            error = str(exc)
    raise ValueError(f"Backup verification failed after retries: {error}")


async def cleanup_old_backups(db, server_id: str, profile) -> None:
    from models import Backup

    # [AUDIT-07] 保持数上限の実効値を決定する。
    # プロファイルに個別設定 (max_keep_count > 0) があればそれを優先し、
    # 未設定 (0) の場合は全体設定画面の「バックアップ保持数」
    # (app_settings.backup_max_count) を使う。
    # 旧実装は profile.max_keep_count のみを見ていたため、全体設定で
    # 変更しても保持上限に一切反映されなかった。
    keep_count = int(getattr(profile, "max_keep_count", 0) or 0)
    if keep_count <= 0:
        from services.app_settings_helper import get_app_setting_int

        keep_count = await get_app_setting_int("backup_max_count", 10)

    result = await db.execute(
        select(Backup)
        .where(Backup.server_id == server_id, Backup.profile_id == profile.id)
        .order_by(Backup.created_at.desc())
    )
    backups = result.scalars().all()
    deleting = prune_by_retention(backups, keep_count, profile.max_keep_days, profile.max_keep_bytes)
    for backup in deleting:
        try:
            if os.path.exists(backup.path):
                os.remove(backup.path)
            await db.delete(backup)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to delete old backup %s: %s", backup.path, exc)
    await db.commit()


def prune_by_retention(backups: list[Any], keep_count: int, keep_days: int, keep_bytes: int) -> list[Any]:
    deleting: list[Any] = []
    if keep_count > 0 and len(backups) > keep_count:
        deleting.extend(backups[keep_count:])
    if keep_days > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(days=keep_days)
        deleting.extend(item for item in backups if item.created_at < cutoff and item not in deleting)
    if keep_bytes > 0:
        total = sum(item.size_bytes for item in backups if item not in deleting)
        for item in reversed(backups):
            if item in deleting:
                continue
            if total <= keep_bytes:
                break
            deleting.append(item)
            total -= item.size_bytes
    return deleting


def archive_ext(fmt: str) -> str:
    return fmt if fmt in {"zip", "7z"} else "tar.gz"
