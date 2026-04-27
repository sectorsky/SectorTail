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
from services.backup_state import get_lock
from services.minecraft import MinecraftManager
from services.notification_service import NotificationService
from services.storage_service import StorageService

try:
    from zoneinfo import ZoneInfo  # Python 3.9+
except Exception:  # noqa: BLE001
    ZoneInfo = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


# 修正: 全体設定の timezone を DB から読んで、
#       バックアップ履歴・ファイル名のタイムスタンプを TZ ありにするためのヘルパー。
#       デフォルトは Asia/Tokyo (UTC 足し込みは避け、記録は UTC だが名前だけタイムゾーン付与)。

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


async def execute_profile_backup(db, profile, server, notif_id: str) -> bool:
    from models import Backup

    async with get_lock(server.id):
        proc = MinecraftManager.get(server.id)
        record = None
        try:
            await NotificationService.update(db, notif_id, progress=5, message="Running pre-tasks...")
            await execute_tasks(proc, parse_tasks(profile.pre_tasks))
            await NotificationService.update(db, notif_id, progress=15, message="Collecting files...")
            items = await asyncio.to_thread(
                collect_backup_items,
                server.directory,
                parse_json_list(profile.target_include),
                parse_json_list(profile.target_exclude),
            )
            if not items:
                raise ValueError("No files matched the backup target settings.")
            # 修正: 全体設定のタイムゾーンを使ってタイムスタンプを生成し、
            #       バックアップファイル名に反映させる。
            tz_name = await _get_app_timezone(db)
            stamp = _stamp_in_tz(tz_name)
            fmt = profile.format if profile.format in {"zip", "tar.gz", "7z"} else "zip"
            archive_name = f"{profile.name}_{stamp}"
            archive_path = str(resolve_backup_dir(profile, server.id) / f"{archive_name}.{archive_ext(fmt)}")
            level = resolve_level(profile.compression_mode, profile.compression_preset, profile.compression_level)
            checksums = await create_with_verification(db, notif_id, server.directory, archive_path, fmt, level, items, int(profile.retry_limit or 2))
            if profile.encryption_password:
                await NotificationService.update(db, notif_id, progress=72, message="Encrypting backup...")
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
            # 修正: 各保存先について「開始 → 完了 / 失敗」を通知センターで追跡可能にする。
            # 修正: ローカル保存成功をメッセージとして明示してから外部ストレージ転送に進む。
            await NotificationService.update(
                db, notif_id, progress=80,
                message="Local backup saved. Starting external storage uploads...",
            )
            normalized_targets = StorageService.normalize_targets(profile.storage_targets)
            results = await _upload_with_progress_notifications(
                db, notif_id, archive_path, normalized_targets, checksums,
            )
            # 修正: refresh_auth によって access_token が更新されたときは、
            #       その新しい access_token / expires_at / (必要とあれば) refresh_token を
            #       profile.storage_targets に以より上書きして永続化する。
            await _persist_refreshed_tokens(db, profile, normalized_targets)
            record.verification_log = json.dumps({"local": "md5+sha256 verified", "storage": results})
            await db.commit()
            await NotificationService.update(db, notif_id, progress=90, message="Running post-tasks...")
            await execute_tasks(proc, parse_tasks(profile.post_tasks))
            await NotificationService.update(db, notif_id, progress=95, message="Cleaning up old backups...")
            await cleanup_old_backups(db, server.id, profile)
            # 修正: 外部ストレージ転送の一部/全体失敗をステータスに反映。
            failed_targets = [r for r in results if not r.get("success")]
            if results and len(failed_targets) == len(results):
                # ローカル保存は成功しているので success 扱いだが、メッセージで警告を出す。
                detail = "; ".join(
                    f"{r.get('name')}({r.get('storage_type')}): "
                    f"{_humanize_upload_error(r.get('storage_type', ''), r.get('detail') or '')}"
                    for r in failed_targets
                )
                await NotificationService.update(
                    db, notif_id, progress=100, status="success",
                    message=f"Backup completed locally. External storage upload failed: {detail}",
                )
            elif failed_targets:
                detail = "; ".join(
                    f"{r.get('name')}({r.get('storage_type')}): "
                    f"{_humanize_upload_error(r.get('storage_type', ''), r.get('detail') or '')}"
                    for r in failed_targets
                )
                await NotificationService.update(
                    db, notif_id, progress=100, status="success",
                    message=f"Backup completed (some external uploads failed: {detail}).",
                )
            else:
                await NotificationService.update(
                    db, notif_id, progress=100, status="success",
                    message=f"Backup completed. MD5={checksums['md5']} SHA256={checksums['sha256']}",
                )
            return True
        except Exception as exc:
            logger.error("Profile backup failed: %s", exc, exc_info=True)
            if record:
                record.status = "failed"
                record.checksum_verified = False
                record.verification_log = json.dumps({"error": str(exc)})
                await db.commit()
            await NotificationService.update(db, notif_id, status="failed", message=str(exc))
            return False


async def _upload_with_progress_notifications(
    db, notif_id: str, archive_path: str, targets: list[dict], checksums: dict,
) -> list[dict]:
    """
    修正: 外部ストレージ転送を逆シリアルで実行し、途中の進捗・成否を通知するラッパー。
    「ターゲット名 / 種別 / 開始 / 完了 / 失敗」を逐一 NotificationService.update で
    progress / message に反映させる。UI の通知センターから追跡できるようにする。

    追加修正 (今回):
      - access_token が無くても refresh_token を使って事前リフレッシュを試みる。
      - 失敗時のメッセージをユーザー向けにフレンドリーな表現に取り込む
        (「OAuth access_token is not set」のような内部表現だけを UI に出さない)。
        なお詳細デバッグ情報は logger に残す (シークレットは出さない)。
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
    span = 8  # 82-90 % の間で外部アップロード進捗を割り当てる
    for index, target in enumerate(enabled):
        type_name = target.get("storage_type", "")
        name = target.get("name") or type_name
        await NotificationService.update(
            db, notif_id,
            progress=base_progress + int((index / total) * span),
            message=f"Uploading to {name} ({type_name})...",
        )
        # 修正: OAuth 型で access_token が未セットだが refresh_token と client 情報が
        #       ある場合は、アップロード前にリフレッシュを試みる。
        await _ensure_oauth_token(target)

        result = await StorageService.single_upload(archive_path, target, checksums)
        results.append(result)
        if result.get("success"):
            await NotificationService.update(
                db, notif_id,
                progress=base_progress + int(((index + 1) / total) * span),
                message=f"Uploaded to {name} ({type_name}): {result.get('location') or 'ok'}",
            )
        else:
            # silent fail にしない — ユーザー向けにフレンドリーなメッセージを出す。
            user_msg = _humanize_upload_error(type_name, result.get("detail") or "")
            await NotificationService.update(
                db, notif_id,
                progress=base_progress + int(((index + 1) / total) * span),
                message=f"Upload failed: {name} ({type_name}): {user_msg}",
            )
            # 詳細はログにのみ (シークレットは出さない)
            logger.warning(
                "backup upload failed for target=%s type=%s detail=%s",
                name, type_name, _strip_secrets_from_detail(result.get("detail")),
            )
    return results


async def _ensure_oauth_token(target: dict) -> None:
    """
    修正 (今回): 実行時に access_token が空でも、refresh_token があれば
    事前にリフレッシュして access_token を設定する。
    target['credentials'] (dict) を in-place で更新し、adapter が使えるようにする。
    ログにシークレットは出さない。
    """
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
            # 修正: Google は refresh レスポンスで refresh_token を返さないことがあるため、
            #       返ってきたときだけ上書きする。
            if payload.get("refresh_token"):
                creds["refresh_token"] = payload["refresh_token"]
    except Exception as exc:  # noqa: BLE001
        logger.warning("oauth refresh failed for %s: %s", storage_type, exc)


def _token_near_expiry(creds: dict) -> bool:
    """expires_at が 60 秒以内に期限切れになるかを判定。未設定の場合は False。"""
    try:
        exp = int(creds.get("expires_at") or 0)
        if not exp:
            return False
        import time as _t
        return exp - int(_t.time()) < 60
    except Exception:  # noqa: BLE001
        return False


def _humanize_upload_error(storage_type: str, detail: str) -> str:
    """エラー詳細を UI 向けにフレンドリーな表現に変換。シークレットを含まない。"""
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
    """ログ出力用に、トークンと規格の一致しそうな部分をマスクする。"""
    s = str(detail or "")
    # Bearer xxxx パターンをマスク
    import re
    s = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1***", s)
    s = re.sub(r"(access_token\"?\s*:\s*\"?)[^,\"\s}]+", r"\1***", s)
    s = re.sub(r"(refresh_token\"?\s*:\s*\"?)[^,\"\s}]+", r"\1***", s)
    s = re.sub(r"(client_secret\"?\s*:\s*\"?)[^,\"\s}]+", r"\1***", s)
    return s[:500]


async def _persist_refreshed_tokens(db, profile, normalized_targets: list[dict]) -> None:
    """
    修正 (今回): refresh_auth() によって in-place で更新された access_token /
    expires_at / refresh_token を profile.storage_targets に以より上書きして DB に保存する。
    refresh_token は存在するときだけ上書き (Google は返さないことがある)。
    """
    refreshed = [t for t in normalized_targets if t.pop("_token_refreshed", False)]
    if not refreshed:
        return
    try:
        # 現在 DB に保存されている storage_targets をパースし、
        # refreshed[].id と一致するターゲットの credentials_json を再暗号化して上書き。
        items = json.loads(profile.storage_targets or "[]")
        if not isinstance(items, list):
            return
        from services.storage_service import StorageService as _SS
        # normalize して dict 化 (復号済) → 上書き → to_storage_json で再暗号化。
        existing_norm = _SS.normalize_targets(profile.storage_targets)
        by_id = {str(t.get("id")): t for t in existing_norm if t.get("id")}
        for refreshed_target in refreshed:
            tid = str(refreshed_target.get("id") or "")
            if not tid or tid not in by_id:
                continue
            new_creds = dict(refreshed_target.get("credentials") or {})
            old_creds = dict(by_id[tid].get("credentials") or {})
            # 修正: Google Drive で refresh response に refresh_token が無い場合は
            #       既存の refresh_token を消さない。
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
        await NotificationService.update(db, notif_id, progress=25 + index * 10, message=f"Creating archive... ({index + 1}/{attempts})")
        if os.path.exists(archive_path):
            os.remove(archive_path)
        await asyncio.to_thread(create_archive, server_dir, archive_path, fmt, level, items)
        await NotificationService.update(db, notif_id, progress=55 + index * 10, message="Verifying MD5 / SHA256...")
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
