# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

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
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Iterator, Literal, Optional

from core import config as _config_mod
from core.dependencies import AdminUser, DbSession
from core.logging import (
    LOG_LEVEL_MAP,
    DailyCategoryFileHandler,
    get_category_log_path,
    get_logger,
    resolve_log_level,
)
from core.rate_limiter import limiter
from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from models import AppSetting
from pydantic import BaseModel, Field, field_validator
from services import audit_service
from services.admin_log_archive_service import (
    list_archive_log_entries_sync,
    read_archive_entry_tail_sync,
    snapshot_archive_entry_sync,
)
from services.audit_service import AuditAction
from sqlalchemy import select

router = APIRouter()
logger = get_logger("app.admin_logs")
audit_logger = get_logger("audit.operations")

_ACTIVE_SUBDIRS: tuple[str, ...] = ("app", "client", "tasks", "audit", "instances", "server")
_RE_ALLOWED_ACTIVE_LOG = re.compile(r"^(?:app|client|tasks|audit|instances|server)/[A-Za-z0-9_.-]+\.log(?:\.\d+)?$")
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

    if not (_RE_ALLOWED_ACTIVE_LOG.fullmatch(filename) or _RE_ALLOWED_ARCHIVE_ZIP.fullmatch(filename)):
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


class AdminLogSettingsUpdate(BaseModel):
    """
    EN: Validated payload for updating runtime logging level and file retention policies.
    JA: ランタイムログレベルおよびファイル保持ポリシー更新用の検証済みリクエスト。
    """

    log_level: Optional[str] = None
    log_retention_days: Optional[int] = Field(default=None, ge=0, le=3650)
    log_max_bytes: Optional[int] = Field(default=None, ge=0, le=1_073_741_824)

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().upper()
        if cleaned not in LOG_LEVEL_MAP:
            raise ValueError("Unsupported log level")
        return cleaned

    @field_validator("log_max_bytes")
    @classmethod
    def _validate_log_max_bytes(cls, v: Optional[int]) -> Optional[int]:
        if v is None or v == 0:
            return v
        if v < 1024:
            raise ValueError("log_max_bytes must be 0 (unlimited) or at least 1024 bytes")
        return v


def _read_log_tail_sync(target: Path, max_lines: int) -> tuple[list[str], int]:
    """
    EN: Read up to the last max_lines UTF-8 lines and byte size from a verified log file.
    JA: 検証済みログファイルから末尾 max_lines 行の UTF-8 テキストとファイルサイズを読み取る。
    """
    with target.open("r", encoding="utf-8", errors="replace") as handle:
        tail = [line.rstrip("\r\n") for line in deque(handle, maxlen=max_lines)]
    return tail, target.stat().st_size


def _apply_runtime_log_settings(log_level: str, retention_days: int, max_bytes: int) -> None:
    """
    EN: Synchronize in-memory configuration and live root logger handlers with updated settings.
    JA: 更新後のログ設定をメモリ上コンフィグと稼働中ルートハンドラへ即時反映する。
    """
    _config_mod.settings.LOG_LEVEL = log_level
    _config_mod.settings.LOG_RETENTION_DAYS = retention_days
    _config_mod.settings.LOG_MAX_BYTES = max_bytes

    resolved_level = resolve_log_level(log_level)
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG if resolved_level == logging.DEBUG else logging.INFO)

    for handler in root_logger.handlers:
        if isinstance(handler, DailyCategoryFileHandler):
            handler.retention_days = retention_days
            handler.maxBytes = max_bytes
            handler.setLevel(logging.DEBUG if resolved_level == logging.DEBUG else logging.INFO)
        elif isinstance(handler, logging.StreamHandler):
            handler.setLevel(resolved_level)


@router.get("")
@router.get("/", include_in_schema=False)
@limiter.limit("30/minute")
async def list_admin_logs(
    request: Request,
    admin: AdminUser,
    category: Annotated[Optional[str], Query(max_length=64)] = None,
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
        file_category = rel_name.split("/", 1)[0]
        if category and file_category != category:
            continue
        items.append(
            {
                "filename": rel_name,
                "category": file_category,
                "size_bytes": st.st_size,
                "modified_at": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
            }
        )
    return {"files": items}


@router.get("/tail")
@limiter.limit("60/minute")
async def tail_admin_log(
    request: Request,
    admin: AdminUser,
    filename: Annotated[str, Query(min_length=1, max_length=255)],
    lines: Annotated[int, Query(ge=1, le=2000)] = 200,
):
    """
    EN: Return the trailing lines of a single non-archive system log file for live inspection.
    JA: 指定されたシステムログファイル (アーカイブ除く) の末尾行をリアルタイム閲覧用に返却する。
    """
    _flush_log_handlers()
    log_dir = _resolve_log_dir()
    target = resolve_safe_log_path(log_dir, filename)
    if target.suffix.lower() == ".zip":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Archive files must be downloaded rather than previewed inline.",
        )

    tail, size_bytes = await asyncio.to_thread(_read_log_tail_sync, target, lines)
    try:
        rel_name = target.relative_to(log_dir.resolve()).as_posix()
    except ValueError:
        rel_name = target.name
    return {
        "filename": rel_name,
        "lines": tail,
        "line_count": len(tail),
        "size_bytes": size_bytes,
    }


def _resolve_safe_zip_target(filename: str) -> tuple[Path, str]:
    """
    EN: Resolve and verify that the requested filename points to an existing ZIP archive inside LOG_DIR.
    JA: 指定パスが LOG_DIR 配下の正当な既存 .zip アーカイブであることを検証して絶対パスと相対表記を返す。
    """
    log_dir = _resolve_log_dir()
    target = resolve_safe_log_path(log_dir, filename)
    if target.suffix.lower() != ".zip":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Archive inspection requires a .zip file",
        )
    try:
        rel_name = target.relative_to(log_dir.resolve()).as_posix()
    except ValueError:
        rel_name = target.name
    return target, rel_name


@router.get("/archive/entries")
@limiter.limit("60/minute")
async def list_admin_log_archive_entries(
    request: Request,
    admin: AdminUser,
    filename: Annotated[str, Query(min_length=1, max_length=255)],
):
    """
    EN: List readable log file entries inside a monthly compressed ZIP archive for inline inspection.
    JA: 月別 ZIP アーカイブ内に格納された閲覧可能なログエントリ一覧を返す。
    """
    _flush_log_handlers()
    target, rel_name = _resolve_safe_zip_target(filename)
    try:
        entries = await asyncio.to_thread(list_archive_log_entries_sync, target)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None
    return {
        "filename": rel_name,
        "entries": entries,
    }


@router.get("/archive/tail")
@limiter.limit("60/minute")
async def tail_admin_log_archive_entry(
    request: Request,
    admin: AdminUser,
    filename: Annotated[str, Query(min_length=1, max_length=255)],
    entry: Annotated[Optional[str], Query(min_length=1, max_length=255)] = None,
    lines: Annotated[int, Query(ge=1, le=2000)] = 200,
):
    """
    EN: Inspect the trailing lines of a single log entry inside a ZIP archive without disk extraction.
    JA: ZIP アーカイブ内の指定ログエントリ（省略時は先頭エントリ）の末尾行を直接ストリーミング展開して返す。
    """
    _flush_log_handlers()
    target, rel_name = _resolve_safe_zip_target(filename)
    try:
        result = await asyncio.to_thread(read_archive_entry_tail_sync, target, entry, lines)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from None
    return {
        "filename": rel_name,
        **result,
    }


@router.get("/archive/raw")
@limiter.limit("20/minute")
async def download_admin_log_archive_entry(
    request: Request,
    admin: AdminUser,
    filename: Annotated[str, Query(min_length=1, max_length=255)],
    entry: Annotated[str, Query(min_length=1, max_length=255)],
):
    """
    EN: Decompress and download a single safe log entry stored inside a historical ZIP archive.
    JA: 過去ログ ZIP アーカイブ内の単一ログエントリを安全に展開してテキストファイルとしてダウンロード提供する。
    """
    _flush_log_handlers()
    target, rel_name = _resolve_safe_zip_target(filename)
    try:
        spool, leaf_name = await asyncio.to_thread(snapshot_archive_entry_sync, target, entry)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from None

    client_ip = request.client.host if request.client and request.client.host else "-"
    actor_name = getattr(admin, "username", None) or f"user_id:{getattr(admin, 'id', 'admin')}"
    audit_logger.info(
        "[AUDIT] action=admin.logs.download actor=%s target=%s entry=%s ip=%s format=archive_raw count=1",
        actor_name,
        rel_name,
        entry,
        client_ip,
    )
    _flush_log_handlers()
    return StreamingResponse(
        _iter_spool(spool),
        media_type="text/plain; charset=utf-8",
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'attachment; filename="{leaf_name}"',
        },
    )


@router.get("/settings")
@limiter.limit("30/minute")
async def get_admin_log_settings(
    request: Request,
    db: DbSession,
    admin: AdminUser,
):
    """
    EN: Return effective system log level and file rotation/retention policy settings.
    JA: 現在有効なシステムログレベルおよびファイルローテーション・保持期間設定を返却する。
    """
    keys = ("log_level", "log_retention_days", "log_max_bytes")
    rows = (await db.execute(select(AppSetting).where(AppSetting.key.in_(keys)))).scalars().all()
    stored = {row.key: row.value for row in rows}

    level = str(stored.get("log_level") or _config_mod.settings.LOG_LEVEL).strip().upper()
    if level not in LOG_LEVEL_MAP:
        level = _config_mod.settings.LOG_LEVEL
    try:
        retention_days = int(stored["log_retention_days"]) if "log_retention_days" in stored else int(_config_mod.settings.LOG_RETENTION_DAYS)
    except (TypeError, ValueError):
        retention_days = int(_config_mod.settings.LOG_RETENTION_DAYS)
    try:
        max_bytes = int(stored["log_max_bytes"]) if "log_max_bytes" in stored else int(_config_mod.settings.LOG_MAX_BYTES)
    except (TypeError, ValueError):
        max_bytes = int(_config_mod.settings.LOG_MAX_BYTES)

    return {
        "log_level": level,
        "log_retention_days": retention_days,
        "log_max_bytes": max_bytes,
    }


@router.patch("/settings")
@limiter.limit("20/minute")
async def update_admin_log_settings(
    request: Request,
    body: AdminLogSettingsUpdate,
    db: DbSession,
    admin: AdminUser,
):
    """
    EN: Update persisted and active system log level and rotation settings with audit logging.
    JA: システムログレベルおよびローテーション設定を永続化・即時反映し、監査ログへ記録する。
    """
    updates: dict[str, str] = {}
    if body.log_level is not None:
        updates["log_level"] = body.log_level
    if body.log_retention_days is not None:
        updates["log_retention_days"] = str(body.log_retention_days)
    if body.log_max_bytes is not None:
        updates["log_max_bytes"] = str(body.log_max_bytes)

    if updates:
        existing_rows = (
            await db.execute(select(AppSetting).where(AppSetting.key.in_(tuple(updates.keys()))))
        ).scalars().all()
        existing_map = {row.key: row for row in existing_rows}
        for key, value in updates.items():
            row = existing_map.get(key)
            if row is not None:
                row.value = value
            else:
                db.add(AppSetting(key=key, value=value))

    all_keys = ("log_level", "log_retention_days", "log_max_bytes")
    rows = (await db.execute(select(AppSetting).where(AppSetting.key.in_(all_keys)))).scalars().all()
    stored = {row.key: row.value for row in rows}
    stored.update(updates)

    eff_level = str(stored.get("log_level") or _config_mod.settings.LOG_LEVEL).strip().upper()
    if eff_level not in LOG_LEVEL_MAP:
        eff_level = _config_mod.settings.LOG_LEVEL
    try:
        eff_retention = int(stored["log_retention_days"]) if "log_retention_days" in stored else int(_config_mod.settings.LOG_RETENTION_DAYS)
    except (TypeError, ValueError):
        eff_retention = int(_config_mod.settings.LOG_RETENTION_DAYS)
    try:
        eff_max_bytes = int(stored["log_max_bytes"]) if "log_max_bytes" in stored else int(_config_mod.settings.LOG_MAX_BYTES)
    except (TypeError, ValueError):
        eff_max_bytes = int(_config_mod.settings.LOG_MAX_BYTES)

    _apply_runtime_log_settings(eff_level, eff_retention, eff_max_bytes)

    audit_service.record(
        db,
        AuditAction.ADMIN_LOGS_SETTINGS_UPDATE,
        actor=admin,
        target="admin_logs_settings",
        detail={
            "log_level": eff_level,
            "log_retention_days": eff_retention,
            "log_max_bytes": eff_max_bytes,
        },
        request=request,
    )
    await db.commit()

    return {
        "log_level": eff_level,
        "log_retention_days": eff_retention,
        "log_max_bytes": eff_max_bytes,
    }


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
        if safe_file.suffix.lower() == ".zip":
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
                candidates = [p for p in _collect_safe_log_files(log_dir, max_files=20) if p.parent.name == "app"]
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
