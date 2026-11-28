# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: System health checks, client error log ingestion, and application updates router.
JA: システムヘルスチェック、クライアントエラーログ集約、およびアプリケーション更新ルーター。

Provides endpoints for client frontend error telemetry collection, unauthenticated health
checks, online update checks via GitHub Releases, offline manual ZIP update inspection and application,
and zero-data-loss rollback to previous application code snapshots.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from typing import Annotated, Any, Optional, Union

from core.dependencies import AdminUser, DbSession, ReauthDep
from core.logging import LOG_LEVEL_MAP, get_logger, resolve_log_level
from core.rate_limiter import limiter
from core.startup_state import get_startup_snapshot
from database import AsyncSessionLocal
from fastapi import APIRouter, Body, File, HTTPException, Query, Request, Response, UploadFile, status
from pydantic import BaseModel, Field, ValidationError, field_validator
from services import update_service
from sqlalchemy import text

router = APIRouter()
logger = get_logger("client.frontend")

MAX_CLIENT_LOG_BODY_BYTES = 64 * 1024  # 64KB
MAX_STACK_LENGTH = 2000
MAX_MESSAGE_LENGTH = 4000
MAX_URL_LENGTH = 2048
HTTP_413_TOO_LARGE = getattr(status, "HTTP_413_CONTENT_TOO_LARGE", 413)
HTTP_422_INVALID = getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)


_RE_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def _sanitize_single_line(value: str) -> str:
    """
    EN: Sanitize log message string by replacing newlines and stripping terminal control characters.
    JA: ログ1行構造を壊す改行コードおよび端末制御文字(ANSIエスケープ等)を除去・正規化する。
    """
    cleaned = value.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    return _RE_CONTROL_CHARS.sub("", cleaned).strip()


def _sanitize_stack(value: str) -> str:
    """
    EN: Truncate stack trace to 2000 characters and format line breaks safely with delimiters.
    JA: スタックトレースを最大 2000 文字へトランケートし、改行・制御文字を安全に整形する。
    """
    truncated = value[:MAX_STACK_LENGTH]
    normalized = truncated.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _RE_CONTROL_CHARS.sub("", normalized)
    return normalized.replace("\n", " | ").strip()


class ClientLogPayload(BaseModel):
    level: str = Field(default="ERROR")
    message: str = Field(..., min_length=1)
    stack: Optional[str] = None
    url: Optional[str] = None
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @field_validator("level", mode="before")
    @classmethod
    def validate_level(cls, v: Any) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError("level must be a non-empty string")
        upper = v.strip().upper()
        if upper not in LOG_LEVEL_MAP:
            raise ValueError(f"Unsupported log level: {v!r}")
        return upper

    @field_validator("message", mode="before")
    @classmethod
    def validate_message(cls, v: Any) -> str:
        if v is None:
            raise ValueError("message is required")
        text = str(v).strip()
        if not text:
            raise ValueError("message must not be empty")
        return text[:MAX_MESSAGE_LENGTH]

    @field_validator("stack", mode="before")
    @classmethod
    def truncate_stack(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        text = str(v)
        if not text.strip():
            return None
        return text[:MAX_STACK_LENGTH]

    @field_validator("url", mode="before")
    @classmethod
    def truncate_url(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        text = str(v).strip()
        return text[:MAX_URL_LENGTH] if text else None

    @field_validator("timestamp", mode="before")
    @classmethod
    def normalize_timestamp(cls, v: Optional[Union[str, int, float]]) -> str:
        if v is None or (isinstance(v, str) and not v.strip()):
            return datetime.now(timezone.utc).isoformat()
        return str(v).strip()[:128]


class UpdateApplyRequest(BaseModel):
    stop_running_servers: bool = False


class UpdateApplyZipRequest(BaseModel):
    upload_token: Optional[str] = None
    stop_running_servers: bool = False


class UpdateRollbackRequest(BaseModel):
    restore_db: bool = True
    stop_running_servers: bool = True


async def _read_bounded_body(request: Request, max_bytes: int = MAX_CLIENT_LOG_BODY_BYTES) -> bytes:
    """
    EN: Read request body stream up to max_bytes, raising HTTP 413 immediately on overflow.
    JA: 最大 max_bytes までリクエストボディを読み取り、超過時は即座に 413 を送出する。
    """
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > max_bytes:
                raise HTTPException(
                    status_code=HTTP_413_TOO_LARGE,
                    detail="Client log payload exceeds 64KB limit",
                )
        except ValueError:
            pass

    buf = bytearray()
    async for chunk in request.stream():
        buf.extend(chunk)
        if len(buf) > max_bytes:
            raise HTTPException(
                status_code=HTTP_413_TOO_LARGE,
                detail="Client log payload exceeds 64KB limit",
            )
    return bytes(buf)


@router.post(
    "/client-logs",
    status_code=status.HTTP_202_ACCEPTED,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": ClientLogPayload.model_json_schema(),
                }
            },
        }
    },
)
@router.post("/client-logs/", status_code=status.HTTP_202_ACCEPTED, include_in_schema=False)
@limiter.limit("30/minute")
async def ingest_client_log(request: Request):
    """
    EN: Ingest client-side error telemetry and write into system log with [Frontend] prefix.
    JA: フロントエンドのエラーログを受信し、[Frontend] プレフィックス付きでシステムログへ記録する。
    """
    raw_body = await _read_bounded_body(request, MAX_CLIENT_LOG_BODY_BYTES)
    if not raw_body:
        raise HTTPException(
            status_code=HTTP_422_INVALID,
            detail="Request body must not be empty",
        )

    try:
        decoded_json = json.loads(raw_body.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=HTTP_422_INVALID,
            detail=f"Invalid JSON payload: {exc.msg}",
        ) from None

    if not isinstance(decoded_json, dict):
        raise HTTPException(
            status_code=HTTP_422_INVALID,
            detail="JSON payload must be an object",
        )

    try:
        payload = ClientLogPayload.model_validate(decoded_json)
    except ValidationError as exc:
        raise HTTPException(
            status_code=HTTP_422_INVALID,
            detail=exc.errors(include_url=False, include_context=False),
        ) from None

    client_ip = request.client.host if request.client and request.client.host else "-"
    parts = [
        f"ts={_sanitize_single_line(payload.timestamp)}",
        f"ip={_sanitize_single_line(client_ip)}",
    ]
    if payload.url:
        parts.append(f"url={_sanitize_single_line(payload.url)}")
    parts.append(f"message={_sanitize_single_line(payload.message)}")
    if payload.stack:
        parts.append(f"stack={_sanitize_stack(payload.stack)}")

    log_line = "[Frontend] " + " ".join(parts)
    level_int = resolve_log_level(payload.level)
    if level_int >= logging.CRITICAL:
        logger.fatal("%s", log_line)
    else:
        logger.log(level_int, "%s", log_line)

    return {"status": "accepted"}


# ── システムヘルスチェック (認証不要・再起動復帰検知用) ─────────────────


@router.get("/health")
@router.get("/health/", include_in_schema=False)
async def get_system_health(response: Response):
    """
    EN: Unauthenticated health check endpoint reporting startup phase, DB probe, and version.
    JA: 起動フェーズ・DB 疎通確認・アプリバージョンを返す未認証ヘルスチェックエンドポイント。
    """
    response.headers["Cache-Control"] = "no-store"
    snap = get_startup_snapshot()
    db_status = "ok"
    try:
        async def _probe_db() -> None:
            async with AsyncSessionLocal() as probe_db:
                await probe_db.execute(text("SELECT 1"))

        await asyncio.wait_for(_probe_db(), timeout=2.0)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Health check database probe failed: %s", exc)
        db_status = "error"

    phase = str(snap.get("phase") or "ready")
    is_initializing = not bool(snap.get("ready")) and phase in (
        "starting",
        "db_init",
        "seeding",
        "services_init",
        "shutting_down",
    )
    if is_initializing:
        status_str = "starting"
    elif db_status != "ok":
        status_str = "degraded"
    else:
        status_str = "ok"

    return {
        "status": status_str,
        "ready": bool(snap.get("ready")) and db_status == "ok",
        "phase": phase,
        "version": update_service.get_current_version(),
        "checks": {
            "database": db_status,
            "services": snap.get("checks", {}).get("services", "ok"),
        },
    }


# ── システム更新・オフラインZIP手動更新・ロールバック (Admin権限必須) ───


@router.get("/update/check")
@router.get("/update/check/", include_in_schema=False)
async def check_system_update(
    _admin: AdminUser,
    db: DbSession,
    force: Annotated[bool, Query(description="Bypass update check cache")] = False,
):
    """
    EN: Check for latest application releases on GitHub Releases with offline and cache resiliency.
    JA: GitHub Releases から最新更新を確認する（未リリース404・オフライン環境でも200応答）。
    """
    return await update_service.check_for_updates(force_refresh=force, db=db)


@router.get("/update/status")
@router.get("/update/status/", include_in_schema=False)
async def get_system_update_status(_admin: AdminUser):
    """
    EN: Return current or most recent application update or rollback task progress and status.
    JA: 現在または直近の更新/ロールバックジョブ進捗状態を返す。
    """
    return update_service.get_update_job_status()


@router.post("/update/apply", status_code=status.HTTP_202_ACCEPTED)
@router.post("/update/apply/", status_code=status.HTTP_202_ACCEPTED, include_in_schema=False)
async def apply_online_system_update(
    request: Request,
    admin: AdminUser,
    db: DbSession,
    _reauth: ReauthDep,
    payload: Annotated[Optional[UpdateApplyRequest], Body()] = None,
    stop_running_servers: Annotated[Optional[bool], Query()] = None,
):
    """
    EN: Dispatch online application update job downloading latest release asset from GitHub.
    JA: GitHub Releases からの自動オンライン更新を開始する。
    """
    effective_stop = (
        stop_running_servers
        if stop_running_servers is not None
        else (payload.stop_running_servers if payload is not None else False)
    )
    return await update_service.start_online_update(
        db,
        actor=admin,
        stop_running_servers=effective_stop,
        request=request,
    )


@router.post("/update/inspect-zip")
@router.post("/update/inspect-zip/", include_in_schema=False)
async def inspect_manual_update_zip(
    _admin: AdminUser,
    file: Annotated[UploadFile, File(description="SectorTail release .zip archive")],
):
    """
    EN: Upload and inspect offline update ZIP archive for integrity, Zip Slip safety, and structure.
    JA: 手動更新用の .zip ファイルをアップロードし、破損・Zip Slip・構造・バージョンを検査する。
    """
    return await update_service.inspect_uploaded_update_zip(file)


@router.post("/update/apply-zip", status_code=status.HTTP_202_ACCEPTED)
@router.post("/update/apply-zip/", status_code=status.HTTP_202_ACCEPTED, include_in_schema=False)
async def apply_manual_update_zip(
    request: Request,
    admin: AdminUser,
    db: DbSession,
    _reauth: ReauthDep,
    payload: Annotated[Optional[UpdateApplyZipRequest], Body()] = None,
    upload_token: Annotated[Optional[str], Query()] = None,
    stop_running_servers: Annotated[Optional[bool], Query()] = None,
):
    """
    EN: Apply inspected manual update ZIP archive using verified upload token.
    JA: 事前検査済みの upload_token を指定してオフライン手動 ZIP 更新を開始する。
    """
    effective_token = (
        upload_token if upload_token is not None else (payload.upload_token if payload is not None else None)
    )
    if not effective_token:
        raise HTTPException(
            status_code=HTTP_422_INVALID,
            detail="upload_token is required.",
        )
    effective_stop = (
        stop_running_servers
        if stop_running_servers is not None
        else (payload.stop_running_servers if payload is not None else False)
    )
    return await update_service.apply_uploaded_update_zip(
        db,
        upload_token=effective_token,
        actor=admin,
        stop_running_servers=effective_stop,
        request=request,
    )


@router.post("/update/rollback", status_code=status.HTTP_202_ACCEPTED)
@router.post("/update/rollback/", status_code=status.HTTP_202_ACCEPTED, include_in_schema=False)
async def rollback_system_update(
    request: Request,
    admin: AdminUser,
    db: DbSession,
    _reauth: ReauthDep,
    payload: Annotated[Optional[UpdateRollbackRequest], Body()] = None,
    restore_db: Annotated[Optional[bool], Query()] = None,
    stop_running_servers: Annotated[Optional[bool], Query()] = None,
):
    """
    EN: Roll back application code and optional database snapshot to previous backup generation.
    JA: 直前の軽量バックアップ世代へロールバックを開始する。
    """
    effective_restore_db = (
        restore_db if restore_db is not None else (payload.restore_db if payload is not None else True)
    )
    effective_stop = (
        stop_running_servers
        if stop_running_servers is not None
        else (payload.stop_running_servers if payload is not None else True)
    )
    return await update_service.start_rollback(
        db,
        actor=admin,
        restore_db=effective_restore_db,
        stop_running_servers=effective_stop,
        request=request,
    )
