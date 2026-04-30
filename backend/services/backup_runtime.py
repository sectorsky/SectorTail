import asyncio
import base64
import hashlib
import json
import logging
import os
import time as _time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import select

from core.config import settings
from services.backup_archiver import (
    calculate_hashes,
    collect_backup_items,
    create_archive,
    resolve_level,
    verify_archive_integrity,
)
from services.backup_state import (
    BackupCancelled,
    clear_cancel_event,
    get_lock,
    raise_if_cancelled,
    register_cancel_event,
)
from services.minecraft import MinecraftManager
from services.minecraft_save_control import freeze_world_writes
from services.notification_service import NotificationService
from services.storage_service import StorageService

try:
    from zoneinfo import ZoneInfo  # Python 3.9+
except Exception:  # noqa: BLE001
    ZoneInfo = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


# 修正 (不具合 ③): 全体設定の timezone を DB から読んで、
#   バックアップ履歴・ファイル名のタイムスタンプを TZ ありにするためのヘルパー。
#   既定 Asia/Tokyo (UTC 足し込みは避け、記録は UTC だが名前だけタイムゾーン付与)。
_DEFAULT_TIMEZONE = "Asia/Tokyo"


# ---------------------------------------------------------------------------
# 不具合②: 全体タスク進捗を組み立てるための補助。
# ---------------------------------------------------------------------------
# プロファイルバックアップでの「全体タスク」は概ね下記。
#   1. pre_tasks
#   2. collect targets
#   3. archive (リトライ含む)
#   4. verify (md5/sha256)
#   5. encrypt (任意)
#   6. local_saved (commit)
#   7. upload(s)  -- 各保存先 = 1 タスクずつ
#   8. post_tasks
#   9. cleanup_old
#
# 各タスクには「全体進捗の中での開始 % / 終了 %」を割り当て、サブ進捗 0..100 を
# その間にマップして全体 progress に反映する。これにより
#   - 既存 UI のメインプログレスバー (= notification.progress) は連続して動く
#   - 通知 detail に sub_progress を載せ、フロント側でサブバーが描画される
# という両立が可能。
class _SubReporter:
    """
    現在実行中タスクの内部進捗を通知センターへ送るヘルパ。

    使い方::

        reporter = _SubReporter(db, notif_id, base=25, span=30,
                                label_key="backup.sub.archiving",
                                task_index=3, task_total=9)
        reporter.start()
        # アーカイブ作成のスレッドからは emit(done, total) を呼ぶ
    """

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
        min_interval: float = 0.4,
    ):
        self._db = db
        self._notif_id = notif_id
        self._base = max(0, min(100, int(base)))
        self._span = max(0, min(100 - self._base, int(span)))
        self._label_key = label_key
        self._label_params = dict(label_params or {})
        self._task_index = task_index
        self._task_total = task_total
        self._min_interval = float(min_interval)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._last_emit = 0.0
        self._started_at = 0.0
        self._last_done = 0
        self._last_total = 1

    def start(self) -> None:
        """同 task の開始を通知 (sub_progress=0)。"""
        self._loop = asyncio.get_running_loop()
        self._started_at = _time.monotonic()
        self._last_done = 0
        self._last_total = 1
        # フェーズ開始時点で 1 度送る (UI で「タスクが切り替わった」が見えるように)
        asyncio.create_task(self._send_async(0, 0, eta=None))

    def emit(self, done: int, total: int) -> None:
        """
        worker thread (asyncio.to_thread) から呼ばれる thread-safe な進捗通知。
        高頻度コールでも DB を叩きすぎないよう、min_interval でスロットリングする。
        """
        if self._loop is None:
            return
        now = _time.monotonic()
        # 100% は必ず送る、それ以外は間引く
        if total > 0 and done < total and (now - self._last_emit) < self._min_interval:
            return
        self._last_emit = now
        ratio = 0.0 if total <= 0 else max(0.0, min(1.0, done / total))
        sub_pct = int(ratio * 100)

        # ETA 推定: 経過時間と進捗から線形外挿。ratio<=0 のときは未推定。
        elapsed = max(0.001, now - self._started_at)
        eta: Optional[int]
        if ratio <= 0.001:
            eta = None
        else:
            remain = elapsed * (1 - ratio) / ratio
            eta = max(0, int(remain))

        self._last_done = done
        self._last_total = max(1, total)

        # asyncio Task としてスケジュール (DB 更新)
        try:
            asyncio.run_coroutine_threadsafe(
                self._send_async(sub_pct, ratio, eta=eta),
                self._loop,
            )
        except RuntimeError:
            # ループ停止後の race: 何もしない
            pass

    async def finish(self) -> None:
        """フェーズ完了を確実に送る (sub_progress=100)。"""
        await self._send_async(100, 1.0, eta=0)

    # -- internal --
    async def _send_async(self, sub_pct: int, ratio: float, eta: Optional[int]) -> None:
        overall = self._base + int(self._span * max(0.0, min(1.0, ratio)))
        try:
            await NotificationService.update(
                self._db, self._notif_id,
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
    """このプロファイルの全体タスク数を概算。UI の「N/M」表示用。"""
    pre = parse_tasks(profile.pre_tasks) if profile else []
    post = parse_tasks(profile.post_tasks) if profile else []
    enabled_targets = StorageService.normalize_targets(profile.storage_targets) if profile else []
    enabled_targets = [t for t in enabled_targets if t.get("is_enabled")]
    encrypt_step = 1 if (profile and profile.encryption_password) else 0
    # 1: pre / 2: collect / 3: archive / 4: verify / 5: encrypt? / 6: upload x N /
    # 7: post / 8: cleanup
    base = 1 + 1 + 1 + 1 + encrypt_step + max(1, len(enabled_targets) or 1) + 1 + 1
    if pre:
        base += 0  # pre は既に 1 でカウント済 (ステップ単位でなく phase 単位)
    if post:
        base += 0
    return base


async def _get_app_timezone(db) -> str:
    """AppSetting テーブルから timezone を読む。未設定/例外時はデフォルト。"""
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
    """YYYYMMDD_HHMMSS 形式のタイムスタンプを指定 TZ で返す。"""
    if ZoneInfo is None:
        return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    try:
        return datetime.now(ZoneInfo(tz_name)).strftime("%Y%m%d_%H%M%S")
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
    """非進捗版 (後方互換)。"""
    encrypt_file_with_progress(file_path, password, None)


def encrypt_file_with_progress(
    file_path: str,
    password: str,
    progress_cb,
) -> None:
    """
    Fernet で暗号化する。

    不具合②: progress_cb(done_bytes, total_bytes) を受け取る。
              Fernet は単発 encrypt(全バイト) のため細粒度ではないが、
              「読み取り → 暗号化 → 書き戻し」のフェーズ別に進捗を出すことで
              UI 上の体感を滑らかにする。
    """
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
            progress_cb(int(total * 0.4), total)  # 読み取り完了相当
        except Exception:  # noqa: BLE001
            pass
    enc = cipher.encrypt(raw)
    if progress_cb:
        try:
            progress_cb(int(total * 0.8), total)  # 暗号化完了相当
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
    """i18n キーを `i18n:<key>?<urlencoded params>` 形式の文字列にエンコード。"""
    if not params:
        return f"i18n:{key}"
    try:
        from urllib.parse import urlencode
        return f"i18n:{key}?{urlencode({k: ('' if v is None else str(v)) for k, v in params.items()})}"
    except Exception:  # noqa: BLE001
        return f"i18n:{key}"


async def execute_profile_backup(db, profile, server, notif_id: str) -> bool:
    """
    バックアッププロファイルを実行する本体。

    不具合①対応:
      Minecraft サーバー稼働中でも整合性あるバックアップを取得するため、
      アーカイブ作成中は ``freeze_world_writes`` で
      save-off / save-all flush / save-on を制御する。
      停止サーバー / Bedrock の場合は no-op で素通しする。

    不具合②対応:
      アーカイブ作成・検証・暗号化・各アップロードの内部進捗を
      ``_SubReporter`` 経由で通知センターに送る。
      全体タスク進捗 (notification.progress) は従来通り維持する。
    """
    from models import Backup

    register_cancel_event(notif_id)

    # 不具合②: 全体タスク数の見積り (UI の N/M 用)
    targets_normalized = StorageService.normalize_targets(profile.storage_targets)
    enabled_targets = [t for t in targets_normalized if t.get("is_enabled")]
    upload_count = len(enabled_targets)
    encrypt_step = 1 if profile.encryption_password else 0
    # 1:pre 2:collect 3:archive 4:verify (5:encrypt) 6:upload×N(or 0=skip) 7:post 8:cleanup
    task_total = 6 + encrypt_step + max(0, upload_count) + 1  # = 7+enc+uploads+1=8+...
    # 上の式を素直にすると: pre(1)+collect(2)+archive(3)+verify(4)[+enc(5)]+uploads+post+cleanup
    task_total = 1 + 1 + 1 + 1 + encrypt_step + max(0, upload_count) + 1 + 1

    async with get_lock(server.id):
        proc = MinecraftManager.get(server.id)
        record = None
        try:
            # ------------------ 1: pre tasks ------------------
            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db, notif_id, progress=5,
                message=_i18n("backup.notif.pre_tasks"),
                task_index=1, task_total=task_total, clear_sub=True,
            )
            await execute_tasks(proc, parse_tasks(profile.pre_tasks))

            # ------------------ 2: collect ------------------
            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db, notif_id, progress=15,
                message=_i18n("backup.notif.collecting"),
                task_index=2, task_total=task_total, clear_sub=True,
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

            # ------------------ 3: archive (with live freeze) ------------------
            raise_if_cancelled(notif_id)

            # 不具合①: アーカイブ作成中は save-off / save-all flush / save-on で
            #   ワールドの書き込みを停止し、ロック競合 (PermissionError) を防ぐ。
            #   サーバーが停止中 / Bedrock の場合は no-op (yield のみ)。
            #   freeze 中ステータスは UI の sub_label_key で表現する。
            await NotificationService.update(
                db, notif_id,
                message=_i18n("backup.notif.live_freeze_engage"),
                task_index=3, task_total=task_total,
                sub_progress=0,
                sub_label_key="backup.sub.live_freeze",
            )

            async with freeze_world_writes(proc) as freeze_state:
                if freeze_state.get("frozen"):
                    logger.info(
                        "live freeze engaged for server=%s before archiving",
                        server.id,
                    )
                else:
                    logger.info(
                        "live freeze skipped for server=%s reason=%s",
                        server.id, freeze_state.get("reason"),
                    )
                checksums = await create_with_verification(
                    db, notif_id, server.directory, archive_path, fmt, level, items,
                    int(profile.retry_limit or 2),
                    task_index=3, task_total=task_total,
                )
            # save-on は freeze_world_writes の finally で必ず実行されている。

            # ------------------ 5: encrypt (任意) ------------------
            if profile.encryption_password:
                raise_if_cancelled(notif_id)
                # encrypt フェーズ: 全体 70..76 をマップ
                enc_reporter = _SubReporter(
                    db, notif_id, base=70, span=6,
                    label_key="backup.sub.encrypting",
                    task_index=5, task_total=task_total,
                )
                enc_reporter.start()
                await NotificationService.update(
                    db, notif_id, progress=70,
                    message=_i18n("backup.notif.encrypting"),
                    task_index=5, task_total=task_total,
                )
                try:
                    await asyncio.to_thread(
                        encrypt_file_with_progress,
                        archive_path, profile.encryption_password, enc_reporter.emit,
                    )
                finally:
                    await enc_reporter.finish()
                # 暗号化後はチェックサム再計算
                hash_reporter = _SubReporter(
                    db, notif_id, base=76, span=2,
                    label_key="backup.sub.verifying",
                    task_index=5, task_total=task_total,
                )
                hash_reporter.start()
                checksums = await asyncio.to_thread(
                    calculate_hashes, archive_path, hash_reporter.emit,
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
                verification_log=json.dumps({"local": "md5+sha256 verified"}),
            )
            db.add(record)
            await db.commit()
            await db.refresh(record)

            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db, notif_id, progress=80,
                message=_i18n("backup.notif.local_saved"),
                clear_sub=True,
            )

            # ------------------ 7: uploads ------------------
            results = await _upload_with_progress_notifications(
                db, notif_id, archive_path, targets_normalized, checksums,
                task_total=task_total,
                # アップロードフェーズの全体進捗マッピング: 82..90
                base_progress=82, span=8,
                # アーカイブまでで使ったタスク番号 (encrypt 含めて) の続き
                first_task_index=5 + encrypt_step + 1,
            )
            await _persist_refreshed_tokens(db, profile, targets_normalized)
            record.verification_log = json.dumps({"local": "md5+sha256 verified", "storage": results})
            await db.commit()

            # ------------------ 8: post tasks ------------------
            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db, notif_id, progress=90,
                message=_i18n("backup.notif.post_tasks"),
                task_index=task_total - 1, task_total=task_total, clear_sub=True,
            )
            await execute_tasks(proc, parse_tasks(profile.post_tasks))

            # ------------------ 9: cleanup ------------------
            await NotificationService.update(
                db, notif_id, progress=95,
                message=_i18n("backup.notif.cleanup_old"),
                task_index=task_total, task_total=task_total, clear_sub=True,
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
                    db, notif_id, progress=100, status="failed",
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
                    db, notif_id, progress=100, status="failed",
                    message=_i18n("backup.notif.completed_external_partial", detail=detail),
                    clear_sub=True,
                )
            else:
                await NotificationService.update(
                    db, notif_id, progress=100, status="success",
                    message=_i18n(
                        "backup.notif.completed_ok",
                        md5=checksums["md5"], sha256=checksums["sha256"],
                    ),
                    clear_sub=True,
                )
            return True

        except BackupCancelled:
            logger.info("backup cancelled by user: notif_id=%s", notif_id)
            if record:
                record.status = "cancelled"
                record.checksum_verified = False
                record.verification_log = json.dumps({"cancelled": True})
                await db.commit()
            try:
                if 'archive_path' in locals() and archive_path and os.path.exists(archive_path):
                    os.remove(archive_path)
            except Exception:  # noqa: BLE001
                pass
            await NotificationService.update(
                db, notif_id, status="cancelled",
                message=_i18n("backup.notif.cancelled"),
                clear_sub=True,
            )
            return False

        except Exception as exc:
            logger.error("Profile backup failed: %s", exc, exc_info=True)
            if record:
                record.status = "failed"
                record.checksum_verified = False
                record.verification_log = json.dumps({"error": str(exc)})
                await db.commit()
            await NotificationService.update(
                db, notif_id, status="failed",
                message=_i18n("backup.notif.failed", error=str(exc)),
                clear_sub=True,
            )
            return False
        finally:
            clear_cancel_event(notif_id)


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
    """
    外部ストレージ転送をシリアル実行。

    不具合②: 各ターゲットの内部進捗 (size 既知の場合は 0..100%) を
              StorageService.single_upload にコールバックを渡す形では現実装は
              対応していないため、ターゲット境界では確実に sub_progress=0/100 を
              出し、転送中はタイムベースの擬似進捗 (経過時間からの推定) を出す。
              これにより少なくとも「現在ターゲットの開始/完了」と「経過時間」を
              UI に反映できる。
              なお内部進捗は ``StorageService.single_upload`` 完了で 100% になり、
              全体プログレスバー (= notification.progress) は従来通りタスク数で進む。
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
        upload_key = (
            "backup.notif.uploading_gdrive"
            if type_name == "google_drive"
            else "backup.notif.uploading"
        )
        # 全体進捗の現在ターゲット開始位置
        overall_start = base_progress + int((index / total) * span)
        overall_end = base_progress + int(((index + 1) / total) * span)
        await NotificationService.update(
            db, notif_id,
            progress=overall_start,
            message=_i18n(upload_key, name=name, type=type_name),
            sub_progress=0,
            sub_label_key=(
                "backup.sub.uploading_gdrive"
                if type_name == "google_drive"
                else "backup.sub.uploading"
            ),
            sub_label_params={"name": name, "type": type_name},
            task_index=first_task_index + index,
            task_total=task_total,
        )

        await _ensure_oauth_token(target)

        # 擬似サブ進捗: アップロード中の経過時間に応じて 0→90% を補間し続け、
        # 完了で 100% に飛ばす。バックエンドのアップローダがバイト単位 cb を返さない
        # 現状の最小侵襲解 (UI が「フリーズしていない」ことを表現できる)。
        progress_task: Optional[asyncio.Task] = None
        cancel_event = asyncio.Event()

        async def _ticker_loop():
            import math
            started = _time.monotonic()
            k = 30.0
            try:
                while not cancel_event.is_set():
                    elapsed = _time.monotonic() - started
                    pseudo = int(min(90.0, 90.0 * (1.0 - math.exp(-elapsed / k))))
                    overall = overall_start + int((overall_end - overall_start) * (pseudo / 100.0))
                    try:
                        await NotificationService.update(
                            db, notif_id,
                            progress=overall,
                            sub_progress=pseudo,
                            sub_label_key=(
                                "backup.sub.uploading_gdrive"
                                if type_name == "google_drive"
                                else "backup.sub.uploading"
                            ),
                            sub_label_params={"name": name, "type": type_name},
                            sub_eta_seconds=int(max(1.0, k * 2.0 - elapsed)),
                            task_index=first_task_index + index,
                            task_total=task_total,
                        )
                    except Exception:  # noqa: BLE001
                        pass
                    try:
                        await asyncio.wait_for(cancel_event.wait(), timeout=1.5)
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
            done_key = (
                "backup.notif.uploaded_gdrive"
                if type_name == "google_drive"
                else "backup.notif.uploaded"
            )
            await NotificationService.update(
                db, notif_id,
                progress=overall_end,
                message=_i18n(
                    done_key, name=name, type=type_name,
                    location=result.get("location") or "ok",
                ),
                sub_progress=100,
                sub_label_key=(
                    "backup.sub.uploaded_gdrive"
                    if type_name == "google_drive"
                    else "backup.sub.uploaded"
                ),
                sub_label_params={"name": name, "type": type_name},
                sub_eta_seconds=0,
                task_index=first_task_index + index,
                task_total=task_total,
            )
        else:
            user_msg = _humanize_upload_error(type_name, result.get("detail") or "")
            await NotificationService.update(
                db, notif_id,
                progress=overall_end,
                message=_i18n(
                    "backup.notif.upload_failed", name=name, type=type_name, detail=user_msg,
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
                name, type_name, _strip_secrets_from_detail(result.get("detail")),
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
    client_secret = creds.get("client_secret")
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
    process = await asyncio.create_subprocess_shell(command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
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
    task_index: int = 3,
    task_total: int = 9,
) -> dict[str, str]:
    """
    アーカイブ作成 + 検証 (md5/sha256, 整合性) のリトライループ。

    不具合②: アーカイブ作成と検証それぞれで内部進捗を通知センターに送る。
              全体進捗 (notification.progress) のマッピングは下記:
                - archive: 25..55  (リトライ毎に 25,35,45 と base がずれる)
                - verify : 55..70  (同上)
    """
    attempts = max(1, retry_limit + 1)
    error = "verification-failed"
    for index in range(attempts):
        raise_if_cancelled(notif_id)

        # archive フェーズ: 25 + index*10 を base、span=10 でマップ。
        # (リトライ時に base が後ろにずれるため、UI 上で「やり直し」が分かる)
        archive_base = 25 + index * 10
        archive_span = 10  # 25..35, 35..45, 45..55
        await NotificationService.update(
            db, notif_id, progress=archive_base,
            message=_i18n("backup.notif.archiving", index=index + 1, total=attempts),
            task_index=task_index, task_total=task_total,
        )
        if os.path.exists(archive_path):
            os.remove(archive_path)

        archive_reporter = _SubReporter(
            db, notif_id,
            base=archive_base, span=archive_span,
            label_key="backup.sub.archiving",
            label_params={"index": index + 1, "total": attempts},
            task_index=task_index, task_total=task_total,
        )
        archive_reporter.start()
        try:
            await asyncio.to_thread(
                create_archive, server_dir, archive_path, fmt, level, items,
                archive_reporter.emit,
            )
        finally:
            await archive_reporter.finish()

        raise_if_cancelled(notif_id)

        # verify フェーズ: 55..65 (固定 10pt 幅)
        verify_base = 55 + index * 5
        verify_span = 10
        await NotificationService.update(
            db, notif_id, progress=verify_base,
            message=_i18n("backup.notif.verifying"),
            task_index=task_index + 1, task_total=task_total,
        )
        try:
            verify_reporter = _SubReporter(
                db, notif_id,
                base=verify_base, span=verify_span,
                label_key="backup.sub.verifying",
                task_index=task_index + 1, task_total=task_total,
            )
            verify_reporter.start()
            try:
                first = await asyncio.to_thread(calculate_hashes, archive_path, verify_reporter.emit)
                second = await asyncio.to_thread(calculate_hashes, archive_path, None)
            finally:
                await verify_reporter.finish()
            if await asyncio.to_thread(verify_archive_integrity, archive_path, fmt) and first == second:
                return first
            error = "checksum mismatch or archive integrity failure"
        except Exception as exc:
            error = str(exc)
    raise ValueError(f"Backup verification failed after retries: {error}")


async def cleanup_old_backups(db, server_id: str, profile) -> None:
    from models import Backup

    result = await db.execute(select(Backup).where(Backup.server_id == server_id, Backup.profile_id == profile.id).order_by(Backup.created_at.desc()))
    backups = result.scalars().all()
    deleting = prune_by_retention(backups, profile.max_keep_count, profile.max_keep_days, profile.max_keep_bytes)
    for backup in deleting:
        try:
            if os.path.exists(backup.path):
                os.remove(backup.path)
            await db.delete(backup)
        except Exception as exc:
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
