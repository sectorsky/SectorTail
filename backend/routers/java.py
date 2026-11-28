# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Java runtime management router.
JA: Javaランタイム管理ルーター。

Provides endpoints for querying installed Java runtimes, downloading official JDKs,
determining required Java version for Minecraft versions, and deleting unused runtimes.
"""

import os

from core.config import settings
from core.dependencies import AdminUser, CurrentUser, DbSession
from fastapi import APIRouter, HTTPException
from services import permission_service as perms
from services.java_manager import (
    SUPPORTED_JAVA_LTS_VERSIONS,
    delete_java,
    get_java_major_from_identifier,
    get_java_usage_counts,
    get_java_usage_details,
    get_os_arch,
    get_required_java,
    list_installed_javas,
    start_java_download_task,
)

router = APIRouter()


@router.get("/installed")
async def installed_javas(*, db: DbSession, current_user: CurrentUser):
    """
    EN: List installed Java runtimes including active server usage counts and scoped server details.
    JA: インストール済みJavaランタイム一覧を取得する（使用サーバー数および権限範囲内の使用サーバー詳細を含む）。
    """
    javas = await list_installed_javas()
    usage = await get_java_usage_counts(db)
    allowed = None if getattr(current_user, "role", "user") == "admin" else await perms.allowed_server_ids(db, current_user)
    usage_details = await get_java_usage_details(db, allowed_server_ids=allowed)
    for j in javas:
        v_name = j.get("version", "")
        major = j.get("major")
        count = usage.get(v_name, 0)
        lookup_keys = [v_name]
        if major is not None:
            count = max(count, usage.get(str(major), 0), usage.get(f"jdk-{major}", 0))
            lookup_keys.extend([str(major), f"jdk-{major}"])
        j["server_count"] = count
        seen_ids: set[str] = set()
        servers_list: list[dict[str, str]] = []
        for k in lookup_keys:
            for srv in usage_details.get(k, []):
                if srv["id"] not in seen_ids:
                    seen_ids.add(srv["id"])
                    servers_list.append(srv)
        j["servers"] = servers_list
    return {"javas": javas, "supported_lts": list(SUPPORTED_JAVA_LTS_VERSIONS)}


def _enqueue_java_download(major: int) -> dict:
    """
    EN: Validate requested Java major version and queue background JDK installation via TaskManager.
    JA: 指定 Java メジャーバージョンを検証し、TaskManager 経由でバックグラウンド JDK ダウンロードを開始する。
    """
    if major < 8 or major > 99:
        raise HTTPException(status_code=400, detail="i18n:java.error.invalid_version")
    if get_os_arch()[0] == "termux":
        raise HTTPException(status_code=400, detail="i18n:java.termux_hint")
    target = os.path.join(settings.JAVA_DIR, f"jdk-{major}")
    task = start_java_download_task(major, target)
    return {"success": True, "task_id": task.id, "major": major}


@router.post("/download")
async def download_java_version(*, body: dict, current_user: AdminUser):
    """
    EN: Schedule asynchronous download and installation for a Java major version from JSON body.
    JA: リクエストボディで指定された Java メジャーバージョンの非同期ダウンロード・導入を開始する。
    """
    try:
        major = int(body.get("version", 25))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="i18n:java.error.invalid_version") from exc
    return _enqueue_java_download(major)


@router.post("/download/{major}")
async def download_java_major(*, major: int, current_user: AdminUser):
    """
    EN: Schedule asynchronous download and installation for the Java major version in the path.
    JA: パスで指定された Java メジャーバージョンの非同期ダウンロード・導入を開始する。
    """
    return _enqueue_java_download(major)


@router.delete("/{version}")
async def remove_java_version(*, version: str, db: DbSession, current_user: AdminUser):
    """
    EN: Delete a managed Java runtime, rejecting deletion if currently referenced by any server.
    JA: 指定されたJavaランタイムを削除する。いずれかのサーバーで使用中の場合は拒否する。
    """
    usage = await get_java_usage_counts(db)
    major = get_java_major_from_identifier(version)
    count = usage.get(version, 0)
    if major is not None:
        count = max(count, usage.get(str(major), 0), usage.get(f"jdk-{major}", 0))
    if count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"i18n:api.java.in_use_by_servers?count={count}",
        )
    try:
        success = delete_java(version)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    if not success:
        raise HTTPException(status_code=404, detail="i18n:api.java.not_found")
    return {"success": True}


@router.get("/required")
async def required_java(mc_version: str = "1.21.1", server_type: str = ""):
    """
    EN: Return recommended Java major version for the specified Minecraft release and server platform type.
    JA: 指定されたMinecraftバージョンおよびサーバー種別に推奨されるJavaメジャーバージョンを返す。
    """
    major = get_required_java(mc_version, server_type=server_type)
    return {
        "mc_version": mc_version,
        "server_type": server_type,
        "java_version": major,
        "required_major": major,
        "supported_lts": list(SUPPORTED_JAVA_LTS_VERSIONS),
    }
