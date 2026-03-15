"""Servers router - CRUD + start/stop/restart + jar download"""
import os
import asyncio
import httpx
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional, Dict, Any
from database import get_db
from models import MinecraftServer, AuditLog
from schemas import ServerCreate, ServerUpdate, ServerOut
from core.security import get_current_user, require_admin
from core.config import settings
from services.minecraft import MinecraftProcess, MinecraftManager
from services.java_manager import ensure_java, get_required_java
import psutil
import logging

router = APIRouter()
logger = logging.getLogger(__name__)


def _next_port(used: list[int]) -> int:
    port = 25565
    while port in used:
        port += 1
    return port


async def _log_audit(db, user, action, target, detail="", ip=""):
    db.add(AuditLog(user_id=user.id, action=action, target=target, detail=detail, ip_address=ip))


def _check_jar_ready(server: MinecraftServer) -> bool:
    """Bug Fix ②: JARファイルが実際に存在するか確認"""
    if not server.directory:
        return False
    jar_path = os.path.join(server.directory, server.jar_file)
    return os.path.isfile(jar_path) and os.path.getsize(jar_path) > 0


def _server_to_dict(server: MinecraftServer) -> Dict[str, Any]:
    """ServerORM → dict (jar_readyを付与)"""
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
        "status": server.status,
        "auto_restart": server.auto_restart,
        "eula_accepted": server.eula_accepted,
        "jar_ready": _check_jar_ready(server),
        "motd": server.motd,
        "discord_channel_id": server.discord_channel_id,
        "dynmap_url": server.dynmap_url,
        "created_at": server.created_at,
    }


# ── JARダウンロード用ヘルパー ──────────────────────────────
async def _download_jar_for_server(server: MinecraftServer) -> bool:
    """
    Bug Fix ②: サーバー種別・MCバージョンに応じたJARを非同期でダウンロードする。
    - paper / spigot: PaperMC API
    - vanilla / その他: Mojang Manifest API
    - bedrock: Bedrock Dedicated Server
    """
    server_dir = server.directory
    jar_path = os.path.join(server_dir, server.jar_file)
    mc_version = server.mc_version.strip()
    server_type = server.server_type.lower()

    os.makedirs(server_dir, exist_ok=True)

    try:
        async with httpx.AsyncClient(timeout=300, follow_redirects=True) as client:

            # ── Paper ──────────────────────────────────────────
            if server_type == "paper":
                # PaperMC APIからlatestビルドを取得
                builds_url = f"https://api.papermc.io/v2/projects/paper/versions/{mc_version}/builds"
                resp = await client.get(builds_url)
                resp.raise_for_status()
                builds = resp.json().get("builds", [])
                if not builds:
                    raise ValueError(f"Paper builds not found for {mc_version}")
                latest = sorted(builds, key=lambda b: b["build"])[-1]
                build_num = latest["build"]
                jar_name = latest["downloads"]["application"]["name"]
                dl_url = (
                    f"https://api.papermc.io/v2/projects/paper/versions/{mc_version}"
                    f"/builds/{build_num}/downloads/{jar_name}"
                )

            # ── Spigot（BuildToolsが必要なため、代替としてPaperを使用）──
            elif server_type == "spigot":
                builds_url = f"https://api.papermc.io/v2/projects/paper/versions/{mc_version}/builds"
                resp = await client.get(builds_url)
                resp.raise_for_status()
                builds = resp.json().get("builds", [])
                if not builds:
                    raise ValueError(f"Paper(Spigot代替) builds not found for {mc_version}")
                latest = sorted(builds, key=lambda b: b["build"])[-1]
                build_num = latest["build"]
                jar_name = latest["downloads"]["application"]["name"]
                dl_url = (
                    f"https://api.papermc.io/v2/projects/paper/versions/{mc_version}"
                    f"/builds/{build_num}/downloads/{jar_name}"
                )

            # ── Vanilla / Forge / Fabric（Mojang Manifestから取得）──
            elif server_type in ("vanilla", "forge", "fabric"):
                manifest_url = "https://launchermeta.mojang.com/mc/game/version_manifest.json"
                resp = await client.get(manifest_url)
                resp.raise_for_status()
                versions = resp.json().get("versions", [])
                ver_info = next((v for v in versions if v["id"] == mc_version), None)
                if not ver_info:
                    # latestを取得
                    latest_release = resp.json().get("latest", {}).get("release", "")
                    ver_info = next((v for v in versions if v["id"] == latest_release), None)
                if not ver_info:
                    raise ValueError(f"Version {mc_version} not found in Mojang manifest")
                ver_resp = await client.get(ver_info["url"])
                ver_resp.raise_for_status()
                dl_url = ver_resp.json()["downloads"]["server"]["url"]

            # ── Bedrock ────────────────────────────────────────
            elif server_type == "bedrock":
                # Bedrock Dedicated Server（Windowsの場合zip, Linuxの場合.zip）
                import platform
                if platform.system().lower() == "windows":
                    dl_url = "https://minecraft.azureedge.net/bin-win/bedrock-server-latest.zip"
                else:
                    dl_url = "https://minecraft.azureedge.net/bin-linux/bedrock-server-latest.zip"
                # bedrockはzip展開が必要
                import zipfile, io
                resp = await client.get(dl_url)
                resp.raise_for_status()
                with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                    zf.extractall(server_dir)
                # bedrock_server 実行ファイルを jar_file 名でシンボリックリンクまたはコピー
                bedrock_exe = "bedrock_server.exe" if platform.system().lower() == "windows" else "bedrock_server"
                bedrock_path = os.path.join(server_dir, bedrock_exe)
                if os.path.exists(bedrock_path):
                    logger.info(f"Bedrock server extracted to {server_dir}")
                    return True
                return False

            else:
                # フォールバック: Vanilla扱い
                manifest_url = "https://launchermeta.mojang.com/mc/game/version_manifest.json"
                resp = await client.get(manifest_url)
                resp.raise_for_status()
                versions = resp.json().get("versions", [])
                latest_release = resp.json().get("latest", {}).get("release", "")
                ver_info = next((v for v in versions if v["id"] == latest_release), None)
                if not ver_info:
                    raise ValueError("Cannot resolve vanilla server URL")
                ver_resp = await client.get(ver_info["url"])
                ver_resp.raise_for_status()
                dl_url = ver_resp.json()["downloads"]["server"]["url"]

            # ── 実際にダウンロード ──────────────────────────────
            logger.info(f"Downloading JAR from {dl_url} → {jar_path}")
            async with client.stream("GET", dl_url) as resp:
                resp.raise_for_status()
                with open(jar_path, "wb") as f:
                    async for chunk in resp.aiter_bytes(chunk_size=65536):
                        f.write(chunk)

        logger.info(f"JAR downloaded successfully: {jar_path} ({os.path.getsize(jar_path)} bytes)")
        return True

    except Exception as e:
        logger.error(f"JAR download failed for server {server.id}: {e}")
        # 壊れたファイルを削除
        if os.path.exists(jar_path):
            try:
                os.remove(jar_path)
            except Exception:
                pass
        return False


# ── ルートハンドラ ─────────────────────────────────────────

@router.get("/", response_model=List[ServerOut])
async def list_servers(db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(MinecraftServer))
    servers = result.scalars().all()
    out = []
    for s in servers:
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

    # Bug Fix ②: パス構築をos.path.joinで確実に行う（Windows/Ubuntu両対応）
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
    await _log_audit(db, current_user, "server_create", payload.name, ip=request.client.host if request.client else "")
    await db.commit()
    await db.refresh(server)

    # Bug Fix ②: サーバー作成直後にバックグラウンドでJARをダウンロード開始
    background_tasks.add_task(_download_jar_for_server, server)

    d = _server_to_dict(server)
    return ServerOut(**d)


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


@router.get("/{server_id}", response_model=ServerOut)
async def get_server(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")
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
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(server, field, value)
    await _log_audit(db, current_user, "server_update", server.name, ip=request.client.host if request.client else "")
    await db.commit()
    await db.refresh(server)
    d = _server_to_dict(server)
    return ServerOut(**d)


@router.delete("/{server_id}")
async def delete_server(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")
    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        await proc.stop()
    await _log_audit(db, current_user, "server_delete", server.name, ip=request.client.host if request.client else "")
    await db.delete(server)
    await db.commit()
    return {"message": "削除しました"}


@router.post("/{server_id}/download-jar")
async def download_jar(
    server_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Bug Fix ②: 手動でJARファイルをダウンロードするエンドポイント"""
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")

    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        raise HTTPException(400, detail="稼働中のサーバーのJARは更新できません")

    background_tasks.add_task(_download_jar_for_server, server)
    return {"message": "JARのダウンロードを開始しました。完了後に起動できます。"}


@router.post("/{server_id}/start")
async def start_server(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")

    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        raise HTTPException(400, detail="既に起動中です")

    if not server.eula_accepted:
        raise HTTPException(400, detail="EULAに同意してください")

    # Bug Fix ②: JARファイルの存在チェック
    if not _check_jar_ready(server):
        raise HTTPException(400, detail="サーバーJARが見つかりません。先にJARをダウンロードしてください。")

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
        server.java_version = str(get_required_java(server.mc_version))
        await _log_audit(db, current_user, "server_start", server.name, ip=request.client.host if request.client else "")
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

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server:
        server.status = "stopped"
        await _log_audit(db, current_user, "server_stop", server.name, ip=request.client.host if request.client else "")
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

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server:
        await _log_audit(db, current_user, "server_restart", server.name, ip=request.client.host if request.client else "")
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
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server:
        server.status = "stopped"
        await _log_audit(db, current_user, "server_force_kill", server.name, ip=request.client.host if request.client else "")
        await db.commit()
    return {"message": "強制終了しました"}


@router.post("/{server_id}/eula")
async def accept_eula(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Bug Fix ①: EULAへの同意エンドポイント（eula.txtの書き込み + DBフラグ更新）"""
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404)

    # Bug Fix ②: ディレクトリが存在しない場合も作成する
    os.makedirs(server.directory, exist_ok=True)
    eula_path = os.path.join(server.directory, "eula.txt")
    with open(eula_path, "w") as f:
        f.write("# Generated by Sector-Tail\n")
        f.write("# By changing the setting below to TRUE you are indicating your agreement\n")
        f.write("# to the Minecraft End User License Agreement (https://aka.ms/MinecraftEULA).\n")
        f.write("eula=true\n")

    server.eula_accepted = True
    await db.commit()
    return {"message": "EULAに同意しました"}


@router.get("/{server_id}/status")
async def server_status(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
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
async def broadcast(server_id: str, body: dict, current_user=Depends(get_current_user)):
    proc = MinecraftManager.get(server_id)
    if not proc:
        raise HTTPException(404)
    msg = body.get("message", "")
    await proc.send_command(f"say {msg}")
    return {"message": "送信しました"}