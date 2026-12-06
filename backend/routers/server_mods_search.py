# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Mod and plugin search router integrating Modrinth and CurseForge.
JA: ModrinthおよびCurseForgeと連携するMod・プラグイン検索ルーター。

Provides search, project detail lookup, version resolution, dependency resolution,
and automated installation endpoints for Minecraft mods and server plugins.
"""

import logging
import os
import re
from pathlib import Path
from typing import Annotated, List, Set

import httpx
from core.config import settings
from core.dependencies import DbSession
from core.i18n_helper import _i18n_param
from core.security import require_server_permission
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from models import MinecraftServer, User
from services import alert_events as _alertevt
from services import catalog_providers
from services.mod_destination import (
    classify_artifact_subdir,
    get_artifact_search_dirs,
    resolve_artifact_dir,
)
from services.mod_download_guard import stream_mod_download, validate_mod_download_url
from services.path_safety import ensure_no_symlink_ancestors, safe_join
from sqlalchemy import select

router = APIRouter()
logger = logging.getLogger(__name__)

MODRINTH_API = "https://api.modrinth.com/v2"
CURSEFORGE_API = "https://api.curseforge.com/v1"

# EN: Proxy types supporting plugin search without matching game-world mc_version strings.
# JA: ゲーム本体の mc_version で絞り込まずにプラグイン検索・導入を行えるプロキシ種別。
_PROXY_PLUGIN_TYPES = frozenset({"velocity", "bungeecord", "waterdogpe"})

_MODRINTH_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_CURSEFORGE_ID_RE = re.compile(r"^\d{1,12}$")


def _validate_upstream_id(provider: str, raw_id: str) -> str:
    """
    EN: Validate upstream provider identifier strictly before interpolating into upstream API URLs.
    JA: 外部 API URL へ組み込む前に Modrinth / CurseForge / Hangar / SpigotMC 識別子を厳格に検証する。
    """
    cleaned = str(raw_id or "").strip()
    if provider == "hangar":
        try:
            return catalog_providers.validate_hangar_slug(cleaned)
        except ValueError:
            raise HTTPException(400, detail="i18n:api.mods.invalid_identifier") from None
    if provider == "spigotmc":
        try:
            return catalog_providers.validate_spigot_id(cleaned)
        except ValueError:
            raise HTTPException(400, detail="i18n:api.mods.invalid_identifier") from None
    pattern = _MODRINTH_ID_RE if provider == "modrinth" else _CURSEFORGE_ID_RE
    if not pattern.match(cleaned):
        raise HTTPException(400, detail="i18n:api.mods.invalid_identifier")
    return cleaned


def _get_mods_dir(server: MinecraftServer) -> str:
    return resolve_artifact_dir(server)


def _get_installed_mod_names(server: MinecraftServer) -> Set[str]:
    """
    EN: Return lowercased filenames, base names, and prefixes of already installed mods/plugins.
    JA: サーバーにインストール済みのファイル名、ベース名、プレフィックスを小文字セットで返す。
    """
    dirs = get_artifact_search_dirs(server)

    names = set()
    for d in dirs:
        if os.path.exists(d):
            try:
                for entry in os.scandir(d):
                    if entry.is_file():
                        raw_name = entry.name.lower()
                        names.add(raw_name)
                        # .jar / .disabled / .old を除いた名前
                        clean = re.sub(r"\.(jar|disabled|old)$", "", raw_name)
                        names.add(clean)
                        # バージョン番号等を除いたプレフィックス (例: fabric-api-0.92.0 -> fabric-api)
                        prefix = re.sub(r"[-_][vV]?\d+.*$", "", clean)
                        if prefix:
                            names.add(prefix)
            except Exception:  # noqa: BLE001
                pass
    return names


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
    elif st == "waterdogpe":
        return ["waterdogpe"]
    elif st == "youer":
        return ["neoforge", "forge", "paper", "spigot", "purpur"]
    return []


def get_modrinth_project_type(server_type: str) -> str:
    st = server_type.lower()
    if st in ("paper", "spigot", "purpur", "folia", "velocity", "bungeecord", "waterdogpe"):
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
    if st in ("paper", "spigot", "purpur", "folia", "bungeecord", "velocity", "waterdogpe"):
        return 5  # Bukkit Plugins
    return 6  # Mods


@router.get("/{server_id}/mods/search")
async def search_mods(
    *,
    server_id: str,
    query: Annotated[str, Query()] = "",
    provider: Annotated[str, Query()] = "modrinth",  # "modrinth" or "curseforge"
    project_type: Annotated[str, Query()] = None,  # None (auto), "modpack", "resourcepack"
    limit: Annotated[int, Query()] = 50,
    offset: Annotated[int, Query()] = 0,
    sort: Annotated[str, Query()] = "relevance",
    category: Annotated[str, Query()] = None,
    env_client: Annotated[str, Query()] = None,
    env_server: Annotated[str, Query()] = None,
    version: Annotated[str, Query()] = None,
    filter_loader: Annotated[bool, Query()] = False,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    st = (server.server_type or "").lower()
    mc_version = server.mc_version or ""
    query_str = (query or "").strip()

    if provider == "modrinth":
        loaders = get_modrinth_loaders(st)
        ptype = project_type or get_modrinth_project_type(st)

        if st == "youer" and not project_type:
            facets = ['["project_type:mod","project_type:plugin"]']
        else:
            facets = [f'["project_type:{ptype}"]']
        if loaders and ptype != "modpack":
            loader_elements = [f'"categories:{ldr}"' for ldr in loaders]
            facets.append(f"[{','.join(loader_elements)}]")
        if version:
            facets.append(f'["versions:{version}"]')
        if category:
            facets.append(f'["categories:{category}"]')
        if env_client:
            facets.append(f'["client_side:{env_client}"]')
        if env_server == "compatible":
            facets.append('["server_side:required","server_side:optional"]')
        elif env_server:
            facets.append(f'["server_side:{env_server}"]')

        facets_str = f"[{','.join(facets)}]"
        chosen_index = sort if sort in ("relevance", "downloads", "newest", "updated") else "relevance"
        if not query_str and chosen_index == "relevance":
            chosen_index = "downloads"

        params = {
            "facets": facets_str,
            "limit": min(limit, 50),
            "offset": offset,
            "index": chosen_index,
        }
        if query_str:
            params["query"] = query_str

        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(f"{MODRINTH_API}/search", params=params)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as e:
            logger.warning(f"Modrinth search request failed: {e}")
            raise HTTPException(502, detail="i18n:api.mods.upstream_error") from None

        hits = []
        for h in data.get("hits", []):
            hits.append(
                {
                    "id": h.get("project_id"),
                    "provider": "modrinth",
                    "project_type": h.get("project_type"),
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
        cf_sort = sort_map.get(sort, 1)
        if not query_str and sort == "relevance":
            cf_sort = 6  # fallback to popular downloads when query is empty

        params = {
            "gameId": 432,
            "classId": cid,
            "pageSize": min(limit, 50),
            "index": offset,
            "sortField": cf_sort,
            "sortOrder": "desc",
        }
        if query_str:
            params["searchFilter"] = query_str
        if version:
            params["gameVersion"] = version
        if filter_loader:
            modloader = get_curseforge_modloader_type(st)
            if modloader != 0:
                params["modLoaderType"] = modloader

        headers = {"x-api-key": settings.CURSEFORGE_API_KEY}
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(f"{CURSEFORGE_API}/mods/search", params=params, headers=headers)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as e:
            logger.warning(f"CurseForge search request failed: {e}")
            raise HTTPException(502, detail="i18n:api.mods.upstream_error") from None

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

    elif provider == "hangar":
        try:
            res = await catalog_providers.search_hangar(
                query_str,
                server_type=st,
                version=version,
                sort=sort,
                limit=limit,
                offset=offset,
            )
        except httpx.HTTPError as e:
            logger.warning(f"Hangar search request failed: {e}")
            raise HTTPException(502, detail="i18n:api.mods.upstream_error") from None
        return {
            "hits": res["hits"],
            "total": res["total"],
            "mc_version": mc_version,
            "server_type": st,
        }

    elif provider == "spigotmc":
        try:
            res = await catalog_providers.search_spigotmc(
                query_str,
                sort=sort,
                limit=limit,
                offset=offset,
            )
        except httpx.HTTPError as e:
            logger.warning(f"SpigotMC search request failed: {e}")
            raise HTTPException(502, detail="i18n:api.mods.upstream_error") from None
        return {
            "hits": res["hits"],
            "total": res["total"],
            "mc_version": mc_version,
            "server_type": st,
        }

    raise HTTPException(400, detail="i18n:api.mods.unknown_provider")


@router.get("/{server_id}/mods/search/{provider}/{project_id}")
async def get_mod_details(
    *,
    server_id: str,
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
        project_id = _validate_upstream_id("modrinth", project_id)
        loaders = get_modrinth_loaders(st)
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(f"{MODRINTH_API}/project/{project_id}")
                resp.raise_for_status()
                proj = resp.json()

                params = {}
                if loaders:
                    params["loaders"] = f"[{','.join([f'{chr(34)}{l}{chr(34)}' for l in loaders])}]"  # noqa: E741
                if mc_version and st not in _PROXY_PLUGIN_TYPES:
                    params["game_versions"] = f'["{mc_version}"]'

                v_resp = await client.get(f"{MODRINTH_API}/project/{project_id}/version", params=params)
                v_resp.raise_for_status()
                versions = v_resp.json()
        except httpx.HTTPError as e:
            logger.warning(f"Modrinth project details failed for {project_id}: {e}")
            raise HTTPException(502, detail="i18n:api.mods.upstream_error") from None

        return {
            "id": proj.get("id"),
            "provider": "modrinth",
            "project_type": proj.get("project_type"),
            "title": proj.get("title"),
            "description": proj.get("description"),
            "body": proj.get("body", ""),  # markdown
            "author": proj.get("author"),
            "downloads": proj.get("downloads"),
            "icon_url": proj.get("icon_url"),
            "client_side": proj.get("client_side"),
            "server_side": proj.get("server_side"),
            "website_url": f"https://modrinth.com/{proj.get('project_type', 'mod')}/{proj.get('slug', proj.get('id'))}",
            "versions": [
                {
                    "id": v.get("id"),
                    "name": v.get("name"),
                    "version_number": v.get("version_number"),
                    "version_type": v.get("version_type"),
                    "game_versions": v.get("game_versions", []),
                    "loaders": v.get("loaders", []),
                    "downloads": v.get("downloads"),
                    "changelog": (v.get("changelog") or "")[:2000],
                    "date_published": v.get("date_published"),
                    "dependencies": v.get("dependencies", []),
                    "files": [
                        {
                            **f,
                            "downloadable": bool(f.get("url")),
                        }
                        for f in v.get("files", [])
                    ],
                }
                for v in versions
            ],
        }

    elif provider == "curseforge":
        project_id = _validate_upstream_id("curseforge", project_id)
        if not settings.CURSEFORGE_API_KEY:
            raise HTTPException(400, detail="i18n:api.mods.curseforge_key_missing")

        headers = {"x-api-key": settings.CURSEFORGE_API_KEY}
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(f"{CURSEFORGE_API}/mods/{project_id}", headers=headers)
                resp.raise_for_status()
                proj = resp.json().get("data", {})

                desc_resp = await client.get(f"{CURSEFORGE_API}/mods/{project_id}/description", headers=headers)
                body = desc_resp.json().get("data", "") if desc_resp.status_code == 200 else ""

                v_params = {}
                if mc_version and st not in _PROXY_PLUGIN_TYPES:
                    v_params["gameVersion"] = mc_version
                modloader = get_curseforge_modloader_type(st)
                if modloader != 0:
                    v_params["modLoaderType"] = modloader

                v_resp = await client.get(f"{CURSEFORGE_API}/mods/{project_id}/files", params=v_params, headers=headers)
                v_resp.raise_for_status()
                versions = v_resp.json().get("data", [])
        except httpx.HTTPError as e:
            logger.warning(f"CurseForge project details failed for {project_id}: {e}")
            raise HTTPException(502, detail="i18n:api.mods.upstream_error") from None

        logo = proj.get("logo") or {}
        links = proj.get("links") or {}
        website_url = (
            links.get("websiteUrl") or f"https://www.curseforge.com/minecraft/mc-mods/{proj.get('slug', project_id)}"
        )
        return {
            "id": str(proj.get("id")),
            "provider": "curseforge",
            "project_type": "plugin" if proj.get("classId") == 5 else "mod",
            "title": proj.get("name"),
            "description": proj.get("summary"),
            "body": body,  # html
            "author": proj.get("authors", [{}])[0].get("name", ""),
            "downloads": proj.get("downloadCount"),
            "icon_url": logo.get("thumbnailUrl"),
            "website_url": website_url,
            "versions": [
                {
                    "id": str(v.get("id")),
                    "name": v.get("displayName"),
                    "version_number": v.get("displayName"),
                    "release_type": v.get("releaseType"),
                    "game_versions": v.get("gameVersions", []),
                    "loaders": [],
                    "download_count": v.get("downloadCount"),
                    "file_length": v.get("fileLength"),
                    "date_published": v.get("fileDate"),
                    "dependencies": v.get("dependencies", []),
                    "files": [
                        {
                            "url": v.get("downloadUrl"),
                            "filename": v.get("fileName"),
                            "size": v.get("fileLength"),
                            "primary": True,
                            "downloadable": bool(v.get("downloadUrl")),
                        }
                    ],
                }
                for v in versions
            ],
        }

    elif provider == "hangar":
        project_id = _validate_upstream_id("hangar", project_id)
        try:
            return await catalog_providers.get_hangar_details(
                project_id,
                server_type=st,
                mc_version=mc_version,
            )
        except httpx.HTTPError as e:
            logger.warning(f"Hangar project details failed for {project_id}: {e}")
            raise HTTPException(502, detail="i18n:api.mods.upstream_error") from None

    elif provider == "spigotmc":
        project_id = _validate_upstream_id("spigotmc", project_id)
        try:
            return await catalog_providers.get_spigotmc_details(project_id)
        except httpx.HTTPError as e:
            logger.warning(f"SpigotMC project details failed for {project_id}: {e}")
            raise HTTPException(502, detail="i18n:api.mods.upstream_error") from None

    raise HTTPException(400, detail="i18n:api.mods.unknown_provider")


@router.post("/{server_id}/mods/resolve_dependencies")
async def resolve_dependencies(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    """
    EN: Recursively resolve mod dependencies up to depth 3 and check installation status.
    JA: Mod依存関係を最大深さ3まで再帰的に解決し、サーバーへのインストール状況を判定する。
    """
    provider = body.get("provider", "modrinth")
    dependencies = body.get("dependencies", [])

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    st = (server.server_type or "").lower()
    mc_version = server.mc_version or ""
    loaders = get_modrinth_loaders(st)

    installed_names = _get_installed_mod_names(server)
    resolved = []
    visited_projects = set()
    visited_versions = set()

    if provider == "modrinth":
        async with httpx.AsyncClient(timeout=15) as client:
            queue = [(d, 1) for d in dependencies]
            while queue and len(resolved) < 25:
                dep, depth = queue.pop(0)
                version_id = dep.get("version_id")
                project_id = dep.get("project_id")
                dep_type = dep.get("dependency_type", "required")

                if project_id and project_id in visited_projects:
                    continue
                if version_id and version_id in visited_versions:
                    continue

                target_vdata = None
                if version_id:
                    version_id = _validate_upstream_id("modrinth", str(version_id))
                    visited_versions.add(version_id)
                    resp = await client.get(f"{MODRINTH_API}/version/{version_id}")
                    if resp.status_code == 200:
                        target_vdata = resp.json()
                elif project_id:
                    project_id = _validate_upstream_id("modrinth", str(project_id))
                    visited_projects.add(project_id)
                    v_params = {}
                    if loaders:
                        v_params["loaders"] = f"[{','.join([f'{chr(34)}{ldr}{chr(34)}' for ldr in loaders])}]"
                    if mc_version and st not in _PROXY_PLUGIN_TYPES:
                        v_params["game_versions"] = f'["{mc_version}"]'
                    resp = await client.get(f"{MODRINTH_API}/project/{project_id}/version", params=v_params)
                    if resp.status_code == 200:
                        v_list = resp.json()
                        if v_list:
                            target_vdata = v_list[0]
                            version_id = target_vdata.get("id")

                if target_vdata:
                    actual_proj_id = target_vdata.get("project_id") or project_id
                    if actual_proj_id:
                        visited_projects.add(actual_proj_id)
                    files = target_vdata.get("files", [])
                    if files:
                        f = next((x for x in files if x.get("primary")), files[0])
                        fname = f.get("filename", "")
                        clean_fname = re.sub(r"\.(jar|disabled|old)$", "", fname.lower())
                        prefix = re.sub(r"[-_][vV]?\d+.*$", "", clean_fname)

                        is_installed = (
                            fname.lower() in installed_names
                            or clean_fname in installed_names
                            or (prefix and prefix in installed_names)
                            or (actual_proj_id and actual_proj_id.lower() in installed_names)
                        )

                        resolved.append(
                            {
                                "project_id": actual_proj_id,
                                "version_id": target_vdata.get("id"),
                                "title": target_vdata.get("name") or fname,
                                "filename": fname,
                                "file_url": f.get("url"),
                                "type": dep_type,
                                "already_installed": is_installed,
                            }
                        )

                        if depth < 3:
                            for sub in target_vdata.get("dependencies", []):
                                if sub.get("dependency_type") in ("required", "optional"):
                                    queue.append((sub, depth + 1))

    elif provider == "curseforge":
        if settings.CURSEFORGE_API_KEY:
            headers = {"x-api-key": settings.CURSEFORGE_API_KEY}
            async with httpx.AsyncClient(timeout=15) as client:
                queue = [(d, 1) for d in dependencies]
                while queue and len(resolved) < 25:
                    dep, depth = queue.pop(0)
                    mod_id = dep.get("modId") or dep.get("project_id")
                    if not mod_id:
                        continue
                    mod_id_str = _validate_upstream_id("curseforge", str(mod_id))
                    if mod_id_str in visited_projects:
                        continue
                    visited_projects.add(mod_id_str)

                    rel_type = dep.get("relationType", 3)
                    type_str = "required" if rel_type == 3 else "optional"

                    v_params = {}
                    if mc_version:
                        v_params["gameVersion"] = mc_version
                    modloader = get_curseforge_modloader_type(st)
                    if modloader != 0:
                        v_params["modLoaderType"] = modloader

                    resp = await client.get(f"{CURSEFORGE_API}/mods/{mod_id_str}/files", params=v_params, headers=headers)
                    if resp.status_code == 200:
                        cf_files = resp.json().get("data", [])
                        if cf_files:
                            target_f = cf_files[0]
                            fname = target_f.get("fileName")
                            dl_url = target_f.get("downloadUrl")

                            clean_fname = re.sub(r"\.(jar|disabled|old)$", "", fname.lower())
                            prefix = re.sub(r"[-_][vV]?\d+.*$", "", clean_fname)
                            is_installed = (
                                fname.lower() in installed_names
                                or clean_fname in installed_names
                                or (prefix and prefix in installed_names)
                            )

                            resolved.append(
                                {
                                    "project_id": str(mod_id),
                                    "version_id": str(target_f.get("id")),
                                    "title": target_f.get("displayName") or fname,
                                    "filename": fname,
                                    "file_url": dl_url,
                                    "type": type_str,
                                    "already_installed": is_installed,
                                }
                            )

                            if depth < 3:
                                for sub in target_f.get("dependencies", []):
                                    if sub.get("relationType") in (2, 3):
                                        queue.append((sub, depth + 1))

    elif provider == "hangar":
        resolved = await catalog_providers.resolve_hangar_dependencies(
            dependencies,
            server_type=st,
            mc_version=mc_version,
            installed_names=installed_names,
        )

    return {"resolved": resolved}


@router.post("/{server_id}/mods/install")
async def install_mod(
    *,
    server_id: str,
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

    if body.get("external_only"):
        raise HTTPException(400, detail="i18n:api.mods.external_download_unsupported")

    if not file_url or not filename:
        raise HTTPException(400, detail="i18n:api.mods.file_url_required")

    try:
        file_url = await validate_mod_download_url(str(file_url), resolve_dns=True)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc) or "i18n:api.mods.invalid_download_url") from None

    clean_fname = os.path.basename(str(filename).replace("\\", "/")).strip()
    if (
        not clean_fname
        or clean_fname in (".", "..")
        or "/" in str(filename)
        or "\\" in str(filename)
        or "\x00" in clean_fname
    ):
        raise HTTPException(400, detail="i18n:api.files.invalid_path")
    filename = clean_fname

    # Ensure filename is safe and ends with .jar
    if not filename.endswith(".jar"):
        filename += ".jar"

    project_type = body.get("project_type")
    loaders = body.get("loaders")
    explicit_target = body.get("target_dir")

    dest_dir = resolve_artifact_dir(
        server,
        project_type=project_type,
        loaders=loaders,
        explicit_target=explicit_target,
    )
    os.makedirs(dest_dir, exist_ok=True)

    # Path traversal check
    final_path = safe_join(dest_dir, filename)
    resolve_ctx = {
        "server_id": server_id,
        "server_type": server.server_type or "",
        "server_directory": server.directory,
        "filename": os.path.basename(final_path),
        "project_type": project_type,
        "loaders": loaders,
        "explicit_target": explicit_target,
        "provider": provider,
        "project_id": body.get("project_id"),
        "version_id": body.get("version_id"),
        "version_number": body.get("version_number"),
    }

    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=str(filename)[:256],
        detail={"action": "install", "filename": filename, "provider": provider},
        created_by=current_user.username,
        source="auto",
    )

    from services.task_manager import TaskManager

    task = TaskManager.create(
        label=f"i18n:api.mods.task_install_label?name={_i18n_param(filename)}",
        task_type="install",
        server_id=server_id,
        detail="i18n:api.mods.task_connecting",
    )

    background_tasks.add_task(_download_and_install_mod, file_url, final_path, task.id, resolve_ctx)

    return {
        "message": f"i18n:api.mods.download_started?key={_i18n_param(filename)}",
        "task_id": task.id,
    }


async def _download_and_install_mod(
    url: str,
    final_path,
    task_id: str | None = None,
    resolve_ctx: dict | None = None,
):
    from services.task_manager import TaskManager

    part_path = str(final_path) + ".part"
    try:
        if task_id:
            TaskManager.update(task_id, 0, "i18n:api.mods.task_connecting")

        def _on_progress(downloaded: int, total_size: int) -> None:
            if not task_id:
                return
            if total_size > 0:
                progress = int((downloaded / total_size) * 100)
                TaskManager.update(
                    task_id,
                    progress,
                    f"i18n:api.mods.task_downloading_pct?progress={progress}",
                )
            else:
                mb = downloaded / 1024 / 1024
                TaskManager.update(
                    task_id,
                    0,
                    f"i18n:api.mods.task_downloading_mb?mb={mb:.1f}",
                )

        await stream_mod_download(
            url,
            Path(part_path),
            on_progress=_on_progress,
            client_factory=httpx.AsyncClient,
        )
        target_final = final_path
        if resolve_ctx and (resolve_ctx.get("server_type") or "").strip().lower() == "youer":
            resolved_subdir = classify_artifact_subdir(
                "youer",
                project_type=resolve_ctx.get("project_type"),
                loaders=resolve_ctx.get("loaders"),
                jar_path_or_bytes=part_path,
                explicit_target=resolve_ctx.get("explicit_target"),
            )
            resolved_dir = safe_join(resolve_ctx["server_directory"], resolved_subdir)
            os.makedirs(resolved_dir, exist_ok=True)
            target_final = safe_join(resolved_dir, resolve_ctx["filename"])
        if resolve_ctx and resolve_ctx.get("server_directory"):
            srv_root = Path(resolve_ctx["server_directory"]).resolve()
            ensure_no_symlink_ancestors(srv_root, Path(target_final).parent)
        if Path(target_final).is_symlink():
            raise ValueError("i18n:api.files.invalid_path")
        # EN: Atomically replace the final destination once download and classification finish.
        # JA: ダウンロードと配置先解決の完了後に一時ファイルを最終配置先へアトミックに配置する。
        os.replace(part_path, target_final)
        if resolve_ctx and resolve_ctx.get("provider") in ("hangar", "spigotmc"):
            catalog_providers.record_artifact_provenance(
                str(resolve_ctx.get("server_id") or ""),
                os.path.basename(target_final),
                provider=str(resolve_ctx.get("provider")),
                project_id=resolve_ctx.get("project_id"),
                version_id=resolve_ctx.get("version_id"),
                version_number=resolve_ctx.get("version_number"),
            )
        if task_id:
            TaskManager.done(task_id, "i18n:api.mods.task_download_complete")
    except Exception as e:  # noqa: BLE001
        logger.error(f"Failed to download mod {url}: {e}")
        if os.path.exists(part_path):
            os.remove(part_path)
        if task_id:
            TaskManager.error(
                task_id,
                f"i18n:api.mods.task_download_failed?reason={_i18n_param(str(e))}",
            )
