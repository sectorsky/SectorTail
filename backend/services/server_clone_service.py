# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server duplication engine executing atomic directory cloning, configuration synchronization, and database replication.
JA: ディレクトリ複製、設定ファイル同期、およびデータベース複製を安全に実行するサーバークローンサービス。
"""

from __future__ import annotations

import asyncio
import os
import shutil
import stat
import uuid
from pathlib import Path
from typing import Literal, Optional

from core.config import settings
from core.logging import get_logger
from fastapi import HTTPException
from models import MinecraftServer, ServerTag, User
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from services import audit_service
from services import permission_service as perms
from services.minecraft import MinecraftManager
from services.minecraft_save_control import freeze_world_writes
from services.path_safety import UPLOAD_ROOT_NAME, ensure_no_symlink_ancestors, is_staging_name, safe_join
from services.server_order_service import next_server_sort_order
from services.server_properties import sync_server_properties

logger = get_logger(__name__)


def resolve_next_available_port(server_type: str, used: list[int]) -> int:
    """
    EN: Determine the next available networking port starting from the server type default base.
    JA: サーバー種別に応じた既定ポートを起点として次の空きポート番号を算出する。
    """
    stype_lower = (server_type or "").lower()
    if stype_lower in ("bedrock", "geyser_standalone", "bedrock_connect", "waterdogpe"):
        base_port = 19132
    elif stype_lower in ("velocity", "bungeecord"):
        base_port = 25577
    elif stype_lower == "viaproxy":
        base_port = 25568
    else:
        base_port = 25565

    port = base_port
    used_set = set(used)
    while port in used_set:
        port += 1
    return port


def _copy_tree_safe(src: str, dst: str) -> None:
    """
    EN: Recursively copy server directory contents preserving strict containment and skipping all symlinks.
    JA: ロックファイルや全シンボリックリンク・特殊ファイルを除外し、コピー先ディレクトリ境界を強制して再帰複製する。
    """
    os.makedirs(dst, exist_ok=True)
    dst_p = Path(dst).resolve()

    for root, dirs, files in os.walk(src, followlinks=False):
        dirs[:] = [
            d
            for d in dirs
            if not d.endswith(".lck")
            and not os.path.islink(os.path.join(root, d))
            and not (root == src and d == UPLOAD_ROOT_NAME)
        ]
        rel_dir = os.path.relpath(root, src)
        if rel_dir == ".":
            target_dir_path = dst_p
        else:
            target_dir_path = (dst_p / rel_dir).resolve()
            if not target_dir_path.is_relative_to(dst_p):
                logger.warning("Skipping out-of-bounds directory during clone: %s", root)
                dirs[:] = []
                continue
            ensure_no_symlink_ancestors(dst_p, target_dir_path)
            target_dir_path.mkdir(parents=True, exist_ok=True)

        for f in files:
            if f == "session.lock" or f.endswith(".lck"):
                continue

            file_src = Path(root) / f
            if file_src.is_symlink():
                logger.warning("Skipping symlink during clone: %s", file_src)
                continue

            file_dst = target_dir_path / f
            if file_dst.is_symlink():
                logger.warning("Skipping symlink destination during clone: %s", file_dst)
                continue

            # EN: Skip socket files and named pipes (FIFOs) which cannot be copied as files.
            # JA: 通常ファイルとしてコピーできないソケットファイルおよび名前付きパイプ (FIFO) を除外。
            try:
                st = file_src.lstat()
                if stat.S_ISSOCK(st.st_mode) or stat.S_ISFIFO(st.st_mode):
                    continue
            except OSError:
                continue

            try:
                shutil.copy2(file_src, file_dst)
            except OSError as copy_err:
                logger.warning("Failed to copy file %s to %s: %s", file_src, file_dst, copy_err)


class _PropertiesSyncShim:
    """
    EN: Shim adapter exposing properties required by sync_server_properties.
    JA: sync_server_properties の要求プロパティを満たす軽量アダプタクラス。
    """

    __slots__ = (
        "directory",
        "port",
        "server_type",
        "motd",
        "name",
        "port_secondary",
        "mc_version",
        "rcon_password",
        "rcon_enabled",
    )

    def __init__(
        self,
        directory: str,
        port: int,
        server_type: str,
        motd: str,
        name: str,
        port_secondary: Optional[int],
        mc_version: str,
    ):
        self.directory = directory
        self.port = port
        self.server_type = server_type
        self.motd = motd
        self.name = name
        self.port_secondary = port_secondary
        self.mc_version = mc_version
        self.rcon_password = ""
        self.rcon_enabled = False


async def clone_server(
    db: AsyncSession,
    source_server_id: str,
    new_name: str,
    port_mode: Literal["inherit", "auto", "manual"] = "auto",
    manual_port: Optional[int] = None,
    copy_tags: bool = True,
    overwrite_existing_by_name: bool = False,
    current_user: Optional[User] = None,
) -> MinecraftServer:
    """
    EN: Clone a Minecraft server instance safely duplicating files and creating or updating database records.
    JA: 稼働中サーバーの一貫性を保護しつつファイルと設定を複製し、クローンサーバーを生成または上書き同期する。
    """
    name_clean = (new_name or "").strip()
    if not name_clean:
        raise HTTPException(status_code=400, detail="i18n:api.servers.name_required")

    # EN: Retrieve source server instance. / JA: コピー元サーバーの取得。
    res = await db.execute(select(MinecraftServer).where(MinecraftServer.id == source_server_id))
    source_server = res.scalar_one_or_none()
    if not source_server:
        raise HTTPException(status_code=404, detail="i18n:api.servers.not_found")

    if not source_server.directory or not os.path.isdir(source_server.directory):
        raise HTTPException(status_code=404, detail="i18n:api.servers.server_dir_missing")

    # EN: Check if target server name already exists. / JA: 同名サーバーの存在確認。
    target_res = await db.execute(select(MinecraftServer).where(MinecraftServer.name == name_clean))
    existing_target = target_res.scalar_one_or_none()

    if existing_target:
        if existing_target.id == source_server.id:
            raise HTTPException(status_code=400, detail="i18n:api.servers.clone_source_same_as_target")

        if not overwrite_existing_by_name:
            raise HTTPException(status_code=400, detail="i18n:api.servers.server_name_exists")

        if current_user is not None and getattr(current_user, "role", "user") != "admin":
            can_settings = await perms.user_has_server_permission(
                db, current_user, "server.settings.write", existing_target.id
            )
            can_files = await perms.user_has_server_permission(
                db, current_user, "server.file.write", existing_target.id
            )
            if not (can_settings and can_files):
                raise HTTPException(status_code=403, detail="i18n:api.servers.forbidden_scope")

        # EN: Reject overwriting if destination server is currently running.
        # JA: 上書き対象が稼働中の場合は安全のため拒否。
        proc = MinecraftManager.get(existing_target.id)
        if (proc and proc.status == "running") or existing_target.status == "running":
            raise HTTPException(status_code=409, detail="i18n:api.servers.clone_target_running")

        target_dir = existing_target.directory
    else:
        # EN: Resolve new destination directory path within servers root.
        # JA: サーバーディレクトリ配下に新規ディレクトリパスを安全に解決。
        if is_staging_name(name_clean):
            raise HTTPException(status_code=400, detail="i18n:api.servers.invalid_server_name")
        target_dir = str(safe_join(settings.SERVERS_DIR, name_clean))

    # EN: Determine primary port number based on requested mode.
    # JA: 指定されたモードに基づきプライマリポート番号を決定。
    if port_mode == "inherit":
        target_port = source_server.port
    elif port_mode == "manual":
        if manual_port is None or not (1 <= manual_port <= 65535):
            raise HTTPException(status_code=400, detail="i18n:api.servers.invalid_port")
        target_port = manual_port
    else:
        # EN: Automatic port allocation mode avoiding all active and configured ports.
        # JA: 既存および設定済みポートを避けた空きポート自動採番モード。
        exclude_id = existing_target.id if existing_target else ""
        used_res = await db.execute(select(MinecraftServer.port).where(MinecraftServer.id != exclude_id))
        used_ports = [r[0] for r in used_res.all() if r[0]]
        target_port = resolve_next_available_port(source_server.server_type, used_ports)

    # EN: Freeze live world writes if source is running to prevent corruption during copy.
    # JA: 稼働中サーバーのワールド書き込みを安全に一時停止してファイル複製を実行。
    source_proc = MinecraftManager.get(source_server.id)
    async with freeze_world_writes(source_proc):
        await asyncio.to_thread(_copy_tree_safe, source_server.directory, target_dir)

    # EN: Synchronize port configurations in destination server.properties file.
    # JA: クローン先ディレクトリの server.properties のポート設定を同期。
    is_bedrock = (source_server.server_type or "").lower() == "bedrock"
    secondary_port = target_port + 1 if is_bedrock else source_server.port_secondary
    shim = _PropertiesSyncShim(
        directory=target_dir,
        port=target_port,
        server_type=source_server.server_type,
        motd=source_server.motd,
        name=name_clean,
        port_secondary=secondary_port,
        mc_version=source_server.mc_version,
    )
    sync_server_properties(shim, create=False)

    # EN: Create or update server database entity. / JA: DB レコードの生成または更新。
    if existing_target:
        cloned = existing_target
        cloned.server_type = source_server.server_type
        cloned.mc_version = source_server.mc_version
        cloned.java_version = source_server.java_version
        cloned.port = target_port
        cloned.port_secondary = secondary_port
        cloned.max_memory = source_server.max_memory
        cloned.min_memory = source_server.min_memory
        cloned.jvm_args = source_server.jvm_args
        cloned.fabric_loader_version = source_server.fabric_loader_version
        cloned.fabric_installer_version = source_server.fabric_installer_version
        cloned.jar_file = source_server.jar_file
        cloned.launch_file = source_server.launch_file
        cloned.status = "stopped"
        cloned.auto_restart = False
        cloned.auto_start_on_boot = False
        cloned.auto_restart_on_crash = source_server.auto_restart_on_crash
        cloned.max_crash_restarts = source_server.max_crash_restarts
        cloned.crash_restart_delay_sec = source_server.crash_restart_delay_sec
        cloned.eula_accepted = source_server.eula_accepted
        cloned.motd = source_server.motd
        cloned.rcon_enabled = source_server.rcon_enabled
        cloned.rcon_port = target_port + 10 if source_server.rcon_port else None
        cloned.rcon_password = source_server.rcon_password
    else:
        cloned = MinecraftServer(
            id=str(uuid.uuid4()),
            name=name_clean,
            display_name=name_clean,
            server_type=source_server.server_type,
            mc_version=source_server.mc_version,
            java_version=source_server.java_version,
            port=target_port,
            port_secondary=secondary_port,
            max_memory=source_server.max_memory,
            min_memory=source_server.min_memory,
            jvm_args=source_server.jvm_args,
            fabric_loader_version=source_server.fabric_loader_version,
            fabric_installer_version=source_server.fabric_installer_version,
            jar_file=source_server.jar_file,
            launch_file=source_server.launch_file,
            status="stopped",
            auto_restart=False,
            auto_start_on_boot=False,
            auto_restart_on_crash=source_server.auto_restart_on_crash,
            max_crash_restarts=source_server.max_crash_restarts,
            crash_restart_delay_sec=source_server.crash_restart_delay_sec,
            eula_accepted=source_server.eula_accepted,
            directory=target_dir,
            motd=source_server.motd,
            discord_channel_id="",
            discord_bot_token="",
            discord_bot_credential_id=None,
            dynmap_url="",
            rcon_enabled=source_server.rcon_enabled,
            rcon_port=target_port + 10 if source_server.rcon_port else None,
            rcon_password=source_server.rcon_password,
            sort_order=await next_server_sort_order(db),
        )
        db.add(cloned)
        await db.flush()

    # EN: Duplicate server tags when requested. / JA: 要求時にサーパータグを複製。
    if copy_tags:
        tags_res = await db.execute(select(ServerTag).where(ServerTag.server_id == source_server.id))
        source_tags = list(tags_res.scalars().all())
        if existing_target:
            await db.execute(delete(ServerTag).where(ServerTag.server_id == cloned.id))
        for stag in source_tags:
            db.add(ServerTag(server_id=cloned.id, name=stag.name, kind=stag.kind))

    await db.commit()
    await db.refresh(cloned)

    audit_service.record(
        db,
        action="server.clone",
        actor=current_user,
        target=f"server:{cloned.id}",
        detail=f"Cloned from {source_server.name} ({source_server.id}) to {cloned.name} (port={cloned.port})",
        server_id=cloned.id,
    )

    logger.info(
        "Successfully cloned server '%s' (%s) -> '%s' (%s)",
        source_server.name,
        source_server.id,
        cloned.name,
        cloned.id,
    )
    return cloned
