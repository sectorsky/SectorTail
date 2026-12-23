# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Backup restoration service performing safe archive extraction, port resync, and rollback safety.
JA: 安全なアーカイブ展開、ポート再同期、およびロールバック保護を行うバックアップ復元サービス。
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Optional

from core.config import settings

from services import sevenzip
from services.backup_archiver import calculate_hashes
from services.backup_scope import is_trusted_archive
from services.backup_state import get_lock
from services.minecraft import MinecraftManager
from services.notification_service import NotificationService
from services.path_safety import (
    UnsafePathError,
    ensure_no_symlink_ancestors,
    iter_protected_launch_files,
    resolve_within,
    safe_extract_tar,
    safe_extract_zip,
    validate_local_backup_path,
)
from services.storage.remote import (
    FtpsStorageAdapter,
    FtpStorageAdapter,
    SftpStorageAdapter,
    SmbStorageAdapter,
    _ensure_safe_ftp_arg,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Storage source resolution
# ---------------------------------------------------------------------------


def _result_response(
    success: bool,
    error_key: Optional[str] = None,
    *,
    extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    EN: Format standard restoration operation result response payload.
    JA: 標準的な復元処理結果レスポンスペイロードをフォーマットする。
    """
    payload: dict[str, Any] = {"success": success}
    if error_key:
        payload["error"] = error_key
    if extra:
        payload.update(extra)
    return payload


async def _ensure_local_archive(
    source: dict[str, Any],
    backup_path: str,
    *,
    notif_id: Optional[str] = None,
) -> tuple[str, Optional[str]]:
    """
    EN: Download or resolve local filesystem path for backup archive from storage source.
    JA: ストレージソースからバックアップアーカイブを取得または解決し、ローカルファイルパスを準備する。
    """
    kind = (source or {}).get("kind", "local")
    if kind == "local":
        if not backup_path or Path(backup_path).is_symlink():
            raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
        return str(validate_local_backup_path(backup_path)), None

    if kind != "destination":
        raise ValueError(f"unsupported restore source kind: {kind}")

    destination = source.get("destination") or {}
    remote_path = source.get("remote_path") or destination.get("remote_path") or ""
    if not destination or not destination.get("storage_type"):
        raise ValueError("destination is missing or has no storage_type")

    storage_type = destination.get("storage_type")
    # 一時ディレクトリ: 呼び出し元 (restore_backup / preview_backup) が finally で削除
    tmpdir = tempfile.mkdtemp(prefix="sectortail-restore-src-")
    raw_fname = (
        os.path.basename(str(remote_path or "").replace("\\", "/"))
        or os.path.basename(str(backup_path or "").replace("\\", "/"))
        or "backup.archive"
    )
    if raw_fname in ("", ".", "..") or "\x00" in raw_fname:
        raw_fname = "backup.archive"
    local_path = str(resolve_within(tmpdir, raw_fname))

    if notif_id:
        await NotificationService.update(
            None,
            notif_id,
            progress=8,
            message=(f"i18n:backup.notif.restore_fetching?type={storage_type}&name={raw_fname}"),
        )

    try:
        await _download_from_destination(destination, remote_path, local_path)
    except Exception:  # noqa: BLE001
        # 取得失敗時は temp を片付けてから呼び出し元に投げ返す
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise

    return local_path, tmpdir


async def _download_from_destination(
    destination: dict[str, Any],
    remote_path: str,
    local_path: str,
) -> None:
    """
    EN: Download backup archive file from remote storage destination with progress updates.
    JA: 進捗通知を行いながら外部ストレージ先からバックアップアーカイブファイルをダウンロードする。
    """
    storage_type = destination.get("storage_type")
    if storage_type in {"google_drive", "onedrive", "dropbox"}:
        from services.storage_service import StorageService

        await StorageService.ensure_oauth_credentials(destination, refresh_if_expired=True)
    credentials = destination.get("credentials") or {}  # noqa: F841

    if storage_type == "local":
        src = remote_path or destination.get("remote_path") or ""
        if not src or Path(src).is_symlink():
            raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
        resolved_src = validate_local_backup_path(src)
        dest_root_raw = str(destination.get("remote_path") or "").strip()
        if dest_root_raw and remote_path:
            resolved_root = validate_local_backup_path(dest_root_raw)
            if resolved_root.is_dir() and not resolved_src.is_relative_to(resolved_root):
                raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
        if not resolved_src.is_file():
            raise FileNotFoundError(f"local source not found: {src}")
        await asyncio.to_thread(shutil.copyfile, str(resolved_src), local_path)
        return

    if storage_type == "s3":
        await _download_from_s3(destination, remote_path, local_path)
        return

    if storage_type == "google_drive":
        await _download_from_google_drive(destination, remote_path, local_path)
        return

    if storage_type == "onedrive":
        await _download_from_onedrive(destination, remote_path, local_path)
        return

    if storage_type == "dropbox":
        await _download_from_dropbox(destination, remote_path, local_path)
        return

    if storage_type in ("ftp", "ftps"):
        await _download_from_ftp(destination, remote_path, local_path, tls=storage_type == "ftps")
        return

    if storage_type == "sftp":
        await _download_from_sftp(destination, remote_path, local_path)
        return

    if storage_type in ("smb", "cifs"):
        await _download_from_smb(destination, remote_path, local_path)
        return

    if storage_type == "webdav":
        from services.storage.webdav import webdav_download_file

        await webdav_download_file(destination, remote_path, local_path)
        return

    raise ValueError(f"unsupported storage_type for restore: {storage_type}")


# -- 保存先ごとの DL 関数 (SDK / プロトコルアダプタへの薄いラッパ) --------


async def _download_from_s3(destination: dict[str, Any], key: str, local_path: str) -> None:
    from services.storage.cloud import build_s3_client

    creds = destination.get("credentials") or {}
    bucket = creds.get("bucket")
    if not bucket:
        raise ValueError("S3 destination missing bucket")

    def _run():
        client = build_s3_client(creds)
        client.download_file(bucket, key.lstrip("/"), local_path)

    await asyncio.to_thread(_run)


async def _download_from_google_drive(
    destination: dict[str, Any],
    file_id: str,
    local_path: str,
) -> None:
    import httpx  # type: ignore

    creds = destination.get("credentials") or {}
    token = creds.get("access_token")
    if not token:
        raise ValueError("Google Drive destination missing access_token")
    if not file_id:
        raise ValueError("Google Drive file id is required for restore source")
    resolved_id = file_id.strip()
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=None) as client:
        if "/" in resolved_id:
            parent_id, child_name = resolved_id.strip("/").rsplit("/", 1)
            escaped = child_name.replace("'", "\\'")
            q = f"'{parent_id}' in parents and name = '{escaped}' and trashed = false"
            search_resp = await client.get(
                "https://www.googleapis.com/drive/v3/files",
                params={
                    "q": q,
                    "fields": "files(id)",
                    "pageSize": 1,
                    "supportsAllDrives": "true",
                    "includeItemsFromAllDrives": "true",
                },
                headers=headers,
            )
            search_resp.raise_for_status()
            files = (search_resp.json() or {}).get("files") or []
            if not files:
                raise FileNotFoundError(f"Google Drive file not found: {resolved_id}")
            resolved_id = str(files[0]["id"])
        url = f"https://www.googleapis.com/drive/v3/files/{resolved_id}?alt=media&supportsAllDrives=true"
        async with client.stream("GET", url, headers=headers) as r:
            r.raise_for_status()
            with open(local_path, "wb") as fh:
                async for chunk in r.aiter_bytes(chunk_size=1024 * 1024):
                    if chunk:
                        fh.write(chunk)


async def _download_from_onedrive(
    destination: dict[str, Any],
    item_id: str,
    local_path: str,
) -> None:
    import httpx  # type: ignore

    creds = destination.get("credentials") or {}
    token = creds.get("access_token")
    if not token:
        raise ValueError("OneDrive destination missing access_token")
    if not item_id:
        raise ValueError("OneDrive item id is required for restore source")
    if "/" in item_id:
        remote_root = str(destination.get("remote_path") or "").strip("/")
        parent_part, child_name = item_id.lstrip("/").rsplit("/", 1)
        if remote_root and "/" not in remote_root and parent_part == remote_root:
            url = f"https://graph.microsoft.com/v1.0/me/drive/items/{remote_root}:/{child_name}:/content"
        else:
            url = f"https://graph.microsoft.com/v1.0/me/drive/root:/{item_id.lstrip('/')}:/content"
    else:
        url = f"https://graph.microsoft.com/v1.0/me/drive/items/{item_id}/content"
    async with httpx.AsyncClient(timeout=None, follow_redirects=True) as client:
        async with client.stream("GET", url, headers={"Authorization": f"Bearer {token}"}) as r:
            r.raise_for_status()
            with open(local_path, "wb") as fh:
                async for chunk in r.aiter_bytes(chunk_size=1024 * 1024):
                    if chunk:
                        fh.write(chunk)


async def _download_from_dropbox(
    destination: dict[str, Any],
    path: str,
    local_path: str,
) -> None:
    import json as _json

    import httpx  # type: ignore

    creds = destination.get("credentials") or {}
    token = creds.get("access_token")
    if not token:
        raise ValueError("Dropbox destination missing access_token")
    dbx_path = path if (path.startswith("/") or path.startswith("id:")) else "/" + path.lstrip("/")
    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream(
            "POST",
            "https://content.dropboxapi.com/2/files/download",
            headers={
                "Authorization": f"Bearer {token}",
                "Dropbox-API-Arg": _json.dumps({"path": dbx_path}),
            },
        ) as r:
            r.raise_for_status()
            with open(local_path, "wb") as fh:
                async for chunk in r.aiter_bytes(chunk_size=1024 * 1024):
                    if chunk:
                        fh.write(chunk)


async def _download_from_ftp(
    destination: dict[str, Any],
    remote_path: str,
    local_path: str,
    *,
    tls: bool,
) -> None:
    creds = destination.get("credentials") or {}
    host = str(creds.get("host") or "").strip()
    if not host:
        raise ValueError("FTP destination missing host")
    port = int(creds.get("port", 21))
    _ensure_safe_ftp_arg(remote_path, "remote_path")

    adapter_cls = FtpsStorageAdapter if tls else FtpStorageAdapter
    adapter = adapter_cls({"credentials": {**creds, "host": host, "port": port}, "remote_path": remote_path})

    def _run():
        client = adapter.connect()
        try:
            path_clean = remote_path
            if path_clean.startswith("/"):
                client.cwd("/")
                path_clean = path_clean.lstrip("/")
            parts = [p for p in path_clean.split("/") if p]
            if parts:
                file_name = parts[-1]
                _ensure_safe_ftp_arg(file_name, "filename")
                for d in parts[:-1]:
                    _ensure_safe_ftp_arg(d, "directory")
                    client.cwd(d)
            else:
                file_name = os.path.basename(remote_path)
                _ensure_safe_ftp_arg(file_name, "filename")
            with open(local_path, "wb") as fh:
                client.retrbinary(f"RETR {file_name}", fh.write)
        finally:
            try:
                client.quit()
            except Exception:  # noqa: BLE001
                client.close()

    await asyncio.to_thread(_run)


async def _download_from_sftp(
    destination: dict[str, Any],
    remote_path: str,
    local_path: str,
) -> None:
    creds = destination.get("credentials") or {}
    host = str(creds.get("host") or "").strip()
    if not host:
        raise ValueError("SFTP destination missing host")
    if "\x00" in str(remote_path or ""):
        raise ValueError("Unsafe SFTP path")
    timeout = float(creds.get("timeout", 60))
    adapter = SftpStorageAdapter({"credentials": creds, "remote_path": remote_path})
    conn = await adapter._connect()
    async with conn:
        sftp = await conn.start_sftp_client()
        await asyncio.wait_for(sftp.get(remote_path, local_path), timeout=timeout)


async def _download_from_smb(
    destination: dict[str, Any],
    remote_path: str,
    local_path: str,
) -> None:
    creds = destination.get("credentials") or {}
    server = creds.get("server")
    share = creds.get("share")
    if not (server and share):
        raise ValueError("SMB destination missing server/share")
    adapter = SmbStorageAdapter({"credentials": creds, "remote_path": ""})
    raw_path = (remote_path or "").replace("/", "\\")
    if raw_path.startswith("\\\\"):
        safe_unc = adapter._validate_unc_within_share(raw_path)
    else:
        safe_unc = adapter._smb_path(raw_path)

    def _run():
        import smbclient  # type: ignore

        adapter._register()
        with smbclient.open_file(safe_unc, mode="rb") as src, open(local_path, "wb") as dst:
            while True:
                chunk = src.read(8 * 1024 * 1024)
                if not chunk:
                    break
                dst.write(chunk)

    await asyncio.to_thread(_run)


# ---------------------------------------------------------------------------
# Preview / Restore
# ---------------------------------------------------------------------------


async def _resolve_profile_password_from_db(backup_path: str) -> str:
    """
    EN: Resolve and decrypt the stored encryption password from Backup -> BackupProfile records.
    JA: バックアップ履歴に紐づくプロファイルから暗号化パスワードをデータベース経由で取得・復号する。
    """
    if not backup_path:
        return ""
    try:
        from database import AsyncSessionLocal
        from models import Backup, BackupProfile
        from sqlalchemy import select as _select

        from services.backup_runtime import decrypt_profile_password

        async with AsyncSessionLocal() as db:
            res = await db.execute(_select(Backup).where(Backup.path == backup_path))
            bak = res.scalar_one_or_none()
            if not bak or not bak.profile_id:
                return ""
            prof_res = await db.execute(_select(BackupProfile).where(BackupProfile.id == bak.profile_id))
            prof = prof_res.scalar_one_or_none()
            if not prof:
                return ""
            return decrypt_profile_password(getattr(prof, "encryption_password", "") or "")
    except Exception as exc:  # noqa: BLE001
        logger.debug("profile password lookup skipped for %s: %s", backup_path, exc)
        return ""


async def _maybe_decrypt_for_read(
    local_path: str,
    explicit_password: Optional[str] = None,
    *,
    backup_path_key: Optional[str] = None,
    profile: Any = None,
) -> tuple[str, Optional[str], bool]:
    """
    EN: Detect Fernet encryption on an archive file and decrypt it into a temporary archive path when required.
    JA: アーカイブが Fernet 暗号化されている場合に一時ファイルへ復号し、復号後パスと一時ディレクトリを返す。
    """
    from services.backup_runtime import (
        decrypt_file_to,
        decrypt_profile_password,
        is_fernet_encrypted_file,
    )

    if not is_fernet_encrypted_file(local_path):
        return local_path, None, False

    resolved_pw = (explicit_password or "").strip()
    if not resolved_pw and profile is not None:
        resolved_pw = decrypt_profile_password(getattr(profile, "encryption_password", "") or "")
    if not resolved_pw:
        resolved_pw = await _resolve_profile_password_from_db(backup_path_key or local_path)
    if not resolved_pw:
        raise ValueError("i18n:backup.notif.decryption_password_required")

    dec_tmpdir = tempfile.mkdtemp(prefix="sectortail-dec-")
    base_name = os.path.basename(local_path) or "archive.zip"
    if base_name.lower().endswith(".enc"):
        base_name = base_name[:-4] or "archive.zip"
    dec_path = os.path.join(dec_tmpdir, base_name)
    try:
        await asyncio.to_thread(decrypt_file_to, local_path, dec_path, resolved_pw)
    except Exception:
        shutil.rmtree(dec_tmpdir, ignore_errors=True)
        raise
    return dec_path, dec_tmpdir, True


async def preview_backup(
    backup_path: str,
    *,
    source: Optional[dict[str, Any]] = None,
    decryption_password: Optional[str] = None,
    profile: Any = None,
) -> dict[str, Any]:
    """
    EN: List entries contained in an archive, transparently decrypting Fernet-protected archives.
    JA: バックアップアーカイブ内のエントリ一覧を返す（暗号化済みの場合は一時復号して解析）。
    """
    if not source:
        source = {"kind": "local"}

    cleanup_dir: Optional[str] = None
    dec_dir: Optional[str] = None
    try:
        if source.get("kind") == "local":
            if not backup_path or Path(backup_path).is_symlink():
                raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
            local_path = str(validate_local_backup_path(backup_path))
            if not os.path.exists(local_path):
                return {"items": [], "total_files": 0, "total_dirs": 0, "truncated": False, "is_encrypted": False}
        else:
            local_path, cleanup_dir = await _ensure_local_archive(source, backup_path)

        readable_path, dec_dir, is_encrypted = await _maybe_decrypt_for_read(
            local_path,
            decryption_password,
            backup_path_key=backup_path,
            profile=profile,
        )
        items = await asyncio.to_thread(_list_archive_entries, readable_path)
        total_files = sum(1 for it in items if not it["is_dir"])
        total_dirs = sum(1 for it in items if it["is_dir"])
        return {
            "items": items,
            "total_files": total_files,
            "total_dirs": total_dirs,
            "truncated": False,
            "is_encrypted": is_encrypted,
        }
    finally:
        if dec_dir:
            shutil.rmtree(dec_dir, ignore_errors=True)
        if cleanup_dir:
            shutil.rmtree(cleanup_dir, ignore_errors=True)


def _list_archive_entries(backup_path: str) -> list[dict[str, Any]]:
    if backup_path.endswith(".zip"):
        import zipfile

        with zipfile.ZipFile(backup_path, "r") as archive:
            return [
                {
                    "name": info.filename.replace("\\", "/"),
                    "size": int(info.file_size or 0),
                    "is_dir": info.is_dir(),
                }
                for info in archive.infolist()
            ]
    if backup_path.endswith((".tar.gz", ".tgz")):
        import tarfile

        with tarfile.open(backup_path, "r:gz") as archive:
            return [
                {
                    "name": info.name.replace("\\", "/"),
                    "size": int(info.size or 0),
                    "is_dir": info.isdir(),
                }
                for info in archive.getmembers()
            ]
    if backup_path.endswith(".7z"):
        return [
            {"name": str(item["name"]), "size": int(item["size"]), "is_dir": bool(item["is_dir"])}
            for item in sevenzip.list_entries(backup_path)
        ]
    return []


async def check_server_running(server_id: str) -> dict[str, Any]:
    """
    EN: Check whether Minecraft server is currently running prior to executing restoration.
    JA: 復元処理の実行前に Minecraft サーバーが現在稼働中であるかを検査する。
    """
    proc = MinecraftManager.get(server_id)
    if proc is None:
        return {"running": False, "status": None}
    return {"running": proc.status == "running", "status": proc.status}


def _emit_restore_automation_event(server_id: str, kind: str) -> None:
    """
    EN: Best-effort helper emitting backup restore lifecycle events into the automation state tracker.
    JA: バックアップ復元のライフサイクルイベントをオートメーションステートトラッカーへ記録する補助関数。
    """
    try:
        from services.automation_engine.state_tracker import AutomationStateTracker

        AutomationStateTracker.instance().record_event(server_id, f"backup.{kind}")
    except Exception:  # noqa: BLE001
        pass


async def _create_safety_backup(
    server_id: str,
    server_dir: str,
    notif_id: Optional[str],
) -> Optional[dict[str, Any]]:
    """
    EN: Create a local pre-restore safety zip snapshot without acquiring get_lock (caller already holds lock).
    JA: リストア前のローカル安全バックアップを get_lock を再取得せず直接作成する（デッドロック回避専用）。
    """
    from datetime import datetime, timezone
    from pathlib import Path

    from core.config import settings
    from models import Backup

    from services.backup_archiver import (
        calculate_hashes,
        collect_backup_items,
        create_archive,
    )
    from services.backup_staging import (
        cleanup_staging,
        manifest_items_for_archive,
        stage_items,
    )

    if not server_dir or not os.path.isdir(server_dir):
        return None
    items = await asyncio.to_thread(collect_backup_items, server_dir, [], [])
    if not items:
        return None

    if notif_id:
        await NotificationService.update(
            None,
            notif_id,
            progress=12,
            message="i18n:backup.notif.restore_creating_safety_backup",
        )

    backup_root = Path(settings.BACKUP_DIR) / server_id
    staging_root = backup_root / ".staging"
    backup_root.mkdir(parents=True, exist_ok=True)
    staging_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    archive_name = f"pre_restore_{stamp}"
    archive_path = str(backup_root / f"{archive_name}.zip")
    staging_dir = tempfile.mkdtemp(prefix=f"safety_{stamp}_", dir=str(staging_root))
    try:
        stage_result = await asyncio.to_thread(stage_items, server_dir, items, staging_dir)
        archive_items = manifest_items_for_archive(staging_dir, stage_result.manifest)
        if not archive_items:
            return None
        await asyncio.to_thread(create_archive, staging_dir, archive_path, "zip", 5, archive_items)
        checksums = await asyncio.to_thread(calculate_hashes, archive_path)
        size_bytes = os.path.getsize(archive_path)

        from database import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            record = Backup(
                server_id=server_id,
                profile_id=None,
                profile_name="pre_restore",
                name=archive_name,
                path=archive_path,
                format="zip",
                size_bytes=size_bytes,
                status="done",
                checksum_md5=checksums.get("md5", ""),
                checksum_sha256=checksums.get("sha256", ""),
                checksum_verified=True,
                is_encrypted=False,
                verification_log=json.dumps({"pre_restore_safety": True}),
            )
            db.add(record)
            await db.commit()
        return {"name": archive_name, "path": archive_path, "size_bytes": size_bytes}
    finally:
        cleanup_staging(staging_dir)


async def _is_untrusted_for_launch_files(server_id: str, archive_path: str) -> bool:
    """
    EN: Decide whether launch files in this archive must be ignored because SectorTail did not create it.
    JA: SectorTail の作成物ではないため、アーカイブ内の起動ファイルを無視すべきかを判定する。
    """
    from database import AsyncSessionLocal

    try:
        hashes = await asyncio.to_thread(calculate_hashes, archive_path)
        async with AsyncSessionLocal() as db:
            return not await is_trusted_archive(db, server_id, hashes.get("sha256", ""))
    except Exception as exc:  # noqa: BLE001
        # EN: Fail closed: without a confirmed match the launch files stay as they are.
        # JA: 一致を確認できない場合は安全側に倒し、起動ファイルを現状のまま維持する。
        logger.warning("Archive origin check failed for server=%s: %s", server_id, str(exc))
        return True


def _remove_except_launch_files(path: str) -> None:
    """
    EN: Delete a restore target while leaving protected launch files and their parent directories in place.
    JA: 保護対象の起動ファイルとその親ディレクトリを残したまま、復元対象を削除する。
    """
    kept = set(iter_protected_launch_files(path))
    if not kept:
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.exists(path):
            os.remove(path)
        return
    for current, dirs, files in os.walk(path, topdown=False, followlinks=False):
        for name in files:
            entry = Path(current) / name
            if entry not in kept:
                entry.unlink()
        for name in dirs:
            entry = Path(current) / name
            if entry.is_symlink():
                entry.unlink()
            elif not any(entry.iterdir()):
                entry.rmdir()


def _carry_over_launch_files(previous_dir: str, server_dir: str) -> None:
    """
    EN: Copy the current launch files into a fully replaced server directory.
    JA: 完全置換したサーバーディレクトリへ、現在の起動ファイルを引き継ぐ。
    """
    for source in iter_protected_launch_files(previous_dir):
        destination = resolve_within(server_dir, source.relative_to(previous_dir).as_posix())
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination, follow_symlinks=False)


async def restore_backup(
    server_id: str,
    server_dir: str,
    backup_path: str,
    notif_id: str,
    options: dict,
) -> dict[str, Any]:
    """
    EN: Execute backup restoration workflow with archive extraction, port resync, and safe rollbacks.
    JA: アーカイブ展開、ポート再同期、およびロールバック保護を伴うバックアップ復元処理を実行する。
    """
    _emit_restore_automation_event(server_id, "restore_started")
    lock = get_lock(server_id)
    async with lock:
        source = options.get("source") or {"kind": "local"}

        # ===========================================================
        # ④ サーバー稼働状態の確認 + 停止確認フロー
        # ===========================================================
        proc = MinecraftManager.get(server_id)
        is_running = bool(proc and proc.status == "running")
        auto_stop = bool(options.get("auto_stop"))
        confirm_stop = bool(options.get("confirm_stop"))
        force = bool(options.get("force"))

        if is_running:
            if force:
                # 強制続行: 停止せず、そのまま展開する。
                await NotificationService.update(
                    None,
                    notif_id,
                    progress=4,
                    message="i18n:backup.notif.restore_force_continue",
                )
            elif auto_stop:
                if not confirm_stop:
                    # UI に「停止していいか確認してください」を返し、ジョブ自体は失敗とする。
                    # status=needs_confirmation という独自シグナルを返し、
                    # 上位 (router) が 409 で UI に確認を求める。
                    await NotificationService.update(
                        None,
                        notif_id,
                        status="failed",
                        message="i18n:backup.notif.restore_needs_stop_confirmation",
                    )
                    return _result_response(
                        False,
                        "i18n:backup.notif.restore_needs_stop_confirmation",
                        extra={"needs_confirmation": True, "reason": "server_running"},
                    )
                # 確認済み: 停止
                await NotificationService.update(
                    None,
                    notif_id,
                    progress=5,
                    message="i18n:backup.notif.restore_stopping_server",
                )
                try:
                    await proc.stop()
                except Exception as exc:  # noqa: BLE001
                    logger.warning("server stop failed before restore: %s", exc)
                    if not force:
                        await NotificationService.update(
                            None,
                            notif_id,
                            status="failed",
                            message=f"i18n:backup.notif.restore_stop_failed?error={exc}",
                        )
                        return _result_response(
                            False,
                            f"i18n:backup.notif.restore_stop_failed?error={exc}",
                        )
                # 停止後の状態をもう一度確認 (ghost 検知)
                proc_again = MinecraftManager.get(server_id)
                if proc_again and proc_again.status == "running" and not force:
                    await NotificationService.update(
                        None,
                        notif_id,
                        status="failed",
                        message="i18n:backup.notif.restore_stop_failed_unknown",
                    )
                    return _result_response(
                        False,
                        "i18n:backup.notif.restore_stop_failed_unknown",
                    )
            else:
                # auto_stop=False / confirm_stop=False / force=False:
                #   UI に確認 (停止していい?) を求める。
                await NotificationService.update(
                    None,
                    notif_id,
                    status="failed",
                    message="i18n:backup.notif.restore_needs_stop_confirmation",
                )
                return _result_response(
                    False,
                    "i18n:backup.notif.restore_needs_stop_confirmation",
                    extra={"needs_confirmation": True, "reason": "server_running"},
                )

        # ===========================================================
        # アーカイブをローカル一時に確保 (ローカル元ならそのまま使う)
        # ===========================================================
        cleanup_dir: Optional[str] = None
        dec_dir: Optional[str] = None
        try:
            try:
                local_archive_path, cleanup_dir = await _ensure_local_archive(
                    source,
                    backup_path,
                    notif_id=notif_id,
                )
            except Exception as exc:  # noqa: BLE001
                logger.error("restore source fetch failed: %s", exc)
                msg = f"i18n:backup.notif.restore_fetch_failed?error={exc}"
                await NotificationService.update(None, notif_id, status="failed", message=msg)
                return _result_response(False, msg)

            if not os.path.exists(local_archive_path):
                msg = "i18n:backup.notif.restore_file_not_found"
                await NotificationService.update(None, notif_id, status="failed", message=msg)
                return _result_response(False, msg)

            # EN: Judge the archive before decryption because the recorded checksum covers the stored file.
            # JA: 記録済みチェックサムは保存ファイル自体のものなので、復号する前に判定する。
            protect_launch_files = bool(options.get("protect_launch_files"))
            skipped_launch_files: Optional[list[str]] = None
            if protect_launch_files and await _is_untrusted_for_launch_files(server_id, local_archive_path):
                skipped_launch_files = []

            try:
                local_archive_path, dec_dir, _ = await _maybe_decrypt_for_read(
                    local_archive_path,
                    options.get("decryption_password") or options.get("password"),
                    backup_path_key=backup_path,
                    profile=options.get("_profile"),
                )
            except ValueError as dec_exc:
                msg = str(dec_exc)
                _emit_restore_automation_event(server_id, "restore_verify_failed")
                _emit_restore_automation_event(server_id, "restore_failed")
                await NotificationService.update(None, notif_id, status="failed", message=msg)
                return _result_response(False, msg)

            # ===========================================================
            # 展開準備: 復元前セーフティバックアップ & 完全置換モード
            # ===========================================================
            safety_info: Optional[dict[str, Any]] = None
            if bool(options.get("create_safety_backup", False)):
                try:
                    safety_info = await _create_safety_backup(server_id, server_dir, notif_id)
                except Exception as safety_exc:  # noqa: BLE001
                    logger.error("Pre-restore safety backup failed for server=%s: %s", server_id, safety_exc)
                    msg = f"i18n:backup.notif.restore_safety_backup_failed?error={safety_exc}"
                    await NotificationService.update(None, notif_id, status="failed", message=msg)
                    return _result_response(False, msg)

            target_paths = options.get("target_paths", []) or []
            overwrite = bool(options.get("overwrite", True))
            full_restore = len(target_paths) == 0
            temp_dir = server_dir + "_restore_temp"

            try:
                if full_restore and not overwrite:
                    # 完全置換: server_dir を一旦退避 → 新規作成 → 展開
                    if os.path.exists(temp_dir):
                        shutil.rmtree(temp_dir)
                    if os.path.exists(server_dir):
                        shutil.move(server_dir, temp_dir)
                    os.makedirs(server_dir, exist_ok=True)
                elif not full_restore and not overwrite:
                    # 部分復元: 対象パスだけ削除してから展開
                    server_resolved = Path(server_dir).resolve()
                    for rel_path in target_paths:
                        # EN: Restrict partial restore deletion targets strictly within server directory and reject server root.
                        # JA: 部分復元の削除対象パスをサーバーディレクトリ配下に厳格に限定し、ルート自身およびシンボリックリンクを拒否する。
                        target_resolved = resolve_within(server_dir, rel_path)
                        if target_resolved == server_resolved or target_resolved.is_symlink():
                            raise UnsafePathError("Invalid partial restore deletion target")
                        ensure_no_symlink_ancestors(server_resolved, target_resolved)
                        full_path = str(target_resolved)
                        if protect_launch_files:
                            await asyncio.to_thread(_remove_except_launch_files, full_path)
                        elif os.path.isdir(full_path):
                            shutil.rmtree(full_path, ignore_errors=True)
                        elif os.path.exists(full_path):
                            os.remove(full_path)

                # EN: Keep restore execution resilient when auxiliary progress notification persistence is unavailable.
                # JA: 補助的な進捗通知の永続化に失敗しても、サーバー復元処理自体は中断せず継続させる。
                try:
                    await NotificationService.update(
                        None,
                        notif_id,
                        progress=20,
                        message="i18n:backup.notif.restore_extracting",
                    )
                except Exception as notif_exc:  # noqa: BLE001
                    logger.warning("Failed to update restore progress notification: %s", notif_exc)

                await asyncio.to_thread(
                    _extract_archive,
                    local_archive_path,
                    server_dir,
                    target_paths if not full_restore else None,
                    skipped_launch_files,
                )

                if full_restore and not overwrite:
                    if skipped_launch_files is not None and os.path.isdir(temp_dir):
                        await asyncio.to_thread(_carry_over_launch_files, temp_dir, server_dir)
                    shutil.rmtree(temp_dir, ignore_errors=True)
                # server.properties is authoritative for the restored server port.
                try:
                    from database import AsyncSessionLocal
                    from models import MinecraftServer
                    from sqlalchemy import select as _select

                    from services.server_properties import read_server_properties_port

                    async with AsyncSessionLocal() as db:
                        srv_res = await db.execute(_select(MinecraftServer).where(MinecraftServer.id == server_id))
                        server = srv_res.scalar_one_or_none()
                        if server is not None:
                            restored_port = read_server_properties_port(
                                server_dir,
                                getattr(server, "server_type", "") or "java",
                            )
                            if restored_port and int(restored_port) != int(server.port):
                                old_port = server.port
                                server.port = int(restored_port)
                                await db.commit()
                                logger.info("Restored server port synchronized: %s -> %s", old_port, restored_port)
                                # EN: Notify operator if restored server.properties port differs from database value upon resync.
                                # JA: 復元後に server.properties 側のポートと DB 登録値に不一致があった場合、自動同期を通知する。
                                try:
                                    server_label = (getattr(server, "display_name", None) or server.name or "").strip()
                                    await NotificationService.create(
                                        db,
                                        type="backup",
                                        title="i18n:backup.notif_port_resynced_title",
                                        message=(
                                            f"i18n:backup.notif_port_resynced_body"
                                            f"?old_port={old_port}&new_port={restored_port}"
                                        ),
                                        detail=json.dumps(
                                            {
                                                "server_id": str(server.id),
                                                "server_name": server_label,
                                                "old_port": int(old_port),
                                                "new_port": int(restored_port),
                                            },
                                            ensure_ascii=False,
                                        ),
                                        server_id=str(server.id),
                                        status="success",
                                        progress=100,
                                    )
                                except Exception as notif_exc:  # noqa: BLE001
                                    logger.warning("port resync notification failed: %s", notif_exc)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Restored server.properties port sync skipped: %s", exc)
                _emit_restore_automation_event(server_id, "restore_completed")
                extra_out: dict[str, Any] = {"safety_backup_name": safety_info["name"]} if safety_info else {}
                if skipped_launch_files:
                    extra_out["skipped_launch_files"] = len(skipped_launch_files)
                return _result_response(True, extra=extra_out or None)
            except Exception as exc:  # noqa: BLE001
                logger.error("Restore failed: %s", exc)
                _emit_restore_automation_event(server_id, "restore_failed")
                if full_restore and not overwrite and os.path.exists(temp_dir):
                    # 失敗時はロールバック
                    shutil.rmtree(server_dir, ignore_errors=True)
                    shutil.move(temp_dir, server_dir)
                msg = f"i18n:backup.notif.restore_failed?error={exc}"
                return _result_response(False, msg)
        finally:
            if dec_dir:
                shutil.rmtree(dec_dir, ignore_errors=True)
            if cleanup_dir:
                shutil.rmtree(cleanup_dir, ignore_errors=True)


def _extract_archive(
    backup_path: str,
    server_dir: str,
    target_paths: list[str] | None,
    skipped_launch_files: list[str] | None = None,
) -> None:
    """
    EN: Safely extract zip, tar.gz/tgz, or 7z backup archives using strict symlink, traversal, and size guards.
    JA: シンボリックリンク・トラバーサル・展開容量上限を適用してバックアップアーカイブを安全に展開する。
    """
    max_bytes = int(settings.IMPORT_MAX_EXTRACT_BYTES)
    max_entries = int(settings.IMPORT_MAX_ENTRIES)
    max_ratio = int(settings.IMPORT_MAX_COMPRESSION_RATIO)
    if backup_path.endswith(".zip"):
        safe_extract_zip(
            backup_path,
            server_dir,
            max_bytes=max_bytes,
            max_entries=max_entries,
            max_ratio=max_ratio,
            reject_symlinks=True,
            include_prefixes=target_paths,
            skipped_launch_files=skipped_launch_files,
        )
        return
    if backup_path.endswith((".tar.gz", ".tgz")):
        safe_extract_tar(
            backup_path,
            server_dir,
            max_bytes=max_bytes,
            max_entries=max_entries,
            max_ratio=max_ratio,
            include_prefixes=target_paths,
            skipped_launch_files=skipped_launch_files,
        )
        return
    if backup_path.endswith(".7z"):
        sevenzip.extract(backup_path, server_dir, target_paths, skipped_launch_files=skipped_launch_files)
        return
    raise ValueError("Unsupported archive format")
