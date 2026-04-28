import asyncio
import base64
import hashlib
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select

from core.config import settings
from services.backup_archiver import calculate_hashes, collect_backup_items, create_archive, resolve_level, verify_archive_integrity
from services.backup_state import (
    BackupCancelled,
    clear_cancel_event,
    get_lock,
    raise_if_cancelled,
    register_cancel_event,
)
from services.minecraft import MinecraftManager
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
    from cryptography.fernet import Fernet

    key = base64.urlsafe_b64encode(hashlib.sha256(password.encode()).digest())
    cipher = Fernet(key)
    Path(file_path).write_bytes(cipher.encrypt(Path(file_path).read_bytes()))


def resolve_backup_dir(profile: Any, server_id: str) -> Path:
    base = Path(getattr(profile, "storage_path", "") or Path(settings.BACKUP_DIR) / server_id)
    base.mkdir(parents=True, exist_ok=True)
    return base


# ---------------------------------------------------------------------------
# 修正 (不具合 ⑨): 通知メッセージは i18n キーで返す。
#   フロント (NotificationCenter) は `i18n:` prefix を見て `t(key, params)` に
#   変換する。後方互換のため、参考の英語テキストも併記する。
# ---------------------------------------------------------------------------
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

    修正 (不具合 ⑧): 開始時にキャンセルイベントを登録し、
        各ステップ境界で `raise_if_cancelled` を呼んで協調的中断する。

    修正 (不具合 ⑨): UI 通知メッセージはすべて i18n キーで返し、
        言語環境に依存しない表示を可能にする。
    """
    from models import Backup

    register_cancel_event(notif_id)
    async with get_lock(server.id):
        proc = MinecraftManager.get(server.id)
        record = None
        try:
            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db, notif_id, progress=5,
                message=_i18n("backup.notif.pre_tasks"),
            )
            await execute_tasks(proc, parse_tasks(profile.pre_tasks))

            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db, notif_id, progress=15,
                message=_i18n("backup.notif.collecting"),
            )
            items = await asyncio.to_thread(
                collect_backup_items,
                server.directory,
                parse_json_list(profile.target_include),
                parse_json_list(profile.target_exclude),
            )
            if not items:
                raise ValueError("No files matched the backup target settings.")

            # 修正 (不具合 ③): 全体設定のタイムゾーンを使ってタイムスタンプを生成し、
            #   バックアップファイル名に反映させる。
            tz_name = await _get_app_timezone(db)
            stamp = _stamp_in_tz(tz_name)
            fmt = profile.format if profile.format in {"zip", "tar.gz", "7z"} else "zip"
            archive_name = f"{profile.name}_{stamp}"
            archive_path = str(resolve_backup_dir(profile, server.id) / f"{archive_name}.{archive_ext(fmt)}")
            level = resolve_level(profile.compression_mode, profile.compression_preset, profile.compression_level)

            raise_if_cancelled(notif_id)
            checksums = await create_with_verification(
                db, notif_id, server.directory, archive_path, fmt, level, items, int(profile.retry_limit or 2)
            )

            if profile.encryption_password:
                raise_if_cancelled(notif_id)
                await NotificationService.update(
                    db, notif_id, progress=72,
                    message=_i18n("backup.notif.encrypting"),
                )
                await asyncio.to_thread(encrypt_file, archive_path, profile.encryption_password)
                checksums = await asyncio.to_thread(calculate_hashes, archive_path)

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
            )
            normalized_targets = StorageService.normalize_targets(profile.storage_targets)
            results = await _upload_with_progress_notifications(
                db, notif_id, archive_path, normalized_targets, checksums,
            )
            # refresh_auth で更新された access_token / expires_at / refresh_token を保存。
            await _persist_refreshed_tokens(db, profile, normalized_targets)
            record.verification_log = json.dumps({"local": "md5+sha256 verified", "storage": results})
            await db.commit()

            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db, notif_id, progress=90,
                message=_i18n("backup.notif.post_tasks"),
            )
            await execute_tasks(proc, parse_tasks(profile.post_tasks))
            await NotificationService.update(
                db, notif_id, progress=95,
                message=_i18n("backup.notif.cleanup_old"),
            )
            await cleanup_old_backups(db, server.id, profile)

            # 修正 (SMB/CIFS 実保存バグ):
            #   外部ストレージへのアップロードが 1 つでも失敗した場合、
            #   通知センターでも「失敗」として見えるように status="failed" を付与する。
            #   旧実装は all-failed / partial も含めて status="success" を返していたため、
            #   ユーザーは「SMB へ保存されていない」ことに気づけず、
            #   「正常終了しているように見える」という不具合を起こしていた。
            #   Backup レコードの status は引き続き "done" のまま保ち、ローカル保存は
            #   成功したケースもリスト上で見せるようにして、通知と verification_log に
            #   失敗詳細を入れるという補助チャネルとする。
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
                )
            elif failed_targets:
                detail = "; ".join(
                    f"{r.get('name')}({r.get('storage_type')}): "
                    f"{_humanize_upload_error(r.get('storage_type', ''), r.get('detail') or '')}"
                    for r in failed_targets
                )
                # partial ケースもユーザーが「気づける」よう failed 手換いにする。
                # (ローカル保存は成功しているため Backup レコード自体は残る)
                await NotificationService.update(
                    db, notif_id, progress=100, status="failed",
                    message=_i18n("backup.notif.completed_external_partial", detail=detail),
                )
            else:
                await NotificationService.update(
                    db, notif_id, progress=100, status="success",
                    message=_i18n(
                        "backup.notif.completed_ok",
                        md5=checksums["md5"], sha256=checksums["sha256"],
                    ),
                )
            return True

        except BackupCancelled:
            # 修正 (不具合 ⑧): 協調的キャンセル要求で安全停止。
            logger.info("backup cancelled by user: notif_id=%s", notif_id)
            if record:
                record.status = "cancelled"
                record.checksum_verified = False
                record.verification_log = json.dumps({"cancelled": True})
                await db.commit()
            # 途中生成物の後始末
            try:
                if 'archive_path' in locals() and archive_path and os.path.exists(archive_path):
                    os.remove(archive_path)
            except Exception:  # noqa: BLE001
                pass
            await NotificationService.update(
                db, notif_id, status="cancelled",
                message=_i18n("backup.notif.cancelled"),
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
            )
            return False
        finally:
            clear_cancel_event(notif_id)


async def _upload_with_progress_notifications(
    db, notif_id: str, archive_path: str, targets: list[dict], checksums: dict,
) -> list[dict]:
    """
    外部ストレージ転送をシリアル実行。
    修正 (不具合 ⑧): 各ターゲット境界でキャンセル確認。
    修正 (不具合 ⑨): 通知メッセージは i18n キーで送る。
    """
    if not targets:
        return []
    enabled = [t for t in targets if t.get("is_enabled")]
    enabled.sort(key=lambda item: (int(item.get("priority", 0)), str(item.get("name", ""))))
    if not enabled:
        return []
    total = len(enabled)
    results: list[dict] = []
    base_progress = 82
    span = 8
    for index, target in enumerate(enabled):
        raise_if_cancelled(notif_id)
        type_name = target.get("storage_type", "")
        name = target.get("name") or type_name
        # storage_type 別の進行中メッセージキーを使い分け (Google Drive のときだけ
        # 専用キーで「Google Drive へアップロード中」を表現する)。
        upload_key = (
            "backup.notif.uploading_gdrive"
            if type_name == "google_drive"
            else "backup.notif.uploading"
        )
        await NotificationService.update(
            db, notif_id,
            progress=base_progress + int((index / total) * span),
            message=_i18n(upload_key, name=name, type=type_name),
        )

        await _ensure_oauth_token(target)

        result = await StorageService.single_upload(archive_path, target, checksums)
        results.append(result)
        if result.get("success"):
            done_key = (
                "backup.notif.uploaded_gdrive"
                if type_name == "google_drive"
                else "backup.notif.uploaded"
            )
            await NotificationService.update(
                db, notif_id,
                progress=base_progress + int(((index + 1) / total) * span),
                message=_i18n(
                    done_key, name=name, type=type_name,
                    location=result.get("location") or "ok",
                ),
            )
        else:
            user_msg = _humanize_upload_error(type_name, result.get("detail") or "")
            await NotificationService.update(
                db, notif_id,
                progress=base_progress + int(((index + 1) / total) * span),
                message=_i18n(
                    "backup.notif.upload_failed", name=name, type=type_name, detail=user_msg,
                ),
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


async def create_with_verification(db, notif_id: str, server_dir: str, archive_path: str, fmt: str, level: int, items, retry_limit: int) -> dict[str, str]:
    attempts = max(1, retry_limit + 1)
    error = "verification-failed"
    for index in range(attempts):
        # 修正 (不具合 ⑧): 各リトライ境界でキャンセル確認。
        raise_if_cancelled(notif_id)
        await NotificationService.update(
            db, notif_id, progress=25 + index * 10,
            message=_i18n("backup.notif.archiving", index=index + 1, total=attempts),
        )
        if os.path.exists(archive_path):
            os.remove(archive_path)
        await asyncio.to_thread(create_archive, server_dir, archive_path, fmt, level, items)
        raise_if_cancelled(notif_id)
        await NotificationService.update(
            db, notif_id, progress=55 + index * 10,
            message=_i18n("backup.notif.verifying"),
        )
        try:
            first = await asyncio.to_thread(calculate_hashes, archive_path)
            second = await asyncio.to_thread(calculate_hashes, archive_path)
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
