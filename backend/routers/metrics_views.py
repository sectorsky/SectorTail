"""[第5回追加: 改修9 / 監査 F-37] 保存済みビュー API。

分析画面の表示状態 (サーバー / 期間 / 系列 / 閾値 / タイムゾーン / 粒度) を
名前付きで保存・共有する。

権限設計 (共有範囲を超える情報露出の防止):
  - 作成: config 内の全サーバーに対し server.metrics.read を要求。
    権限の無いサーバーを含むビューは作成させない (存在の推測も防ぐため 403)。
  - 共有 (share_scope="all" / shared_user_ids): 所有者自身が
    metrics.view.share 権限を持つ場合のみ許可。
  - 閲覧: share_scope="private" は所有者 + shared_user_ids + admin のみ。
    share_scope="all" でも、config 内のサーバーに対する server.metrics.read を
    持たないユーザーにはそのビューを返さない (リストからも除外)。
  - 更新 / 削除: 所有者または admin のみ。共有設定の変更は上記権限を再検証。

OS 依存処理なし (Windows / Ubuntu / Termux 共通)。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user
from database import get_db
from models import SavedView
from schemas import SavedViewCreate, SavedViewOut, SavedViewUpdate
from services import audit_service
from services import permission_service as perms

logger = logging.getLogger(__name__)

router = APIRouter()

# config の許可キー (想定外キー・秘匿値の混入を防ぐホワイトリスト)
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
    """config を検証・正規化する (ホワイトリスト方式)。不正は HTTPException。"""
    if not isinstance(raw, dict):
        raise HTTPException(status_code=422, detail="i18n:views.invalid_config")
    cfg: Dict[str, Any] = {}
    for key, value in raw.items():
        if key not in _ALLOWED_CONFIG_KEYS:
            continue  # 未知キーは黙って捨てる (将来拡張の前方互換)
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
            # 閾値は数値のみ (キー名・件数も制限)
            th: Dict[str, float] = {}
            for tk, tv in list(value.items())[:16]:
                if isinstance(tv, (int, float)) and not isinstance(tv, bool):
                    th[str(tk)[:32]] = float(tv)
            cfg[key] = th
        elif isinstance(value, (str, int, float, bool)) or value is None:
            cfg[key] = value
    return cfg


def _shared_user_ids(raw: str) -> List[str]:
    try:
        value = json.loads(raw) if raw else []
        return [str(v) for v in value] if isinstance(value, list) else []
    except (TypeError, json.JSONDecodeError):
        return []


async def _check_config_servers(db: AsyncSession, user, cfg: Dict[str, Any]) -> None:
    """config 内の全サーバーに対する閲覧権限を検証する (非 admin のみ)。"""
    if getattr(user, "role", "user") == "admin":
        return
    for sid in cfg.get("server_ids", []):
        ok = await perms.user_has_server_permission(db, user, "server.metrics.read", sid)
        if not ok:
            raise HTTPException(status_code=403, detail="i18n:views.forbidden_server")


async def _check_share_permission(db: AsyncSession, user, share_scope: str, shared: List[str]) -> None:
    """共有設定の変更には metrics.view.share 権限を要求する (非 admin)。"""
    if share_scope == "private" and not shared:
        return
    if getattr(user, "role", "user") == "admin":
        return
    ok = await perms.user_has_permission(db, user, "metrics.view.share")
    if not ok:
        raise HTTPException(status_code=403, detail="i18n:views.share_forbidden")


def _can_read(view: SavedView, user, cfg_server_ids: List[str], readable: List[str]) -> bool:
    """閲覧可否。owner / admin / 共有対象かつ config サーバー全てが閲覧可能。"""
    if view.owner_id == user.id or getattr(user, "role", "user") == "admin":
        pass  # 所有者/管理者はビュー自体は閲覧可 (サーバーデータは別途 API が保護)
    elif view.share_scope == "all":
        pass
    elif user.id in _shared_user_ids(view.shared_user_ids):
        pass
    else:
        return False
    # 共有範囲を超える情報露出の防止: config のサーバーが 1 つでも
    # 閲覧不可能なら、所有者/admin 以外にはビューを見せない。
    if view.owner_id != user.id and getattr(user, "role", "user") != "admin":
        if any(sid not in readable for sid in cfg_server_ids):
            return False
    return True


def _to_out(view: SavedView, owner_name: str = "") -> SavedViewOut:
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
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """自分が閲覧可能なビュー一覧 (所有 + 共有)。権限外は返さない。"""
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
    payload: SavedViewCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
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
    view_id: str,
    payload: SavedViewUpdate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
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
    view_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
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
