import warnings
warnings.filterwarnings("ignore", message=".*ARC4 has been moved.*",    category=DeprecationWarning)
warnings.filterwarnings("ignore", message=".*TripleDES has been moved.*", category=DeprecationWarning)

import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# 修正 (HTTPS / nginx Proxy Manager 配下対応):
#   PM (や Next.js rewrites) を介してバックエンドに到達したリクエストは、
#   接続元 IP がプロキシのものになる。クライアントの本来の IP を
#   `request.client.host` / SlowAPI の rate limit key / 監査ログで使うため、
#   `X-Forwarded-For` / `X-Forwarded-Proto` / `X-Forwarded-Host` を信頼する
#   ProxyHeadersMiddleware を追加する (uvicorn 同梱)。
#   これにより HTTPS で OAuth callback URL 生成やスケーム検出が正しくなる。
#   ローカル HTTP 環境では X-Forwarded-* ヘッダーが付与されないため
#   既存動作を壊さない。
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from core.config import settings
from core.logging import setup_logging
from database import init_db, create_default_admin
from routers import (
    auth, servers, console, files, backup,
    players, java, discord_bot, scheduler,
    metrics, users, audit, transfer, notifications,
    # [第3回追加] Discord 資格情報セット (全体設定 / サーバー単位の両方)
    discord_credentials,
)
from routers.settings import router as settings_router
from routers.mods     import router as mods_router
from routers.tasks    import router as tasks_router
from routers.i18n     import router as i18n_router
# [今回追加] 自分自身向けユーザー API (/me/language, /me/password)。
#   300 行制約のため routers/users.py から分離。同一 /api/users プレフィックス。
from routers.users_me import me_router as users_me_router
# [今回追加] サーバー単位の手動タグ管理 (新規追加 / 編集 / 削除) ルーター
from routers.server_tags import router as server_tags_router
from services.metrics_service   import MetricsCollector
from services.scheduler_service import SchedulerService
from services.discord_service   import DiscordService

setup_logging()
logger = logging.getLogger(__name__)

limiter = Limiter(key_func=get_remote_address)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Sector-Tail Backend starting up...")
    await init_db()
    await create_default_admin()

    from database import AsyncSessionLocal
    from models import MinecraftServer
    from sqlalchemy import update
    async with AsyncSessionLocal() as db:
        await db.execute(
            update(MinecraftServer)
            .where(MinecraftServer.status.in_(["running", "starting", "stopping"]))
            .values(status="stopped")
        )
        await db.commit()
    logger.info("Cleaned up ghost server statuses.")

    metrics_collector = MetricsCollector()
    app.state.metrics_collector = metrics_collector
    asyncio.create_task(metrics_collector.start())

    scheduler_service = SchedulerService()
    app.state.scheduler = scheduler_service
    scheduler_service.start()
    await scheduler_service.reload_from_db()

    discord_service = DiscordService()
    app.state.discord = discord_service

    try:
        from services.sftp_service import SFTPService
        sftp = SFTPService()
        app.state.sftp = sftp

        async def _sftp_auth(username: str, password: str):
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

    logger.info("Sector-Tail Backend ready!")
    yield

    logger.info("Sector-Tail Backend shutting down...")
    metrics_collector.stop()
    scheduler_service.stop()
    await discord_service.close()
    if hasattr(app.state, "sftp"):
        await app.state.sftp.stop()

app = FastAPI(
    title="Sector-Tail API",
    description="Minecraft Server Management Platform",
    version="1.2.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 修正 (HTTPS 対応):
#   nginx Proxy Manager / Next.js rewrites 越しのリクエストで X-Forwarded-Proto
#   を読み取り、request.url.scheme を 'https' に訪れるようにする。
#   trusted_hosts="*" は「どのプロキシからも X-Forwarded-* を信頼」の意。
#   コンテナ内でのめ闉使用が主体となるため、デフォルトとしては
#   他の設定上の保護 (ファイアウォール、LAN 限定公開) に依存させる。
app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")

app.include_router(auth.router,        prefix="/api/auth",      tags=["auth"])
# [重要] users_me_router は users.router より先に登録する。
#   Starlette は先に登録されたルートを優先マッチするため、順序が逆だと
#   PATCH /api/users/me/language が PATCH /api/users/{user_id} に奪われ
#   既存の言語設定機能が 404 で壊れる。
app.include_router(users_me_router,    prefix="/api/users",     tags=["users"])
app.include_router(users.router,       prefix="/api/users",     tags=["users"])
app.include_router(servers.router,     prefix="/api/servers",   tags=["servers"])
# [今回追加] /api/servers/{server_id}/tags 配下を server_tags_router に委譲。
#   servers ルーターの後段に登録することで、既存の /api/servers/{id} 配下のパスと
#   競合せずに /tags サブパスを公開できる。
app.include_router(server_tags_router, prefix="/api/servers",   tags=["server-tags"])
app.include_router(console.router,     prefix="/api/console",   tags=["console"])
app.include_router(files.router,       prefix="/api/files",     tags=["files"])
app.include_router(backup.router,      prefix="/api/backup",    tags=["backup"])
app.include_router(players.router,     prefix="/api/players",   tags=["players"])
app.include_router(java.router,        prefix="/api/java",      tags=["java"])
app.include_router(discord_bot.router, prefix="/api/discord",   tags=["discord"])
# [第3回追加] Discord 資格情報セット — 全体設定 (/api/discord/credentials/*) と
#   サーバー単位 (/api/servers/{id}/discord/credentials/*) の両方を登録。
#   server_router は server_tags_router と同様に /api/servers にぶら下げる。
app.include_router(discord_credentials.router,        prefix="/api/discord",  tags=["discord-credentials"])
app.include_router(discord_credentials.server_router, prefix="/api/servers",  tags=["discord-credentials"])
app.include_router(scheduler.router,   prefix="/api/scheduler", tags=["scheduler"])
app.include_router(metrics.router,     prefix="/api/metrics",   tags=["metrics"])
app.include_router(audit.router,       prefix="/api/audit",     tags=["audit"])
app.include_router(transfer.router,    prefix="/api/transfer",  tags=["transfer"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["notifications"])
app.include_router(settings_router,    prefix="/api/settings",  tags=["settings"])
app.include_router(mods_router,        prefix="/api/mods",      tags=["mods"])
app.include_router(tasks_router,       prefix="/api/tasks",     tags=["tasks"])
app.include_router(i18n_router,        prefix="/api/i18n",      tags=["i18n"])

@app.get("/api/health")
async def health_check():
    return {"status": "ok", "app": "Sector-Tail", "version": "1.2.0"}

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.APP_DEBUG,
        log_level="info",
    )
