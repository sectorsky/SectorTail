# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Modpack installation background worker extracting client and server packages with path protection.
JA: パストラバーサル保護を施してクライアントおよびサーバーパッケージを展開する Modpack インストールワーカー。
"""

import json
import logging
import os
import re
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace

import httpx
from core.config import settings
from core.i18n_helper import _i18n_param
from database import AsyncSessionLocal
from models import MinecraftServer
from sqlalchemy import select

from services import alert_events as _alertevt
from services.mod_destination import resolve_artifact_dir
from services.mod_download_guard import stream_mod_download
from services.path_safety import (
    ensure_no_symlink_ancestors,
    is_protected_launch_file,
    resolve_within,
    safe_extract_zip,
    safe_join,
)
from services.task_manager import TaskManager

logger = logging.getLogger(__name__)
_CF_ID_RE = re.compile(r"^\d{1,12}$")


async def run_modpack_install(
    task_id: str,
    server_id: str,
    file_url: str,
    provider: str,
    user_name: str,
    *,
    is_admin: bool = False,
):
    TaskManager.update(task_id, 5, "i18n:api.mods.modpack_downloading_archive")

    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
            server = result.scalar_one_or_none()
            if not server:
                raise RuntimeError("i18n:api.files.server_not_found")

            server_dir = server.directory
            st = (server.server_type or "").lower()
            server_ref = SimpleNamespace(server_type=st, directory=server_dir)
            mods_dir = resolve_artifact_dir(server_ref)

        srv_root = Path(server_dir).resolve()
        reject_launch = not is_admin

        with tempfile.TemporaryDirectory() as tmpdir:
            archive_path = os.path.join(tmpdir, "modpack.zip")

            # 1. Download
            await stream_mod_download(
                file_url,
                Path(archive_path),
                client_factory=httpx.AsyncClient,
            )

            TaskManager.update(task_id, 20, "i18n:api.mods.modpack_extracting")

            # 2. Extract & Parse
            extract_dir = os.path.join(tmpdir, "extracted")
            os.makedirs(extract_dir, exist_ok=True)
            safe_extract_zip(
                archive_path,
                extract_dir,
                max_bytes=int(settings.IMPORT_MAX_EXTRACT_BYTES),
                max_entries=int(settings.IMPORT_MAX_ENTRIES),
                max_ratio=int(settings.IMPORT_MAX_COMPRESSION_RATIO),
                reject_symlinks=True,
                reject_launch_files=reject_launch,
            )

            if provider == "modrinth":
                # Look for modrinth.index.json
                index_path = os.path.join(extract_dir, "modrinth.index.json")
                if not os.path.exists(index_path):
                    raise RuntimeError("i18n:api.mods.modpack_missing_index")

                with open(index_path, "r", encoding="utf-8") as f:
                    manifest = json.load(f)

                files = manifest.get("files", [])
                total_files = len(files)

                # Create directories
                os.makedirs(mods_dir, exist_ok=True)

                # Overrides
                overrides_dir = os.path.join(extract_dir, "overrides")
                if os.path.exists(overrides_dir):
                    _copy_overrides(overrides_dir, server_dir, reject_launch_files=reject_launch)

                TaskManager.update(task_id, 40, f"i18n:api.mods.modpack_downloading_mods?total={total_files}")

                success_count = 0
                for i, mfile in enumerate(files):
                    try:
                        env = mfile.get("env")
                        if isinstance(env, dict) and env.get("server") == "unsupported":
                            continue

                        downloads = mfile.get("downloads", [])
                        if not downloads:
                            continue

                        target_rel_path = mfile.get("path")  # e.g. mods/fabric-api.jar
                        if not target_rel_path:
                            continue
                        if reject_launch and is_protected_launch_file(target_rel_path):
                            logger.warning("Modpack launch script blocked for non-admin: %s", target_rel_path)
                            continue

                        rel_norm = target_rel_path.replace("\\", "/")
                        dl_url = downloads[0]
                        part_dl = os.path.join(tmpdir, f"modrinth_{i}.part")
                        await stream_mod_download(
                            dl_url,
                            Path(part_dl),
                            client_factory=httpx.AsyncClient,
                        )

                        if "/" in rel_norm:
                            target_abs = safe_join(server_dir, target_rel_path)
                        else:
                            dest_dir = resolve_artifact_dir(server_ref, jar_path_or_bytes=part_dl)
                            target_abs = safe_join(dest_dir, target_rel_path)

                        ensure_no_symlink_ancestors(srv_root, Path(target_abs).parent)
                        os.makedirs(os.path.dirname(target_abs), exist_ok=True)
                        if Path(target_abs).is_symlink():
                            continue
                        _place_file(part_dl, target_abs)

                        success_count += 1
                    except Exception as e:  # noqa: BLE001
                        logger.error(f"Failed to download modpack file: {e}")

                    # EN: Clamp denominator so empty or single-entry manifests avoid ZeroDivisionError.
                    # JA: 空や単一要素のマニフェストでのゼロ除算を防ぐため分母を 1 以上に保つ。
                    progress = 40 + int((i / max(total_files, 1)) * 50)
                    TaskManager.update(
                        task_id,
                        progress,
                        f"i18n:api.mods.modpack_progress?done={success_count}&total={total_files}",
                    )

            elif provider == "curseforge":
                # manifest.json
                index_path = os.path.join(extract_dir, "manifest.json")
                if not os.path.exists(index_path):
                    raise RuntimeError("i18n:api.mods.modpack_missing_manifest")

                with open(index_path, "r", encoding="utf-8") as f:
                    manifest = json.load(f)

                files = manifest.get("files", [])
                total_files = len(files)

                # Create directories
                os.makedirs(mods_dir, exist_ok=True)

                # Overrides (validated strictly within extract_dir)
                overrides_rel = str(manifest.get("overrides") or "overrides")
                overrides_dir_p = resolve_within(extract_dir, overrides_rel)
                if overrides_dir_p.is_dir() and not overrides_dir_p.is_symlink():
                    _copy_overrides(str(overrides_dir_p), server_dir, reject_launch_files=reject_launch)

                TaskManager.update(task_id, 40, f"i18n:api.mods.modpack_resolving_cf?total={total_files}")

                success_count = 0
                cf_key = settings.CURSEFORGE_API_KEY

                if not cf_key:
                    raise RuntimeError("i18n:api.mods.curseforge_key_missing")

                headers = {"x-api-key": cf_key}
                async with httpx.AsyncClient(timeout=30) as client:
                    for i, mfile in enumerate(files):
                        pid = mfile.get("projectID")
                        fid = mfile.get("fileID")
                        try:
                            if not pid or not fid:
                                continue
                            pid_s, fid_s = str(pid).strip(), str(fid).strip()
                            if not (_CF_ID_RE.match(pid_s) and _CF_ID_RE.match(fid_s)):
                                continue

                            # Get file info
                            file_resp = await client.get(
                                f"https://api.curseforge.com/v1/mods/{pid_s}/files/{fid_s}", headers=headers
                            )
                            if file_resp.status_code == 200:
                                fdata = file_resp.json().get("data", {})
                                dl_url = fdata.get("downloadUrl")
                                fname = fdata.get("fileName")

                                if dl_url and fname:
                                    if reject_launch and is_protected_launch_file(fname):
                                        continue
                                    part_dl = os.path.join(tmpdir, f"cf_{i}.part")
                                    await stream_mod_download(
                                        dl_url,
                                        Path(part_dl),
                                        client_factory=httpx.AsyncClient,
                                    )
                                    dest_dir = resolve_artifact_dir(server_ref, jar_path_or_bytes=part_dl)
                                    os.makedirs(dest_dir, exist_ok=True)
                                    target_abs = safe_join(dest_dir, fname)
                                    ensure_no_symlink_ancestors(srv_root, Path(target_abs).parent)
                                    if Path(target_abs).is_symlink():
                                        continue
                                    _place_file(part_dl, target_abs)
                                    success_count += 1
                        except Exception as e:  # noqa: BLE001
                            logger.error(f"Failed to download Curseforge mod {pid}/{fid}: {e}")

                        progress = 40 + int((i / max(total_files, 1)) * 50)
                        TaskManager.update(
                            task_id,
                            progress,
                            f"i18n:api.mods.modpack_progress?done={success_count}&total={total_files}",
                        )

        # Emit audit
        await _alertevt.emit_event(
            "config.mod",
            server_id=server_id,
            label="Modpack Install",
            detail={"action": "modpack", "provider": provider},
            created_by=user_name,
            source="system",
        )
        TaskManager.done(task_id, detail="i18n:api.mods.modpack_complete")

    except Exception as e:  # noqa: BLE001
        logger.exception("Modpack installation failed")
        err_msg = str(e)
        detail = (
            err_msg
            if err_msg.startswith("i18n:")
            else f"i18n:api.mods.modpack_failed?reason={_i18n_param(err_msg[:120])}"
        )
        TaskManager.error(task_id, detail=detail)


def _place_file(source: str, target: str) -> None:
    """
    EN: Move a downloaded file into the server folder. The temporary folder is often on another disk, where a file cannot
        simply be moved, so it is copied next to the target first. The target is only ever replaced by a complete file.
    JA: ダウンロードしたファイルをサーバーのフォルダへ移す。一時フォルダは別のディスクにあることが多く、その場合は
        そのまま移動できないため、先に移動先の隣へコピーする。移動先を置き換えるのは、完全なファイルがそろってからにする。
    """
    folder, name = os.path.split(target)
    partial = os.path.join(folder, f".{name}.part")
    try:
        shutil.copyfile(source, partial)
        os.replace(partial, target)
    except OSError:
        Path(partial).unlink(missing_ok=True)
        raise
    os.unlink(source)


def _copy_overrides(src_dir: str, dst_dir: str, *, reject_launch_files: bool = False):
    """
    EN: Safely copy modpack override files preventing path traversal, symlinks, and launch script overwrites.
    JA: トラバーサル・シンボリックリンク・起動スクリプト上書きを防止しながら Modpack オーバーライドを安全にコピーする。
    """
    dst_root = Path(dst_dir).resolve()
    for root, dirs, files in os.walk(src_dir, followlinks=False):
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(root, d))]
        rel_dir = os.path.relpath(root, src_dir)
        target_dir = safe_join(dst_dir, rel_dir)
        ensure_no_symlink_ancestors(dst_root, Path(target_dir))
        os.makedirs(target_dir, exist_ok=True)

        for file in files:
            src_file = os.path.join(root, file)
            if os.path.islink(src_file):
                continue
            rel_file = file if rel_dir in (".", "") else f"{rel_dir}/{file}"
            if reject_launch_files and is_protected_launch_file(rel_file):
                logger.warning("Blocked protected launch script override from modpack: %s", rel_file)
                continue
            dst_file = safe_join(target_dir, file)
            ensure_no_symlink_ancestors(dst_root, Path(dst_file).parent)
            if Path(dst_file).is_symlink():
                continue
            shutil.copy2(src_file, dst_file)
