import logging
import os
from typing import Annotated, List

import httpx
from core.config import settings
from core.dependencies import DbSession
from core.security import require_server_permission
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from models import MinecraftServer, User
from services import alert_events as _alertevt
from services.path_safety import safe_join
from sqlalchemy import select

router = APIRouter()
logger = logging.getLogger(__name__)

MODRINTH_API = "https://api.modrinth.com/v2"
CURSEFORGE_API = "https://api.curseforge.com/v1"


def _get_mods_dir(server: MinecraftServer) -> str:
    st = (server.server_type or "").lower()
    if "fabric" in st or "forge" in st or "neoforge" in st or "youer" in st:
        return os.path.join(server.directory, "mods")
    else:
        return os.path.join(server.directory, "plugins")


def get_modrinth_loaders(server_type: str) -> List[str]:
    st = server_type.lower()
    if st == "fabric":
        return ["fabric"]
    elif st == "forge":
        return ["forge"]
    elif st == "neoforge":
        return ["neoforge"]
    elif st in ("paper", "spigot", "purpur", "folia"):
        return ["paper", "spigot", "purpur", "folia"]
    elif st == "velocity":
        return ["velocity"]
    elif st == "bungeecord":
        return ["bungeecord", "waterfall"]
    elif st == "youer":
        return ["neoforge", "forge", "paper", "spigot", "purpur"]
    return []


def get_modrinth_project_type(server_type: str) -> str:
    st = server_type.lower()
    if st in ("paper", "spigot", "purpur", "folia", "velocity", "bungeecord"):
        return "plugin"
    return "mod"


def get_curseforge_modloader_type(server_type: str) -> int:
    st = server_type.lower()
    if st == "forge":
        return 1
    if st == "fabric":
        return 4
    if st in ("neoforge", "youer"):
        return 6
    return 0


def get_curseforge_class_id(server_type: str) -> int:
    st = server_type.lower()
    if st in ("paper", "spigot", "purpur", "folia", "bungeecord", "velocity"):
        return 5  # Bukkit Plugins
    return 6  # Mods


@router.get("/{server_id}/mods/search")
async def search_mods(
    *, server_id: str,
    query: Annotated[str, Query()] = ...,
    provider: Annotated[str, Query()] = 'modrinth',  # "modrinth" or "curseforge"
    project_type: Annotated[str, Query()] = None,  # None (auto), "modpack", "resourcepack"
    limit: Annotated[int, Query()] = 50,
    offset: Annotated[int, Query()] = 0,
    sort: Annotated[str, Query()] = 'relevance',
    category: Annotated[str, Query()] = None,
    env_client: Annotated[str, Query()] = None,
    env_server: Annotated[str, Query()] = None,
    version: Annotated[str, Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    st = (server.server_type or "").lower()
    mc_version = server.mc_version or ""

    if provider == "modrinth":
        loaders = get_modrinth_loaders(st)  # noqa: F841
        ptype = project_type or get_modrinth_project_type(st)

        facets = [f'["project_type:{ptype}"]']
        if version:
            facets.append(f'["versions:{version}"]')
        if category:
            facets.append(f'["categories:{category}"]')
        if env_client:
            facets.append(f'["client_side:{env_client}"]')
        if env_server:
            facets.append(f'["server_side:{env_server}"]')

        facets_str = f"[{','.join(facets)}]"
        params = {
            "query": query,
            "facets": facets_str,
            "limit": min(limit, 50),
            "offset": offset,
            "index": sort if sort in ("relevance", "downloads", "newest", "updated") else "relevance",
        }
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(f"{MODRINTH_API}/search", params=params)
            resp.raise_for_status()
            data = resp.json()

        hits = []
        for h in data.get("hits", []):
            hits.append(
                {
                    "id": h.get("project_id"),
                    "provider": "modrinth",
                    "slug": h.get("slug"),
                    "title": h.get("title"),
                    "description": h.get("description"),
                    "author": h.get("author"),
                    "downloads": h.get("downloads"),
                    "icon_url": h.get("icon_url"),
                    "supported_versions": h.get("versions", []),
                    "loaders": h.get("display_categories", []),
                }
            )
        return {"hits": hits, "total": data.get("total_hits", 0), "mc_version": mc_version, "server_type": st}

    elif provider == "curseforge":
        if not settings.CURSEFORGE_API_KEY:
            raise HTTPException(400, detail="i18n:api.mods.curseforge_key_missing")

        sort_map = {
            "relevance": 1,
            "downloads": 6,
            "updated": 3,
            "newest": 3,  # CurseForge doesn't have newest, fallback to updated
        }

        cid = 4471 if project_type == "modpack" else get_curseforge_class_id(st)
        params = {
            "gameId": 432,
            "classId": cid,
            "searchFilter": query,
            "pageSize": min(limit, 50),
            "index": offset,
            "sortField": sort_map.get(sort, 1),
            "sortOrder": "desc",
        }
        if version:
            params["gameVersion"] = version

        # Do not strictly filter by modloader in the global search
        # otherwise users complain about missing results.
        # We will strictly filter versions in the get_mod_details API instead.

        headers = {"x-api-key": settings.CURSEFORGE_API_KEY}
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(f"{CURSEFORGE_API}/mods/search", params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        hits = []
        for m in data.get("data", []):
            logo = m.get("logo") or {}
            hits.append(
                {
                    "id": str(m.get("id")),
                    "provider": "curseforge",
                    "slug": m.get("slug"),
                    "title": m.get("name"),
                    "description": m.get("summary"),
                    "author": m.get("authors", [{}])[0].get("name", ""),
                    "downloads": m.get("downloadCount"),
                    "icon_url": logo.get("thumbnailUrl"),
                    "supported_versions": [],
                    "loaders": [],
                }
            )
        return {
            "hits": hits,
            "total": data.get("pagination", {}).get("totalCount", 0),
            "mc_version": mc_version,
            "server_type": st,
        }

    raise HTTPException(400, detail="Unknown provider")


@router.get("/{server_id}/mods/search/{provider}/{project_id}")
async def get_mod_details(
    *, server_id: str,
    provider: str,
    project_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    st = (server.server_type or "").lower()
    mc_version = server.mc_version or ""

    if provider == "modrinth":
        loaders = get_modrinth_loaders(st)
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(f"{MODRINTH_API}/project/{project_id}")
            resp.raise_for_status()
            proj = resp.json()

            params = {}
            if loaders:
                params["loaders"] = f"[{','.join([f'{chr(34)}{l}{chr(34)}' for l in loaders])}]"  # noqa: E741
            if mc_version:
                params["game_versions"] = f'["{mc_version}"]'

            v_resp = await client.get(f"{MODRINTH_API}/project/{project_id}/version", params=params)
            v_resp.raise_for_status()
            versions = v_resp.json()

        return {
            "id": proj.get("id"),
            "provider": "modrinth",
            "title": proj.get("title"),
            "description": proj.get("description"),
            "body": proj.get("body", ""),  # markdown
            "author": proj.get("author"),
            "downloads": proj.get("downloads"),
            "icon_url": proj.get("icon_url"),
            "versions": [
                {
                    "id": v.get("id"),
                    "name": v.get("name"),
                    "version_number": v.get("version_number"),
                    "game_versions": v.get("game_versions", []),
                    "loaders": v.get("loaders", []),
                    "date_published": v.get("date_published"),
                    "dependencies": v.get("dependencies", []),
                    "files": v.get("files", []),
                }
                for v in versions
            ],
        }

    elif provider == "curseforge":
        if not settings.CURSEFORGE_API_KEY:
            raise HTTPException(400, detail="i18n:api.mods.curseforge_key_missing")

        headers = {"x-api-key": settings.CURSEFORGE_API_KEY}
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(f"{CURSEFORGE_API}/mods/{project_id}", headers=headers)
            resp.raise_for_status()
            proj = resp.json().get("data", {})

            desc_resp = await client.get(f"{CURSEFORGE_API}/mods/{project_id}/description", headers=headers)
            body = desc_resp.json().get("data", "") if desc_resp.status_code == 200 else ""

            v_params = {}
            if mc_version:
                v_params["gameVersion"] = mc_version
            modloader = get_curseforge_modloader_type(st)
            if modloader != 0:
                v_params["modLoaderType"] = modloader

            v_resp = await client.get(f"{CURSEFORGE_API}/mods/{project_id}/files", params=v_params, headers=headers)
            v_resp.raise_for_status()
            versions = v_resp.json().get("data", [])

        logo = proj.get("logo") or {}
        return {
            "id": str(proj.get("id")),
            "provider": "curseforge",
            "title": proj.get("name"),
            "description": proj.get("summary"),
            "body": body,  # html
            "author": proj.get("authors", [{}])[0].get("name", ""),
            "downloads": proj.get("downloadCount"),
            "icon_url": logo.get("thumbnailUrl"),
            "versions": [
                {
                    "id": str(v.get("id")),
                    "name": v.get("displayName"),
                    "version_number": v.get("displayName"),
                    "game_versions": v.get("gameVersions", []),
                    "loaders": [],
                    "date_published": v.get("fileDate"),
                    "dependencies": v.get("dependencies", []),
                    "files": [{"url": v.get("downloadUrl"), "filename": v.get("fileName"), "primary": True}],
                }
                for v in versions
            ],
        }


@router.post("/{server_id}/mods/resolve_dependencies")
async def resolve_dependencies(
    *, server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    """
    Given a list of dependencies, resolves them to their primary file URLs.
    This is a simplified 1-level resolver.
    """
    provider = body.get("provider", "modrinth")
    dependencies = body.get("dependencies", [])

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    resolved = []

    if provider == "modrinth":
        async with httpx.AsyncClient(timeout=15) as client:
            for dep in dependencies:
                version_id = dep.get("version_id")
                project_id = dep.get("project_id")
                if not version_id and not project_id:
                    continue

                # If we have version_id, get that specific version
                if version_id:
                    resp = await client.get(f"{MODRINTH_API}/version/{version_id}")
                    if resp.status_code == 200:
                        vdata = resp.json()
                        files = vdata.get("files", [])
                        if files:
                            f = next((x for x in files if x.get("primary")), files[0])
                            resolved.append(
                                {
                                    "project_id": project_id,
                                    "version_id": version_id,
                                    "filename": f["filename"],
                                    "file_url": f["url"],
                                    "type": dep.get("dependency_type"),
                                }
                            )

    return {"resolved": resolved}


@router.post("/{server_id}/mods/install")
async def install_mod(
    *, server_id: str,
    body: dict,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    file_url = body.get("file_url")
    filename = body.get("filename")
    provider = body.get("provider", "modrinth")

    if not file_url or not filename:
        raise HTTPException(400, detail="i18n:api.mods.file_url_required")

    # Security: check if file_url is from allowed domains
    if not (
        file_url.startswith("https://cdn.modrinth.com/")
        or file_url.startswith("https://edge.forgecdn.net/")
        or file_url.startswith("https://mediafilez.forgecdn.net/")
    ):
        raise HTTPException(400, detail="i18n:api.mods.invalid_download_url")

    # Ensure filename is safe and ends with .jar
    if not filename.endswith(".jar"):
        filename += ".jar"

    dest_dir = _get_mods_dir(server)
    os.makedirs(dest_dir, exist_ok=True)

    # Path traversal check
    final_path = safe_join(dest_dir, filename)

    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(filename)[:256],
        detail={"action": "install", "filename": filename, "provider": provider},
        created_by=current_user.username,
        source="auto",
    )

    from services.task_manager import TaskManager

    task = TaskManager.create(label=f"Install Mod: {filename}", task_type="install", server_id=server_id)

    background_tasks.add_task(_download_and_install_mod, file_url, final_path, task.id)

    return {"message": f"i18n:api.mods.download_started?key={filename}"}


async def _download_and_install_mod(url: str, final_path, task_id: str | None = None):
    from services.task_manager import TaskManager

    part_path = str(final_path) + ".part"
    try:
        if task_id:
            TaskManager.update(task_id, 0, "Connecting...")
        async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
            async with client.stream("GET", url) as resp:
                resp.raise_for_status()
                total_size = int(resp.headers.get("content-length", 0))
                downloaded = 0

                with open(part_path, "wb") as f:
                    async for chunk in resp.aiter_bytes(65536):
                        f.write(chunk)
                        downloaded += len(chunk)
                        if task_id:
                            if total_size > 0:
                                progress = int((downloaded / total_size) * 100)
                                TaskManager.update(task_id, progress, f"Downloading: {progress}%")
                            else:
                                mb = downloaded / 1024 / 1024
                                TaskManager.update(task_id, 0, f"Downloading: {mb:.1f} MB")
        # Rename to final
        os.rename(part_path, final_path)
        if task_id:
            TaskManager.done(task_id, "Download complete")
    except Exception as e:  # noqa: BLE001
        logger.error(f"Failed to download mod {url}: {e}")
        if os.path.exists(part_path):
            os.remove(part_path)
        if task_id:
            TaskManager.error(task_id, str(e))
