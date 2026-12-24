# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Where an automation belongs: one server, one server group, or SectorTail as a whole. An automation of a group may
    touch every member, so its permissions are asked for on all of them, never on just one.
JA: オートメーションの所属先（1 台のサーバー、サーバーグループ、SectorTail 全体）を扱う。グループのオートメーションは
    全メンバーに影響し得るため、権限は必ず全メンバーに対して確認する。
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from typing import Any, Optional

from fastapi import HTTPException
from models import AutomationProfile, MinecraftServer, ServerGroup, User
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services import permission_service as perms
from services.automation_engine.task_normalize import GROUP_TASKS, parse_tasks_field, resolve_task_type

# EN: Permissions that an action needs on the server it acts on. Group actions need them on every member.
# JA: アクションの対象サーバーに必要な権限。グループ用のアクションでは全メンバーに必要となる。
TASK_SERVER_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "server_start": ("server.lifecycle.start",),
    "server_stop": ("server.lifecycle.stop",),
    "server_restart": ("server.lifecycle.restart",),
    "server_force_stop": ("server.lifecycle.force_stop",),
    "server_force_restart": ("server.lifecycle.force_stop", "server.lifecycle.restart"),
    "command": ("server.console.write",),
    "backup_run_profile": ("server.backup.create",),
    "world_reset": ("server.settings.write",),
    "group_start": ("server.lifecycle.start",),
    "group_stop": ("server.lifecycle.stop",),
    "group_restart": ("server.lifecycle.restart",),
}


@dataclass(frozen=True)
class AutomationScope:
    server_id: Optional[str] = None
    group_id: Optional[str] = None
    member_ids: tuple[str, ...] = ()

    @property
    def is_global(self) -> bool:
        return self.server_id is None and self.group_id is None


async def member_ids_of(db: AsyncSession, group_id: str) -> tuple[str, ...]:
    rows = await db.execute(
        select(MinecraftServer.id)
        .where(MinecraftServer.group_id == group_id)
        .order_by(MinecraftServer.group_position.asc(), MinecraftServer.id.asc())
    )
    return tuple(rows.scalars().all())


async def resolve_scope(
    db: AsyncSession, server_id: Optional[str] = None, group_id: Optional[str] = None
) -> AutomationScope:
    """
    EN: Build the scope named by a request. A server and a group at once is contradictory and refused.
    JA: リクエストで指定された所属先を組み立てる。サーバーとグループの同時指定は矛盾するため拒否する。
    """
    if server_id and group_id:
        raise HTTPException(400, detail="i18n:api.automation.scope_conflict")
    if group_id:
        if await db.get(ServerGroup, group_id) is None:
            raise HTTPException(404, detail="i18n:api.server_groups.not_found")
        return AutomationScope(group_id=group_id, member_ids=await member_ids_of(db, group_id))
    return AutomationScope(server_id=server_id or None)


async def scope_of(db: AsyncSession, profile: AutomationProfile) -> AutomationScope:
    return await resolve_scope(db, profile.server_id, profile.group_id)


async def holds_on_all(db: AsyncSession, user: User, server_ids: Collection[str], permissions: Iterable[str]) -> bool:
    """
    EN: Whether the user holds every permission on every server. False without any server.
    JA: 全サーバーに対して全権限を持つかを返す。サーバーが 1 台もない場合は False を返す。
    """
    if not server_ids:
        return False
    if getattr(user, "role", "user") == "admin":
        return True
    for permission in permissions:
        for server_id in server_ids:
            if not await perms.user_has_server_permission(db, user, permission, server_id):
                return False
    return True


async def readable_group_ids(db: AsyncSession, user: User) -> set[str]:
    """
    EN: Groups whose automations the user may read, which takes the permission on every member.
    JA: 利用者がオートメーションを閲覧できるグループ。全メンバーに対する権限を必要とする。
    """
    members: dict[str, list[str]] = {}
    rows = await db.execute(
        select(MinecraftServer.group_id, MinecraftServer.id).where(MinecraftServer.group_id.is_not(None))
    )
    for group_id, server_id in rows.all():
        members.setdefault(str(group_id), []).append(server_id)
    return {
        group_id for group_id, ids in members.items() if await holds_on_all(db, user, ids, ("server.automation.read",))
    }


def member_permissions(profiles: Iterable[AutomationProfile]) -> set[str]:
    """
    EN: Permissions a server's owner has to hold before these automations may act on that server as a new member.
    JA: サーバーを新しいメンバーとして加える前に、そのサーバーに対して必要となる権限。これらのオートメーションが
        実行できる操作をもとに決める。
    """
    needed: set[str] = set()
    for profile in profiles:
        needed.add("server.automation.write")
        for task in _tasks(profile.tasks):
            if task["task_type"] in GROUP_TASKS:
                needed.update(TASK_SERVER_PERMISSIONS[task["task_type"]])
    return needed


def _tasks(raw: Any) -> list[dict[str, Any]]:
    return [{**task, "task_type": resolve_task_type(task.get("task_type"))} for task in parse_tasks_field(raw)]
