"""Servers router - CRUD + start/stop/restart"""
import os
import asyncio
import httpx
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
from database import get_db
from models import MinecraftServer, AuditLog
from schemas import ServerCreate, ServerUpdate, ServerOut
from core.security import get_current_user, require_admin
from core.config import settings
from services.minecraft import MinecraftProcess, MinecraftManager
from services.java_manager import ensure_java, get_required_java
import psutil

router = APIRouter()


def _next_port(used: list[int]) -> int:
    port = 25565
    while port in used:
        port += 1
    return port


async def _log_audit(db, user, action, target, detail="", ip=""):
    db.add(AuditLog(user_id=user.id, action=action, target=target, detail=detail, ip_address=ip))


@router.get("/", response_model=List[ServerOut])
async def list_servers(db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(MinecraftServer))
    servers = result.scalars().all()
    # プロセス状態を同期
    for s in servers:
        proc = MinecraftManager.get(s.id)
        if proc:
            s.status = proc.status
    return servers


@router.post("/", response_model=ServerOut)
async def create_server(
    payload: ServerCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    # 使用中ポート一覧
    result = await db.execute(select(MinecraftServer.port))
    used_ports = [row[0] for row in result.all()]

    port = payload.port or _next_port(used_ports)
    if port in used_ports:
        raise HTTPException(400, detail=f"ポート {port} は既に使用中です")

    server_dir = os.path.join(settings.SERVERS_DIR, payload.name)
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
    )
    db.add(server)
    await _log_audit(db, current_user, "server_create", payload.name, ip=request.client.host if request.client else "")
    await db.commit()
    await db.refresh(server)
    return server


@router.get("/{server_id}", response_model=ServerOut)
async def get_server(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")
    proc = MinecraftManager.get(server_id)
    if proc:
        server.status = proc.status
    return server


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
    return server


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

    # Java取得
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
    java_path = await ensure_java("")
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
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404)
    eula_path = os.path.join(server.directory, "eula.txt")
    with open(eula_path, "w") as f:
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
