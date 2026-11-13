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
from services.java_manager import (
    SUPPORTED_JAVA_LTS_VERSIONS,
    delete_java,
    download_java,
    get_java_major_from_identifier,
    get_java_usage_counts,
    get_required_java,
    list_installed_javas,
)

router = APIRouter()


@router.get("/installed")
async def installed_javas(*, db: DbSession, current_user: CurrentUser):
    """
    EN: List installed Java runtimes including active server usage counts.
    JA: インストール済みJavaランタイム一覧を取得する（各ランタイムの使用サーバー数を含む）。
    """
    javas = await list_installed_javas()
    usage = await get_java_usage_counts(db)
    for j in javas:
        v_name = j.get("version", "")
        major = j.get("major")
        count = usage.get(v_name, 0)
        if major is not None:
            count = max(count, usage.get(str(major), 0), usage.get(f"jdk-{major}", 0))
        j["server_count"] = count
    return {"javas": javas, "supported_lts": list(SUPPORTED_JAVA_LTS_VERSIONS)}


@router.post("/download")
async def download_java_version(*, body: dict, current_user: AdminUser):
    """
    EN: Download and install a specified Java major version into the managed runtime directory.
    JA: 指定されたJavaメジャーバージョンを管理対象ランタイムディレクトリにダウンロード・展開する。
    """
    java_ver = body.get("version", 25)
    target = os.path.join(settings.JAVA_DIR, f"jdk-{java_ver}")
    success = await download_java(int(java_ver), target)
    return {"success": success}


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
