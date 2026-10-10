"""[F-013] OAuth クライアント認証情報 (client_id / client_secret) のバックエンド金庫。

セルフホスト型 OAuth (ユーザー自身の OAuth アプリを使う設計) において、
client_secret をフロントエンドに保持させず、バックエンド DB
(oauth_client_secrets テーブル) に暗号化して保管するためのサービス層。

- 暗号化は core/crypto.py の対称暗号 (SECRET_KEY 派生 Fernet 鍵) を使用。
- プロバイダ (google_drive / onedrive / dropbox) ごとに 1 レコード。
- 参照は OAuth コールバック / リフレッシュ時にバックエンド内でのみ行い、
  API レスポンスには has_client_secret フラグのみを返す (本体は返さない)。
- OS 依存処理なし (Windows / Ubuntu / Termux 共通)。
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.crypto import encrypt_str, decrypt_str
from models import OAuthClientSecret

logger = logging.getLogger(__name__)

OAUTH_PROVIDERS = ("google_drive", "onedrive", "dropbox")


async def get_secret(
    db: AsyncSession,
    provider: str,
    client_id: str,
) -> Optional[str]:
    """登録済みの client_secret を復号して返す。未登録 / client_id 不一致なら None。"""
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
    """client_id / client_secret を登録・更新する (冪等)。

    client_secret が空文字の場合は既存のシークレットを保持する
    (管理 UI で client_id だけを更新するケース / 伏字再送信対策)。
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
    """登録済みクライアントの一覧 (client_secret 本体は含めない)。"""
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
