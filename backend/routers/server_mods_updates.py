# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Mod and plugin update checking, safe atomic updating, and modpack installation router.
JA: Mod・プラグインの更新確認、安全なアトミック更新、およびModパック導入ルーター。

Provides hash-based update detection via Modrinth API, transactional file replacement
with rollback support, and candidate detection for configuration files.
"""

import hashlib
import logging
import os
import re
from pathlib import Path
from typing import Annotated, Dict

import httpx
from core.dependencies import DbSession
from core.i18n_helper import _i18n_param
from core.security import require_server_permission
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from models import MinecraftServer, User
from services import alert_events as _alertevt
from services import catalog_providers
from services.mod_destination import (
    find_existing_artifact,
    get_artifact_search_dirs,
    resolve_artifact_dir,
)
from services.mod_download_guard import stream_mod_download, validate_mod_download_url
from services.path_safety import ensure_no_symlink_ancestors, safe_join
from sqlalchemy import select

router = APIRouter()
logger = logging.getLogger(__name__)

MODRINTH_API = "https://api.modrinth.com/v2"


def _get_mods_dirs(server: MinecraftServer) -> list[str]:
    return get_artifact_search_dirs(server)


def _get_mods_dir(server: MinecraftServer) -> str:
    return resolve_artifact_dir(server)


def _find_mod_file(server: MinecraftServer, filename: str) -> str | None:
    _, found = find_existing_artifact(server, filename)
    return found


def _compute_sha1(filepath: str) -> str:
    hasher = hashlib.sha1()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            hasher.update(chunk)
    return hasher.hexdigest()


def _compute_sha512(filepath: str) -> str:
    hasher = hashlib.sha512()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            hasher.update(chunk)
    return hasher.hexdigest()


@router.post("/{server_id}/mods/check_updates")
async def check_server_mods_updates(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    """
    EN: Check for mod/plugin updates via Modrinth API hash matching.
    JA: Modrinth APIのハッシュ照合を用いて特定Mod/プラグインの更新有無を確認する。

    Body format: {"filenames": ["mod1.jar", "mod2.jar"]}
    """
    filenames = body.get("filenames", [])
    if not filenames:
        return {"updates": {}}

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    file_hashes: Dict[str, str] = {}
    hash_to_file: Dict[str, str] = {}

    for fname in filenames:
        # Ignore disabled/old
        if not fname.endswith(".jar"):
            continue
        try:
            path = _find_mod_file(server, fname)
            if path and os.path.exists(path):
                h = _compute_sha1(path)
                file_hashes[fname] = h
                hash_to_file[h] = fname
        except Exception:  # noqa: BLE001
            pass

    if not file_hashes:
        return {"updates": {}}

    hashes_list = list(file_hashes.values())
    updates = {}

    mc_version = server.mc_version or ""
    st = (server.server_type or "").lower()
    loaders = []
    if st == "fabric":
        loaders = ["fabric"]
    elif st == "forge":
        loaders = ["forge"]
    elif st == "neoforge":
        loaders = ["neoforge"]
    elif st in ("paper", "spigot", "purpur", "folia"):
        loaders = ["paper", "spigot", "purpur", "folia"]
    elif st == "velocity":
        loaders = ["velocity"]
    elif st == "bungeecord":
        loaders = ["bungeecord", "waterfall"]
    elif st == "waterdogpe":
        loaders = ["waterdogpe"]
    elif st == "youer":
        loaders = ["neoforge", "forge", "paper", "spigot", "purpur"]

    is_proxy_plugin = st in ("velocity", "bungeecord", "waterdogpe")

    # 1. Map hashes to Modrinth versions/projects
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(f"{MODRINTH_API}/version_files", json={"hashes": hashes_list, "algorithm": "sha1"})

            if resp.status_code == 200:
                data = resp.json()  # {hash: version_data}

                # We need to query projects to find latest versions
                # Actually, /updates endpoint in Modrinth!
                # https://docs.modrinth.com/api-spec/#tag/versions/operation/getLatestVersionsFromHashes
                req_data = {
                    "hashes": hashes_list,
                    "algorithm": "sha1",
                    "loaders": loaders,
                    "game_versions": [mc_version] if (mc_version and not is_proxy_plugin) else [],
                }
                upd_resp = await client.post(f"{MODRINTH_API}/version_updates", json=req_data)
                if upd_resp.status_code == 200:
                    upd_data = upd_resp.json()  # {hash: version_data (latest)}
                    for h, vinfo in upd_data.items():
                        fname = hash_to_file.get(h)
                        if fname:
                            # if version_data id is different from current one in `data` (the /version_files response)
                            current_vinfo = data.get(h)
                            if current_vinfo and current_vinfo.get("id") != vinfo.get("id"):
                                files = vinfo.get("files", [])
                                if files:
                                    primary = next((f for f in files if f.get("primary")), files[0])
                                    updates[fname] = {
                                        "status": "update_available",
                                        "version": vinfo.get("version_number"),
                                        "file_url": primary.get("url"),
                                        "new_filename": primary.get("filename"),
                                        "provider": "modrinth",
                                        "project_id": vinfo.get("project_id"),
                                    }
                            else:
                                updates[fname] = {"status": "latest"}
            else:
                for fname in filenames:
                    updates[fname] = {"status": "check_failed"}

    except Exception as e:  # noqa: BLE001
        logger.error(f"Failed to check updates: {e}")
        for fname in filenames:
            updates[fname] = {"status": "check_failed"}

    # 2. Check Hangar / SpigotMC catalog updates for files not resolved on Modrinth.
    # EN: Query catalog provenance fallback strictly for files without Modrinth hash matches.
    # JA: Modrinth ハッシュ照合で解決しなかったファイルのみカタログ由来メタデータ経由で更新確認を行う。
    unknown_files = [fn for fn in filenames if fn not in updates]
    if unknown_files:
        try:
            catalog_hits = await catalog_providers.check_catalog_updates(server, unknown_files)
            updates.update(catalog_hits)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Catalog fallback update check failed: %s", exc)

    # Fill remaining as unknown (not on modrinth)
    for fname in filenames:
        if fname not in updates:
            updates[fname] = {"status": "unknown"}

    # EN: Emit mod/plugin update detection events into the automation state tracker.
    # JA: Mod またはプラグインの更新が検出された場合にオートメーションイベントを記録する。
    if any(isinstance(v, dict) and v.get("status") == "update_available" for v in updates.values()):
        try:
            from services.automation_engine.state_tracker import AutomationStateTracker

            evt_kind = (
                "update.plugin_update_detected"
                if st in ("paper", "spigot", "purpur", "folia", "velocity", "bungeecord", "waterdogpe")
                else "update.mod_update_detected"
            )
            AutomationStateTracker.instance().record_event(server_id, evt_kind)
        except Exception:  # noqa: BLE001
            pass

    return {"updates": updates}


@router.post("/{server_id}/mods/update_install")
async def update_server_mod(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """
    EN: Safely update a single mod by renaming old to .old, downloading .part, and finalizing.
    JA: 既存ファイルを.oldへ退避し、.partへダウンロード後にアトミック置換して安全に更新する。
    """
    old_filename = body.get("old_filename")
    file_url = body.get("file_url")
    new_filename = body.get("new_filename")

    if not old_filename or not file_url or not new_filename:
        raise HTTPException(400, detail="i18n:api.mods.missing_parameters")

    try:
        file_url = await validate_mod_download_url(str(file_url), resolve_dns=True)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc) or "i18n:api.mods.invalid_download_url") from None

    clean_new = os.path.basename(str(new_filename).replace("\\", "/")).strip()
    if (
        not clean_new
        or clean_new in (".", "..")
        or "/" in str(new_filename)
        or "\\" in str(new_filename)
        or "\x00" in clean_new
    ):
        raise HTTPException(400, detail="i18n:api.files.invalid_path")
    new_filename = clean_new

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    target_dir, old_path = find_existing_artifact(server, old_filename)

    if not target_dir or not old_path or not os.path.exists(old_path):
        raise HTTPException(404, detail="i18n:api.files.not_found")

    if not new_filename.endswith(".jar"):
        new_filename += ".jar"
    new_path = safe_join(target_dir, new_filename)
    ensure_no_symlink_ancestors(Path(server.directory).resolve(), Path(new_path).parent)
    if Path(new_path).is_symlink():
        raise HTTPException(400, detail="i18n:api.files.invalid_path")

    # 1. Rename old to .old
    old_backup_path = str(old_path) + ".old"
    if os.path.exists(old_backup_path):
        os.remove(old_backup_path)
    os.rename(old_path, old_backup_path)

    # 2. Download new to .part
    part_path = str(new_path) + ".part"
    try:
        await stream_mod_download(
            file_url,
            Path(part_path),
            timeout=30.0,
            client_factory=httpx.AsyncClient,
        )
        # 3. Rename .part to .jar
        os.rename(part_path, new_path)

        if body.get("provider") in ("hangar", "spigotmc") and body.get("project_id"):
            catalog_providers.record_artifact_provenance(
                server_id,
                os.path.basename(new_path),
                provider=str(body.get("provider")),
                project_id=str(body.get("project_id")),
                version_id=body.get("version_id"),
                version_number=body.get("version"),
            )

        # Emit audit
        await _alertevt.emit_event(
            "config.mod",
            server_id=server_id,
            label=new_filename,
            detail={"action": "update", "old_filename": old_filename, "new_filename": new_filename},
            created_by=current_user.username,
            source="user",
        )
        try:
            from services.automation_engine.state_tracker import AutomationStateTracker

            AutomationStateTracker.instance().record_event(server_id, "update.apply_done")
            AutomationStateTracker.instance().record_event(server_id, "update.version_changed")
        except Exception:  # noqa: BLE001
            pass
        return {"message": "i18n:api.mods.update_successful"}
    except Exception as e:  # noqa: BLE001
        logger.error(f"Failed to update mod {old_filename}: {e}")
        try:
            from services.automation_engine.state_tracker import AutomationStateTracker

            AutomationStateTracker.instance().record_event(server_id, "update.apply_failed")
        except Exception:  # noqa: BLE001
            pass
        # Rollback
        if os.path.exists(part_path):
            os.remove(part_path)
        if os.path.exists(old_backup_path) and not os.path.exists(old_path):
            os.rename(old_backup_path, old_path)
        raise HTTPException(500, detail="i18n:api.mods.update_failed_rollback") from None


@router.post("/{server_id}/mods/install_modpack")
async def install_server_modpack(
    *,
    server_id: str,
    body: dict,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    """
    EN: Start a background task to download and extract a modpack into the server directory.
    JA: Modパックをダウンロードしてサーバーディレクトリに展開するバックグラウンドタスクを開始する。
    """
    file_url = body.get("file_url")
    provider = body.get("provider")

    if not file_url or not provider:
        raise HTTPException(400, detail="i18n:api.mods.missing_parameters")
    if provider not in ("modrinth", "curseforge"):
        raise HTTPException(400, detail="i18n:api.mods.unknown_provider")
    try:
        file_url = await validate_mod_download_url(str(file_url), resolve_dns=True)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc) or "i18n:api.mods.invalid_download_url") from None

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    # Start task
    from services.modpack_worker import run_modpack_install
    from services.task_manager import TaskManager

    task_label = f"i18n:api.mods.task_modpack_label?provider={_i18n_param(provider)}"
    task = TaskManager.create(label=task_label, task_type="install", server_id=server_id)

    background_tasks.add_task(
        run_modpack_install,
        task.id,
        server_id,
        file_url,
        provider,
        current_user.username,
        is_admin=(getattr(current_user, "role", "user") == "admin"),
    )

    return {"message": "i18n:api.mods.modpack_started", "task_id": task.id}


@router.post("/{server_id}/mods/rollback")
async def rollback_server_mod(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    old_filename = body.get("old_filename") or body.get("filename")
    if not old_filename or not old_filename.endswith(".old"):
        raise HTTPException(400, detail="i18n:api.mods.invalid_old_filename")

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    target_dir, old_path = find_existing_artifact(server, old_filename)
    if not target_dir or not old_path or not os.path.exists(old_path):
        raise HTTPException(404, detail="i18n:api.mods.backup_not_found")

    restored_filename = old_filename[:-4]
    restored_path = safe_join(target_dir, restored_filename)

    # 1. 明示的に渡された current_filename の新バージョン .jar を削除
    current_filename = body.get("current_filename")
    if current_filename and current_filename != old_filename:
        try:
            curr_path = safe_join(target_dir, current_filename)
            if os.path.exists(curr_path):
                os.remove(curr_path)
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Failed to remove current jar {current_filename}: {e}")

    # 2. 自動検出: 同一プレフィックスを持つアクティブな新バージョン .jar を削除し二重ロードを防止
    prefix = re.split(r"[-_][0-9vV]", restored_filename)[0].lower()
    if len(prefix) >= 3 and os.path.exists(target_dir):
        for entry in os.scandir(target_dir):
            if entry.is_file() and entry.name.endswith(".jar") and not entry.name.endswith(".old"):
                if entry.name != restored_filename and entry.name.lower().startswith(prefix):
                    try:
                        os.remove(entry.path)
                        logger.info(f"Removed newer version jar during rollback: {entry.name}")
                    except Exception as e:  # noqa: BLE001
                        logger.warning(f"Failed to remove conflicting jar {entry.name}: {e}")

    # 3. 復元先ファイルが既に存在する場合は削除して上書き可能にする
    if os.path.exists(restored_path):
        os.remove(restored_path)

    os.rename(old_path, restored_path)

    await _alertevt.emit_event(
        "config.mod",
        server_id=server_id,
        label=restored_filename,
        detail={"action": "rollback", "restored": restored_filename},
        created_by=current_user.username,
        source="user",
    )
    return {"message": "i18n:api.mods.rollback_successful"}


@router.get("/{server_id}/mods/config_candidates")
async def get_config_candidates(
    *,
    server_id: str,
    filename: Annotated[str, Query()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.read"))],
):
    """
    EN: Find configuration file and directory candidates for a given mod/plugin filename.
    JA: 指定されたMod/プラグインファイル名に対応する設定ファイル・ディレクトリの候補を検出する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    # Strip extension for base name
    base_name = filename
    if base_name.endswith(".jar"):
        base_name = base_name[:-4]
    elif base_name.endswith(".jar.disabled"):
        base_name = base_name[:-13]

    # Try to clean up version numbers e.g. "worldedit-bukkit-7.2.14" -> "worldedit" (heuristic)
    # A simple heuristic: split by '-' and take the first few parts, or just look for directories containing the base name prefix.
    import re

    clean_name = re.sub(r"[-_][vV]?\d+.*$", "", base_name)
    if not clean_name:
        clean_name = base_name

    candidates = []

    config_dir = safe_join(server.directory, "config")
    plugins_dir = safe_join(server.directory, "plugins")

    prefix = clean_name.split("-")[0].lower() if "-" in clean_name else clean_name.lower()

    # 1. config/ModName.*
    if os.path.exists(config_dir):
        for entry in os.scandir(config_dir):
            ename = entry.name.lower()
            if entry.is_file() and (
                ename.startswith(clean_name.lower()) or (len(prefix) >= 3 and ename.startswith(prefix))
            ):
                rel = os.path.relpath(entry.path, server.directory).replace("\\", "/")
                candidates.append(rel)

    # 2. plugins/PluginName/config.*
    if os.path.exists(plugins_dir):
        for entry in os.scandir(plugins_dir):
            ename = entry.name.lower()
            if entry.is_dir() and (
                ename.startswith(clean_name.lower()) or (len(prefix) >= 3 and ename.startswith(prefix))
            ):
                for sub_entry in os.scandir(entry.path):
                    if sub_entry.is_file() and sub_entry.name.lower() in ("config.yml", "config.json", "config.toml"):
                        rel = os.path.relpath(sub_entry.path, server.directory).replace("\\", "/")
                        candidates.append(rel)

    return {"candidates": list(set(candidates))}


@router.post("/{server_id}/mods/bulk_action")
async def bulk_action_server_mods(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.file.write"))],
):
    action = body.get("action")
    filenames = body.get("filenames", [])

    if not action or not filenames:
        raise HTTPException(400, detail="i18n:api.mods.invalid_bulk_params")

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")

    success = []
    failed = []

    for fname in filenames:
        try:
            target_dir, old_path = find_existing_artifact(server, fname)
            if not target_dir or not old_path or not os.path.exists(old_path):
                failed.append(fname)
                continue

            if action == "delete":
                os.remove(old_path)
                success.append(fname)
            elif action == "enable":
                if fname.endswith(".disabled"):
                    new_fname = fname[:-9]
                    new_path = safe_join(target_dir, new_fname)
                    os.rename(old_path, new_path)
                    success.append(fname)
                else:
                    failed.append(fname)
            elif action == "disable":
                if fname.endswith(".jar"):
                    new_fname = fname + ".disabled"
                    new_path = safe_join(target_dir, new_fname)
                    os.rename(old_path, new_path)
                    success.append(fname)
                else:
                    failed.append(fname)
            else:
                failed.append(fname)
        except Exception:  # noqa: BLE001
            failed.append(fname)

    if success:
        await _alertevt.emit_event(
            "config.mod",
            server_id=server_id,
            label=f"Bulk {action}",
            detail={"action": f"bulk_{action}", "success_count": len(success)},
            created_by=current_user.username,
            source="user",
        )

    return {"success": success, "failed": failed}
