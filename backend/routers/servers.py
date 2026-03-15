"""Servers router - CRUD + start/stop/restart + jar download"""
import io
import os
import asyncio
import httpx
import platform
import shutil
import stat
import zipfile
from fastapi import APIRouter, Depends, HTTPException, Request, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional, Dict, Any
from database import get_db
from models import MinecraftServer, AuditLog
from schemas import ServerCreate, ServerUpdate, ServerOut
from core.security import get_current_user, require_admin
from core.config import settings
from services.minecraft import MinecraftProcess, BedrockProcess, MinecraftManager
from services.java_manager import ensure_java, get_required_java
import psutil
import logging

router = APIRouter()
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# ユーティリティ
# ─────────────────────────────────────────────────────────────

def _next_port(used: list[int]) -> int:
    port = 25565
    while port in used:
        port += 1
    return port


async def _log_audit(db, user, action, target, detail="", ip=""):
    db.add(AuditLog(
        user_id=user.id, action=action, target=target,
        detail=detail, ip_address=ip
    ))


def _check_jar_ready(server: MinecraftServer) -> bool:
    """JARファイル（またはBedrockバイナリ）が実在するか確認"""
    if not server.directory:
        return False
    if server.server_type == "bedrock":
        exe = ("bedrock_server.exe"
               if platform.system().lower() == "windows"
               else "bedrock_server")
        path = os.path.join(server.directory, exe)
        return os.path.isfile(path) and os.path.getsize(path) > 0
    jar_path = os.path.join(server.directory, server.jar_file)
    return os.path.isfile(jar_path) and os.path.getsize(jar_path) > 0


def _dir_exists(server: MinecraftServer) -> bool:
    """機能②: サーバーディレクトリが実在するか確認（ゴーストチェック）"""
    return bool(server.directory) and os.path.isdir(server.directory)


def _server_to_dict(server: MinecraftServer) -> Dict[str, Any]:
    """ORM → dict（jar_ready / ghost フラグを付与）"""
    ghost = not _dir_exists(server)
    return {
        "id": server.id,
        "name": server.name,
        "display_name": server.display_name,
        "server_type": server.server_type,
        "mc_version": server.mc_version,
        "java_version": server.java_version,
        "port": server.port,
        "max_memory": server.max_memory,
        "min_memory": server.min_memory,
        "jvm_args": server.jvm_args,
        "jar_file": server.jar_file,
        # 機能②: ゴーストの場合は強制的に "lost" ステータスにする
        "status": "lost" if ghost else server.status,
        "auto_restart": server.auto_restart,
        "eula_accepted": server.eula_accepted,
        "jar_ready": False if ghost else _check_jar_ready(server),
        "ghost": ghost,
        "motd": server.motd,
        "discord_channel_id": server.discord_channel_id,
        "dynmap_url": server.dynmap_url,
        "created_at": server.created_at,
    }


# ─────────────────────────────────────────────────────────────
# JARダウンロード（バックグラウンドタスク）
# ─────────────────────────────────────────────────────────────

async def _download_jar_for_server(server: MinecraftServer) -> bool:
    """
    サーバー種別・MCバージョンに応じた実行ファイルを非同期ダウンロード。
    - paper / spigot : PaperMC API
    - vanilla / forge / fabric : Mojang Manifest
    - bedrock : Bedrock Dedicated Server ZIP（障害⑤修正: 実行権限も付与）
    """
    server_dir = server.directory
    mc_version = server.mc_version.strip()
    server_type = server.server_type.lower()
    os.makedirs(server_dir, exist_ok=True)

    try:
        async with httpx.AsyncClient(timeout=300, follow_redirects=True) as client:

            # ── Paper ──────────────────────────────────────────────────
            if server_type in ("paper", "spigot"):
                builds_url = (
                    f"https://api.papermc.io/v2/projects/paper"
                    f"/versions/{mc_version}/builds"
                )
                resp = await client.get(builds_url)
                resp.raise_for_status()
                builds = resp.json().get("builds", [])
                if not builds:
                    raise ValueError(f"Paper builds not found for {mc_version}")
                latest = sorted(builds, key=lambda b: b["build"])[-1]
                build_num = latest["build"]
                jar_name = latest["downloads"]["application"]["name"]
                dl_url = (
                    f"https://api.papermc.io/v2/projects/paper"
                    f"/versions/{mc_version}/builds/{build_num}/downloads/{jar_name}"
                )
                jar_path = os.path.join(server_dir, server.jar_file)
                logger.info(f"Downloading Paper JAR → {jar_path}")
                async with client.stream("GET", dl_url) as r:
                    r.raise_for_status()
                    with open(jar_path, "wb") as f:
                        async for chunk in r.aiter_bytes(65536):
                            f.write(chunk)

            # ── Vanilla / Forge / Fabric ───────────────────────────────
            elif server_type in ("vanilla", "forge", "fabric"):
                manifest_url = (
                    "https://launchermeta.mojang.com/mc/game/version_manifest_v2.json"
                )
                resp = await client.get(manifest_url)
                resp.raise_for_status()
                data = resp.json()
                versions = data.get("versions", [])
                ver_info = next(
                    (v for v in versions if v["id"] == mc_version), None
                )
                if not ver_info:
                    latest_release = data.get("latest", {}).get("release", "")
                    ver_info = next(
                        (v for v in versions if v["id"] == latest_release), None
                    )
                if not ver_info:
                    raise ValueError(f"Version {mc_version} not found in Mojang manifest")
                ver_resp = await client.get(ver_info["url"])
                ver_resp.raise_for_status()
                dl_url = ver_resp.json()["downloads"]["server"]["url"]
                jar_path = os.path.join(server_dir, server.jar_file)
                logger.info(f"Downloading Vanilla JAR → {jar_path}")
                async with client.stream("GET", dl_url) as r:
                    r.raise_for_status()
                    with open(jar_path, "wb") as f:
                        async for chunk in r.aiter_bytes(65536):
                            f.write(chunk)

            # ── Bedrock ────────────────────────────────────────────────
            elif server_type == "bedrock":
                is_win = platform.system().lower() == "windows"
                if is_win:
                    dl_url = "https://minecraft.azureedge.net/bin-win/bedrock-server-latest.zip"
                else:
                    dl_url = "https://minecraft.azureedge.net/bin-linux/bedrock-server-latest.zip"

                logger.info(f"Downloading Bedrock server ZIP → {server_dir}")
                resp = await client.get(dl_url)
                resp.raise_for_status()
                with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                    zf.extractall(server_dir)

                # 障害⑤修正: Linux では実行権限を付与
                if not is_win:
                    exe_path = os.path.join(server_dir, "bedrock_server")
                    if os.path.exists(exe_path):
                        st = os.stat(exe_path)
                        os.chmod(
                            exe_path,
                            st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH,
                        )
                        logger.info(f"chmod +x applied: {exe_path}")
                    # 依存 .so ファイルにも実行権限を付与
                    for fname in os.listdir(server_dir):
                        if fname.endswith(".so") or fname.endswith(".so.1"):
                            p = os.path.join(server_dir, fname)
                            os.chmod(p, os.stat(p).st_mode | stat.S_IREAD | stat.S_IRGRP)

                logger.info(f"Bedrock server ready at {server_dir}")
                return True

            else:
                raise ValueError(f"Unknown server type: {server_type}")

        logger.info(f"Download complete: {server_dir}")
        return True

    except Exception as e:
        logger.error(f"Download failed for {server.id}: {e}")
        return False


# ─────────────────────────────────────────────────────────────
# 機能③: 動的MCバージョン一覧取得
# ─────────────────────────────────────────────────────────────

@router.get("/mc-versions")
async def get_mc_versions(current_user=Depends(get_current_user)):
    """
    機能③: Mojang Manifest API からリリース版バージョン一覧を動的取得。
    Paper サポート一覧も取得して重複排除したリストを返す。
    """
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            # Mojang から全リリース版取得
            resp = await client.get(
                "https://launchermeta.mojang.com/mc/game/version_manifest_v2.json"
            )
            resp.raise_for_status()
            data = resp.json()
            latest_release = data.get("latest", {}).get("release", "")
            mojang_versions = [
                v["id"] for v in data.get("versions", [])
                if v.get("type") == "release"
            ][:30]  # 最新30件に絞る

        return {
            "latest": latest_release,
            "versions": mojang_versions,
        }
    except Exception as e:
        logger.warning(f"Failed to fetch MC versions from Mojang: {e}")
        # フォールバック: ハードコードリスト
        fallback = [
            "1.21.4", "1.21.3", "1.21.1", "1.21",
            "1.20.6", "1.20.4", "1.20.2", "1.20.1", "1.20",
            "1.19.4", "1.19.2", "1.18.2", "1.17.1", "1.16.5",
        ]
        return {"latest": fallback[0], "versions": fallback}


# ─────────────────────────────────────────────────────────────
# システム情報（/system/info は /{server_id} より先に定義する必要あり）
# ─────────────────────────────────────────────────────────────

@router.get("/system/info")
async def system_info(current_user=Depends(get_current_user)):
    disk = psutil.disk_usage("/")
    mem = psutil.virtual_memory()
    return {
        "cpu_percent": psutil.cpu_percent(interval=0.5),
        "memory_total_mb": mem.total / 1024 / 1024,
        "memory_used_mb": mem.used / 1024 / 1024,
        "memory_percent": mem.percent,
        "disk_total_gb": disk.total / 1024 / 1024 / 1024,
        "disk_used_gb": disk.used / 1024 / 1024 / 1024,
        "disk_percent": disk.percent,
    }


# ─────────────────────────────────────────────────────────────
# CRUD
# ─────────────────────────────────────────────────────────────

@router.get("/", response_model=List[ServerOut])
async def list_servers(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(MinecraftServer))
    servers = result.scalars().all()
    out = []
    for s in servers:
        # 機能②: ゴーストチェック（ディレクトリ消滅）
        if not _dir_exists(s):
            # プロセスが残っていれば強制終了してステータスを lost に
            proc = MinecraftManager.get(s.id)
            if proc and proc.status == "running":
                await proc.force_kill()
                MinecraftManager.remove(s.id)
            s.status = "lost"
        else:
            proc = MinecraftManager.get(s.id)
            if proc:
                s.status = proc.status
        d = _server_to_dict(s)
        out.append(ServerOut(**d))
    return out


@router.post("/", response_model=ServerOut)
async def create_server(
    payload: ServerCreate,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(select(MinecraftServer.port))
    used_ports = [row[0] for row in result.all()]

    port = payload.port or _next_port(used_ports)
    if port in used_ports:
        raise HTTPException(400, detail=f"ポート {port} は既に使用中です")

    server_dir = os.path.join(os.path.abspath(settings.SERVERS_DIR), payload.name)
    os.makedirs(server_dir, exist_ok=True)

    java_ver = get_required_java(payload.mc_version) if payload.mc_version else 21
    server = MinecraftServer(
        name=payload.name,
        display_name=payload.display_name or payload.name,
        server_type=payload.server_type,
        mc_version=payload.mc_version,
        java_version=str(java_ver),
        port=port,
        max_memory=payload.max_memory,
        min_memory=payload.min_memory,
        jvm_args=payload.jvm_args,
        jar_file=payload.jar_file,
        motd=payload.motd,
        auto_restart=payload.auto_restart,
        directory=server_dir,
        status="stopped",
    )
    db.add(server)
    await _log_audit(
        db, current_user, "server_create", payload.name,
        ip=request.client.host if request.client else "",
    )
    await db.commit()
    await db.refresh(server)

    background_tasks.add_task(_download_jar_for_server, server)

    d = _server_to_dict(server)
    return ServerOut(**d)


@router.get("/{server_id}", response_model=ServerOut)
async def get_server(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")

    # 機能②: ゴーストチェック
    if not _dir_exists(server):
        server.status = "lost"
    else:
        proc = MinecraftManager.get(server_id)
        if proc:
            server.status = proc.status

    d = _server_to_dict(server)
    return ServerOut(**d)


@router.patch("/{server_id}", response_model=ServerOut)
async def update_server(
    server_id: str,
    payload: ServerUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(server, field, value)
    await _log_audit(
        db, current_user, "server_update", server.name,
        ip=request.client.host if request.client else "",
    )
    await db.commit()
    await db.refresh(server)
    d = _server_to_dict(server)
    return ServerOut(**d)


@router.delete("/{server_id}")
async def delete_server(
    server_id: str,
    request: Request,
    delete_files: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """
    機能①: サーバー削除。
    delete_files=true を渡すとサーバーディレクトリも物理削除する。
    """
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")

    # 起動中なら先に停止
    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        await proc.stop()
    MinecraftManager.remove(server_id)

    server_dir = server.directory
    server_name = server.name

    await _log_audit(
        db, current_user, "server_delete", server_name,
        detail=f"delete_files={delete_files}",
        ip=request.client.host if request.client else "",
    )
    await db.delete(server)
    await db.commit()

    # 機能①: ファイルごと削除
    if delete_files and server_dir and os.path.isdir(server_dir):
        try:
            shutil.rmtree(server_dir)
            logger.info(f"Server directory deleted: {server_dir}")
        except Exception as e:
            logger.warning(f"Failed to delete directory {server_dir}: {e}")
            return {"message": "DBからは削除しましたが、ファイルの削除に失敗しました", "dir": server_dir}

    return {"message": "削除しました"}


# ─────────────────────────────────────────────────────────────
# JARダウンロード（手動トリガー）
# ─────────────────────────────────────────────────────────────

@router.post("/{server_id}/download-jar")
async def download_jar(
    server_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")
    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        raise HTTPException(400, detail="稼働中のサーバーは更新できません")
    background_tasks.add_task(_download_jar_for_server, server)
    return {"message": "ダウンロードを開始しました。完了後に起動できます。"}


# ─────────────────────────────────────────────────────────────
# 起動 / 停止 / 再起動 / 強制終了
# ─────────────────────────────────────────────────────────────

@router.post("/{server_id}/start")
async def start_server(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")

    # 機能②: ゴーストは起動不可
    if not _dir_exists(server):
        raise HTTPException(400, detail="サーバーディレクトリが存在しません（ゴーストサーバー）")

    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        raise HTTPException(400, detail="既に起動中です")

    if not server.eula_accepted:
        raise HTTPException(400, detail="EULAに同意してください")

    if not _check_jar_ready(server):
        raise HTTPException(
            400,
            detail="実行ファイルが見つかりません。先にダウンロードしてください。",
        )

    # 障害⑤修正: Bedrock は BedrockProcess、それ以外は MinecraftProcess
    if server.server_type == "bedrock":
        proc = BedrockProcess(
            server_id=server.id,
            server_dir=server.directory,
        )
    else:
        java_path = await ensure_java(server.mc_version)
        proc = MinecraftProcess(
            server_id=server.id,
            server_dir=server.directory,
            jar_file=server.jar_file,
            java_path=java_path,
            min_mem=server.min_memory,
            max_mem=server.max_memory,
            jvm_args=server.jvm_args,
        )

    MinecraftManager.set(server_id, proc)
    success = await proc.start()
    if success:
        server.status = "running"
        if server.server_type != "bedrock":
            server.java_version = str(get_required_java(server.mc_version))
        await _log_audit(
            db, current_user, "server_start", server.name,
            ip=request.client.host if request.client else "",
        )
        await db.commit()
        return {"message": "起動しました"}
    else:
        raise HTTPException(500, detail="起動に失敗しました")


@router.post("/{server_id}/stop")
async def stop_server(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    proc = MinecraftManager.get(server_id)
    if not proc or proc.status != "running":
        raise HTTPException(400, detail="サーバーは起動していません")
    await proc.stop()
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if server:
        server.status = "stopped"
        await _log_audit(
            db, current_user, "server_stop", server.name,
            ip=request.client.host if request.client else "",
        )
        await db.commit()
    return {"message": "停止しました"}


@router.post("/{server_id}/restart")
async def restart_server(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    proc = MinecraftManager.get(server_id)
    if not proc:
        raise HTTPException(404, detail="プロセスが見つかりません")
    await proc.stop()
    await proc.start()
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if server:
        await _log_audit(
            db, current_user, "server_restart", server.name,
            ip=request.client.host if request.client else "",
        )
        await db.commit()
    return {"message": "再起動しました"}


@router.post("/{server_id}/force-kill")
async def force_kill_server(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.force_kill()
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if server:
        server.status = "stopped"
        await _log_audit(
            db, current_user, "server_force_kill", server.name,
            ip=request.client.host if request.client else "",
        )
        await db.commit()
    return {"message": "強制終了しました"}


# ─────────────────────────────────────────────────────────────
# EULA 同意
# ─────────────────────────────────────────────────────────────

@router.post("/{server_id}/eula")
async def accept_eula(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404)
    os.makedirs(server.directory, exist_ok=True)
    eula_path = os.path.join(server.directory, "eula.txt")
    with open(eula_path, "w") as f:
        f.write("# Generated by Sector-Tail\n")
        f.write("# https://aka.ms/MinecraftEULA\n")
        f.write("eula=true\n")
    server.eula_accepted = True
    await db.commit()
    return {"message": "EULAに同意しました"}


# ─────────────────────────────────────────────────────────────
# ステータス・ブロードキャスト
# ─────────────────────────────────────────────────────────────

@router.get("/{server_id}/status")
async def server_status(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    proc = MinecraftManager.get(server_id)
    if not proc:
        return {"status": "stopped", "cpu": 0, "memory_mb": 0, "uptime_seconds": 0}
    usage = proc.get_resource_usage()
    uptime = 0
    if proc.started_at:
        from datetime import datetime, timezone
        uptime = int((datetime.now(timezone.utc) - proc.started_at).total_seconds())
    return {"status": proc.status, "uptime_seconds": uptime, **usage}


@router.post("/{server_id}/broadcast")
async def broadcast(
    server_id: str,
    body: dict,
    current_user=Depends(get_current_user),
):
    proc = MinecraftManager.get(server_id)
    if not proc:
        raise HTTPException(404)
    await proc.send_command(f"say {body.get('message', '')}")
    return {"message": "送信しました"}