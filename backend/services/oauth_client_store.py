# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: OAuth client secrets vault storing encrypted client IDs and secrets for external cloud providers.
JA: 外部クラウドプロバイダー用の暗号化クライアント ID およびシークレットを保管する OAuth 金庫。
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from core.crypto import decrypt_str, encrypt_str
from models import OAuthClientSecret
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

OAUTH_PROVIDERS = ("google_drive", "onedrive", "dropbox")


async def get_secret(
    db: AsyncSession,
    provider: str,
    client_id: str,
) -> Optional[str]:
    """
    EN: Retrieve and decrypt stored client_secret from vault, returning None if absent or mismatch.
    JA: 金庫から暗号化 client_secret を復号して取得し、未登録または不一致時は None を返す。
    """
    row = (
        await db.execute(select(OAuthClientSecret).where(OAuthClientSecret.provider == provider))
    ).scalar_one_or_none()
    if row is None or not client_id or row.client_id != client_id:
        return None
    secret = decrypt_str(row.client_secret_encrypted or "")
    return secret or None


async def upsert_client(
    db: AsyncSession,
    provider: str,
    client_id: str,
    client_secret: str,
) -> None:
    """
    EN: Create or update OAuth client ID and secret in encrypted database vault idempotently.
    JA: 暗号化データベース金庫へ OAuth クライアント ID およびシークレットを冪等に登録・更新する。
    """
    row = (
        await db.execute(select(OAuthClientSecret).where(OAuthClientSecret.provider == provider))
    ).scalar_one_or_none()
    if row is None:
        row = OAuthClientSecret(
            provider=provider,
            client_id=client_id,
            client_secret_encrypted=encrypt_str(client_secret),
        )
        db.add(row)
    else:
        row.client_id = client_id
        if client_secret:
            row.client_secret_encrypted = encrypt_str(client_secret)
    await db.commit()
    logger.info("OAuth client registered/updated: provider=%s", provider)


async def list_clients(db: AsyncSession) -> list[dict[str, Any]]:
    """
    EN: Return list of configured OAuth clients exposing presence flags without leaking plaintext secrets.
    JA: 平文シークレットを露出させずに設定済み OAuth クライアントの登録状況一覧を返す。
    """
    rows = (await db.execute(select(OAuthClientSecret))).scalars().all()
    return [
        {
            "provider": r.provider,
            "client_id": r.client_id,
            "has_client_secret": bool(r.client_secret_encrypted),
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        }
        for r in rows
    ]


async def delete_client(db: AsyncSession, provider: str) -> None:
    """登録済みクライアントを削除する。"""
    row = (
        await db.execute(select(OAuthClientSecret).where(OAuthClientSecret.provider == provider))
    ).scalar_one_or_none()
    if row is not None:
        await db.delete(row)
        await db.commit()
        logger.info("OAuth client deleted: provider=%s", provider)
