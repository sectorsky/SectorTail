"""
Sector-Tail Backend - Main Entry Point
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

    discord_service = DiscordService()
    app.state.discord = discord_service

    logger.info("✅ Sector-Tail Backend ready!")
    yield

    # シャットダウン処理
    logger.info("🛑 Sector-Tail Backend shutting down...")
    metrics_collector.stop()
    scheduler_service.stop()
    await discord_service.close()


app = FastAPI(
    title="Sector-Tail API",
    description="Minecraft Server Management Platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# Rate Limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Bug Fix ③: CORS設定
# allow_origins=["*"] と allow_credentials=True は仕様上共存不可のため、
# Bearer tokenベース認証に切り替え、allow_credentials=False に統一する。
# これにより外部IP・スマホ・グローバルIPすべての接続元からアクセス可能になる。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ルーター登録
app.include_router(auth.router,        prefix="/api/auth",      tags=["認証"])
app.include_router(users.router,       prefix="/api/users",     tags=["ユーザー管理"])
app.include_router(servers.router,     prefix="/api/servers",   tags=["サーバー管理"])
app.include_router(console.router,     prefix="/api/console",   tags=["コンソール"])
app.include_router(files.router,       prefix="/api/files",     tags=["ファイル管理"])
app.include_router(backup.router,      prefix="/api/backup",    tags=["バックアップ"])
app.include_router(players.router,     prefix="/api/players",   tags=["プレイヤー管理"])
app.include_router(java.router,        prefix="/api/java",      tags=["Java管理"])
app.include_router(discord_bot.router, prefix="/api/discord",   tags=["Discord連携"])
app.include_router(scheduler.router,   prefix="/api/scheduler", tags=["スケジューラ"])
app.include_router(metrics.router,     prefix="/api/metrics",   tags=["メトリクス"])
app.include_router(audit.router,       prefix="/api/audit",     tags=["監査ログ"])
app.include_router(transfer.router,    prefix="/api/transfer",  tags=["ファイル転送"])


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "app": "Sector-Tail", "version": "1.0.0"}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )


if __name__ == "__main__":
    import uvicorn
    # Bug Fix ③: host=0.0.0.0 で外部からのパケットを受け付ける（settings.APP_HOSTはデフォルト0.0.0.0）
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,   # "0.0.0.0"
        port=settings.APP_PORT,
        reload=settings.APP_DEBUG,
        log_level="info",
    )