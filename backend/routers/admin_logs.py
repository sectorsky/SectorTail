"""
EN: Administrator system logs download and inspection router.
JA: 管理者限定システムログダウンロードおよび照会ルーター。

Provides secured endpoints for administrators to query available log files across
subdirectories (app, client, tasks, audit, instances, archives) and safely stream
spooled ZIP archives or individual log files with multi-layered path traversal prevention.
"""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Iterator, Literal, Optional

from core import config as _config_mod
from core.dependencies import AdminUser
from core.logging import get_category_log_path, get_logger
from core.rate_limiter import limiter
from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse

router = APIRouter()
logger = get_logger("app.admin_logs")
audit_logger = get_logger("audit.operations")

_ACTIVE_SUBDIRS: tuple[str, ...] = ("app", "client", "tasks", "audit", "instances", "server")
_RE_ALLOWED_ACTIVE_LOG = re.compile(
    r"^(?:app|client|tasks|audit|instances|server)/[A-Za-z0-9_.-]+\.log(?:\.\d+)?$"
)
_RE_ALLOWED_ARCHIVE_ZIP = re.compile(r"^archive/\d{4}-\d{2}/[A-Za-z0-9_.-]+\.zip$")
_RE_SAFE_LEAF_NAME = re.compile(r"^[A-Za-z0-9_.-]+\.log(?:\.\d+)?$")
_RE_SAFE_ZIP_LEAF_NAME = re.compile(r"^[A-Za-z0-9_.-]+\.zip$")

_SPOOL_MAX_MEMORY_BYTES = 8 * 1024 * 1024  # 8MB 超過時のみ一時ファイルへ退避
_STREAM_CHUNK_BYTES = 64 * 1024  # 64KB チャンク


def _resolve_log_dir() -> Path:
    """
    EN: Resolve normalized absolute Path to the log storage directory from configuration.
    JA: 現在の設定値からログ保存ディレクトリの正規化済み絶対パスを解決する。
    """
    raw_dir = Path(_config_mod.settings.LOG_DIR)
    if not raw_dir.is_absolute():
        raw_dir = (_config_mod._PROJECT_ROOT / raw_dir).resolve()
    return raw_dir.resolve()


def _flush_log_handlers() -> None:
    """
    EN: Flush all root logging handlers to ensure latest lines are written to disk before streaming.
    JA: 取得直前にルートロガー配下の全ハンドラをフラッシュし、最新行を反映させる。
    """
    for handler in list(logging.getLogger().handlers):
        try:
            handler.flush()
        except OSError:
            pass


def resolve_safe_log_path(log_dir: Path, filename: str) -> Path:
    """
    EN: Strictly validate relative log filename and return resolved safe Path within LOG_DIR.
    JA: 相対ログファイルパスを厳格検証し、LOG_DIR 配下の正当な実ファイルパスのみを返す。
    """
    if not isinstance(filename, str) or not filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid log filename",
        )
    if (
        "\x00" in filename
        or "\\" in filename
        or ":" in filename
        or ".." in filename
        or "//" in filename
        or filename.startswith("/")
        or filename.endswith("/")
        or filename != filename.strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Path traversal or invalid characters detected",
        )

    if not (
        _RE_ALLOWED_ACTIVE_LOG.fullmatch(filename)
        or _RE_ALLOWED_ARCHIVE_ZIP.fullmatch(filename)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Disallowed log filename",
        )

    resolved_dir = log_dir.resolve()
    current = resolved_dir
    for part in filename.split("/"):
        current = current / part
        if current.is_symlink():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Symlink log files are not permitted",
            )

    resolved_candidate = current.resolve(strict=False)
    if not resolved_candidate.is_relative_to(resolved_dir):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Path traversal detected",
        )
    if not resolved_candidate.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Log file not found",
        )
    return resolved_candidate


def _collect_safe_log_files(
    log_dir: Path,
    max_files: int = 20,
    *,
    include_archives: bool = False,
) -> list[Path]:
    """
    EN: Collect safe active and archived log files across permitted subdirectories in reverse chronological order.
    JA: LOG_DIR 配下の許可サブディレクトリから正当なログファイルのみを最新順で収集する。
    """
    resolved_dir = log_dir.resolve()
    if not resolved_dir.is_dir():
        return []

    matched: list[tuple[float, str, Path]] = []

    for subdir in _ACTIVE_SUBDIRS:
        sub_path = resolved_dir / subdir
        try:
            if not sub_path.is_dir() or sub_path.is_symlink():
                continue
            entries = list(sub_path.iterdir())
        except OSError:
            continue

        for entry in entries:
            if ".." in entry.name or not _RE_SAFE_LEAF_NAME.fullmatch(entry.name) or entry.is_symlink():
                continue
            try:
                resolved_entry = entry.resolve(strict=True)
                if not resolved_entry.is_relative_to(resolved_dir) or not resolved_entry.is_file():
                    continue
                mtime = resolved_entry.stat().st_mtime
            except OSError:
                continue
            rel = resolved_entry.relative_to(resolved_dir).as_posix()
            matched.append((mtime, rel, resolved_entry))

    if include_archives:
        archive_root = resolved_dir / "archive"
        try:
            month_dirs = list(archive_root.iterdir()) if archive_root.is_dir() and not archive_root.is_symlink() else []
        except OSError:
            month_dirs = []
        for month_dir in month_dirs:
            if not re.fullmatch(r"\d{4}-\d{2}", month_dir.name) or month_dir.is_symlink():
                continue
            try:
                if not month_dir.is_dir():
                    continue
                zip_entries = list(month_dir.iterdir())
            except OSError:
                continue
            for zentry in zip_entries:
                if ".." in zentry.name or not _RE_SAFE_ZIP_LEAF_NAME.fullmatch(zentry.name) or zentry.is_symlink():
                    continue
                try:
                    resolved_zip = zentry.resolve(strict=True)
                    if not resolved_zip.is_relative_to(resolved_dir) or not resolved_zip.is_file():
                        continue
                    mtime = resolved_zip.stat().st_mtime
                except OSError:
                    continue
                rel = resolved_zip.relative_to(resolved_dir).as_posix()
                matched.append((mtime, rel, resolved_zip))

    matched.sort(key=lambda item: (-item[0], item[1]))
    return [path for _, _, path in matched[: max(1, max_files)]]


def _snapshot_raw_file(file_path: Path) -> tempfile.SpooledTemporaryFile[bytes]:
    spool: tempfile.SpooledTemporaryFile[bytes] = tempfile.SpooledTemporaryFile(
        max_size=_SPOOL_MAX_MEMORY_BYTES,
        mode="w+b",
    )
    try:
        with open(file_path, "rb") as src:
            shutil.copyfileobj(src, spool, length=_STREAM_CHUNK_BYTES)
        spool.seek(0)
        return spool
    except Exception:
        spool.close()
        raise


def _build_zip_archive(log_dir: Path, files: list[Path]) -> tempfile.SpooledTemporaryFile[bytes]:
    resolved_root = log_dir.resolve()
    spool: tempfile.SpooledTemporaryFile[bytes] = tempfile.SpooledTemporaryFile(
        max_size=_SPOOL_MAX_MEMORY_BYTES,
        mode="w+b",
    )
    try:
        with zipfile.ZipFile(spool, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for file_path in files:
                try:
                    arcname = file_path.resolve().relative_to(resolved_root).as_posix()
                except ValueError:
                    arcname = file_path.name
                with open(file_path, "rb") as src, zf.open(arcname, mode="w") as dest:
                    shutil.copyfileobj(src, dest, length=_STREAM_CHUNK_BYTES)
        spool.seek(0)
        return spool
    except Exception:
        spool.close()
        raise


def _iter_spool(spool: tempfile.SpooledTemporaryFile[bytes]) -> Iterator[bytes]:
    try:
        while True:
            chunk = spool.read(_STREAM_CHUNK_BYTES)
            if not chunk:
                break
            yield chunk
    finally:
        spool.close()


@router.get("")
@router.get("/", include_in_schema=False)
@limiter.limit("30/minute")
async def list_admin_logs(
    request: Request,
    admin: AdminUser,
):
    """
    EN: Return available active system logs and historical archive files for administrators.
    JA: 管理者向けに取得可能なシステムログおよび過去アーカイブ一覧を返却する。
    """
    _flush_log_handlers()
    log_dir = _resolve_log_dir()
    files = _collect_safe_log_files(log_dir, max_files=100, include_archives=True)
    items = []
    for path in files:
        try:
            st = path.stat()
            rel_name = path.relative_to(log_dir).as_posix()
        except (OSError, ValueError):
            continue
        items.append(
            {
                "filename": rel_name,
                "category": rel_name.split("/", 1)[0],
                "size_bytes": st.st_size,
                "modified_at": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
            }
        )
    return {"files": items}


@router.get("/download")
@router.get("/download/", include_in_schema=False)
@limiter.limit("10/minute")
async def download_admin_logs(
    request: Request,
    admin: AdminUser,
    format: Annotated[Optional[Literal["zip", "raw"]], Query(description="返却形式: zip または raw")] = None,
    filename: Annotated[
        Optional[str],
        Query(description="取得対象の相対ログファイルパス (例: app/api_2026-10-27.log)"),
    ] = None,
    file: Annotated[Optional[str], Query(include_in_schema=False)] = None,
    max_files: Annotated[int, Query(ge=1, le=50, description="ZIP 同梱する直近ログの最大ファイル数")] = 15,
):
    """
    EN: Stream spooled ZIP archive of logs or download a specified individual log file.
    JA: 管理者限定でシステムログ（直近ログ一式 ZIP または指定単一ファイル）を安全にダウンロードする。
    """
    target_name = filename if filename is not None else file
    client_ip = request.client.host if request.client and request.client.host else "-"
    actor_name = getattr(admin, "username", None) or f"user_id:{getattr(admin, 'id', 'admin')}"

    log_dir = _resolve_log_dir()
    _flush_log_handlers()

    serve_existing_zip_directly = False
    if target_name is not None:
        safe_file = resolve_safe_log_path(log_dir, target_name)
        if safe_file.suffix.lower() == ".zip" and format is None:
            serve_existing_zip_directly = True
            effective_format: Literal["zip", "raw"] = "zip"
        else:
            effective_format = format or "raw"
        target_files = [safe_file]
    else:
        effective_format = format or "zip"
        if effective_format == "raw":
            default_app_log = get_category_log_path("app", log_dir=log_dir)
            if default_app_log.is_file() and not default_app_log.is_symlink():
                target_files = [default_app_log.resolve()]
            else:
                candidates = [
                    p
                    for p in _collect_safe_log_files(log_dir, max_files=20)
                    if p.parent.name == "app"
                ]
                if not candidates:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Log file not found",
                    )
                target_files = [candidates[0]]
        else:
            target_files = _collect_safe_log_files(log_dir, max_files=max_files)
            if not target_files:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Log file not found",
                )

    audit_logger.info(
        "[AUDIT] action=admin.logs.download actor=%s target=%s ip=%s format=%s count=%d",
        actor_name,
        target_name or "recent_bundle",
        client_ip,
        effective_format,
        len(target_files),
    )
    _flush_log_handlers()

    common_headers = {
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }

    if serve_existing_zip_directly:
        zip_target = target_files[0]
        spool = await asyncio.to_thread(_snapshot_raw_file, zip_target)
        headers = {
            **common_headers,
            "Content-Disposition": f'attachment; filename="{zip_target.name}"',
        }
        return StreamingResponse(
            _iter_spool(spool),
            media_type="application/zip",
            headers=headers,
        )

    if effective_format == "raw":
        raw_target = target_files[0]
        spool = await asyncio.to_thread(_snapshot_raw_file, raw_target)
        headers = {
            **common_headers,
            "Content-Disposition": f'attachment; filename="{raw_target.name}"',
        }
        return StreamingResponse(
            _iter_spool(spool),
            media_type="text/plain; charset=utf-8",
            headers=headers,
        )

    spool = await asyncio.to_thread(_build_zip_archive, log_dir, target_files)
    ts_str = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    archive_name = f"sectortail-logs-{ts_str}.zip"
    headers = {
        **common_headers,
        "Content-Disposition": f'attachment; filename="{archive_name}"',
    }
    return StreamingResponse(
        _iter_spool(spool),
        media_type="application/zip",
        headers=headers,
    )
