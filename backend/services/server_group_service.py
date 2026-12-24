# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server groups: servers that belong together, such as a Bedrock server and its companion, in the order they start.
    A group is shared by everyone, so changing one needs permission for every server it touches, including those of
    another group that a server is taken from.
JA: サーバーグループ。統合版サーバーとその補助のように、一緒に使うサーバーを起動順にまとめる。グループは全員に共通の
    ため、変更には関係するサーバーすべての権限を必要とする。ほかのグループから移す場合は、移動元のサーバーも含む。
"""

from __future__ import annotations

import asyncio
from typing import Any, Iterable, Optional, Sequence

from core.i18n_helper import _i18n_param
from fastapi import HTTPException, Request
from models import AutomationConfirmation, AutomationExecutionLog, AutomationProfile, MinecraftServer, ServerGroup, User
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from services import audit_service, server_group_runner
from services import permission_service as perms
from services.automation_engine.loader import collect_referenced_server_ids, load_definition
from services.automation_scope import holds_on_all, member_permissions
from services.notification_service import NotificationService
from services.server_order_service import server_order_clauses

MAX_MEMBERS = 50
_EDIT_PERMISSION = "server.update"

# EN: Two edits at once could each take a server from the other, so they run one after another.
# JA: 同時に編集すると互いのサーバーを取り合うおそれがあるため、編集は 1 件ずつ行う。
_edit_lock = asyncio.Lock()


async def group_members(db: AsyncSession, group_ids: Iterable[str]) -> dict[str, list[MinecraftServer]]:
    """
    EN: Servers of each group in starting order.
    JA: 各グループに属するサーバーを、起動する順に返す。
    """
    wanted = [group_id for group_id in dict.fromkeys(group_ids) if group_id]
    members: dict[str, list[MinecraftServer]] = {group_id: [] for group_id in wanted}
    if wanted:
        rows = await db.execute(
            select(MinecraftServer)
            .where(MinecraftServer.group_id.in_(wanted))
            .order_by(MinecraftServer.group_position.asc(), *server_order_clauses())
        )
        for server in rows.scalars():
            members[str(server.group_id)].append(server)
    return members


async def may_use_all(db: AsyncSession, user: User, servers: Iterable[MinecraftServer], permission: str) -> bool:
    """
    EN: Whether the user holds the permission for every one of these servers. False for none at all.
    JA: 渡されたサーバーすべてに権限を持つかを返す。サーバーが 1 台もない場合は False を返す。
    """
    checked = False
    for server in servers:
        checked = True
        if user.role != "admin" and not await perms.user_has_server_permission(db, user, permission, server.id):
            return False
    return checked


async def visible_members(db: AsyncSession, user: User, members: Sequence[MinecraftServer]) -> list[MinecraftServer]:
    allowed = await perms.allowed_server_ids(db, user)
    return [server for server in members if perms.server_scope_allows(allowed, server.id)]


async def get_group(db: AsyncSession, group_id: str) -> ServerGroup:
    """
    EN: Load a group or answer 404.
    JA: グループを取得する。存在しない場合は 404 を返す。
    """
    group = await db.get(ServerGroup, group_id, populate_existing=True)
    if group is None:
        raise HTTPException(404, detail="i18n:api.server_groups.not_found")
    return group


async def describe_group(
    db: AsyncSession, user: User, group: ServerGroup, members: Sequence[MinecraftServer]
) -> Optional[dict[str, Any]]:
    """
    EN: What the user may know about a group, or None when they can see none of its servers.
    JA: 利用者に見せてよいグループの情報を返す。属するサーバーを 1 台も見られない場合は None を返す。
    """
    visible = await visible_members(db, user, members)
    if not visible:
        return None
    run = server_group_runner.latest_run(group.id)
    visible_ids = {server.id for server in visible}
    return {
        "id": group.id,
        "name": group.name,
        "revision": group.revision,
        "ready_timeout_seconds": group.ready_timeout_seconds,
        "server_ids": [server.id for server in visible],
        "has_hidden_servers": len(visible) < len(members),
        "can_edit": await may_use_all(db, user, members, _EDIT_PERMISSION),
        "automations": await _automation_counts(db, user, group.id, members),
        "run": None
        if run is None
        else {
            **server_group_runner.describe_run(run, visible_ids),
            "can_cancel": run.status == server_group_runner.RUNNING and await may_cancel(db, user, run, members),
        },
    }


async def _automations_of(db: AsyncSession, group_ids: Iterable[str]) -> list[AutomationProfile]:
    rows = await db.execute(
        select(AutomationProfile)
        .where(AutomationProfile.group_id.in_(list(group_ids)))
        .order_by(AutomationProfile.created_at.asc())
    )
    return list(rows.scalars().all())


async def _automation_counts(
    db: AsyncSession, user: User, group_id: str, members: Sequence[MinecraftServer]
) -> Optional[dict[str, Any]]:
    """
    EN: How many automations the group has, or None when the user may not read them.
    JA: グループのオートメーションの件数を返す。閲覧できない場合は None を返す。
    """
    ids = [server.id for server in members]
    if not await holds_on_all(db, user, ids, ("server.automation.read",)):
        return None
    profiles = await _automations_of(db, [group_id])
    return {
        "total": len(profiles),
        "enabled": sum(profile.is_enabled for profile in profiles),
        "can_edit": await holds_on_all(db, user, ids, ("server.automation.write",)),
    }


async def _refuse_unsafe_additions(
    db: AsyncSession, user: User, group_id: Optional[str], added: Sequence[MinecraftServer]
) -> None:
    """
    EN: An automation of the group will act on every server that joins it, so adding one takes the same permissions as
        writing such an automation for that server.
    JA: 加わったサーバーは、グループのオートメーションの対象になる。そのため、同じ内容のオートメーションを作れる権限を
        そのサーバーに対しても必要とする。
    """
    profiles = await _automations_of(db, [group_id]) if group_id else []
    if profiles and added and not await holds_on_all(db, user, [s.id for s in added], sorted(member_permissions(profiles))):
        raise HTTPException(403, detail="i18n:api.server_groups.automation_forbidden")


async def _disable_broken_automations(db: AsyncSession, group_id: str) -> list[AutomationProfile]:
    """
    EN: Turn off automations of the group that name a server which is not a member any more. The caller commits.
    JA: メンバーでなくなったサーバーを指定しているオートメーションをオフにする。確定は呼び出し元が行う。
    """
    await db.flush()
    members = {server.id for server in (await group_members(db, [group_id]))[group_id]}
    disabled = []
    for profile in await _automations_of(db, [group_id]):
        if not profile.is_enabled:
            continue
        try:
            broken = not set(collect_referenced_server_ids(load_definition(profile), profile)) <= members
        except ValueError:
            continue
        if broken:
            profile.is_enabled = False
            disabled.append(profile)
    return disabled


async def announce_disabled(db: AsyncSession, disabled: Sequence[AutomationProfile]) -> None:
    """
    EN: Explain why automations were turned off, and stop their schedules. Call after the change has been committed.
    JA: オートメーションをオフにした理由を知らせ、予定を止める。変更の確定後に呼び出す。
    """
    for profile in disabled:
        members = (await group_members(db, [profile.group_id]))[profile.group_id]
        await NotificationService.create(
            db,
            type="automation",
            title=f"i18n:automation.notif_group_disabled_title?profile={_i18n_param(profile.name)}",
            message="i18n:automation.notif_group_disabled_message",
            status="failed",
            progress=100,
            member_ids=[server.id for server in members],
        )


async def reload_automations() -> None:
    """
    EN: Make the running scheduler follow a change of groups or their members.
    JA: グループやメンバーの変更を、動作中のスケジューラーに反映する。
    """
    from services.automation_service import get_automation_service

    service = get_automation_service()
    if service is not None:
        await service.reload_from_db()


def _refuse_while_running(group_ids: Iterable[str]) -> None:
    if any(server_group_runner.is_running(group_id) for group_id in group_ids):
        raise HTTPException(409, detail="i18n:api.server_groups.member_busy")


async def may_cancel(
    db: AsyncSession, user: User, run: server_group_runner.GroupRun, members: Sequence[MinecraftServer]
) -> bool:
    """
    EN: Whoever began an operation may cancel it, and so may anyone who could have begun it on the same servers.
    JA: 操作を始めた本人と、同じサーバーに同じ操作を行える人は、操作を中止できる。
    """
    if run.actor_id is not None and run.actor_id == user.id:
        return True
    targets = {server.id for server in run.servers}
    return await may_use_all(db, user, [m for m in members if m.id in targets], f"server.lifecycle.{run.action}")


async def run_action(
    db: AsyncSession, user: User, group_id: str, action: str, *, request: Optional[Request] = None, resume: bool = False
) -> None:
    """
    EN: Start, stop, or restart the members the user may control. With `resume`, carry on where the latest operation gave
        up; the servers it never reached are then the only ones considered.
    JA: 利用者が操作できるメンバーを起動・停止・再起動する。`resume` の場合は直前の操作が止まったところから続け、
        まだ終わっていないサーバーだけを対象とする。
    """
    group = await get_group(db, group_id)
    members = (await group_members(db, [group_id]))[group_id]
    if not await visible_members(db, user, members):
        raise HTTPException(404, detail="i18n:api.server_groups.not_found")
    candidates, permission = members, f"server.lifecycle.{action}"
    if resume:
        run = server_group_runner.latest_run(group_id)
        unfinished = set(run.unfinished_ids) if run is not None else set()
        if run is None or not unfinished:
            raise HTTPException(409, detail="i18n:api.server_groups.nothing_to_start")
        candidates, permission = [m for m in members if m.id in unfinished], f"server.lifecycle.{run.action}"
    targets = [server for server in candidates if await may_use_all(db, user, [server], permission)]
    if not targets:
        raise HTTPException(403, detail="i18n:api.server_groups.no_target")
    try:
        server_group_runner.begin(group, members, action, targets=targets, actor=user)
    except server_group_runner.GroupRunError as refused:
        raise HTTPException(409, detail=f"i18n:api.server_groups.{refused.code}") from None
    audit_service.record(
        db,
        f"server_group_{action}",
        actor=user,
        target=group.name,
        detail={"group_id": group_id, "server_ids": [server.id for server in targets]},
        request=request,
    )
    await db.commit()


async def cancel_action(db: AsyncSession, user: User, group_id: str) -> None:
    """
    EN: Stop the running operation before it reaches the next server.
    JA: 実行中の操作を、次のサーバーへ進む前に中止する。
    """
    await get_group(db, group_id)
    members = (await group_members(db, [group_id]))[group_id]
    run = server_group_runner.latest_run(group_id)
    if run is None or run.status != server_group_runner.RUNNING:
        raise HTTPException(409, detail="i18n:api.server_groups.not_running")
    if not await may_cancel(db, user, run, members):
        raise HTTPException(403, detail="i18n:api.server_groups.no_target")
    server_group_runner.cancel_run(run)


async def list_groups(db: AsyncSession, user: User) -> list[dict[str, Any]]:
    groups = (await db.execute(select(ServerGroup).order_by(ServerGroup.created_at.asc()))).scalars().all()
    members = await group_members(db, [group.id for group in groups])
    described = [await describe_group(db, user, group, members[group.id]) for group in groups]
    return [item for item in described if item is not None]


async def _load_requested_servers(db: AsyncSession, user: User, server_ids: Sequence[str]) -> list[MinecraftServer]:
    if not server_ids or len(server_ids) > MAX_MEMBERS or len(set(server_ids)) != len(server_ids):
        raise HTTPException(400, detail="i18n:api.server_groups.invalid_servers")
    # EN: The scope is checked before existence, so IDs of servers the user cannot see are not confirmed.
    # JA: 存在確認より先に閲覧範囲を確かめ、見る権限のないサーバーの ID が実在するかを知らせない。
    allowed = await perms.allowed_server_ids(db, user)
    if any(not perms.server_scope_allows(allowed, server_id) for server_id in server_ids):
        raise HTTPException(403, detail="i18n:api.server_groups.forbidden")
    rows = await db.execute(select(MinecraftServer).where(MinecraftServer.id.in_(server_ids)))
    by_id = {server.id: server for server in rows.scalars()}
    if len(by_id) != len(server_ids):
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    return [by_id[server_id] for server_id in server_ids]


async def save_group(
    db: AsyncSession,
    user: User,
    *,
    group_id: Optional[str],
    name: str,
    server_ids: Sequence[str],
    ready_timeout_seconds: int,
    revision: Optional[int] = None,
    request: Optional[Request] = None,
) -> ServerGroup:
    """
    EN: Create or change a group. A server leaves the group it was in, and a group left without servers is removed.
    JA: グループを作成または変更する。追加したサーバーは元のグループから外れ、1 台もなくなったグループは削除する。
    """
    async with _edit_lock:
        requested = await _load_requested_servers(db, user, server_ids)
        group = await get_group(db, group_id) if group_id else None
        sources = {str(server.group_id) for server in requested if server.group_id and server.group_id != group_id}
        members = await group_members(db, [*sources, *([group.id] if group else [])])
        affected = {server.id: server for server in [*requested, *(s for group_list in members.values() for s in group_list)]}
        if not await may_use_all(db, user, affected.values(), _EDIT_PERMISSION):
            raise HTTPException(403, detail="i18n:api.server_groups.forbidden")
        if group is not None and revision != group.revision:
            raise HTTPException(409, detail="i18n:api.server_groups.changed_elsewhere")
        _refuse_while_running(members)
        moved = {server.id for server in requested}
        emptied = [key for key in sources if all(server.id in moved for server in members[key])]
        if await _automations_of(db, emptied):
            raise HTTPException(409, detail="i18n:api.server_groups.would_drop_automations")
        await _refuse_unsafe_additions(db, user, group_id, [s for s in requested if s.group_id != group_id])
        for changed_id in members:
            server_group_runner.forget(changed_id)

        created = group is None
        if group is None:
            group = ServerGroup(name=name, ready_timeout_seconds=ready_timeout_seconds)
            db.add(group)
            await db.flush()
        else:
            group.name = name
            group.ready_timeout_seconds = ready_timeout_seconds
            group.revision += 1
            for server in members[group.id]:
                server.group_id, server.group_position = None, 0
        for position, server in enumerate(requested):
            server.group_id, server.group_position = group.id, position
        for source_id in sources:
            if source_id in emptied:
                await _drop_group(db, source_id)
            else:
                await db.execute(
                    update(ServerGroup).where(ServerGroup.id == source_id).values(revision=ServerGroup.revision + 1)
                )
        audit_service.record(
            db,
            audit_service.AuditAction.SERVER_GROUP_CREATE if created else audit_service.AuditAction.SERVER_GROUP_UPDATE,
            actor=user,
            target=name,
            detail={"group_id": group.id, "server_ids": list(server_ids)},
            request=request,
        )
        disabled = [p for key in members if key not in emptied for p in await _disable_broken_automations(db, key)]
        await db.commit()
        await announce_disabled(db, disabled)
        if await _automations_of(db, members):
            await reload_automations()
        return group


async def delete_group(
    db: AsyncSession, user: User, group_id: str, request: Optional[Request] = None, *, expected_automations: int = 0
) -> None:
    """
    EN: Remove the group and its automations; the servers and the history stay. `expected_automations` is how many the
        user has agreed to lose, so that one created since then is never deleted unseen.
    JA: グループとそのオートメーションを削除する。サーバーと実行履歴は残る。`expected_automations` は、利用者が削除に
        同意した件数。確認後に追加されたオートメーションを、知らないうちに削除することを防ぐ。
    """
    async with _edit_lock:
        group = await get_group(db, group_id)
        members = (await group_members(db, [group_id]))[group_id]
        if not await may_use_all(db, user, members, _EDIT_PERMISSION):
            raise HTTPException(403, detail="i18n:api.server_groups.forbidden")
        _refuse_while_running([group_id])
        automations = await _automations_of(db, [group_id])
        if automations and not await holds_on_all(db, user, [s.id for s in members], ("server.automation.write",)):
            raise HTTPException(403, detail="i18n:api.server_groups.automation_forbidden")
        if len(automations) != expected_automations:
            raise HTTPException(409, detail="i18n:api.server_groups.changed_elsewhere")
        name = group.name
        await _drop_group(db, group_id)
        audit_service.record(
            db,
            audit_service.AuditAction.SERVER_GROUP_DELETE,
            actor=user,
            target=name,
            detail={"group_id": group_id, "automations": [profile.name for profile in automations]},
            request=request,
        )
        await db.commit()
        if automations:
            await reload_automations()


async def _drop_group(db: AsyncSession, group_id: str) -> None:
    server_group_runner.forget(group_id)
    owned = select(AutomationProfile.id).where(AutomationProfile.group_id == group_id)
    await db.execute(delete(AutomationConfirmation).where(AutomationConfirmation.profile_id.in_(owned)))
    await db.execute(
        update(AutomationExecutionLog).where(AutomationExecutionLog.profile_id.in_(owned)).values(profile_id=None)
    )
    await db.execute(delete(AutomationProfile).where(AutomationProfile.group_id == group_id))
    await db.execute(
        update(MinecraftServer).where(MinecraftServer.group_id == group_id).values(group_id=None, group_position=0)
    )
    await db.execute(delete(ServerGroup).where(ServerGroup.id == group_id))


async def leave_group(db: AsyncSession, server: MinecraftServer) -> list[AutomationProfile]:
    """
    EN: Take a server that is being deleted out of its group, removing the group when it was the last one. Returns the
        automations that were turned off because they name the server. The caller commits.
    JA: 削除するサーバーをグループから外し、最後の 1 台だった場合はグループも削除する。このサーバーを指定していたために
        オフにしたオートメーションを返す。確定は呼び出し元が行う。
    """
    group_id = server.group_id
    if not group_id:
        return []
    server.group_id, server.group_position = None, 0
    await db.flush()
    if (await group_members(db, [group_id]))[group_id]:
        await db.execute(
            update(ServerGroup).where(ServerGroup.id == group_id).values(revision=ServerGroup.revision + 1)
        )
        return await _disable_broken_automations(db, group_id)
    await _drop_group(db, group_id)
    return []


async def group_labels(db: AsyncSession, servers: Iterable[MinecraftServer]) -> dict[str, str]:
    """
    EN: Names of the groups these servers belong to, by group ID.
    JA: 渡されたサーバーが属するグループの名前を、グループの ID ごとに返す。
    """
    ids = {str(server.group_id) for server in servers if server.group_id}
    if not ids:
        return {}
    rows = await db.execute(select(ServerGroup.id, ServerGroup.name).where(ServerGroup.id.in_(ids)))
    return {group_id: name for group_id, name in rows.all()}
