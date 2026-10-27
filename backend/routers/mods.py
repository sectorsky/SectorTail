"""
Modrinth & CurseForge mod/plugin downloader router
"""

import logging
import os
from typing import Annotated

import httpx
from core.config import settings
from core.dependencies import DbSession
from core.security import require_permission, require_server_permission
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from models import MinecraftServer, User
from services.path_safety import safe_join  # [F-023] インストールファイル名の検証
from sqlalchemy import select

router = APIRouter()
logger = logging.getLogger(__name__)

MODRINTH_API = "https://api.modrinth.com/v2"
CURSEFORGE_API = "https://api.curseforge.com/v1"


# ─────────────────────────────────────────────────────────────
# Modrinth
# ─────────────────────────────────────────────────────────────


@router.get("/modrinth/search")
async def modrinth_search(
    *, query: Annotated[str, Query()] = ...,
    project_type: Annotated[str, Query()] = 'mod',  # mod / plugin / resourcepack / modpack
    game_version: Annotated[str, Query()] = '',
    limit: Annotated[int, Query()] = 20,
    # [F-008] アクセス制御漏れ修正: ファイル閲覧権限を要求
    current_user: Annotated[User, Depends(require_permission("server.file.read"))],
):
    """Modrinthでmod/pluginを検索"""
    params: dict = {
        "query": query,
        "facets": f'[["project_type:{project_type}"]]',
        "limit": min(limit, 50),
    }
    if game_version:
        params["facets"] = f'[["project_type:{project_type}"],["versions:{game_version}"]]'
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(f"{MODRINTH_API}/search", params=params)
        resp.raise_for_status()
        data = resp.json()
    hits = []
    for h in data.get("hits", []):
        hits.append(
            {
                "id": h.get("project_id"),
                "slug": h.get("slug"),
                "title": h.get("title"),
                "description": h.get("description"),
                "author": h.get("author"),
                "downloads": h.get("downloads"),
                "icon_url": h.get("icon_url"),
                "versions": h.get("versions", []),
                "categories": h.get("categories", []),
                "source": "modrinth",
            }
        )
    return {"hits": hits, "total": data.get("total_hits", 0)}


@router.get("/modrinth/{project_id}/versions")
async def modrinth_versions(
    *, project_id: str,
    game_version: Annotated[str, Query()] = '',
    # [F-008] アクセス制御漏れ修正: ファイル閲覧権限を要求
    current_user: Annotated[User, Depends(require_permission("server.file.read"))],
):
    """Modrinthプロジェクトのバージョン一覧"""
    params = {}
    if game_version:
        params["game_versions"] = f'["{game_version}"]'
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{MODRINTH_API}/project/{project_id}/version",
            params=params,
        )
        resp.raise_for_status()
    versions = []
    for v in resp.json():
        versions.append(
            {
                "id": v["id"],
                "name": v["name"],
                "version_number": v["version_number"],
                "game_versions": v.get("game_versions", []),
                "loaders": v.get("loaders", []),
                "downloads": v.get("downloads", 0),
                "date_published": v.get("date_published"),
                "files": [
                    {
                        "filename": f["filename"],
                        "url": f["url"],
                        "size": f["size"],
                        "primary": f.get("primary", False),
                    }
                    for f in v.get("files", [])
                ],
            }
        )
    return {"versions": versions}


@router.post("/modrinth/{server_id}/install")
async def modrinth_install(
    *, server_id: str,
    body: dict,
    background_tasks: BackgroundTasks,
    db: DbSession,
    # [F-008] アクセス制御漏れ修正: サーバー単位のファイル書き込み権限を要求
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """Modrinthからmod/pluginをサーバーにインストール"""
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    file_url = body.get("file_url")
    filename = body.get("filename")
    if not file_url or not filename:
        raise HTTPException(400, detail="i18n:api.mods.file_url_required")

    # mod は plugins/ または mods/ フォルダへ
    st = (server.server_type or "").lower()
    if "fabric" in st or "forge" in st or "youer" in st:
        dest_dir = os.path.join(server.directory, "mods")
    else:
        dest_dir = os.path.join(server.directory, "plugins")

    # [F-023] ファイル名のパストラバーサル検証 (mods/plugins 外への書き込み防止)
    safe_join(dest_dir, filename)

    # [第5回追加: 改修7] MOD 変更イベント (グラフマーカー)。
    # 作成者 = 操作ユーザー、作成元 = auto。失敗してもインストール処理は継続。
    from services import alert_events as _alertevt

    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(filename)[:256],
        detail={"filename": filename, "provider": "modrinth"},
        created_by=current_user.username,
        source="auto",
    )

    from services.task_manager import TaskManager

    task = TaskManager.create(label=f"Install Mod: {filename}", task_type="install", server_id=server_id)
    background_tasks.add_task(_download_mod, file_url, filename, dest_dir, None, task.id)
    return {"message": f"i18n:api.mods.download_started?key={filename}"}


async def _download_mod(
    url: str, filename: str, dest_dir: str, headers: dict | None = None, task_id: str | None = None
):
    """mod/plugin ファイルを dest_dir へダウンロードする共通処理。

    [今回改修] headers パラメータを追加。
    CurseForge 等の API キー必須の配布 URL に対して、認証ヘッダ付きで
    ダウンロードできるようにするための拡張 (省略時は従来通りヘッダなし)。
    OS 依存の処理はなく、Windows / Ubuntu / Termux で同一に動作する。
    """
    from services.task_manager import TaskManager

    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, filename)
    try:
        if task_id:
            TaskManager.update(task_id, 0, "Connecting...")
        async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
            async with client.stream("GET", url, headers=headers) as resp:
                resp.raise_for_status()
                total_size = int(resp.headers.get("content-length", 0))
                downloaded = 0

                with open(dest, "wb") as f:
                    async for chunk in resp.aiter_bytes(65536):
                        f.write(chunk)
                        downloaded += len(chunk)
                        if task_id and total_size > 0:
                            progress = int((downloaded / total_size) * 100)
                            TaskManager.update(task_id, progress, f"Downloading: {progress}%")
        logger.info(f"Mod downloaded: {dest}")
        if task_id:
            TaskManager.done(task_id, "Download complete")
    except Exception as e:  # noqa: BLE001
        logger.error(f"Mod download failed: {e}")
        if task_id:
            TaskManager.error(task_id, str(e))


# ─────────────────────────────────────────────────────────────
# CurseForge
# ─────────────────────────────────────────────────────────────


@router.get("/curseforge/search")
async def curseforge_search(
    *, query: Annotated[str, Query()] = ...,
    game_version: Annotated[str, Query()] = '',
    class_id: Annotated[int, Query()] = 6,  # 6=Mods, 12=ResourcePacks, 4471=Modpacks
    limit: Annotated[int, Query()] = 20,
    # [F-008] アクセス制御漏れ修正: ファイル閲覧権限を要求
    current_user: Annotated[User, Depends(require_permission("server.file.read"))],
):
    """CurseForgeでmod/pluginを検索"""
    if not settings.CURSEFORGE_API_KEY:
        raise HTTPException(400, detail="i18n:api.mods.curseforge_key_missing")

    params: dict = {
        "gameId": 432,  # Minecraft
        "classId": class_id,
        "searchFilter": query,
        "pageSize": min(limit, 50),
    }
    if game_version:
        params["gameVersion"] = game_version

    headers = {"x-api-key": settings.CURSEFORGE_API_KEY}
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{CURSEFORGE_API}/mods/search",
            params=params,
            headers=headers,
        )
        resp.raise_for_status()
        data = resp.json()

    hits = []
    for m in data.get("data", []):
        logo = m.get("logo") or {}
        hits.append(
            {
                "id": m.get("id"),
                "name": m.get("name"),
                "summary": m.get("summary"),
                "author": m.get("authors", [{}])[0].get("name", ""),
                "downloads": m.get("downloadCount"),
                "icon_url": logo.get("thumbnailUrl"),
                "source": "curseforge",
            }
        )
    return {"hits": hits, "total": data.get("pagination", {}).get("totalCount", 0)}


@router.post("/curseforge/{server_id}/install")
async def curseforge_install(
    *, server_id: str,
    body: dict,
    background_tasks: BackgroundTasks,
    db: DbSession,
    # [F-008] アクセス制御漏れ修正: サーバー単位のファイル書き込み権限を要求
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """CurseForgeからmod/pluginをサーバーにインストール

    [今回改修] 従来フロントエンドは CurseForge のファイルも
    Modrinth 用エンドポイント (/mods/modrinth/{server_id}/install) を流用していた。
    API の責務分離と将来の認証要件変更への備えとして、CurseForge 専用の
    インストールエンドポイントを新設した。

    ・CURSEFORGE_API_KEY 未設定時は 400 (検索・ファイル一覧 API と同じガード)。
    ・ダウンロード要求には x-api-key ヘッダを付与し、配布側が API キー付きの
      ヘッダを要求するようになった場合でも 403 で失敗しないようにする。
    """
    if not settings.CURSEFORGE_API_KEY:
        raise HTTPException(400, detail="i18n:api.mods.curseforge_key_missing")

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    file_url = body.get("file_url")
    filename = body.get("filename")
    if not file_url or not filename:
        raise HTTPException(400, detail="i18n:api.mods.file_url_required")

    # mod は plugins/ または mods/ フォルダへ (Modrinth 側と同一ルール)
    st = (server.server_type or "").lower()
    if "fabric" in st or "forge" in st or "youer" in st:
        dest_dir = os.path.join(server.directory, "mods")
    else:
        dest_dir = os.path.join(server.directory, "plugins")

    # [F-023] ファイル名のパストラバーサル検証 (mods/plugins 外への書き込み防止)
    safe_join(dest_dir, filename)

    # [第5回追加: 改修7] MOD 変更イベント (グラフマーカー)。
    from services import alert_events as _alertevt

    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(filename)[:256],
        detail={"filename": filename, "provider": "curseforge"},
        created_by=current_user.username,
        source="auto",
    )

    from services.task_manager import TaskManager

    task = TaskManager.create(label=f"Install Mod: {filename}", task_type="install", server_id=server_id)
    background_tasks.add_task(
        _download_mod, file_url, filename, dest_dir, {"x-api-key": settings.CURSEFORGE_API_KEY}, task.id
    )
    return {"message": f"i18n:api.mods.download_started?key={filename}"}


@router.get("/curseforge/{mod_id}/files")
async def curseforge_files(
    *, mod_id: int,
    game_version: Annotated[str, Query()] = '',
    # [F-008] アクセス制御漏れ修正: ファイル閲覧権限を要求
    current_user: Annotated[User, Depends(require_permission("server.file.read"))],
):
    """CurseForgeモッドのファイル一覧"""
    if not settings.CURSEFORGE_API_KEY:
        raise HTTPException(400, detail="i18n:api.mods.curseforge_key_missing")

    params: dict = {"pageSize": 20}
    if game_version:
        params["gameVersion"] = game_version

    headers = {"x-api-key": settings.CURSEFORGE_API_KEY}
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{CURSEFORGE_API}/mods/{mod_id}/files",
            params=params,
            headers=headers,
        )
        resp.raise_for_status()
        data = resp.json()

    files = []
    for f in data.get("data", []):
        files.append(
            {
                "id": f.get("id"),
                "display_name": f.get("displayName"),
                "file_name": f.get("fileName"),
                "game_versions": f.get("gameVersions", []),
                "download_url": f.get("downloadUrl"),
                "file_size": f.get("fileLength"),
                "date": f.get("fileDate"),
            }
        )
    return {"files": files}
