"""
EN: Modpack installation background worker extracting client and server packages with path protection.
JA: パストラバーサル保護を施してクライアントおよびサーバーパッケージを展開する Modpack インストールワーカー。
"""

import json
import logging
import os
import shutil
import tempfile
import zipfile
from types import SimpleNamespace

import httpx
from core.i18n_helper import _i18n_param
from database import AsyncSessionLocal
from models import MinecraftServer
from sqlalchemy import select

from services import alert_events as _alertevt
from services.mod_destination import resolve_artifact_dir
from services.path_safety import safe_join, validate_archive_members
from services.task_manager import TaskManager

logger = logging.getLogger(__name__)


async def run_modpack_install(task_id: str, server_id: str, file_url: str, provider: str, user_name: str):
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

        with tempfile.TemporaryDirectory() as tmpdir:
            archive_path = os.path.join(tmpdir, "modpack.zip")

            # 1. Download
            async with httpx.AsyncClient(timeout=60) as client:
                async with client.stream("GET", file_url) as resp:
                    resp.raise_for_status()
                    with open(archive_path, "wb") as f:
                        async for chunk in resp.aiter_bytes():
                            f.write(chunk)

            TaskManager.update(task_id, 20, "i18n:api.mods.modpack_extracting")

            # 2. Extract & Parse
            extract_dir = os.path.join(tmpdir, "extracted")
            os.makedirs(extract_dir, exist_ok=True)

            with zipfile.ZipFile(archive_path, "r") as zip_ref:
                validate_archive_members(extract_dir, zip_ref.namelist())
                zip_ref.extractall(extract_dir)

            if provider == "modrinth":
                # Look for modrinth.index.json
                index_path = os.path.join(extract_dir, "modrinth.index.json")
                if not os.path.exists(index_path):
                    raise RuntimeError("i18n:api.mods.modpack_missing_index")

                with open(index_path, "r") as f:
                    manifest = json.load(f)

                files = manifest.get("files", [])
                total_files = len(files)

                # Create directories
                os.makedirs(mods_dir, exist_ok=True)

                # Overrides
                overrides_dir = os.path.join(extract_dir, "overrides")
                if os.path.exists(overrides_dir):
                    _copy_overrides(overrides_dir, server_dir)

                TaskManager.update(task_id, 40, f"i18n:api.mods.modpack_downloading_mods?total={total_files}")

                success_count = 0
                async with httpx.AsyncClient(timeout=60) as client:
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

                            # EN: Route bare filenames via mod_destination while preserving explicit relative subpaths.
                            # JA: 相対サブパス付きエントリはそのまま安全結合し、単独ファイル名の場合は配置先解決サービスで振り分ける。
                            rel_norm = target_rel_path.replace("\\", "/")
                            dl_url = downloads[0]
                            resp = await client.get(dl_url)
                            resp.raise_for_status()

                            if "/" in rel_norm:
                                target_abs = safe_join(server_dir, target_rel_path)
                            else:
                                dest_dir = resolve_artifact_dir(server_ref, jar_path_or_bytes=resp.content)
                                target_abs = safe_join(dest_dir, target_rel_path)
                            os.makedirs(os.path.dirname(target_abs), exist_ok=True)

                            with open(target_abs, "wb") as f:
                                f.write(resp.content)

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

                with open(index_path, "r") as f:
                    manifest = json.load(f)

                files = manifest.get("files", [])
                total_files = len(files)

                # Create directories
                os.makedirs(mods_dir, exist_ok=True)

                # Overrides
                overrides_dir = os.path.join(extract_dir, manifest.get("overrides", "overrides"))
                if os.path.exists(overrides_dir):
                    _copy_overrides(overrides_dir, server_dir)

                TaskManager.update(task_id, 40, f"i18n:api.mods.modpack_resolving_cf?total={total_files}")

                success_count = 0
                # Curseforge requires querying API for each projectID/fileID to get download URL
                from core.config import settings

                cf_key = settings.CURSEFORGE_API_KEY

                if not cf_key:
                    raise RuntimeError("i18n:api.mods.curseforge_key_missing")

                headers = {"x-api-key": cf_key}
                async with httpx.AsyncClient(timeout=30) as client:
                    for i, mfile in enumerate(files):
                        try:
                            pid = mfile.get("projectID")
                            fid = mfile.get("fileID")
                            if not pid or not fid:
                                continue

                            # Get file info
                            file_resp = await client.get(
                                f"https://api.curseforge.com/v1/mods/{pid}/files/{fid}", headers=headers
                            )
                            if file_resp.status_code == 200:
                                fdata = file_resp.json().get("data", {})
                                dl_url = fdata.get("downloadUrl")
                                fname = fdata.get("fileName")

                                if dl_url and fname:
                                    dl = await client.get(dl_url)
                                    dl.raise_for_status()
                                    dest_dir = resolve_artifact_dir(server_ref, jar_path_or_bytes=dl.content)
                                    os.makedirs(dest_dir, exist_ok=True)
                                    target_abs = safe_join(dest_dir, fname)
                                    with open(target_abs, "wb") as outf:
                                        outf.write(dl.content)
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


def _copy_overrides(src_dir: str, dst_dir: str):
    """
    EN: Safely copy modpack override files preventing path traversal outside target directory.
    JA: 対象ディレクトリ外へのパストラバーサルを防止しながら Modpack オーバーライドファイルを安全にコピーする。
    """
    for root, dirs, files in os.walk(src_dir):  # noqa: B007
        rel_dir = os.path.relpath(root, src_dir)
        target_dir = safe_join(dst_dir, rel_dir)
        os.makedirs(target_dir, exist_ok=True)

        for file in files:
            src_file = os.path.join(root, file)
            dst_file = safe_join(target_dir, file)
            # Avoid overwriting critical server files (like server.properties if we don't want to)
            # But modpacks usually expect to overwrite config/ and sometimes server.properties.
            shutil.copy2(src_file, dst_file)
