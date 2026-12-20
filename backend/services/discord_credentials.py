# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Discord credentials service managing encrypted storage of bot tokens and webhooks.
JA: Bot トークンおよび Webhook の暗号化保存を管理する Discord 資格情報サービス。
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Optional

from core.crypto import decrypt_str, encrypt_str
from models import DiscordCredentialSet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


_KINDS = {"webhook", "bot"}
_SCOPES = {"global", "server"}
SNOWFLAKE_RE = re.compile(r"^\d{17,20}$")


def normalize_bot_token(raw: str) -> str:
    """
    EN: Strip surrounding whitespace/newlines and accidental 'Bot ' prefix from a Discord bot token.
    JA: Discord Bot トークン前後の空白・改行および誤って含まれた先頭 'Bot ' プレフィックスを除去して正規化する。
    """
    token = (raw or "").strip()
    if token.lower().startswith("bot "):
        token = token[4:].strip()
    return token


def validate_channel_id(raw: Optional[str]) -> str:
    """
    EN: Trim and validate optional Discord channel ID as a 17-20 digit numeric Snowflake string.
    JA: 任意の Discord チャンネル ID をトリムし、17〜20 桁の数値 Snowflake 形式であることを検証する。
    """
    cleaned = (raw or "").strip()
    if cleaned and not SNOWFLAKE_RE.match(cleaned):
        raise ValueError("invalid_channel_id")
    return cleaned


def _now() -> datetime:
    return datetime.now(timezone.utc)


def to_safe_dict(cred: DiscordCredentialSet) -> dict[str, Any]:
    """
    EN: Return safe dictionary representation for API response, masking secrets with has_secret flag.
    JA: 機密値を has_secret フラグでマスクした安全な API レスポンス辞書表現を返す。
    """
    return {
        "id": cred.id,
        "name": cred.name,
        "kind": cred.kind,
        "scope": cred.scope,
        "server_id": cred.server_id,
        "has_secret": bool(cred.secret_value),
        "default_channel_id": cred.default_channel_id or "",
        "has_default_channel_id": bool(cred.default_channel_id),
        "description": cred.description or "",
        "is_enabled": bool(cred.is_enabled),
        "created_at": cred.created_at.isoformat() if cred.created_at else None,
        "updated_at": cred.updated_at.isoformat() if cred.updated_at else None,
    }


def decrypt_secret(cred: DiscordCredentialSet) -> str:
    """
    EN: Decrypt stored ciphertext secret at execution time without exposing to public API.
    JA: 実行時にのみ保存済み暗号文シークレットを平文へ復号する（API には非公開）。
    """
    if not cred or not cred.secret_value:
        return ""
    try:
        plain = decrypt_str(cred.secret_value) or ""
        if getattr(cred, "kind", "") == "bot":
            return normalize_bot_token(plain)
        return plain.strip()
    except Exception:  # noqa: BLE001
        logger.warning("decrypt_secret failed for DiscordCredentialSet id=%s", cred.id)
        return ""


async def list_credentials(
    db: AsyncSession,
    *,
    scope: str,
    server_id: Optional[str] = None,
    kind: Optional[str] = None,
) -> list[DiscordCredentialSet]:
    """
    EN: List Discord credentials filtered by scope, server ID, and credential kind.
    JA: スコープ、サーバーID、および資格情報種別で絞り込んだ認証情報一覧を返す。
    """
    stmt = select(DiscordCredentialSet).where(DiscordCredentialSet.scope == scope)
    if scope == "server":
        stmt = stmt.where(DiscordCredentialSet.server_id == server_id)
    else:
        stmt = stmt.where(DiscordCredentialSet.server_id.is_(None))
    if kind:
        stmt = stmt.where(DiscordCredentialSet.kind == kind)
    res = await db.execute(stmt.order_by(DiscordCredentialSet.name.asc()))
    return list(res.scalars().all())


async def list_for_task_selection(
    db: AsyncSession,
    *,
    server_id: Optional[str] = None,
) -> list[DiscordCredentialSet]:
    """
    EN: Return combined list of server-specific and global Discord credentials for task selection.
    JA: タスクフォームの選択肢用にサーバー専用および全体設定の Discord 認証情報を統合して返す。
    """
    out: list[DiscordCredentialSet] = []
    out += await list_credentials(db, scope="global")
    if server_id:
        out += await list_credentials(db, scope="server", server_id=server_id)
    return out


async def get_credential(
    db: AsyncSession,
    credential_id: str,
) -> Optional[DiscordCredentialSet]:
    if not credential_id:
        return None
    res = await db.execute(select(DiscordCredentialSet).where(DiscordCredentialSet.id == credential_id))
    return res.scalar_one_or_none()


async def _validate_webhook_secret_if_needed(kind: str, secret_plain: Optional[str]) -> None:
    if kind != "webhook" or not secret_plain or not secret_plain.strip():
        return
    from services import webhook_guard

    ok, reason = await webhook_guard.validate_webhook_url(secret_plain, resolve_dns=True)
    if not ok:
        raise ValueError(f"invalid_webhook_url:{reason}")


async def create_credential(
    db: AsyncSession,
    *,
    name: str,
    kind: str,
    scope: str,
    secret_plain: str,
    default_channel_id: str = "",
    description: str = "",
    is_enabled: bool = True,
    server_id: Optional[str] = None,
) -> DiscordCredentialSet:
    """
    EN: Create new credential set, ensuring plain secret values are encrypted prior to persistence.
    JA: 新規資格情報セットを作成する（平文シークレットは永続化前に必ず暗号化）。
    """
    _validate_basic(name=name, kind=kind, scope=scope, server_id=server_id)
    cleaned_secret = normalize_bot_token(secret_plain) if kind == "bot" else (secret_plain or "").strip()
    if not cleaned_secret:
        raise ValueError("secret_value_required")
    await _validate_webhook_secret_if_needed(kind, cleaned_secret)
    cleaned_channel = validate_channel_id(default_channel_id) if kind == "bot" else (default_channel_id or "").strip()
    cred = DiscordCredentialSet(
        name=name.strip(),
        kind=kind,
        scope=scope,
        server_id=server_id if scope == "server" else None,
        secret_value=encrypt_str(cleaned_secret),
        default_channel_id=cleaned_channel,
        description=(description or "").strip(),
        is_enabled=bool(is_enabled),
    )
    db.add(cred)
    await db.commit()
    await db.refresh(cred)
    return cred


async def update_credential(
    db: AsyncSession,
    cred: DiscordCredentialSet,
    *,
    name: Optional[str] = None,
    description: Optional[str] = None,
    default_channel_id: Optional[str] = None,
    is_enabled: Optional[bool] = None,
    secret_plain: Optional[str] = None,
) -> DiscordCredentialSet:
    """
    EN: Update Discord credential set, preserving existing secret when plain value is empty.
    JA: Discord 認証情報を更新する（平文値が空の場合は既存の暗号化シークレットを維持）。
    """
    if name is not None:
        n = name.strip()
        if not n:
            raise ValueError("name_required")
        cred.name = n
    if description is not None:
        cred.description = description.strip()
    if default_channel_id is not None:
        cred.default_channel_id = (
            validate_channel_id(default_channel_id) if cred.kind == "bot" else default_channel_id.strip()
        )
    if is_enabled is not None:
        cred.is_enabled = bool(is_enabled)
    if secret_plain is not None and secret_plain != "":
        cleaned_secret = normalize_bot_token(secret_plain) if cred.kind == "bot" else secret_plain.strip()
        if not cleaned_secret:
            raise ValueError("secret_value_required")
        await _validate_webhook_secret_if_needed(cred.kind, cleaned_secret)
        cred.secret_value = encrypt_str(cleaned_secret)
    cred.updated_at = _now()
    await db.commit()
    await db.refresh(cred)
    return cred


async def delete_credential(db: AsyncSession, cred: DiscordCredentialSet) -> None:
    await db.delete(cred)
    await db.commit()


async def inherit_from(
    db: AsyncSession,
    source: DiscordCredentialSet,
    *,
    new_name: str,
    new_secret_plain: str,
    description: Optional[str] = None,
    default_channel_id: Optional[str] = None,
    scope: Optional[str] = None,
    server_id: Optional[str] = None,
    is_enabled: bool = True,
) -> DiscordCredentialSet:
    """
    EN: Create new credential set inheriting configuration metadata from an existing set.
    JA: 既存のセットから設定メタ情報を継承して新しい認証情報セットを作成する。
    """
    _validate_basic(
        name=new_name,
        kind=source.kind,
        scope=scope or source.scope,
        server_id=server_id,
    )
    cleaned_secret = normalize_bot_token(new_secret_plain) if source.kind == "bot" else (new_secret_plain or "").strip()
    if not cleaned_secret:
        raise ValueError("new_secret_value_required")
    await _validate_webhook_secret_if_needed(source.kind, cleaned_secret)
    raw_ch = default_channel_id if default_channel_id is not None else source.default_channel_id
    cleaned_ch = validate_channel_id(raw_ch) if source.kind == "bot" else ((raw_ch or "").strip())
    new_scope = (scope or source.scope).strip()
    if new_scope not in _SCOPES:
        raise ValueError("scope_invalid")
    new_cred = DiscordCredentialSet(
        name=new_name.strip(),
        kind=source.kind,
        scope=new_scope,
        server_id=server_id if new_scope == "server" else None,
        secret_value=encrypt_str(cleaned_secret),
        default_channel_id=cleaned_ch,
        description=(description if description is not None else source.description) or "",
        is_enabled=bool(is_enabled),
    )
    db.add(new_cred)
    await db.commit()
    await db.refresh(new_cred)
    return new_cred


def _validate_basic(
    *,
    name: str,
    kind: str,
    scope: str,
    server_id: Optional[str],
) -> None:
    if not name or not name.strip():
        raise ValueError("name_required")
    if kind not in _KINDS:
        raise ValueError("kind_invalid")
    if scope not in _SCOPES:
        raise ValueError("scope_invalid")
    if scope == "server" and not server_id:
        raise ValueError("server_id_required_for_server_scope")
    if scope == "global" and server_id:
        raise ValueError("server_id_must_be_empty_for_global_scope")
