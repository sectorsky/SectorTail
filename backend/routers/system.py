"""System router — フロントエンドからのクライアントエラーログ集約 API。

保護仕様:
  - slowapi (core.rate_limiter.limiter) による IP 単位のレート制限 (DoS 対策)
  - リクエストボディ上限 64KB (Content-Length 検査 + ストリーム逐次読込によるメモリ保護)
  - スタックトレース文字列は最大 2000 文字で自動トランケート
  - 改行・制御文字の正規化によるログインジェクション防止 + core.logging の機密マスク適用
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Optional, Union

from core.logging import LOG_LEVEL_MAP, get_logger, resolve_log_level
from core.rate_limiter import limiter
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field, ValidationError, field_validator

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
    """ログ1行構造を壊す改行コードおよび端末制御文字(ANSIエスケープ等)を除去・正規化する。"""
    cleaned = value.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    return _RE_CONTROL_CHARS.sub("", cleaned).strip()


def _sanitize_stack(value: str) -> str:
    """スタックトレースを最大 2000 文字へトランケートし、改行・制御文字を安全に整形する。"""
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


async def _read_bounded_body(request: Request, max_bytes: int = MAX_CLIENT_LOG_BODY_BYTES) -> bytes:
    """最大 max_bytes までリクエストボディを読み取り、超過時は即座に 413 を送出する。"""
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
    """フロントエンドのエラーログを受信し、[Frontend] プレフィックス付きでシステムログへ記録する。"""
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
