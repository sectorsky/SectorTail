# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Alert rules, incident lifecycle management, and notification capabilities router.
JA: アラートルール、インシデントライフサイクル管理、および通知能力ルーター。

Provides REST endpoints for metric threshold rule configuration, incident listing
and status updates, notification channel capability discovery, and approved manual
action execution with re-authentication and cooldown protection.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Annotated, List, Optional

from core.dependencies import DbSession, ReauthDep
from core.security import require_permission, require_reauth
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from models import AlertIncident, AlertIncidentEntry, AlertRule, AuditLog, MinecraftServer, Notification, User
from schemas import (
    AlertActionApproveRequest,
    AlertActionExecuteRequest,
    AlertCapabilitiesOut,
    AlertChannelTestRequest,
    AlertIncidentDetailOut,
    AlertIncidentEntryOut,
    AlertIncidentOut,
    AlertIncidentsResponse,
    AlertIncidentUpdateRequest,
    AlertRuleCreate,
    AlertRuleDryRunRequest,
    AlertRuleOut,
    AlertRuleSilenceRequest,
    AlertRuleUpdate,
)
from services import alert_engine, alert_notify, alert_service, audit_service
from services import permission_service as perms
from services.audit_service import AuditAction
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

ALLOWED_ACTIONS = ("none", "warning", "backup_proposal", "restart_proposal")
EXECUTABLE_ACTIONS = ("warning", "backup", "restart")
# 手動実行 (特に再起動) のクールダウン (秒)。監査ログで永続判定する。
EXECUTE_COOLDOWN_SECONDS = 300


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_json_list(raw: str, default: List[str]) -> List[str]:
    try:
        value = json.loads(raw) if raw else default
        return value if isinstance(value, list) else default
    except (TypeError, json.JSONDecodeError):
        return default


def _parse_json_dict(raw: str, default: dict) -> dict:
    try:
        value = json.loads(raw) if raw else default
        return value if isinstance(value, dict) else default
    except (TypeError, json.JSONDecodeError):
        return default


def _rule_out(rule: AlertRule) -> AlertRuleOut:
    return AlertRuleOut(
        id=rule.id,
        server_id=rule.server_id,
        name=rule.name or "",
        metric=rule.metric,
        operator=rule.operator,
        threshold=rule.threshold,
        unit=rule.unit or "",
        severity=rule.severity,
        duration_seconds=rule.duration_seconds,
        recover_threshold=rule.recover_threshold,
        cooldown_seconds=rule.cooldown_seconds,
        renotify_interval_seconds=rule.renotify_interval_seconds,
        max_notifications=rule.max_notifications,
        channels=_parse_json_list(rule.channels, ["web"]),
        schedule_config=_parse_json_dict(rule.schedule_config, {}),
        action_config=_parse_json_dict(rule.action_config, {"action": "none"}),
        is_enabled=rule.is_enabled,
        silenced_until=getattr(rule, "silenced_until", None),
        created_by=rule.created_by or "",
        created_at=rule.created_at,
        updated_at=rule.updated_at,
    )


def _validate_rule_fields(
    metric: Optional[str],
    operator: Optional[str],
    severity: Optional[str],
    channels: Optional[List[str]],
    action_config: Optional[dict],
) -> None:
    """
    EN: Validate alert rule field values and raise HTTP 422 with i18n keys on invalid values.
    JA: アラートルールの設定値を検証し、不正な値が存在する場合はHTTP 422とi18nキーを送出する。
    """
    if metric is not None and metric not in alert_engine.SUPPORTED_METRICS:
        raise HTTPException(422, detail=f"i18n:alerts.invalid_metric?value={metric}")
    if operator is not None and operator not in alert_engine.OPERATORS:
        raise HTTPException(422, detail=f"i18n:alerts.invalid_operator?value={operator}")
    if severity is not None and severity not in alert_engine.SEVERITIES:
        raise HTTPException(422, detail=f"i18n:alerts.invalid_severity?value={severity}")
    if channels is not None:
        for ch in channels:
            if ch not in alert_notify.ALL_CHANNELS:
                raise HTTPException(422, detail=f"i18n:alerts.invalid_channel?value={ch}")
    if action_config is not None:
        action = str(action_config.get("action", "none"))
        if action not in ALLOWED_ACTIONS:
            raise HTTPException(422, detail=f"i18n:alerts.invalid_action?value={action}")


async def _check_scope(db: AsyncSession, user, server_id: Optional[str]) -> bool:
    """
    EN: Verify non-admin server scope access (None/global targets require admin role).
    JA: 非管理者ユーザーのサーバースコープ権限を検証する（None/グローバル対象は管理者のみ許可）。
    """
    if getattr(user, "role", "user") == "admin":
        return True
    if server_id is None:
        return False
    allowed = await perms.allowed_server_ids(db, user)
    return perms.server_scope_allows(allowed, server_id)


async def _incident_out(db: AsyncSession, inc: AlertIncident) -> AlertIncidentOut:
    rule_name = ""
    server_name = ""
    if inc.rule_id:
        rule = (await db.execute(select(AlertRule).where(AlertRule.id == inc.rule_id))).scalars().first()
        rule_name = (rule.name or rule.metric) if rule else ""
    if inc.server_id:
        srv = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == inc.server_id))).scalars().first()
        server_name = (srv.display_name or srv.name) if srv else ""
    return AlertIncidentOut(
        id=inc.id,
        rule_id=inc.rule_id,
        server_id=inc.server_id,
        metric=inc.metric or "",
        severity=inc.severity or "warning",
        status=inc.status or "open",
        fired_at=inc.fired_at,
        resolved_at=inc.resolved_at,
        last_notified_at=inc.last_notified_at,
        notify_count=inc.notify_count,
        fire_value=inc.fire_value,
        resolve_value=inc.resolve_value,
        detail=_parse_json_dict(inc.detail, {}),
        assignee_id=inc.assignee_id,
        acknowledged_by=inc.acknowledged_by or "",
        resolved_by=inc.resolved_by or "",
        created_at=inc.created_at,
        rule_name=rule_name,
        server_name=server_name,
    )


# ──────────────────────────────────────────────────────────────
# 通知能力 (設定済みチャネルのみ True)
# ──────────────────────────────────────────────────────────────
@router.get("/capabilities", response_model=AlertCapabilitiesOut)
async def get_alert_capabilities(
    *,
    current_user: Annotated[User, Depends(require_permission("menu.alerts.read"))],
):
    return AlertCapabilitiesOut(channels=await alert_notify.available_channels())


# ──────────────────────────────────────────────────────────────
# アラートルール CRUD
# ──────────────────────────────────────────────────────────────
@router.get("/rules", response_model=List[AlertRuleOut])
async def list_rules(
    *,
    server_id: Annotated[Optional[str], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.rule.read"))],
):
    stmt = select(AlertRule).order_by(AlertRule.created_at.desc())
    if server_id:
        stmt = stmt.where(AlertRule.server_id == server_id)
    rules = (await db.execute(stmt)).scalars().all()
    if getattr(current_user, "role", "user") == "admin":
        return [_rule_out(r) for r in rules]
    allowed = await perms.allowed_server_ids(db, current_user)
    out = []
    for r in rules:
        if r.server_id is None:
            continue  # グローバルルールは admin のみ閲覧
        if perms.server_scope_allows(allowed, r.server_id):
            out.append(_rule_out(r))
    return out


@router.post("/rules", response_model=AlertRuleOut, status_code=201)
async def create_rule(
    *,
    body: AlertRuleCreate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.rule.write"))],
):
    _validate_rule_fields(body.metric, body.operator, body.severity, body.channels, body.action_config)
    if not await _check_scope(db, current_user, body.server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.rule.write")
    if body.server_id is not None:
        srv = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == body.server_id))).scalars().first()
        if srv is None:
            raise HTTPException(404, detail="i18n:api.servers.not_found")
    unit = body.unit or str(alert_engine.METRIC_DEFS.get(body.metric, {}).get("unit", ""))
    rule = AlertRule(
        server_id=body.server_id,
        name=body.name or "",
        metric=body.metric,
        operator=body.operator,
        threshold=body.threshold,
        unit=unit,
        severity=body.severity,
        duration_seconds=body.duration_seconds,
        recover_threshold=body.recover_threshold,
        cooldown_seconds=body.cooldown_seconds,
        renotify_interval_seconds=body.renotify_interval_seconds,
        max_notifications=body.max_notifications,
        channels=json.dumps(body.channels or ["web"], ensure_ascii=False),
        schedule_config=json.dumps(body.schedule_config or {}, ensure_ascii=False),
        action_config=json.dumps(body.action_config or {"action": "none"}, ensure_ascii=False),
        is_enabled=body.is_enabled,
        created_by=getattr(current_user, "username", ""),
    )
    db.add(rule)
    audit_service.record(
        db,
        AuditAction.ALERT_RULE_CREATE,
        actor=current_user,
        target=rule.name or rule.metric,
        detail={
            "metric": rule.metric,
            "operator": rule.operator,
            "threshold": rule.threshold,
            "severity": rule.severity,
            "server_id": rule.server_id,
        },
        request=request,
    )
    await db.commit()
    await db.refresh(rule)
    return _rule_out(rule)


@router.patch("/rules/{rule_id}", response_model=AlertRuleOut)
async def update_rule(
    *,
    rule_id: str,
    body: AlertRuleUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.rule.write"))],
):
    rule = (await db.execute(select(AlertRule).where(AlertRule.id == rule_id))).scalars().first()
    if rule is None:
        raise HTTPException(404, detail="i18n:alerts.rule_not_found")
    if not await _check_scope(db, current_user, rule.server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.rule.write")
    _validate_rule_fields(body.metric, body.operator, body.severity, body.channels, body.action_config)
    data = body.model_dump(exclude_unset=True)
    for key, value in data.items():
        if key in ("channels", "schedule_config", "action_config"):
            setattr(
                rule,
                key,
                json.dumps(value if value is not None else (["web"] if key == "channels" else {}), ensure_ascii=False),
            )
        elif key == "unit" and (value is None or value == ""):
            metric = data.get("metric", rule.metric)
            rule.unit = str(alert_engine.METRIC_DEFS.get(metric, {}).get("unit", ""))
        else:
            setattr(rule, key, value)
    if "metric" in data and not data.get("unit"):
        rule.unit = str(alert_engine.METRIC_DEFS.get(rule.metric, {}).get("unit", ""))
    rule.updated_at = datetime.now(timezone.utc)
    audit_service.record(
        db,
        AuditAction.ALERT_RULE_UPDATE,
        actor=current_user,
        target=rule.name or rule.metric,
        detail={"rule_id": rule.id},
        request=request,
    )
    await db.commit()
    await db.refresh(rule)
    return _rule_out(rule)


@router.delete("/rules/{rule_id}")
async def delete_rule(
    *,
    rule_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.rule.write"))],
):
    rule = (await db.execute(select(AlertRule).where(AlertRule.id == rule_id))).scalars().first()
    if rule is None:
        raise HTTPException(404, detail="i18n:alerts.rule_not_found")
    if not await _check_scope(db, current_user, rule.server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.rule.write")
    audit_service.record(
        db,
        AuditAction.ALERT_RULE_DELETE,
        actor=current_user,
        target=rule.name or rule.metric,
        detail={"rule_id": rule.id},
        request=request,
    )
    await db.delete(rule)
    await db.commit()
    return {"message": "i18n:alerts.rule_deleted"}


@router.post("/rules/{rule_id}/toggle", response_model=AlertRuleOut)
async def toggle_rule(
    *,
    rule_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.rule.write"))],
):
    rule = (await db.execute(select(AlertRule).where(AlertRule.id == rule_id))).scalars().first()
    if rule is None:
        raise HTTPException(404, detail="i18n:alerts.rule_not_found")
    if not await _check_scope(db, current_user, rule.server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.rule.write")
    rule.is_enabled = not rule.is_enabled
    rule.updated_at = datetime.now(timezone.utc)
    audit_service.record(
        db,
        AuditAction.ALERT_RULE_TOGGLE,
        actor=current_user,
        target=rule.name or rule.metric,
        detail={"rule_id": rule.id, "is_enabled": rule.is_enabled},
        request=request,
    )
    await db.commit()
    await db.refresh(rule)
    return _rule_out(rule)


@router.post("/rules/{rule_id}/silence", response_model=AlertRuleOut)
async def silence_rule(
    *,
    rule_id: str,
    body: AlertRuleSilenceRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.rule.write"))],
):
    """
    EN: Temporarily silence an alert rule for N minutes / explicit timestamp or clear silencing.
    JA: アラートルールを指定分数または日時まで一時サイレンス化、あるいは解除する。
    """
    rule = (await db.execute(select(AlertRule).where(AlertRule.id == rule_id))).scalars().first()
    if rule is None:
        raise HTTPException(404, detail="i18n:alerts.rule_not_found")
    if not await _check_scope(db, current_user, rule.server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.rule.write")

    now = datetime.now(timezone.utc)
    if body.clear:
        rule.silenced_until = None
    elif body.silenced_until is not None:
        rule.silenced_until = _utc(body.silenced_until)
    elif body.minutes is not None:
        rule.silenced_until = now + timedelta(minutes=int(body.minutes))
    else:
        rule.silenced_until = now + timedelta(hours=1)
    rule.updated_at = now
    audit_service.record(
        db,
        AuditAction.ALERT_RULE_TOGGLE,
        actor=current_user,
        target=rule.name or rule.metric,
        detail={"rule_id": rule.id, "silenced_until": rule.silenced_until.isoformat() if rule.silenced_until else None},
        request=request,
    )
    await db.commit()
    await db.refresh(rule)
    return _rule_out(rule)


async def _run_rule_dry_run(db: AsyncSession, current_user: User, rule_like) -> dict:
    """
    EN: Evaluate alert rule candidate across visible target servers without persisting DB side effects.
    JA: 副作用なしでアクセス可能サーバー群に対してアラートルール候補の評価結果を集計する。
    """
    from services.app_settings_helper import get_app_setting_int

    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10))
    now = datetime.now(timezone.utc)
    servers = (await db.execute(select(MinecraftServer))).scalars().all()
    is_admin = getattr(current_user, "role", "user") == "admin"
    allowed = None if is_admin else await perms.allowed_server_ids(db, current_user)
    if getattr(rule_like, "server_id", None):
        target_servers = [s for s in servers if s.id == rule_like.server_id]
    else:
        target_servers = [s for s in servers if is_admin or perms.server_scope_allows(allowed, s.id)]
    results = [
        await alert_service.evaluate_rule_for_server(
            db,
            rule_like,
            s.id,
            s.display_name or s.name,
            interval,
            now,
        )
        for s in target_servers
    ]
    return {
        "dry_run": True,
        "side_effects_guaranteed_zero": True,
        "evaluated_at": now.isoformat(),
        "would_fire_count": sum(1 for r in results if r["would_fire"]),
        "results": results,
    }


@router.post("/rules/{rule_id}/dry-run")
async def dry_run_saved_rule(
    *,
    rule_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.rule.read"))],
):
    """
    EN: Side-effect-free dry-run evaluation of an existing saved alert rule against current telemetry.
    JA: 保存済みアラートルールを最新テレメトリに対して副作用なしでドライラン評価する。
    """
    rule = (await db.execute(select(AlertRule).where(AlertRule.id == rule_id))).scalars().first()
    if rule is None:
        raise HTTPException(404, detail="i18n:alerts.rule_not_found")
    if not await _check_scope(db, current_user, rule.server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.rule.read")
    return await _run_rule_dry_run(db, current_user, rule)


@router.post("/rules/dry-run")
async def dry_run_draft_rule(
    *,
    body: AlertRuleDryRunRequest,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.rule.read"))],
):
    """
    EN: Side-effect-free dry-run evaluation for an unsaved draft alert rule configuration.
    JA: 未保存のアラートルール設定下書きを最新テレメトリに対して副作用なしでドライラン評価する。
    """
    _validate_rule_fields(body.metric, body.operator, body.severity, None, None)
    if not await _check_scope(db, current_user, body.server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.rule.read")
    draft = SimpleNamespace(
        id="__draft__",
        server_id=body.server_id,
        name=body.name or "",
        metric=body.metric,
        operator=body.operator,
        threshold=body.threshold,
        unit=body.unit or "",
        severity=body.severity,
        duration_seconds=body.duration_seconds,
        recover_threshold=body.recover_threshold,
        schedule_config=json.dumps(body.schedule_config or {}, ensure_ascii=False),
    )
    return await _run_rule_dry_run(db, current_user, draft)


# ──────────────────────────────────────────────────────────────
# インシデント履歴
# ──────────────────────────────────────────────────────────────
@router.get("/incidents", response_model=AlertIncidentsResponse)
async def list_incidents(
    *,
    response: Response,
    status: Annotated[Optional[str], Query()] = None,
    server_id: Annotated[Optional[str], Query()] = None,
    severity: Annotated[Optional[str], Query()] = None,
    metric: Annotated[Optional[str], Query()] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.incident.read"))],
):
    stmt = select(AlertIncident).order_by(AlertIncident.fired_at.desc())
    if status:
        stmt = stmt.where(AlertIncident.status == status)
    if server_id:
        stmt = stmt.where(AlertIncident.server_id == server_id)
    if severity:
        stmt = stmt.where(AlertIncident.severity == severity)
    if metric:
        stmt = stmt.where(AlertIncident.metric == metric)
    rows = (await db.execute(stmt)).scalars().all()

    is_admin = getattr(current_user, "role", "user") == "admin"
    allowed = None if is_admin else await perms.allowed_server_ids(db, current_user)
    visible = [
        inc
        for inc in rows
        if is_admin or (inc.server_id is not None and perms.server_scope_allows(allowed, inc.server_id))
    ]
    total = len(visible)
    response.headers["X-Total-Count"] = str(total)
    page = visible[offset : offset + limit]
    return AlertIncidentsResponse(
        incidents=[await _incident_out(db, inc) for inc in page],
        total=total,
    )


@router.get("/incidents/{incident_id}", response_model=AlertIncidentDetailOut)
async def get_incident(
    *,
    incident_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.incident.read"))],
):
    inc = (await db.execute(select(AlertIncident).where(AlertIncident.id == incident_id))).scalars().first()
    if inc is None:
        raise HTTPException(404, detail="i18n:alerts.incident_not_found")
    if not await _check_scope(db, current_user, inc.server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.incident.read")
    entries = (
        (
            await db.execute(
                select(AlertIncidentEntry)
                .where(AlertIncidentEntry.incident_id == incident_id)
                .order_by(AlertIncidentEntry.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    return AlertIncidentDetailOut(
        incident=await _incident_out(db, inc),
        entries=[
            AlertIncidentEntryOut(
                id=e.id,
                incident_id=e.incident_id,
                entry_type=e.entry_type,
                actor=e.actor or "",
                body=e.body or "",
                detail=_parse_json_dict(e.detail, {}),
                created_at=e.created_at,
            )
            for e in entries
        ],
    )


@router.patch("/incidents/{incident_id}", response_model=AlertIncidentOut)
async def update_incident(
    *,
    incident_id: str,
    body: AlertIncidentUpdateRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.incident.update"))],
):
    inc = (await db.execute(select(AlertIncident).where(AlertIncident.id == incident_id))).scalars().first()
    if inc is None:
        raise HTTPException(404, detail="i18n:alerts.incident_not_found")
    if not await _check_scope(db, current_user, inc.server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.incident.update")

    actor = getattr(current_user, "username", "")
    now = datetime.now(timezone.utc)

    if body.status is not None:
        new_status = body.status
        if new_status not in alert_service.STATUS_TRANSITIONS:
            raise HTTPException(422, detail=f"i18n:alerts.invalid_status?value={new_status}")
        if not alert_service.is_valid_transition(inc.status, new_status):
            raise HTTPException(
                409,
                detail=f"i18n:alerts.invalid_transition?from={inc.status}&to={new_status}",
            )
        db.add(
            AlertIncidentEntry(
                incident_id=inc.id,
                entry_type="status",
                actor=actor,
                detail=json.dumps({"from": inc.status, "to": new_status}, ensure_ascii=False),
            )
        )
        inc.status = new_status
        if new_status == "acknowledged":
            inc.acknowledged_by = actor
        if new_status in ("resolved", "suppressed"):
            inc.resolved_at = now
            inc.resolved_by = actor

    if body.assignee_id is not None:
        db.add(
            AlertIncidentEntry(
                incident_id=inc.id,
                entry_type="assignee",
                actor=actor,
                detail=json.dumps({"assignee_id": body.assignee_id}, ensure_ascii=False),
            )
        )
        inc.assignee_id = body.assignee_id or None

    if body.comment:
        db.add(
            AlertIncidentEntry(
                incident_id=inc.id,
                entry_type="comment",
                actor=actor,
                body=body.comment[:2000],
            )
        )

    inc.updated_at = now
    audit_service.record(
        db,
        AuditAction.ALERT_INCIDENT_UPDATE,
        actor=current_user,
        target=incident_id,
        detail={"status": body.status, "assignee": body.assignee_id, "has_comment": bool(body.comment)},
        request=request,
    )
    await db.commit()
    await db.refresh(inc)
    return await _incident_out(db, inc)


@router.post("/incidents/{incident_id}/execute")
async def execute_incident_action(
    *,
    incident_id: str,
    body: AlertActionExecuteRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.action.execute"))],
    # EN: Require re-authentication (X-Reauth-Token) for executing destructive incident actions.
    # JA: 破壊的操作を含むインシデント対応の実行に対して再認証（X-Reauth-Token）を必須化する。
    _reauth: ReauthDep,
):
    """
    EN: Execute approved incident action with server scoping, re-authentication, and cooldown.
    JA: サーバースコープ検査、再認証、およびクールダウン制御のもとで承認済みインシデントアクションを実行する。
    """
    if body.action not in EXECUTABLE_ACTIONS:
        raise HTTPException(422, detail=f"i18n:alerts.invalid_action?value={body.action}")
    inc = (await db.execute(select(AlertIncident).where(AlertIncident.id == incident_id))).scalars().first()
    if inc is None:
        raise HTTPException(404, detail="i18n:alerts.incident_not_found")
    if inc.server_id is None:
        raise HTTPException(422, detail="i18n:alerts.invalid_action?value=no_server")
    if not await _check_scope(db, current_user, inc.server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.action.execute")
    # サーバー依存権限をサーバー単位で再評価する (グローバル require_permission だけに頼らない)。
    if getattr(current_user, "role", "user") != "admin":
        ok = await perms.user_has_server_permission(db, current_user, "alert.action.execute", inc.server_id)
        if not ok:
            raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.action.execute")

    server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == inc.server_id))).scalars().first()
    if server is None:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    # クールダウン判定 (監査ログベース)。
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=EXECUTE_COOLDOWN_SECONDS)
    recent = (
        (
            await db.execute(
                select(AuditLog)
                .where(AuditLog.action.in_((AuditAction.ALERT_ACTION_EXECUTE, AuditAction.ALERT_ACTION_APPROVE)))
                .where(AuditLog.target == server.name)
                .where(AuditLog.timestamp >= cutoff)
                .limit(1)
            )
        )
        .scalars()
        .first()
    )
    if recent is not None:
        raise HTTPException(
            429,
            detail=f"i18n:alerts.execute_cooldown?seconds={EXECUTE_COOLDOWN_SECONDS}",
        )

    result = await alert_service.execute_approved_action(
        inc,
        server,
        body.action,
        getattr(current_user, "username", ""),
    )
    db.add(
        AlertIncidentEntry(
            incident_id=inc.id,
            entry_type="action",
            actor=getattr(current_user, "username", ""),
            detail=json.dumps({"action": body.action, "result": result}, ensure_ascii=False)[:2000],
        )
    )
    audit_service.record(
        db,
        AuditAction.ALERT_ACTION_EXECUTE,
        actor=current_user,
        target=server.name,
        detail={"incident_id": inc.id, "action": body.action, "result": result},
        request=request,
    )
    await db.commit()
    return {"message": "i18n:alerts.action_executed", "result": result}


def _map_proposal_to_action(raw: Optional[str]) -> Optional[str]:
    """
    EN: Map proposal type or explicit action keyword to executable remediation action name.
    JA: 自動対応の提案種別または明示アクション名を実効アクション名へ正規化する。
    """
    if not raw:
        return None
    mapping = {
        "backup_proposal": "backup",
        "restart_proposal": "restart",
        "backup": "backup",
        "restart": "restart",
        "warning": "warning",
    }
    return mapping.get(raw)


async def _resolve_incident_proposal_action(
    db: AsyncSession,
    inc: AlertIncident,
    requested: Optional[str],
) -> Optional[str]:
    """
    EN: Determine the proposed executable action from request override, incident timeline, or rule config.
    JA: リクエスト指定、インシデント履歴、またはルール設定から承認対象のアクション種別を特定する。
    """
    mapped = _map_proposal_to_action(requested)
    if mapped:
        return mapped
    entries = (
        (
            await db.execute(
                select(AlertIncidentEntry)
                .where(AlertIncidentEntry.incident_id == inc.id)
                .where(AlertIncidentEntry.entry_type == "action")
                .order_by(AlertIncidentEntry.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    for entry in entries:
        detail = _parse_json_dict(entry.detail, {})
        candidate = _map_proposal_to_action(detail.get("proposal_action") or detail.get("action"))
        if candidate in ("backup", "restart"):
            return candidate
    if inc.rule_id:
        rule = (await db.execute(select(AlertRule).where(AlertRule.id == inc.rule_id))).scalars().first()
        if rule is not None:
            cfg = _parse_json_dict(rule.action_config, {})
            candidate = _map_proposal_to_action(cfg.get("action"))
            if candidate in ("backup", "restart"):
                return candidate
    return None


async def _mark_proposal_notifications(
    db: AsyncSession,
    incident_id: str,
    decision: str,
    action: Optional[str],
) -> None:
    """
    EN: Persist proposal decision inside matching Web notifications so UI state survives page reloads.
    JA: ページ再読込後も提案の承認・却下状態を維持できるよう、対応する Web 通知の detail に結果を反映する。
    """
    notifs = (
        (
            await db.execute(
                select(Notification).where(Notification.type == "alert").order_by(Notification.created_at.desc()).limit(100)
            )
        )
        .scalars()
        .all()
    )
    for n in notifs:
        detail = _parse_json_dict(n.detail, {})
        if detail.get("incident_id") != incident_id:
            continue
        detail["decision"] = decision
        if action:
            detail["resolved_action"] = action
        n.detail = json.dumps(detail, ensure_ascii=False)[:2000]


@router.post("/incidents/{incident_id}/approve")
async def approve_incident_action(
    *,
    incident_id: str,
    body: AlertActionApproveRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("alert.action.approve"))],
    x_reauth_token: Annotated[Optional[str], Header(alias="X-Reauth-Token")] = None,
):
    """
    EN: Approve (with step-up reauth) and run or reject a proposed alert remediation action.
    JA: アラートの自動対応提案を（再認証付きで）承認実行、または却下する。
    """
    inc = (await db.execute(select(AlertIncident).where(AlertIncident.id == incident_id))).scalars().first()
    if inc is None:
        raise HTTPException(404, detail="i18n:alerts.incident_not_found")
    if inc.server_id is None:
        raise HTTPException(422, detail="i18n:alerts.invalid_action?value=no_server")
    if not await _check_scope(db, current_user, inc.server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.action.approve")
    if getattr(current_user, "role", "user") != "admin":
        ok = await perms.user_has_server_permission(db, current_user, "alert.action.approve", inc.server_id)
        if not ok:
            raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=alert.action.approve")

    if inc.status not in alert_service.OPEN_STATUSES:
        raise HTTPException(409, detail="i18n:alerts.incident_already_closed")

    existing_actions = (
        (
            await db.execute(
                select(AlertIncidentEntry)
                .where(AlertIncidentEntry.incident_id == inc.id)
                .where(AlertIncidentEntry.entry_type == "action")
            )
        )
        .scalars()
        .all()
    )
    for existing_entry in existing_actions:
        existing_detail = _parse_json_dict(existing_entry.detail, {})
        if existing_detail.get("decision") in ("approved", "rejected"):
            raise HTTPException(409, detail="i18n:alerts.proposal_already_decided")

    actor = getattr(current_user, "username", "")
    target_action = await _resolve_incident_proposal_action(db, inc, body.action)

    if body.decision == "reject":
        db.add(
            AlertIncidentEntry(
                incident_id=inc.id,
                entry_type="action",
                actor=actor,
                detail=json.dumps(
                    {"action": target_action or "proposal", "decision": "rejected", "result": "rejected"},
                    ensure_ascii=False,
                )[:2000],
            )
        )
        await _mark_proposal_notifications(db, inc.id, "rejected", target_action)
        audit_service.record(
            db,
            AuditAction.ALERT_ACTION_REJECT,
            actor=current_user,
            target=inc.id,
            detail={"incident_id": inc.id, "action": target_action or "proposal"},
            request=request,
        )
        await db.commit()
        return {"decision": "rejected", "message": "i18n:alerts.proposal_rejected"}

    # EN: Require step-up re-authentication when approving remediation execution.
    # JA: 自動対応の承認・実行にはステップアップ再認証を必須とする。
    await require_reauth(current_user=current_user, x_reauth_token=x_reauth_token)

    if target_action not in EXECUTABLE_ACTIONS:
        raise HTTPException(422, detail=f"i18n:alerts.invalid_action?value={body.action or 'unknown'}")

    server = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == inc.server_id))).scalars().first()
    if server is None:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    cutoff = datetime.now(timezone.utc) - timedelta(seconds=EXECUTE_COOLDOWN_SECONDS)
    recent = (
        (
            await db.execute(
                select(AuditLog)
                .where(AuditLog.action.in_((AuditAction.ALERT_ACTION_EXECUTE, AuditAction.ALERT_ACTION_APPROVE)))
                .where(AuditLog.target == server.name)
                .where(AuditLog.timestamp >= cutoff)
                .limit(1)
            )
        )
        .scalars()
        .first()
    )
    if recent is not None:
        raise HTTPException(
            429,
            detail=f"i18n:alerts.execute_cooldown?seconds={EXECUTE_COOLDOWN_SECONDS}",
        )

    result = await alert_service.execute_approved_action(inc, server, target_action, actor)
    db.add(
        AlertIncidentEntry(
            incident_id=inc.id,
            entry_type="action",
            actor=actor,
            detail=json.dumps(
                {"action": target_action, "decision": "approved", "result": result},
                ensure_ascii=False,
            )[:2000],
        )
    )
    await _mark_proposal_notifications(db, inc.id, "approved", target_action)
    audit_service.record(
        db,
        AuditAction.ALERT_ACTION_APPROVE,
        actor=current_user,
        target=server.name,
        detail={"incident_id": inc.id, "action": target_action, "result": result},
        request=request,
    )
    await db.commit()
    return {
        "decision": "approved",
        "action": target_action,
        "result": result,
        "message": "i18n:alerts.proposal_approved",
    }


@router.post("/channels/test")
async def test_alert_channel(
    *,
    body: AlertChannelTestRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("menu.settings.write"))],
):
    """
    EN: Dispatch a test alert notification to SMTP email or generic webhook channel.
    JA: SMTP メールまたは汎用 Webhook 通知チャネルへテストアラートを送信する。
    """
    status_str = await alert_notify.send_test_channel(body.channel)
    audit_service.record(
        db,
        AuditAction.ALERT_CHANNEL_TEST,
        actor=current_user,
        target=body.channel,
        detail={"channel": body.channel, "status": status_str},
        request=request,
    )
    await db.commit()
    return {"ok": status_str == "ok", "status": status_str, "channel": body.channel}
