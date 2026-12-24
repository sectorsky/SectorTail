# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automation API router providing CRUD, import/export, previews, dry runs, approvals, and manual runs.
JA: オートメーションの CRUD・入出力・プレビュー・ドライラン・承認・手動実行を提供する API ルーター。
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Annotated, Any, List, Optional

from core.dependencies import CurrentUser, DbSession
from core.logging import get_logger
from core.security import require_reauth
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from models import AutomationConfirmation, AutomationExecutionLog, AutomationProfile, MinecraftServer, ServerGroup, User
from pydantic import ValidationError
from schemas import (
    AutomationConfirmationOut,
    AutomationCreate,
    AutomationCronPreviewRequest,
    AutomationDraftDryRunRequest,
    AutomationDryRunRequest,
    AutomationExecutionLogOut,
    AutomationExternalEvent,
    AutomationOut,
    AutomationPreviewRequest,
    AutomationRunNowRequest,
)
from services import audit_service
from services import permission_service as perms
from services.audit_service import AuditAction
from services.automation_engine.cron_utils import (
    build_cron_from_fields,
    next_runs_for_schedule,
    parse_cron_to_fields,
    validate_cron,
)
from services.automation_engine.definitions import EXTERNAL_EVENT_KINDS, get_definitions
from services.automation_engine.describe import (
    describe_conditions,
    describe_execution_control,
    describe_schedule,
    describe_trigger,
)

# EN: Discord notification template definitions referenced by client UI forms.
# JA: クライアント UI フォームが参照する Discord 通知テンプレート定義。
from services.automation_engine.discord_templates import DISCORD_TEMPLATES
from services.automation_engine.dry_run_simulator import simulate_profile_dry_run
from services.automation_engine.loader import (
    AutomationValidationError,
    context_availability,
    dump_definition,
    foreign_server_ids,
    load_definition,
    pin_server_scope,
    validate_definition,
)
from services.automation_engine.models import AutomationDefinition, ScheduleTrigger, default_notification_mode
from services.automation_engine.state_tracker import AutomationStateTracker
from services.automation_engine.task_definitions import (
    get_all_tasks,
    get_task_categories,
)
from services.automation_engine.task_normalize import (
    DEFAULT_META as TASK_DEFAULT_META,
)
from services.automation_engine.task_normalize import (
    GROUP_SCOPE_TASKS,
    GROUP_TASKS,
    contains_world_reset,
    parse_tasks_field,
    resolve_task_type,
    visible_params,
)
from services.automation_scope import (
    TASK_SERVER_PERMISSIONS,
    AutomationScope,
    holds_on_all,
    resolve_scope,
    scope_of,
)
from services.world_reset.errors import WorldResetError
from services.world_reset.options import parse_options
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

logger = get_logger("app.automations")
router = APIRouter()

EXPORT_FORMAT_VERSION = 2


# -----------------------------------------------------------
# EN: Shared access, validation, and conversion helpers
# JA: 権限確認・検証・変換の共通ヘルパー
# -----------------------------------------------------------


async def _require_global_perm(db: AsyncSession, current_user, key: str) -> None:
    """
    EN: Verify global permission for user, bypassing check for administrators.
    JA: ユーザーのグローバル権限を検証し、管理者の場合はチェックを短絡通過させる。
    """
    if getattr(current_user, "role", "user") == "admin":
        return
    if not await perms.user_has_permission(db, current_user, key):
        raise HTTPException(403, detail=f"i18n:auth.permission_required?key={key}")


async def _require_server_perm(db: AsyncSession, current_user, server_id: str, key: str) -> None:
    """
    EN: Verify server-scoped permission for user, bypassing check for administrators.
    JA: ユーザーのサーバー単位権限を検証し、管理者の場合はチェックを短絡通過させる。
    """
    if getattr(current_user, "role", "user") == "admin":
        return
    # EN: Evaluate server permission composite (individual allow/deny, groups, and role scopes).
    # JA: サーバー個別権限、グループ権限、ロール権限を合成評価する。
    if not await perms.user_has_server_permission(db, current_user, key, server_id):
        raise HTTPException(403, detail=f"i18n:api.servers.forbidden_scope?key={key}")


# EN: Changing or running an automation of a group acts on servers through someone else's rule, so both rights are needed.
# JA: グループのオートメーションの変更・実行は、他者の設定を通じてサーバーを操作し得るため、両方の権限を必要とする。
_GROUP_ACTIONS = {
    "read": ("server.automation.read",),
    "write": ("server.automation.write",),
    "execute": ("server.automation.write", "server.automation.execute"),
}


async def _require_access(db: AsyncSession, current_user: User, scope: AutomationScope, action: str) -> None:
    """
    EN: Require a server-scoped permission, the same permission on every member of a group, or for global automations
        menu.automation.read / administrator rights.
    JA: サーバー単位の権限を要求する。グループでは全メンバーに対する同じ権限を、全体オートメーションでは閲覧に
        menu.automation.read、変更・実行に管理者権限を要求する。
    """
    if scope.group_id:
        if not await holds_on_all(db, current_user, scope.member_ids, _GROUP_ACTIONS[action]):
            raise HTTPException(403, detail="i18n:api.automation.group_permission_required")
    elif scope.server_id:
        await _require_server_perm(db, current_user, scope.server_id, f"server.automation.{action}")
    elif action == "read":
        await _require_global_perm(db, current_user, "menu.automation.read")
    elif getattr(current_user, "role", "user") != "admin":
        raise HTTPException(403, detail="i18n:api.automation.global_admin_only")


async def _resolve_automation(db: AsyncSession, automation_id: str) -> AutomationProfile:
    """
    EN: Fetch an automation by ID or raise HTTP 404 with a localized key.
    JA: ID でオートメーションを取得し、存在しない場合はローカライズキー付きで HTTP 404 を送出する。
    """
    row = await db.execute(select(AutomationProfile).where(AutomationProfile.id == automation_id))
    profile = row.scalar_one_or_none()
    if not profile:
        raise HTTPException(404, detail="i18n:api.automation.not_found")
    return profile


async def _require_any_automation_access(
    current_user: CurrentUser,
    db: DbSession,
) -> User:
    """
    EN: Allow administrators, users with menu.automation.read, or users holding server-scoped automation permissions.
    JA: 管理者、menu.automation.read 保持者、またはいずれかのサーバーで automation 権限を持つユーザーに定義・プレビュー参照を許可する。
    """
    if getattr(current_user, "role", "user") == "admin":
        return current_user
    if await perms.user_has_permission(db, current_user, "menu.automation.read"):
        return current_user
    server_ids = (await db.execute(select(MinecraftServer.id))).scalars().all()
    for sid in server_ids:
        if await perms.user_has_server_permission(db, current_user, "server.automation.read", sid):
            return current_user
        if await perms.user_has_server_permission(db, current_user, "server.automation.write", sid):
            return current_user
    raise HTTPException(403, detail="i18n:auth.permission_required?key=menu.automation.read")


async def _validate_task_permissions(
    db: AsyncSession,
    current_user: User,
    tasks_raw: Any,
    scope: AutomationScope,
) -> None:
    """
    EN: Validate per-task URL safety against SSRF and enforce server/global permissions matching each task type.
    JA: 各タスクの URL の SSRF 安全性を検証し、非管理者に対してタスク種別ごとの実行先権限を強制する。
    """
    from services import webhook_guard

    server_id = scope.server_id
    parsed_tasks = parse_tasks_field(tasks_raw, server_id)
    is_admin = getattr(current_user, "role", "user") == "admin"

    for t in parsed_tasks:
        ttype = resolve_task_type(t.get("task_type") or t.get("type"))
        params = t.get("params") if isinstance(t.get("params"), dict) else {}

        if ttype in ("webhook", "http_request"):
            url = str(params.get("url") or "").strip()
            if url:
                ok, _ = await webhook_guard.validate_webhook_url(url, resolve_dns=False)
                if not ok:
                    raise HTTPException(400, detail="i18n:api.settings.invalid_webhook_url")
        elif ttype == "discord_send":
            wh_url = str(params.get("webhook_url") or "").strip()
            if wh_url:
                ok, _ = await webhook_guard.validate_webhook_url(wh_url, resolve_dns=False)
                if not ok:
                    raise HTTPException(400, detail="i18n:api.settings.invalid_webhook_url")
            ch_id = str(params.get("channel_id") or "").strip()
            if ch_id and not re.match(r"^\d{17,20}$", ch_id):
                raise HTTPException(400, detail="i18n:automation.validation.discord_channel_invalid")
        elif ttype == "world_reset":
            await _validate_world_reset(db, t, server_id)

        if is_admin:
            continue

        target_sid = str(t.get("server_id") or params.get("server_id") or server_id or "").strip()
        if ttype in GROUP_TASKS:
            if not await holds_on_all(db, current_user, scope.member_ids, TASK_SERVER_PERMISSIONS[ttype]):
                raise HTTPException(403, detail="i18n:api.automation.group_permission_required")
        elif ttype in TASK_SERVER_PERMISSIONS and target_sid:
            for req_perm in TASK_SERVER_PERMISSIONS[ttype]:
                await _require_server_perm(db, current_user, target_sid, req_perm)
        elif ttype == "clone_server":
            await _require_global_perm(db, current_user, "server.create")
            if target_sid:
                await _require_server_perm(db, current_user, target_sid, "server.read")
            if bool(params.get("overwrite_existing_by_name", False)):
                new_name = str(params.get("new_name") or "").strip()
                if new_name:
                    existing_srv = (
                        await db.execute(select(MinecraftServer).where(MinecraftServer.name == new_name))
                    ).scalar_one_or_none()
                    if existing_srv is not None:
                        await _require_server_perm(db, current_user, existing_srv.id, "server.settings.write")
                        await _require_server_perm(db, current_user, existing_srv.id, "server.file.write")


async def _validate_world_reset(db: AsyncSession, task: dict[str, Any], server_id: Optional[str]) -> None:
    """
    EN: Reject reset settings that could never run on the target server.
    JA: 対象サーバーでは実行できないリセット設定を保存時に拒否する。
    """
    target_id = str(task.get("server_id") or server_id or "").strip()
    server = await db.get(MinecraftServer, target_id) if target_id else None
    if server is None:
        raise HTTPException(400, detail="i18n:api.world_reset.server_required")
    try:
        parse_options(visible_params(task), server.server_type)
    except WorldResetError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


async def _require_reauth_for_world_reset(
    request: Request, current_user: User, tasks_raw: Any, server_id: Optional[str]
) -> None:
    """
    EN: Demand step-up reauthentication before anything that lets an automation erase a world.
    JA: オートメーションによるワールドの消去につながる操作の前に、再認証を要求する。
    """
    if contains_world_reset(tasks_raw, server_id):
        await require_reauth(current_user, request.headers.get("X-Reauth-Token"))


def _check_script_task_permission(current_user, tasks_raw: Any, server_id: Optional[str] = None) -> None:
    """
    EN: Restrict registration and execution of host OS script tasks to administrators.
    JA: ホスト OS スクリプトを実行するタスクの登録・編集・実行を管理者ロールのみに限定する。
    """
    if getattr(current_user, "role", "user") == "admin":
        return
    parsed_tasks = parse_tasks_field(tasks_raw, server_id)
    if any(t.get("task_type") == "script" for t in parsed_tasks):
        raise HTTPException(403, detail="i18n:api.automation.script_admin_only")


def _validate_scope(definition: AutomationDefinition, tasks: list[dict[str, Any]], scope: AutomationScope) -> None:
    """
    EN: Validate the definition and reject servers and actions that lie outside the automation's scope.
    JA: 定義を検証し、所属先の範囲外にあるサーバーやアクションを拒否する。
    """
    server_id = scope.server_id
    types = {resolve_task_type(task.get("task_type") or task.get("type")) for task in tasks}
    if scope.group_id:
        if types - GROUP_SCOPE_TASKS:
            raise HTTPException(403, detail="i18n:api.automation.group_task_forbidden")
        for task in tasks:
            params = task.get("params") if isinstance(task.get("params"), dict) else {}
            targets = {str(ref).strip() for ref in (task.get("server_id"), params.get("server_id")) if ref}
            if targets - set(scope.member_ids):
                raise HTTPException(403, detail="i18n:api.automation.outside_group")
    elif types & GROUP_TASKS:
        raise HTTPException(400, detail="i18n:api.automation.group_task_only")
    if server_id:
        for task in tasks:
            if resolve_task_type(task.get("task_type")) in ("automation_enable", "automation_disable"):
                raise HTTPException(403, detail="i18n:api.automation.global_task_forbidden_in_server_scope")
            params = task.get("params") if isinstance(task.get("params"), dict) else {}
            explicit = {str(ref).strip() for ref in (task.get("server_id"), params.get("server_id")) if ref}
            if explicit - {server_id}:
                raise HTTPException(403, detail="i18n:api.automation.cross_server_target_forbidden")
        if foreign_server_ids(definition, server_id):
            raise HTTPException(403, detail="i18n:api.automation.cross_server_target_forbidden")
        pin_server_scope(definition, server_id)
    try:
        validate_definition(definition, server_id, scope.member_ids if scope.group_id else None)
    except AutomationValidationError as exc:
        raise HTTPException(400, detail=f"i18n:{exc.key}") from exc


def _definition_of(payload: AutomationDefinition) -> AutomationDefinition:
    return AutomationDefinition(trigger=payload.trigger, conditions=payload.conditions, execution=payload.execution)


def _to_out(profile: AutomationProfile) -> AutomationOut:
    definition = load_definition(profile)
    return AutomationOut(
        trigger=definition.trigger,
        conditions=definition.conditions,
        execution=definition.execution,
        id=profile.id,
        server_id=profile.server_id,
        group_id=profile.group_id,
        name=profile.name,
        tasks=json.loads(profile.tasks or "[]"),
        is_enabled=profile.is_enabled,
        notification_center_mode=profile.notification_center_mode,
        last_run=profile.last_run,
        created_at=profile.created_at,
    )


async def _authorize_write(
    request: Request, db: AsyncSession, current_user: User, payload: AutomationCreate, scope: AutomationScope
) -> AutomationDefinition:
    """
    EN: Run every permission and safety check required before storing an automation.
    JA: オートメーションの保存前に必要な権限確認と安全性検証をすべて行う。
    """
    await _require_access(db, current_user, scope, "write")
    _check_script_task_permission(current_user, payload.tasks, scope.server_id)
    definition = _definition_of(payload)
    _validate_scope(definition, payload.tasks, scope)
    await _validate_task_permissions(db, current_user, payload.tasks, scope)
    await _require_reauth_for_world_reset(request, current_user, payload.tasks, scope.server_id)
    return definition


async def _store_new(
    request: Request,
    db: AsyncSession,
    current_user: User,
    payload: AutomationCreate,
    scope: AutomationScope,
    audit_detail: dict[str, Any],
) -> AutomationOut:
    """
    EN: Authorize, insert, audit, and activate a new automation.
    JA: 権限を確認して新しいオートメーションを登録し、監査記録と有効化まで行う。
    """
    definition = await _authorize_write(request, db, current_user, payload, scope)
    profile = AutomationProfile(
        server_id=scope.server_id,
        group_id=scope.group_id,
        name=payload.name,
        tasks=json.dumps(payload.tasks, ensure_ascii=False),
        is_enabled=payload.is_enabled,
        notification_center_mode=payload.notification_center_mode
        or default_notification_mode(definition.trigger.type),
        **dump_definition(definition),
    )
    db.add(profile)
    await db.flush()
    _audit(db, request, current_user, AuditAction.AUTOMATION_PROFILE_CREATE, profile, audit_detail)
    await db.commit()
    await db.refresh(profile)
    _record_lifecycle_event("registered", profile)
    await _reload(request)
    return _to_out(profile)


def _audit(
    db: AsyncSession,
    request: Request,
    current_user: User,
    action: Any,
    profile: Any,
    detail: Optional[dict[str, Any]] = None,
) -> None:
    audit_service.record(
        db,
        action,
        actor=current_user,
        target=profile.name,
        detail={
            "profile_id": profile.id,
            **({"server_group_id": profile.group_id} if getattr(profile, "group_id", None) else {}),
            **(detail or {}),
        },
        request=request,
        server_id=profile.server_id,
    )


def _record_lifecycle_event(kind: str, profile: AutomationProfile) -> None:
    AutomationStateTracker.instance().record_event(
        "", f"automation.{kind}", meta={"automation_id": profile.id, "automation_name": profile.name}
    )


async def _reload(request: Request) -> None:
    service = getattr(request.app.state, "automation", None)
    if service is not None:
        await service.reload_from_db()


# -----------------------------------------------------------
# EN: CRUD endpoints
# JA: CRUD エンドポイント
# -----------------------------------------------------------


@router.get("", response_model=List[AutomationOut])
async def list_automations(
    *, server_id: Optional[str] = None, group_id: Optional[str] = None, db: DbSession, current_user: CurrentUser
):
    """
    EN: List automations of one server or one server group, or global automations when neither is given.
    JA: 指定したサーバーまたはサーバーグループのオートメーション一覧を返す。どちらも未指定なら全体用の一覧を返す。
    """
    scope = await resolve_scope(db, server_id, group_id)
    await _require_access(db, current_user, scope, "read")
    belongs = and_(
        AutomationProfile.server_id.is_not_distinct_from(scope.server_id),
        AutomationProfile.group_id.is_not_distinct_from(scope.group_id),
    )
    rows = await db.execute(select(AutomationProfile).where(belongs).order_by(AutomationProfile.created_at.desc()))
    items: list[AutomationOut] = []
    for profile in rows.scalars().all():
        try:
            items.append(_to_out(profile))
        except ValueError as exc:
            # EN: One unreadable row must not hide every other automation.
            # JA: 読み込めない 1 件のために、他のオートメーションまで表示できなくなることを防ぐ。
            logger.error("Automation %s has an unreadable definition: %s", profile.id, str(exc))
    return items


@router.post("", response_model=AutomationOut)
async def create_automation(
    *,
    payload: AutomationCreate,
    request: Request,
    server_id: Optional[str] = None,
    group_id: Optional[str] = None,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Create an automation for a server, for a server group, or for SectorTail as a whole.
    JA: サーバー、サーバーグループ、または SectorTail 全体のオートメーションを作成する。
    """
    return await _store_new(request, db, current_user, payload, await resolve_scope(db, server_id, group_id), {})


@router.patch("/{automation_id}", response_model=AutomationOut)
async def update_automation(
    *,
    automation_id: str,
    payload: AutomationCreate,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Replace an automation's definition; an omitted notification mode keeps the stored value.
    JA: オートメーションの定義を更新する。通知表示モードの省略時は保存済みの値を維持する。
    """
    profile = await _resolve_automation(db, automation_id)
    definition = await _authorize_write(request, db, current_user, payload, await scope_of(db, profile))
    for column, value in dump_definition(definition).items():
        setattr(profile, column, value)
    profile.name = payload.name
    profile.tasks = json.dumps(payload.tasks, ensure_ascii=False)
    profile.is_enabled = payload.is_enabled
    profile.schedule_checked_at = datetime.now(timezone.utc)
    if payload.notification_center_mode is not None:
        profile.notification_center_mode = payload.notification_center_mode
    _audit(db, request, current_user, AuditAction.AUTOMATION_PROFILE_UPDATE, profile)
    await db.commit()
    await db.refresh(profile)
    _record_lifecycle_event("updated", profile)
    await _reload(request)
    return _to_out(profile)


@router.delete("/{automation_id}")
async def delete_automation(*, automation_id: str, request: Request, db: DbSession, current_user: CurrentUser):
    """
    EN: Delete an automation. Its execution history is kept.
    JA: オートメーションを削除する。実行履歴は保持される。
    """
    profile = await _resolve_automation(db, automation_id)
    await _require_access(db, current_user, await scope_of(db, profile), "write")
    _audit(db, request, current_user, AuditAction.AUTOMATION_PROFILE_DELETE, profile)
    await db.delete(profile)
    await db.commit()
    await _reload(request)
    return {"message": "Deleted"}


@router.patch("/{automation_id}/toggle")
async def toggle_automation(*, automation_id: str, request: Request, db: DbSession, current_user: CurrentUser):
    """
    EN: Toggle whether an automation is enabled.
    JA: オートメーションの有効・無効を切り替える。
    """
    profile = await _resolve_automation(db, automation_id)
    scope = await scope_of(db, profile)
    await _require_access(db, current_user, scope, "write")
    if not profile.is_enabled:
        if scope.group_id:
            # EN: It may have been turned off because a server left the group, or the user may lack an action's right.
            # JA: サーバーがグループから外れて無効になっている場合や、アクションの権限を持たない場合がある。
            _validate_scope(load_definition(profile), parse_tasks_field(profile.tasks), scope)
            await _validate_task_permissions(db, current_user, profile.tasks, scope)
        if contains_world_reset(profile.tasks, profile.server_id):
            await _validate_task_permissions(db, current_user, profile.tasks, scope)
            await _require_reauth_for_world_reset(request, current_user, profile.tasks, profile.server_id)
        # EN: Times that passed while the automation was off are not missed runs.
        # JA: 無効だった間に過ぎた予定は、取りこぼしとして扱わない。
        profile.schedule_checked_at = datetime.now(timezone.utc)
    profile.is_enabled = not profile.is_enabled
    _audit(
        db, request, current_user, AuditAction.AUTOMATION_PROFILE_TOGGLE, profile, {"is_enabled": profile.is_enabled}
    )
    await db.commit()
    await _reload(request)
    return {"is_enabled": profile.is_enabled}


@router.post("/{automation_id}/duplicate", response_model=AutomationOut)
async def duplicate_automation(*, automation_id: str, request: Request, db: DbSession, current_user: CurrentUser):
    """
    EN: Copy an automation into the same scope as a disabled automation.
    JA: オートメーションを同じ範囲内に無効状態で複製する。
    """
    profile = await _resolve_automation(db, automation_id)
    source = _to_out(profile)
    payload = AutomationCreate(
        name=f"{source.name[:120]} (Copy)",
        trigger=source.trigger,
        conditions=source.conditions,
        execution=source.execution,
        tasks=source.tasks,
        is_enabled=False,
        notification_center_mode=source.notification_center_mode,
    )
    return await _store_new(
        request, db, current_user, payload, await scope_of(db, profile), {"duplicated_from": source.id}
    )


@router.get("/{automation_id}/export")
async def export_automation(*, automation_id: str, db: DbSession, current_user: CurrentUser) -> dict[str, Any]:
    """
    EN: Export a portable JSON definition.
    JA: 再利用可能な JSON 形式で定義をエクスポートする。
    """
    profile = await _resolve_automation(db, automation_id)
    await _require_access(db, current_user, await scope_of(db, profile), "read")
    exported = _to_out(profile).model_dump(
        mode="json", exclude={"id", "server_id", "group_id", "last_run", "created_at"}
    )
    return {"format_version": EXPORT_FORMAT_VERSION, **exported}


@router.post("/import", response_model=AutomationOut)
async def import_automation(
    *,
    payload: Annotated[dict[str, Any], Body()],
    request: Request,
    server_id: Optional[str] = None,
    group_id: Optional[str] = None,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Import an exported JSON definition. Other format versions are rejected instead of being guessed.
    JA: エクスポートした JSON 定義を取り込む。形式バージョンが異なる場合は推測せず拒否する。
    """
    body = dict(payload)
    if body.pop("format_version", None) != EXPORT_FORMAT_VERSION:
        raise HTTPException(400, detail="i18n:api.automation.import_version_unsupported")
    try:
        automation = AutomationCreate.model_validate(body)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    scope = await resolve_scope(db, server_id, group_id)
    return await _store_new(request, db, current_user, automation, scope, {"imported": True})


# -----------------------------------------------------------
# EN: Manual run, dry run, and history endpoints
# JA: 手動実行・ドライラン・履歴エンドポイント
# -----------------------------------------------------------


@router.post("/{automation_id}/run-now")
async def run_now(
    *,
    automation_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
    payload: Annotated[Optional[AutomationRunNowRequest], Body()] = None,
):
    """
    EN: Run an automation immediately. If conditions still apply unless bypass_conditions is set.
    JA: オートメーションを即時実行する。bypass_conditions を指定しない限り If 条件は適用される。
    """
    profile = await _resolve_automation(db, automation_id)
    scope = await scope_of(db, profile)
    await _require_access(db, current_user, scope, "execute")
    _check_script_task_permission(current_user, profile.tasks, profile.server_id)
    await _validate_task_permissions(db, current_user, profile.tasks, scope)
    options = payload or AutomationRunNowRequest()
    is_test = options.run_mode == "test_safe"
    in_background = not is_test and (
        contains_world_reset(profile.tasks, profile.server_id)
        or any(task["task_type"] in GROUP_TASKS for task in parse_tasks_field(profile.tasks))
    )
    if not is_test:
        await _require_reauth_for_world_reset(request, current_user, profile.tasks, profile.server_id)
        _record_lifecycle_event("manual_run", profile)
    service = request.app.state.automation
    run = service.run_now(
        automation_id, run_mode=options.run_mode, bypass_conditions=options.bypass_conditions
    )
    # EN: Announcements, backups, and group operations outlast an HTTP request, so the notification center has the result.
    # JA: 予告・退避・グループの操作は HTTP リクエストより長くかかるため、結果は通知センターで知らせる。
    outcome = service.run_in_background(run) if in_background else await run
    _audit(
        db,
        request,
        current_user,
        AuditAction.AUTOMATION_PROFILE_DRY_RUN if is_test else AuditAction.AUTOMATION_PROFILE_RUN,
        profile,
        {"run_mode": options.run_mode, "bypass_conditions": options.bypass_conditions},
    )
    await db.commit()
    return {"message": "queued", "run_mode": options.run_mode, **(outcome or {})}


async def _simulate(
    request: Request, db: AsyncSession, current_user: User, profile: Any, options: AutomationDryRunRequest
) -> dict[str, Any]:
    service = getattr(request.app.state, "automation", None)
    result = await simulate_profile_dry_run(
        db,
        profile,
        options,
        live_tracker=service.tracker if service is not None else AutomationStateTracker.instance(),
        run_history_status=getattr(service, "_run_history_status", {}),
    )
    _audit(
        db,
        request,
        current_user,
        AuditAction.AUTOMATION_PROFILE_DRY_RUN,
        profile,
        {
            "bypass_conditions": options.bypass_conditions,
            "mock_server_status": options.mock_server_status,
            "mock_events": options.mock_events,
        },
    )
    await db.commit()
    return result


@router.post("/{automation_id}/dry-run")
async def dry_run_automation(
    *,
    automation_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
    payload: Annotated[Optional[AutomationDryRunRequest], Body()] = None,
):
    """
    EN: Simulate a saved automation without modifying production state.
    JA: 本番状態を一切変更せずに、保存済みオートメーションをシミュレーションする。
    """
    profile = await _resolve_automation(db, automation_id)
    await _require_access(db, current_user, await scope_of(db, profile), "read")
    return await _simulate(request, db, current_user, profile, payload or AutomationDryRunRequest())


@router.post("/dry-run/draft")
async def dry_run_draft(
    *,
    payload: AutomationDraftDryRunRequest,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Simulate an unsaved automation draft.
    JA: 未保存のオートメーション下書きをシミュレーションする。
    """
    scope = await resolve_scope(db, payload.server_id, payload.group_id)
    await _require_access(db, current_user, scope, "read")
    definition = _definition_of(payload)
    _validate_scope(definition, payload.tasks, scope)
    draft = SimpleNamespace(
        id="__draft__",
        name=payload.name or "Draft",
        server_id=scope.server_id,
        group_id=scope.group_id,
        tasks=json.dumps(payload.tasks, ensure_ascii=False),
        is_enabled=payload.is_enabled,
        **dump_definition(definition),
    )
    return await _simulate(request, db, current_user, draft, payload.dry_run)


@router.get("/executions", response_model=List[AutomationExecutionLogOut])
async def list_execution_logs(
    *,
    server_id: Optional[str] = None,
    group_id: Optional[str] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    db: DbSession,
    current_user: Annotated[User, Depends(_require_any_automation_access)],
):
    """
    EN: List persisted automation execution history logs filtered by scope and permissions. History of a server group is
        returned only when that group is asked for; once the group is gone, administrators find it in the full list.
    JA: 実行権限およびスコープに応じた永続化済みオートメーション実行履歴ログ一覧を取得する。サーバーグループの履歴は、
        そのグループを指定したときだけ返す。グループの削除後は、管理者向けの全体の一覧に含める。
    """
    stmt = select(AutomationExecutionLog).order_by(
        AutomationExecutionLog.started_at.desc(),
        AutomationExecutionLog.id.desc(),
    )
    scope = await resolve_scope(db, server_id, group_id)
    is_admin = getattr(current_user, "role", "user") == "admin"
    if scope.group_id:
        await _require_access(db, current_user, scope, "read")
        stmt = stmt.where(AutomationExecutionLog.group_id == scope.group_id)
    elif is_admin:
        stmt = stmt.where(
            or_(AutomationExecutionLog.group_id.is_(None), AutomationExecutionLog.group_id.not_in(select(ServerGroup.id)))
        )
    else:
        stmt = stmt.where(AutomationExecutionLog.group_id.is_(None))
    if server_id:
        await _require_server_perm(db, current_user, server_id, "server.automation.read")
        stmt = stmt.where(AutomationExecutionLog.server_id == server_id)
    elif not is_admin and not scope.group_id:
        has_global = await perms.user_has_permission(db, current_user, "menu.automation.read")
        allowed_ids = await perms.allowed_server_ids(db, current_user, "server.automation.read")
        if has_global and allowed_ids is not None:
            stmt = stmt.where(
                (AutomationExecutionLog.server_id.is_(None))
                | (AutomationExecutionLog.server_id.in_(list(allowed_ids)))
            )
        elif not has_global and allowed_ids is not None:
            stmt = stmt.where(AutomationExecutionLog.server_id.in_(list(allowed_ids)))
        elif not has_global:
            stmt = stmt.where(AutomationExecutionLog.server_id.is_not(None))
    rows = (await db.execute(stmt.limit(limit))).scalars().all()
    return list(rows)


@router.get("/{automation_id}/executions", response_model=List[AutomationExecutionLogOut])
async def list_automation_executions(
    *,
    automation_id: str,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: List execution history of one automation.
    JA: 指定したオートメーションの実行履歴一覧を取得する。
    """
    profile = await _resolve_automation(db, automation_id)
    await _require_access(db, current_user, await scope_of(db, profile), "read")
    rows = await db.execute(
        select(AutomationExecutionLog)
        .where(AutomationExecutionLog.profile_id == automation_id)
        .order_by(AutomationExecutionLog.started_at.desc(), AutomationExecutionLog.id.desc())
        .limit(limit)
    )
    return list(rows.scalars().all())


# -----------------------------------------------------------
# EN: Approval endpoints
# JA: 承認エンドポイント
# -----------------------------------------------------------


async def _serialize_confirmations(
    db: AsyncSession,
    rows: list[AutomationConfirmation],
) -> list[AutomationConfirmationOut]:
    """
    EN: Hydrate confirmation rows with resolved profile and server display names for API output.
    JA: 承認レコードへプロファイル名およびサーバー表示名を付与して API 出力形式へ整形する。
    """
    profile_ids = {r.profile_id for r in rows if r.profile_id}
    server_ids = {r.server_id for r in rows if r.server_id}

    profiles_map: dict[str, str] = {}
    if profile_ids:
        pres = await db.execute(
            select(AutomationProfile.id, AutomationProfile.name).where(AutomationProfile.id.in_(profile_ids))
        )
        profiles_map = {str(pid): str(name) for pid, name in pres.all()}

    servers_map: dict[str, str] = {}
    if server_ids:
        sres = await db.execute(
            select(MinecraftServer.id, MinecraftServer.display_name, MinecraftServer.name).where(
                MinecraftServer.id.in_(server_ids)
            )
        )
        servers_map = {str(sid): str(dname or name) for sid, dname, name in sres.all()}

    out: list[AutomationConfirmationOut] = []
    for row in rows:
        out.append(
            AutomationConfirmationOut(
                id=row.id,
                profile_id=row.profile_id,
                profile_name=profiles_map.get(row.profile_id, ""),
                server_id=row.server_id,
                server_name=servers_map.get(row.server_id or "", ""),
                status=row.status,
                requested_at=row.requested_at,
                expires_at=row.expires_at,
                decided_by=row.decided_by or "",
                decided_at=row.decided_at,
            )
        )
    return out


@router.get("/confirmations", response_model=List[AutomationConfirmationOut])
async def list_confirmations(
    *,
    request: Request,
    server_id: Optional[str] = None,
    group_id: Optional[str] = None,
    status: Optional[str] = None,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: List pending or resolved automation confirmation requests within permitted scope. Requests of a server group are
        returned only when that group is asked for.
    JA: 権限範囲内の承認待ちおよび決定済みスケジュール実行承認リクエスト一覧を返す。サーバーグループの分は、
        そのグループを指定したときだけ返す。
    """
    scope = await resolve_scope(db, server_id, group_id)
    if scope.group_id:
        await _require_access(db, current_user, scope, "read")
    elif server_id:
        await _require_server_perm(db, current_user, server_id, "server.automation.read")
    elif getattr(current_user, "role", "user") != "admin":
        await _require_global_perm(db, current_user, "menu.automation.read")

    sched = getattr(request.app.state, "automation", None)
    if sched is not None and hasattr(sched, "expire_confirmations"):
        await sched.expire_confirmations(db)

    stmt = (
        select(AutomationConfirmation)
        .join(AutomationProfile, AutomationProfile.id == AutomationConfirmation.profile_id)
        .where(AutomationProfile.group_id.is_not_distinct_from(scope.group_id))
        .order_by(AutomationConfirmation.requested_at.desc())
    )
    if server_id:
        stmt = stmt.where(AutomationConfirmation.server_id == server_id)
    if status:
        stmt = stmt.where(AutomationConfirmation.status == status)
    res = await db.execute(stmt.limit(100))
    rows = list(res.scalars().all())

    if scope.is_global and getattr(current_user, "role", "user") != "admin":
        permitted: list[AutomationConfirmation] = []
        for row in rows:
            if row.server_id and await perms.user_has_server_permission(
                db, current_user, "server.automation.read", row.server_id
            ):
                permitted.append(row)
        rows = permitted

    return await _serialize_confirmations(db, rows)


async def _load_confirmation_and_authorize(
    db: AsyncSession,
    confirmation_id: str,
    current_user: User,
) -> tuple[AutomationConfirmation, AutomationProfile]:
    """
    EN: Fetch confirmation record, verify execution permission, and return paired profile.
    JA: 承認レコードと対象プロファイルを取得し、実行承認権限を検証する。
    """
    res = await db.execute(select(AutomationConfirmation).where(AutomationConfirmation.id == confirmation_id))
    conf = res.scalar_one_or_none()
    if not conf:
        raise HTTPException(404, detail="i18n:api.automation.confirmation_not_found")
    profile = await _resolve_automation(db, conf.profile_id)
    scope_server = conf.server_id or profile.server_id
    if profile.group_id:
        scope = await scope_of(db, profile)
        await _require_access(db, current_user, scope, "execute")
        await _validate_task_permissions(db, current_user, profile.tasks, scope)
    elif scope_server:
        await _require_server_perm(db, current_user, scope_server, "server.automation.execute")
    else:
        if getattr(current_user, "role", "user") != "admin":
            raise HTTPException(403, detail="i18n:api.automation.global_admin_only")
    _check_script_task_permission(current_user, profile.tasks, scope_server)
    return conf, profile


async def _authorize_approval(
    request: Request, db: AsyncSession, current_user: User, profile: AutomationProfile
) -> None:
    if contains_world_reset(profile.tasks, profile.server_id):
        await _validate_task_permissions(db, current_user, profile.tasks, await scope_of(db, profile))
        await _require_reauth_for_world_reset(request, current_user, profile.tasks, profile.server_id)


@router.post("/confirmations/{confirmation_id}/approve", response_model=AutomationConfirmationOut)
async def approve_confirmation(
    *,
    confirmation_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Approve a pending automation confirmation request and immediately dispatch the profile execution.
    JA: 承認待ちのスケジュール実行リクエストを承認し、対象プロファイルのタスクを即時実行する。
    """
    conf, profile = await _load_confirmation_and_authorize(db, confirmation_id, current_user)
    await _authorize_approval(request, db, current_user, profile)
    sched = getattr(request.app.state, "automation", None)
    if sched is None or not hasattr(sched, "approve_confirmation"):
        raise HTTPException(503, detail="i18n:api.automation.unavailable")

    ok, updated, reason = await sched.approve_confirmation(
        db,
        confirmation_id,
        decided_by=current_user.username,
    )
    if not ok:
        status_code = 409 if reason in ("already_decided", "expired") else 404
        raise HTTPException(status_code, detail=f"i18n:api.automation.confirmation_{reason}")

    audit_service.record(
        db,
        action="automation_confirmation_approve",
        actor=current_user,
        target=profile.name,
        server_id=conf.server_id or profile.server_id,
        detail={"confirmation_id": conf.id, "profile_id": profile.id},
        request=request,
    )
    await db.commit()
    return (await _serialize_confirmations(db, [updated]))[0]


@router.post("/confirmations/{confirmation_id}/reject", response_model=AutomationConfirmationOut)
async def reject_confirmation(
    *,
    confirmation_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Reject a pending automation confirmation request without executing profile tasks.
    JA: 承認待ちのスケジュール実行リクエストを拒否し、プロファイルタスクを実行せずに終了する。
    """
    conf, profile = await _load_confirmation_and_authorize(db, confirmation_id, current_user)
    sched = getattr(request.app.state, "automation", None)
    if sched is None or not hasattr(sched, "reject_confirmation"):
        raise HTTPException(503, detail="i18n:api.automation.unavailable")

    ok, updated, reason = await sched.reject_confirmation(
        db,
        confirmation_id,
        decided_by=current_user.username,
    )
    if not ok:
        status_code = 409 if reason in ("already_decided", "expired") else 404
        raise HTTPException(status_code, detail=f"i18n:api.automation.confirmation_{reason}")

    audit_service.record(
        db,
        action="automation_confirmation_reject",
        actor=current_user,
        target=profile.name,
        server_id=conf.server_id or profile.server_id,
        detail={"confirmation_id": conf.id, "profile_id": profile.id},
        request=request,
    )
    await db.commit()
    return (await _serialize_confirmations(db, [updated]))[0]


# -----------------------------------------------------------
# EN: Definitions, previews, and external events
# JA: 定義情報・プレビュー・外部イベント
# -----------------------------------------------------------


@router.get("/definitions")
async def get_automation_definitions(
    *,
    current_user: Annotated[User, Depends(_require_any_automation_access)],
) -> dict[str, Any]:
    """
    EN: Return the event, condition, operator, and task catalog used by the editors.
    JA: 編集画面が利用するイベント・条件・演算子・タスクの定義一式を返す。
    """
    return {
        **get_definitions(),
        "task_categories": get_task_categories(),
        "tasks": get_all_tasks(),
        "task_default_meta": dict(TASK_DEFAULT_META),
        "discord_templates": list(DISCORD_TEMPLATES),
    }


@router.post("/cron/preview")
async def preview_cron(
    *,
    payload: AutomationCronPreviewRequest,
    db: DbSession,
    # EN: Cron preview allows menu.automation.read or server-scoped automation users.
    # JA: Cron プレビューには menu.automation.read またはサーバー単位スケジュール権限を許可する。
    current_user: Annotated[User, Depends(_require_any_automation_access)],
) -> dict[str, Any]:
    """
    EN: Validate cron expression, returning human-readable description and upcoming run timestamps.
    JA: Cron 式を検証し、自然文による説明および次回実行予定時刻一覧を返す。
    """
    from services.automation_engine.tz_utils import get_app_timezone

    if payload.fields:
        cron5, seconds, year = build_cron_from_fields(payload.fields)
    else:
        cron5 = (payload.cron or "0 3 * * *").strip()
        seconds = payload.seconds or "0"
        year = payload.year or "*"
    ok, reason = validate_cron(cron5)
    tz_resolved = (payload.timezone or "").strip() or await get_app_timezone(db)
    schedule = ScheduleTrigger(
        kind="cron",
        cron=cron5,
        seconds=str(seconds),
        year=str(year),
        timezone=tz_resolved,
    )
    description = describe_schedule(schedule)
    next_runs = next_runs_for_schedule(schedule.to_dict(), count=payload.count or 5) if ok else []
    return {
        "valid": ok,
        "reason": reason,
        "cron": cron5,
        "seconds": seconds,
        "year": year,
        "fields": parse_cron_to_fields(cron5, seconds=str(seconds), year=str(year)),
        "description": description,
        "next_runs": next_runs,
    }


@router.post("/preview")
async def preview_automation(
    *,
    payload: AutomationPreviewRequest,
    db: DbSession,
    # EN: Preview allows menu.automation.read or any server-scoped automation permission.
    # JA: プレビューには menu.automation.read またはサーバー単位のオートメーション権限を許可する。
    current_user: Annotated[User, Depends(_require_any_automation_access)],
) -> dict[str, Any]:
    """
    EN: Summarize an unsaved definition with its next runs and the run context available to placeholders.
    JA: 未保存の定義について、要約・次回実行予定・プレースホルダーで利用できる情報を返す。
    """
    from services.automation_engine.tz_utils import get_app_timezone

    definition = _definition_of(payload)
    trigger = definition.trigger
    next_runs: list[str] = []
    if isinstance(trigger, ScheduleTrigger):
        schedule = {
            **trigger.to_dict(),
            "timezone": trigger.timezone.strip() or await get_app_timezone(db),
            "start_at": definition.execution.start_at,
            "end_at": definition.execution.end_at,
        }
        next_runs = next_runs_for_schedule(schedule, count=payload.count)
    return {
        "trigger": describe_trigger(trigger),
        "conditions": describe_conditions(definition.conditions),
        "execution": describe_execution_control(definition.execution),
        "next_runs": next_runs,
        "context": context_availability(definition, parse_tasks_field(payload.tasks, payload.server_id)),
    }


@router.post("/events")
async def push_external_event(
    *,
    payload: AutomationExternalEvent,
    db: DbSession,
    current_user: CurrentUser,
) -> dict[str, Any]:
    """
    EN: Record an external event so automations listening for it fire once.
    JA: 外部イベントを記録し、待ち受けているオートメーションを 1 回だけ発火させる。
    """
    await _require_access(db, current_user, AutomationScope(server_id=payload.server_id or None), "write")
    kind = payload.kind.removeprefix("external.")
    if kind not in EXTERNAL_EVENT_KINDS:
        raise HTTPException(400, detail="i18n:api.automation.unknown_event")
    value = "" if payload.value is None else payload.value
    meta = {"value": value, "detail": payload.detail or str(value)[:300]}
    tracker = AutomationStateTracker.instance()
    # EN: The empty scope serves global automations that listen for events from any server.
    # JA: 空の範囲への記録は、サーバーを問わず待ち受ける全体オートメーション向け。
    for scope in dict.fromkeys(("", payload.server_id or "")):
        tracker.record_event(scope, f"external.{kind}", meta=meta)
    return {"accepted": True}
