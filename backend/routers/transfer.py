"""Server-to-Server file transfer router"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import MinecraftServer
from schemas import FileTransferRequest
from core.security import get_current_user
from services import file_service

router = APIRouter()


@router.post("/")
async def transfer_files(
    payload: FileTransferRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    src_result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == payload.source_server_id))
    src_server = src_result.scalar_one_or_none()
    if not src_server:
        raise HTTPException(404, detail="転送元サーバーが見つかりません")

    dst_result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == payload.destination_server_id))
    dst_server = dst_result.scalar_one_or_none()
    if not dst_server:
        raise HTTPException(404, detail="転送先サーバーが見つかりません")

    success = await file_service.transfer_between_servers(
        src_base=src_server.directory,
        dst_base=dst_server.directory,
        src_rel=payload.source_path,
        dst_rel=payload.destination_path,
        operation=payload.operation,
    )
    if not success:
        raise HTTPException(500, detail="転送に失敗しました")
    return {"message": f"{'コピー' if payload.operation == 'copy' else '移動'}が完了しました"}
