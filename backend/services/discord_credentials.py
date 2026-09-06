"""
Discord 資格情報セット — サービス層 (第3回追加)。

責務:
  - DiscordCredentialSet の CRUD (作成 / 更新 / 削除 / 有効化トグル / 一覧)
  - 機密値 (Webhook URL / Bot Token) の暗号化保存と復号取得
  - API レスポンス用の「安全な dict 化」 (has_secret フラグのみ、平文は返さない)
  - 継承作成 (既存セットのメタ情報だけをコピーし、機密値は引き継がない)

セキュリティ方針:
  - 平文機密値は外部に絶対露出させない (API / ログ / 通知 / 履歴で全てマスク)
  - 継承時に「閲覧経由で機密値を読み出させない」ため、機密値は新規入力必須
  - 名称重複防止は (scope, server_id, name) の UNIQUE 制約に依存
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from core.crypto import decrypt_str, encrypt_str
from models import DiscordCredentialSet

logger = logging.getLogger(__name__)


_KINDS = {"webhook", "bot"}
_SCOPES = {"global", "server"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def to_safe_dict(cred: DiscordCredentialSet) -> dict[str, Any]:
    """API レスポンス用に安全な dict を返す。機密値は has_secret フラグのみ。"""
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
    """実行時にのみ平文機密値を取り出す (UI/API には公開しない)。"""
    if not cred or not cred.secret_value:
        return ""
    try:
        return decrypt_str(cred.secret_value) or ""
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
    """scope / server_id / kind で絞り込んだ一覧を返す。"""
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
    """タスクフォームの選択肢用に「サーバー専用 + 全体設定」を統合して返す。

    UI が「全体設定由来 / サーバー専用」を識別できるよう scope は保持する。
    """
    out: list[DiscordCredentialSet] = []
    out += await list_credentials(db, scope="global")
    if server_id:
        out += await list_credentials(db, scope="server", server_id=server_id)
    return out


async def get_credential(
    db: AsyncSession, credential_id: str,
) -> Optional[DiscordCredentialSet]:
    if not credential_id:
        return None
    res = await db.execute(
        select(DiscordCredentialSet).where(DiscordCredentialSet.id == credential_id)
    )
    return res.scalar_one_or_none()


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
    """新規作成。機密値は必ず暗号化して保存する。"""
    _validate_basic(name=name, kind=kind, scope=scope, server_id=server_id)
    if not secret_plain or not secret_plain.strip():
        raise ValueError("secret_value_required")
    cred = DiscordCredentialSet(
        name=name.strip(),
        kind=kind,
        scope=scope,
        server_id=server_id if scope == "server" else None,
        secret_value=encrypt_str(secret_plain),
        default_channel_id=(default_channel_id or "").strip(),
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
    """更新。secret_plain が空文字 / None の場合は機密値を変更しない。

    既存機密値の平文再表示は一切行わない (UI 側にも返さない)。
    """
    if name is not None:
        n = name.strip()
        if not n:
            raise ValueError("name_required")
        cred.name = n
    if description is not None:
        cred.description = description.strip()
    if default_channel_id is not None:
        cred.default_channel_id = default_channel_id.strip()
    if is_enabled is not None:
        cred.is_enabled = bool(is_enabled)
    if secret_plain is not None and secret_plain != "":
        cred.secret_value = encrypt_str(secret_plain)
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
    """継承して新セットを作成する。

    継承の意味:
      - メタ情報 (kind / 説明テンプレ / default_channel_id) はコピー OK
      - 機密値は決してコピーしない (= new_secret_plain が必須)
      - 名称 / scope / server_id は新セット側で再指定可能

    これにより「閲覧経由で機密値を新セットに引き継ぐ」抜け道を作らない。
    """
    _validate_basic(
        name=new_name, kind=source.kind, scope=scope or source.scope, server_id=server_id,
    )
    if not new_secret_plain or not new_secret_plain.strip():
        raise ValueError("new_secret_value_required")
    new_scope = (scope or source.scope).strip()
    if new_scope not in _SCOPES:
        raise ValueError("scope_invalid")
    new_cred = DiscordCredentialSet(
        name=new_name.strip(),
        kind=source.kind,
        scope=new_scope,
        server_id=server_id if new_scope == "server" else None,
        secret_value=encrypt_str(new_secret_plain),
        default_channel_id=(default_channel_id
                            if default_channel_id is not None
                            else source.default_channel_id) or "",
        description=(description
                     if description is not None
                     else source.description) or "",
        is_enabled=bool(is_enabled),
    )
    db.add(new_cred)
    await db.commit()
    await db.refresh(new_cred)
    return new_cred


def _validate_basic(
    *, name: str, kind: str, scope: str, server_id: Optional[str],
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
