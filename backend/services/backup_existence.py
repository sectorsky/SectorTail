# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Backup archive existence verification helpers checking local and remote destination files.
JA: ローカルおよびリモート保存先ファイルを検査するバックアップアーカイブ存在確認ヘルパー。
"""

from __future__ import annotations

import asyncio
import logging
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from services.path_safety import UnsafePathError, validate_local_backup_path
from services.storage.base import RemoteRef
from services.storage.remote import (
    FtpsStorageAdapter,
    FtpStorageAdapter,
    SftpStorageAdapter,
    SmbStorageAdapter,
    _ensure_safe_ftp_arg,
    ftp_file_size,
)

logger = logging.getLogger(__name__)

# 1 件あたりのチェックは UI ブロックを避けるため短時間に。
DEFAULT_TIMEOUT_S = 6.0


@dataclass
class ExistenceResult:
    available: Optional[bool]  # True / False / None (= 未判定)
    reason: Optional[str] = None  # "missing" | "unauthorized" | "network_error" | "unsupported"
    size_bytes: Optional[int] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "available": self.available,
            "reason": self.reason,
            "size_bytes": self.size_bytes,
        }


async def check_source_existence(
    source: dict[str, Any],
    *,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> ExistenceResult:
    """
    EN: Check physical existence of backup archive for given local or remote storage source.
    JA: ローカルまたは外部ストレージ先に対してバックアップアーカイブの物理的実在を確認する。
    """
    if not isinstance(source, dict):
        return ExistenceResult(None, "unsupported")

    kind = source.get("kind") or "local"

    try:
        return await asyncio.wait_for(
            _dispatch_check(kind, source),
            timeout=timeout_s,
        )
    except asyncio.TimeoutError:
        return ExistenceResult(None, "network_error")
    except Exception as exc:  # noqa: BLE001
        logger.warning("existence check failed: %s", exc)
        return ExistenceResult(None, "network_error")


async def check_sources_existence(
    sources: list[dict[str, Any]],
    *,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> list[ExistenceResult]:
    """
    EN: Check existence across multiple backup sources concurrently with individual timeouts.
    JA: 個別タイムアウトを設けて複数ストレージ先のバックアップ実在確認を並列実行する。
    """
    if not sources:
        return []
    tasks = [check_source_existence(s, timeout_s=timeout_s) for s in sources]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    out: list[ExistenceResult] = []
    for r in results:
        if isinstance(r, ExistenceResult):
            out.append(r)
        else:
            out.append(ExistenceResult(None, "network_error"))
    return out


async def _dispatch_check(kind: str, source: dict[str, Any]) -> ExistenceResult:
    if kind == "local":
        return await _check_local(source)

    # destination 系は storage_type で分岐
    storage_type = source.get("storage_type")
    remote_path = source.get("remote_path") or _join_remote(
        source.get("remote_root", ""), source.get("remote_filename", "")
    )
    # ------------------------------------------------------------------
    # EN: Resolve destination credentials from internal or public sources.
    # JA: 内部用 (_destination) および公開用 (destination) の双方を尊重し、
    #     外部ストレージ (OAuth/S3/FTP/SFTP/SMB) の認証情報を安全に解決する。
    # ------------------------------------------------------------------
    destination = (
        source.get("_destination")
        or source.get("destination")
        or {
            "storage_type": storage_type,
            "credentials": source.get("credentials") or {},
            "remote_path": source.get("remote_root", "") or source.get("remote_path", ""),
        }
    )

    # destination.credentials がフロントから来ない経路では、
    # 呼び出し元 (backup_service) で profile.storage_targets から復号済 credentials を
    # 詰めてもらう必要がある。詰まっていない場合は unauthorized 扱い。
    creds = destination.get("credentials") or source.get("credentials") or {}
    if storage_type in {"google_drive", "onedrive", "dropbox"} and not creds.get("access_token"):
        return ExistenceResult(None, "unauthorized")

    if storage_type == "local":
        return await _check_local({"remote_path": remote_path or destination.get("remote_path", "")})
    if storage_type == "s3":
        return await _check_s3(creds, remote_path)
    if storage_type == "google_drive":
        return await _check_google_drive(creds, source.get("remote_file_id") or remote_path)
    if storage_type == "onedrive":
        return await _check_onedrive(
            creds,
            source.get("remote_file_id") or remote_path,
            remote_root=str(source.get("remote_root") or ""),
            remote_filename=str(source.get("remote_filename") or ""),
        )
    if storage_type == "dropbox":
        return await _check_dropbox(creds, remote_path)
    if storage_type in ("ftp", "ftps"):
        if file_id := str(source.get("remote_file_id") or ""):
            configured = FtpStorageAdapter({"credentials": {}, "remote_path": source.get("remote_root") or ""})
            remote_path = configured.path_of(RemoteRef(file_id, ""))
        return await _check_ftp(creds, remote_path, tls=storage_type == "ftps")
    if storage_type == "sftp":
        return await _check_sftp(creds, remote_path)
    if storage_type in ("smb", "cifs"):
        return await _check_smb(creds, remote_path)
    if storage_type == "webdav":
        from services.storage.webdav import webdav_check_exists

        exists, reason, size_bytes = await webdav_check_exists(creds, remote_path)
        return ExistenceResult(exists, reason, size_bytes)
    return ExistenceResult(None, "unsupported")


def _join_remote(root: str, name: str) -> str:
    root = (root or "").rstrip("/\\")
    name = (name or "").lstrip("/\\")
    if not root:
        return name
    if not name:
        return root
    return f"{root}/{name}"


# ---------------------------------------------------------------------------
# Local
# ---------------------------------------------------------------------------
async def _check_local(source: dict[str, Any]) -> ExistenceResult:
    path = str(source.get("remote_path") or source.get("path") or "").strip()
    if not path or Path(path).is_symlink():
        return ExistenceResult(False, "missing")
    try:
        resolved = validate_local_backup_path(path)
    except UnsafePathError:
        return ExistenceResult(False, "missing")
    try:
        is_file = resolved.exists() and resolved.is_file() and not resolved.is_symlink()
    except (OSError, ValueError):
        return ExistenceResult(None, "network_error")
    if is_file:
        try:
            size = resolved.stat().st_size
        except OSError:
            size = None
        return ExistenceResult(True, None, size)
    return ExistenceResult(False, "missing")


# ---------------------------------------------------------------------------
# S3
# ---------------------------------------------------------------------------
async def _check_s3(creds: dict[str, Any], key: str) -> ExistenceResult:
    if not key:
        return ExistenceResult(None, "unsupported")
    bucket = creds.get("bucket")
    if not bucket:
        return ExistenceResult(None, "unauthorized")

    def _run() -> ExistenceResult:
        try:
            from botocore.exceptions import ClientError  # type: ignore

            from services.storage.cloud import build_s3_client
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "unsupported")
        try:
            client = build_s3_client(creds)
            head = client.head_object(Bucket=bucket, Key=key.lstrip("/"))
            return ExistenceResult(True, None, int(head.get("ContentLength") or 0))
        except ValueError:
            return ExistenceResult(None, "unauthorized")
        except ClientError as exc:  # type: ignore
            code = (exc.response or {}).get("Error", {}).get("Code", "")
            if str(code) in {"404", "NoSuchKey", "NotFound"}:
                return ExistenceResult(False, "missing")
            if str(code) in {"403", "Forbidden", "AccessDenied"}:
                return ExistenceResult(None, "unauthorized")
            return ExistenceResult(None, "network_error")
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")

    return await asyncio.to_thread(_run)


# ---------------------------------------------------------------------------
# Google Drive
# ---------------------------------------------------------------------------
async def _check_google_drive(creds: dict[str, Any], file_id_or_path: str) -> ExistenceResult:
    """
    file_id_or_path:
      - Drive ID (Base64-url セーフ ASCII) であれば file metadata を引いて確認。
      - そうでない (= フォルダ ID + ファイル名 など) 場合は親フォルダ配下を name で検索。
    """
    try:
        import httpx  # type: ignore
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "unsupported")

    token = creds.get("access_token")
    if not token:
        return ExistenceResult(None, "unauthorized")
    if not file_id_or_path:
        return ExistenceResult(None, "unsupported")

    # bare file id 判定 (Drive 形式)
    bare = file_id_or_path.strip().strip("/").rsplit("/", 1)
    parent_id: Optional[str] = None
    file_name: Optional[str] = None
    if len(bare) == 1:
        candidate = bare[0]
    else:
        parent_id, file_name = bare[0], bare[1]
        candidate = file_name

    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=10) as client:
        # 1) name 検索 (親が指定されている場合)
        if parent_id and file_name:
            q = f"'{parent_id}' in parents and name = '{file_name.replace(chr(39), chr(92) + chr(39))}' and trashed = false"
            try:
                r = await client.get(
                    "https://www.googleapis.com/drive/v3/files",
                    params={
                        "q": q,
                        "fields": "files(id,size,name)",
                        "pageSize": 1,
                        "supportsAllDrives": "true",
                        "includeItemsFromAllDrives": "true",
                    },
                    headers=headers,
                )
            except Exception:  # noqa: BLE001
                return ExistenceResult(None, "network_error")
            if r.status_code in (401, 403):
                return ExistenceResult(None, "unauthorized")
            if not r.is_success:
                return ExistenceResult(None, "network_error")
            files = (r.json() or {}).get("files") or []
            if files:
                size = int(files[0].get("size") or 0)
                return ExistenceResult(True, None, size)
            return ExistenceResult(False, "missing")
        # 2) bare id を直接 GET
        try:
            r = await client.get(
                f"https://www.googleapis.com/drive/v3/files/{candidate}",
                params={"fields": "id,size,trashed", "supportsAllDrives": "true"},
                headers=headers,
            )
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")
        if r.status_code == 404:
            return ExistenceResult(False, "missing")
        if r.status_code in (401, 403):
            return ExistenceResult(None, "unauthorized")
        if not r.is_success:
            return ExistenceResult(None, "network_error")
        data = r.json() or {}
        if data.get("trashed"):
            return ExistenceResult(False, "missing")
        return ExistenceResult(True, None, int(data.get("size") or 0))


# ---------------------------------------------------------------------------
# OneDrive
# ---------------------------------------------------------------------------
async def _check_onedrive(
    creds: dict[str, Any],
    item_id_or_path: str,
    *,
    remote_root: str = "",
    remote_filename: str = "",
) -> ExistenceResult:
    try:
        import httpx  # type: ignore
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "unsupported")
    token = creds.get("access_token")
    if not token:
        return ExistenceResult(None, "unauthorized")
    if not item_id_or_path:
        return ExistenceResult(None, "unsupported")

    headers = {"Authorization": f"Bearer {token}"}
    if "/" in item_id_or_path:
        if remote_root and "/" not in remote_root and remote_filename:
            url = f"https://graph.microsoft.com/v1.0/me/drive/items/{remote_root}:/{remote_filename}"
        else:
            url = f"https://graph.microsoft.com/v1.0/me/drive/root:/{item_id_or_path.lstrip('/')}"
    else:
        url = f"https://graph.microsoft.com/v1.0/me/drive/items/{item_id_or_path}"
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            r = await client.get(url, headers=headers)
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")
    if r.status_code == 404:
        return ExistenceResult(False, "missing")
    if r.status_code in (401, 403):
        return ExistenceResult(None, "unauthorized")
    if not r.is_success:
        return ExistenceResult(None, "network_error")
    data = r.json() or {}
    if "folder" in data:
        # 期待はファイル。フォルダだったら不存在扱い。
        return ExistenceResult(False, "missing")
    return ExistenceResult(True, None, int(data.get("size") or 0))


# ---------------------------------------------------------------------------
# Dropbox
# ---------------------------------------------------------------------------
async def _check_dropbox(creds: dict[str, Any], path: str) -> ExistenceResult:
    try:
        import httpx  # type: ignore
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "unsupported")
    token = creds.get("access_token")
    if not token:
        return ExistenceResult(None, "unauthorized")
    if not path:
        return ExistenceResult(None, "unsupported")
    dbx_path = path if (path.startswith("/") or path.startswith("id:")) else "/" + path.lstrip("/")
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            r = await client.post(
                "https://api.dropboxapi.com/2/files/get_metadata",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                json={"path": dbx_path, "include_deleted": False},
            )
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")
    if r.status_code in (401, 403):
        return ExistenceResult(None, "unauthorized")
    if r.status_code == 409:
        # path/not_found 系
        try:
            payload = r.json() or {}
            err = (payload.get("error") or {}).get(".tag", "")
            if err in ("path", "not_found"):
                return ExistenceResult(False, "missing")
            # path.not_found の階層
            inner = payload.get("error", {}).get("path", {}).get(".tag")
            if inner in ("not_found",):
                return ExistenceResult(False, "missing")
        except Exception:  # noqa: BLE001
            pass
        return ExistenceResult(False, "missing")
    if not r.is_success:
        return ExistenceResult(None, "network_error")
    data = r.json() or {}
    tag = data.get(".tag")
    if tag == "deleted":
        return ExistenceResult(False, "missing")
    if tag == "folder":
        return ExistenceResult(False, "missing")
    return ExistenceResult(True, None, int(data.get("size") or 0))


# ---------------------------------------------------------------------------
# FTP / FTPS
# ---------------------------------------------------------------------------
async def _check_ftp(
    creds: dict[str, Any],
    remote_path: str,
    *,
    tls: bool,
) -> ExistenceResult:
    if not remote_path:
        return ExistenceResult(None, "unsupported")
    host = creds.get("host")
    if not host:
        return ExistenceResult(None, "unauthorized")
    try:
        _ensure_safe_ftp_arg(remote_path, "remote_path")
    except ValueError:
        return ExistenceResult(None, "unauthorized")

    adapter_cls = FtpsStorageAdapter if tls else FtpStorageAdapter
    adapter = adapter_cls(
        {"credentials": {**creds, "timeout": int(creds.get("timeout", 8))}, "remote_path": remote_path}
    )

    def _run() -> ExistenceResult:
        try:
            from ftplib import error_perm  # type: ignore
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "unsupported")
        client = None
        try:
            client = adapter.connect()
            path_clean = remote_path
            if path_clean.startswith("/"):
                client.cwd("/")
                path_clean = path_clean.lstrip("/")
            parts = [p for p in path_clean.split("/") if p]
            if not parts:
                return ExistenceResult(False, "missing")
            file_name = parts[-1]
            _ensure_safe_ftp_arg(file_name, "filename")
            for d in parts[:-1]:
                _ensure_safe_ftp_arg(d, "directory")
                try:
                    client.cwd(d)
                except error_perm:
                    return ExistenceResult(False, "missing")
            return ExistenceResult(True, None, ftp_file_size(client, file_name))
        except FileNotFoundError:
            return ExistenceResult(False, "missing")
        except (PermissionError, ValueError):
            return ExistenceResult(None, "unauthorized")
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")
        finally:
            if client is not None:
                try:
                    client.quit()
                except Exception:  # noqa: BLE001
                    try:
                        client.close()
                    except Exception:  # noqa: BLE001
                        pass

    return await asyncio.to_thread(_run)


# ---------------------------------------------------------------------------
# SFTP
# ---------------------------------------------------------------------------
async def _check_sftp(creds: dict[str, Any], remote_path: str) -> ExistenceResult:
    if not remote_path:
        return ExistenceResult(None, "unsupported")
    if "\x00" in str(remote_path):
        return ExistenceResult(None, "unauthorized")
    if not creds.get("host"):
        return ExistenceResult(None, "unauthorized")
    try:
        import asyncssh  # type: ignore
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "unsupported")

    adapter = SftpStorageAdapter({"credentials": {**creds, "timeout": float(creds.get("timeout", 8))}, "remote_path": remote_path})
    try:
        conn = await adapter._connect()
    except (ValueError, asyncssh.PermissionDenied):
        return ExistenceResult(None, "unauthorized")
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "network_error")
    try:
        async with conn:
            sftp = await conn.start_sftp_client()
            try:
                attr = await asyncio.wait_for(sftp.stat(remote_path), timeout=DEFAULT_TIMEOUT_S)
            except (asyncssh.SFTPNoSuchFile, asyncssh.SFTPNoSuchPath):
                return ExistenceResult(False, "missing")
            mode = int(getattr(attr, "permissions", 0) or 0)
            if stat.S_ISDIR(mode):
                return ExistenceResult(False, "missing")
            return ExistenceResult(True, None, int(getattr(attr, "size", 0) or 0))
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "network_error")


# ---------------------------------------------------------------------------
# SMB / CIFS
# ---------------------------------------------------------------------------
async def _check_smb(creds: dict[str, Any], remote_path: str) -> ExistenceResult:
    if not (creds.get("server") and creds.get("share")):
        return ExistenceResult(None, "unauthorized")
    if not remote_path:
        return ExistenceResult(None, "unsupported")

    adapter = SmbStorageAdapter({"credentials": creds, "remote_path": ""})
    try:
        raw_path = (remote_path or "").replace("/", "\\")
        safe_unc = adapter._validate_unc_within_share(raw_path) if raw_path.startswith("\\\\") else adapter._smb_path(raw_path)
    except ValueError:
        return ExistenceResult(None, "unauthorized")

    def _run() -> ExistenceResult:
        try:
            import smbclient  # type: ignore
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "unsupported")
        try:
            adapter._register()
            try:
                st = smbclient.stat(safe_unc)
            except FileNotFoundError:
                return ExistenceResult(False, "missing")
            except PermissionError:
                return ExistenceResult(None, "unauthorized")
            except OSError:
                # EN: A lost connection says nothing about the file, so do not call it deleted.
                # JA: 接続が切れてもファイルの有無は分からないため、「削除済み」とはみなさない。
                return ExistenceResult(None, "network_error")
            if stat.S_ISDIR(st.st_mode):
                return ExistenceResult(False, "missing")
            return ExistenceResult(True, None, int(st.st_size))
        except ValueError:
            return ExistenceResult(None, "unauthorized")
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")

    return await asyncio.to_thread(_run)


__all__ = [
    "ExistenceResult",
    "check_source_existence",
    "check_sources_existence",
]
