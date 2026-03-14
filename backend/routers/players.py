"""Players router - whitelist/ban/op management"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import json, os
from database import get_db
from models import MinecraftServer
from core.security import get_current_user
from services.minecraft import MinecraftManager

router = APIRouter()


def _read_json(path: str) -> list:
    if os.path.exists(path):
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:
            return []
    return []


@router.get("/{server_id}/online")
async def online_players(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    """ログ解析からオンラインプレイヤーを推定"""
    proc = MinecraftManager.get(server_id)
    if not proc:
        return {"players": [], "count": 0}
    # ログから参加・離脱をパース（簡易実装）
    players = set()
    for line in proc.log_buffer:
        if "joined the game" in line:
            parts = line.split()
            for i, p in enumerate(parts):
                if p == "joined":
                    players.add(parts[i - 1])
        elif "left the game" in line:
            parts = line.split()
            for i, p in enumerate(parts):
                if p == "left":
                    players.discard(parts[i - 1])
    return {"players": list(players), "count": len(players)}


@router.get("/{server_id}/whitelist")
async def get_whitelist(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404)
    data = _read_json(os.path.join(server.directory, "whitelist.json"))
    return {"whitelist": data}


@router.post("/{server_id}/whitelist/add")
async def whitelist_add(server_id: str, body: dict, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.send_command(f"whitelist add {body.get('player', '')}")
    return {"message": "実行しました"}


@router.post("/{server_id}/whitelist/remove")
async def whitelist_remove(server_id: str, body: dict, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.send_command(f"whitelist remove {body.get('player', '')}")
    return {"message": "実行しました"}


@router.get("/{server_id}/banned")
async def get_banned(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404)
    data = _read_json(os.path.join(server.directory, "banned-players.json"))
    return {"banned": data}


@router.post("/{server_id}/ban")
async def ban_player(server_id: str, body: dict, current_user=Depends(get_current_user)):
    proc = MinecraftManager.get(server_id)
    if proc:
        reason = body.get("reason", "")
        await proc.send_command(f"ban {body.get('player', '')} {reason}")
    return {"message": "BANしました"}


@router.post("/{server_id}/unban")
async def unban_player(server_id: str, body: dict, current_user=Depends(get_current_user)):
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.send_command(f"pardon {body.get('player', '')}")
    return {"message": "BAN解除しました"}


@router.post("/{server_id}/op")
async def op_player(server_id: str, body: dict, current_user=Depends(get_current_user)):
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.send_command(f"op {body.get('player', '')}")
    return {"message": "OP付与しました"}


@router.post("/{server_id}/deop")
async def deop_player(server_id: str, body: dict, current_user=Depends(get_current_user)):
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.send_command(f"deop {body.get('player', '')}")
    return {"message": "OP剥奪しました"}


@router.post("/{server_id}/kick")
async def kick_player(server_id: str, body: dict, current_user=Depends(get_current_user)):
    proc = MinecraftManager.get(server_id)
    if proc:
        reason = body.get("reason", "")
        await proc.send_command(f"kick {body.get('player', '')} {reason}")
    return {"message": "キックしました"}
