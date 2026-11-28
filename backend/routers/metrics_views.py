# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Saved metrics views router for customized analysis dashboards.
JA: カスタマイズされた分析ダッシュボード用の保存済みビューAPIルーター。

Allows saving, updating, sharing, and deleting named metrics view configurations
(server IDs, time ranges, series, thresholds, timezone, granularity) with strict server
scoping and sharing permission boundaries.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List

from core.dependencies import CurrentUser, DbSession
from fastapi import APIRouter, HTTPException
from models import SavedView
from schemas import SavedViewCreate, SavedViewOut, SavedViewUpdate
from services import audit_service
from services import permission_service as perms
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter()

# EN: Whitelist of allowed configuration keys to prevent unexpected parameters or secret leakage.
# JA: 想定外のキーや秘匿値の混入を防ぐための設定許可キーのホワイトリスト。
_ALLOWED_CONFIG_KEYS = {
    "server_ids",
    "hours",
    "start",
    "end",
    "granularity",
    "series",
    "thresholds",
    "timezone",
    "heatmap_field",
    "refresh_seconds",
    "baseline",
    "compare_metric",
    "normalize",
}
_MAX_SERVER_IDS = 32
_MAX_SERIES = 32
_MAX_VIEWS_PER_USER = 100


def _validate_config(raw: Any) -> Dict[str, Any]:
    """
    EN: Validate and normalize view configuration dictionary against allowed whitelist keys.
    JA: 許可されたホワイトリストキーに基づき、ビュー設定辞書を検証・正規化する。
    """
    if not isinstance(raw, dict):
        raise HTTPException(status_code=422, detail="i18n:views.invalid_config")
    cfg: Dict[str, Any] = {}
    for key, value in raw.items():
        if key not in _ALLOWED_CONFIG_KEYS:
            continue  # EN: Discard unknown keys for forward compatibility / JA: 未知キーは将来拡張の前方互換のため除外
        if key == "server_ids":
            if not isinstance(value, list) or len(value) > _MAX_SERVER_IDS:
                raise HTTPException(status_code=422, detail="i18n:views.invalid_config")
            cfg[key] = [str(v) for v in value if isinstance(v, (str, int))][:_MAX_SERVER_IDS]
        elif key == "series":
            if not isinstance(value, list) or len(value) > _MAX_SERIES:
                raise HTTPException(status_code=422, detail="i18n:views.invalid_config")
            cfg[key] = [str(v) for v in value if isinstance(v, (str, int))][:_MAX_SERIES]
        elif key == "thresholds":
            if not isinstance(value, dict):
                raise HTTPException(status_code=422, detail="i18n:views.invalid_config")
            th: Dict[str, float] = {}
            for tk, tv in list(value.items())[:16]:
                if isinstance(tv, (int, float)) and not isinstance(tv, bool):
                    th[str(tk)[:32]] = float(tv)
            cfg[key] = th
        elif isinstance(value, (str, int, float, bool)) or value is None:
            cfg[key] = value
    return cfg


def _shared_user_ids(raw: str) -> List[str]:
    """
    EN: Parse JSON string of shared user IDs into a string list.
    JA: 共有先ユーザーIDのJSON文字列を文字列リストにパースする。
    """
    try:
        value = json.loads(raw) if raw else []
        return [str(v) for v in value] if isinstance(value, list) else []
    except (TypeError, json.JSONDecodeError):
        return []


async def _check_config_servers(db: AsyncSession, user, cfg: Dict[str, Any]) -> None:
    """
    EN: Verify non-admin user possesses server.metrics.read for all servers in the view config.
    JA: ビュー設定に含まれる全サーバーに対して非管理者ユーザーがメトリクス閲覧権限を持つことを検証する。
    """
    if getattr(user, "role", "user") == "admin":
        return
    for sid in cfg.get("server_ids", []):
        ok = await perms.user_has_server_permission(db, user, "server.metrics.read", sid)
        if not ok:
            raise HTTPException(status_code=403, detail="i18n:views.forbidden_server")


async def _check_share_permission(db: AsyncSession, user, share_scope: str, shared: List[str]) -> None:
    """
    EN: Enforce metrics.view.share permission when configuring public or targeted view sharing.
    JA: パブリックまたは特定ユーザーへの共有を設定する際、metrics.view.share 権限を要求する。
    """
    if share_scope == "private" and not shared:
        return
    if getattr(user, "role", "user") == "admin":
        return
    ok = await perms.user_has_permission(db, user, "metrics.view.share")
    if not ok:
        raise HTTPException(status_code=403, detail="i18n:views.share_forbidden")


def _can_read(view: SavedView, user, cfg_server_ids: List[str], readable: List[str]) -> bool:
    """
    EN: Evaluate read permission; requires ownership, admin, or valid share plus access to all servers.
    JA: 閲覧可否を評価する。所有者、管理者、または共有対象かつ設定内全サーバーへの権限が必要。
    """
    if view.owner_id == user.id or getattr(user, "role", "user") == "admin":
        pass  # EN: Owner/admin can view the saved view entity itself / JA: 所有者/管理者はビュー定義自体を閲覧可能
    elif view.share_scope == "all":
        pass
    elif user.id in _shared_user_ids(view.shared_user_ids):
        pass
    else:
        return False

    # EN: Prevent info leakage: hide view if user cannot access any server in the config.
    # JA: 情報漏洩防止: 閲覧不能なサーバーが設定内に1つでも含まれる場合、ビューを非表示にする。
    if view.owner_id != user.id and getattr(user, "role", "user") != "admin":
        if any(sid not in readable for sid in cfg_server_ids):
            return False
    return True


def _to_out(view: SavedView, owner_name: str = "") -> SavedViewOut:
    """
    EN: Transform SavedView ORM model to SavedViewOut response schema.
    JA: SavedView ORM モデルを SavedViewOut レスポンススキーマに変換する。
    """
    try:
        cfg = json.loads(view.config) if view.config else {}
        if not isinstance(cfg, dict):
            cfg = {}
    except (TypeError, json.JSONDecodeError):
        cfg = {}
    return SavedViewOut(
        id=view.id,
        owner_id=view.owner_id,
        owner_name=owner_name,
        name=view.name,
        config=cfg,
        share_scope=view.share_scope,
        shared_user_ids=_shared_user_ids(view.shared_user_ids),
        created_at=view.created_at,
        updated_at=view.updated_at,
    )


@router.get("", response_model=List[SavedViewOut])
async def list_views(
    *,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: List all saved views accessible to the current user (owned or shared).
    JA: 現在のユーザーが閲覧可能な保存済みビュー一覧（所有または共有）を取得する。
    """
    from models import User

    views = (await db.execute(select(SavedView))).scalars().all()
    owners = {u.id: (u.display_name or u.username) for u in (await db.execute(select(User))).scalars().all()}
    allowed = await perms.allowed_server_ids(db, current_user)
    out: List[SavedViewOut] = []
    for v in views:
        try:
            cfg = json.loads(v.config) if v.config else {}
        except (TypeError, json.JSONDecodeError):
            cfg = {}
        sids = cfg.get("server_ids", []) if isinstance(cfg, dict) else []
        readable = [s for s in sids if perms.server_scope_allows(allowed, s)]
        if not _can_read(v, current_user, sids, readable):
            continue
        out.append(_to_out(v, owners.get(v.owner_id, "")))
    return out


@router.post("", response_model=SavedViewOut, status_code=201)
async def create_view(
    *,
    payload: SavedViewCreate,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Create a new saved metrics view configuration.
    JA: 新しい保存済みメトリクスビュー設定を作成する。
    """
    cfg = _validate_config(payload.config)
    await _check_config_servers(db, current_user, cfg)
    await _check_share_permission(db, current_user, payload.share_scope, payload.shared_user_ids)

    count = len((await db.execute(select(SavedView).where(SavedView.owner_id == current_user.id))).scalars().all())
    if count >= _MAX_VIEWS_PER_USER:
        raise HTTPException(status_code=422, detail=f"i18n:views.too_many?max={_MAX_VIEWS_PER_USER}")

    view = SavedView(
        owner_id=current_user.id,
        name=payload.name,
        config=json.dumps(cfg, ensure_ascii=False),
        share_scope=payload.share_scope,
        shared_user_ids=json.dumps(payload.shared_user_ids, ensure_ascii=False),
    )
    db.add(view)
    audit_service.record(
        db,
        "metrics_view.create",
        actor=current_user,
        target=payload.name,
        detail={"share_scope": payload.share_scope},
    )
    await db.commit()
    await db.refresh(view)
    return _to_out(view, current_user.display_name or current_user.username)


@router.patch("/{view_id}", response_model=SavedViewOut)
async def update_view(
    *,
    view_id: str,
    payload: SavedViewUpdate,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Update an existing saved metrics view (owner or admin only).
    JA: 既存の保存済みメトリクスビューを更新する（所有者または管理者のみ）。
    """
    view = (await db.execute(select(SavedView).where(SavedView.id == view_id))).scalar_one_or_none()
    if view is None:
        raise HTTPException(status_code=404, detail="i18n:views.not_found")
    is_admin = getattr(current_user, "role", "user") == "admin"
    if view.owner_id != current_user.id and not is_admin:
        raise HTTPException(status_code=403, detail="i18n:views.not_owner")

    if payload.config is not None:
        cfg = _validate_config(payload.config)
        await _check_config_servers(db, current_user, cfg)
        view.config = json.dumps(cfg, ensure_ascii=False)
    new_scope = payload.share_scope if payload.share_scope is not None else view.share_scope
    new_shared = (
        payload.shared_user_ids if payload.shared_user_ids is not None else _shared_user_ids(view.shared_user_ids)
    )
    if payload.share_scope is not None or payload.shared_user_ids is not None:
        await _check_share_permission(db, current_user, new_scope, new_shared)
        view.share_scope = new_scope
        view.shared_user_ids = json.dumps(new_shared, ensure_ascii=False)
    if payload.name is not None:
        view.name = payload.name

    audit_service.record(
        db,
        "metrics_view.update",
        actor=current_user,
        target=view.name,
        detail={"view_id": view_id},
    )
    await db.commit()
    await db.refresh(view)
    return _to_out(view)


@router.delete("/{view_id}", status_code=204)
async def delete_view(
    *,
    view_id: str,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Delete a saved metrics view (owner or admin only).
    JA: 保存済みメトリクスビューを削除する（所有者または管理者のみ）。
    """
    view = (await db.execute(select(SavedView).where(SavedView.id == view_id))).scalar_one_or_none()
    if view is None:
        raise HTTPException(status_code=404, detail="i18n:views.not_found")
    is_admin = getattr(current_user, "role", "user") == "admin"
    if view.owner_id != current_user.id and not is_admin:
        raise HTTPException(status_code=403, detail="i18n:views.not_owner")
    audit_service.record(
        db,
        "metrics_view.delete",
        actor=current_user,
        target=view.name,
        detail={"view_id": view_id},
    )
    await db.delete(view)
    await db.commit()
