"""
Sector-Tail Backend - Main Entry Point (FIXED)
FastAPI application for Minecraft server management
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from core.config import settings
from core.logging import setup_logging
from database import init_db, create_default_admin
from routers import (
    auth, servers, console, files, backup,
    players, java, discord_bot, scheduler,
    metrics, users, audit, transfer
)
from routers.settings import router as settings_router
from routers.mods import router as mods_router
from services.metrics_service import MetricsCollector
from services.scheduler_service import SchedulerService
from services.discord_service import DiscordService

setup_logging()
logger = logging.getLogger(__name__)

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """アプリケーション起動・終了時の処理"""
    logger.info("🚀 Sector-Tail Backend starting up...")
    await init_db()
    await create_default_admin()

    # バックグラウンドサービス起動
    metrics_collector = MetricsCollector()
    app.state.metrics_collector = metrics_collector
    asyncio.create_task(metrics_collector.start())

    scheduler_service = SchedulerService()
    app.state.scheduler = scheduler_service
    scheduler_service.start()

    # DB内のタスクを復元
    await scheduler_service.reload_from_db()

    discord_service = DiscordService()
    app.state.discord = discord_service

    # SFTP サーバー起動（オプション）
    try:
        from services.sftp_service import SFTPService
        sftp = SFTPService()
        app.state.sftp = sftp

        async def _sftp_auth(username: str, password: str):
            """Sector-Tail認証を使ったSFTP認証コールバック"""
            from database import AsyncSessionLocal
            from models import User
            from sqlalchemy import select
            from core.security import verify_password
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(User).where(User.username == username, User.is_active == True)
                )
                user = result.scalar_one_or_none()
                if user and verify_password(password, user.hashed_password):
                    return {"is_admin": user.role == "admin"}
            return None

        asyncio.create_task(sftp.start(_sftp_auth))
    except Exception as e:
        logger.warning(f"SFTP server could not start: {e}")

    logger.info("✅ Sector-Tail Backend ready!")
    yield

    # シャットダウン処理
    logger.info("🛑 Sector-Tail Backend shutting down...")
    metrics_collector.stop()
    scheduler_service.stop()
    await discord_service.close()

    if hasattr(app.state, "sftp"):
        await app.state.sftp.stop()


app = FastAPI(
    title="Sector-Tail API",
    description="Minecraft Server Management Platform",
    version="1.1.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# Rate Limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS設定 (Bear tokenベース - credentials不要)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ルーター登録
app.include_router(auth.router,          prefix="/api/auth",       tags=["認証"])
app.include_router(users.router,         prefix="/api/users",      tags=["ユーザー管理"])
app.include_router(servers.router,       prefix="/api/servers",    tags=["サーバー管理"])
app.include_router(console.router,       prefix="/api/console",    tags=["コンソール"])
app.include_router(files.router,         prefix="/api/files",      tags=["ファイル管理"])
app.include_router(backup.router,        prefix="/api/backup",     tags=["バックアップ"])
app.include_router(players.router,       prefix="/api/players",    tags=["プレイヤー管理"])
app.include_router(java.router,          prefix="/api/java",       tags=["Java管理"])
app.include_router(discord_bot.router,   prefix="/api/discord",    tags=["Discord連携"])
app.include_router(scheduler.router,     prefix="/api/scheduler",  tags=["スケジューラ"])
app.include_router(metrics.router,       prefix="/api/metrics",    tags=["メトリクス"])
app.include_router(audit.router,         prefix="/api/audit",      tags=["監査ログ"])
app.include_router(transfer.router,      prefix="/api/transfer",   tags=["ファイル転送"])
app.include_router(settings_router,      prefix="/api/settings",   tags=["アプリ設定"])
app.include_router(mods_router,          prefix="/api/mods",       tags=["Mod管理"])


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "app": "Sector-Tail", "version": "1.1.0"}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.APP_DEBUG,
        log_level="info",
    )
