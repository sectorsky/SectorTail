"""
EN: SectorTail backend application entrypoint and FastAPI initialization.
JA: SectorTail バックエンドアプリケーションのエントリーポイントおよび FastAPI 初期化。
"""

import warnings  # noqa: E402

warnings.filterwarnings("ignore", message=".*ARC4 has been moved.*", category=DeprecationWarning)
warnings.filterwarnings("ignore", message=".*TripleDES has been moved.*", category=DeprecationWarning)

import asyncio  # noqa: E402
import logging  # noqa: E402
from contextlib import asynccontextmanager  # noqa: E402

from core.config import APP_NAME, APP_VERSION, settings  # noqa: E402
from core.logging import get_logger, setup_logging, unify_uvicorn_loggers  # noqa: E402

# EN: Shared slowapi Limiter instance for rate-limiting.
# JA: レート制限用の slowapi Limiter 共有インスタンス。
from core.rate_limiter import limiter  # noqa: E402
from core.startup_state import (  # noqa: E402
    get_startup_snapshot,
    mark_ready,
    mark_shutting_down,
    set_startup_phase,
)
from database import (  # noqa: E402
    create_default_admin,
    create_default_roles_and_permissions,
    init_db,
    migrate_metrics_retention_days,
)
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from routers import (  # noqa: E402
    alerts,
    audit,
    auth,
    backup,
    console,
    dashboard,
    delegation,
    discord_bot,
    discord_credentials,
    files,
    groups,
    import_local,
    import_sessions,
    item_assets,
    java,
    metrics,
    metrics_admin,
    metrics_export,
    metrics_views,
    notifications,
    players,
    reports,
    roles,
    scheduler,
    security,
    servers,
    transfer,
    users,
)
from routers.admin_logs import router as admin_logs_router  # noqa: E402
from routers.i18n import router as i18n_router  # noqa: E402
from routers.licenses import (  # noqa: E402
    router as licenses_router,
)
from routers.player_item_icons import router as player_item_icons_router  # noqa: E402
from routers.server_mods import router as server_mods_router  # noqa: E402
from routers.server_mods_search import router as server_mods_search_router  # noqa: E402
from routers.server_mods_updates import router as server_mods_updates_router  # noqa: E402
from routers.server_scope import router as server_scope_router  # noqa: E402
from routers.server_tags import router as server_tags_router  # noqa: E402
from routers.settings import router as settings_router  # noqa: E402
from routers.system import router as system_router  # noqa: E402
from routers.tasks import router as tasks_router  # noqa: E402
from routers.users_me import me_router as users_me_router  # noqa: E402
from services.discord_service import DiscordService  # noqa: E402
from services.metrics_retention import retention_cleanup_loop  # noqa: E402
from services.metrics_service import MetricsCollector  # noqa: E402
from services.scheduler_service import SchedulerService  # noqa: E402
from services.sftp_service import sftp_router  # noqa: E402
from slowapi import _rate_limit_exceeded_handler  # noqa: E402
from slowapi.errors import RateLimitExceeded  # noqa: E402
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware  # noqa: E402

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    EN: Lifespan context manager handling application startup and shutdown procedures.
    JA: アプリケーションの起動およびシャットダウン処理を制御するライフスパンコンテキストマネージャ。
    """
    if not logging.getLogger().handlers:
        setup_logging()
    else:
        unify_uvicorn_loggers()
    logger.info("SectorTail Backend starting up...")
    set_startup_phase("db_init", database="starting", services="starting")
    # EN: Reject startup if default placeholder secret key is used in production (APP_DEBUG=false).
    # JA: 本番運用 (APP_DEBUG=false) で既定プレースホルダーのままなら起動を拒否する。
    if settings.is_default_secret:
        if settings.APP_DEBUG:
            logger.warning("SECRET_KEY is using the DEFAULT value. Allowed only in debug mode.")
        else:
            logger.fatal("SECRET_KEY must be overridden in production mode. Set a random SECRET_KEY in your .env file.")
            raise RuntimeError(
                "SECRET_KEY must be overridden in production mode. Set a random SECRET_KEY in your .env file."
            )
    await init_db()
    await migrate_metrics_retention_days()
    set_startup_phase("seeding", database="ok", services="starting")
    await create_default_admin()
    # EN: Seed initial permissions and system roles; associate system admin role to admin user.
    # JA: 初期 permission と system role をシード投入し、既存 admin ユーザーに system admin ロールを紐付ける。
    await create_default_roles_and_permissions()
    from database import AsyncSessionLocal as _ASL
    from services import permission_service as _perm_svc

    async with _ASL() as _db:
        await _perm_svc.seed_metrics_read_compatibility(_db)
        await _perm_svc.seed_alert_permissions_compatibility(_db)
        await _perm_svc.seed_metrics_export_permissions_compatibility(_db)

    # EN: Reconcile any orphaned Minecraft processes left behind by a prior ungraceful shutdown.
    # JA: 前回の異常終了等で残存した孤立 Minecraft サーバープロセスを起動前およびステータス初期化前に安全回収する。
    try:
        from services.server_orphan_recovery import reconcile_orphaned_servers_on_boot

        recovered_orphans = await reconcile_orphaned_servers_on_boot()
        if recovered_orphans:
            logger.info("Recovered %d orphaned server process(es) on boot.", len(recovered_orphans))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Orphan server recovery skipped on startup: %s", exc)

    from database import AsyncSessionLocal
    from models import MinecraftServer
    from sqlalchemy import update

    # EN: Reset ghost server statuses on startup in case of unexpected previous shutdown.
    # JA: 異常終了時の残存ステータスを解消するため、起動時にサーバー状態を stopped にリセットする。
    async with AsyncSessionLocal() as db:
        await db.execute(
            update(MinecraftServer)
            .where(MinecraftServer.status.in_(["running", "starting", "stopping"]))
            .values(status="stopped")
        )
        await db.commit()
    logger.info("Cleaned up ghost server statuses.")
    set_startup_phase("services_init", database="ok", services="starting")

    metrics_collector = MetricsCollector()
    app.state.metrics_collector = metrics_collector
    asyncio.create_task(metrics_collector.start())
    # EN: Periodic job separated from collection loop to clean up aged metrics data.
    # JA: 古いメトリクス削除を収集ループから分離した日次ジョブ。
    metrics_retention_task = asyncio.create_task(retention_cleanup_loop())
    app.state.metrics_retention_task = metrics_retention_task

    # EN: Alert evaluation engine task.
    # JA: アラート評価エンジン (専用 asyncio タスクで動作)。
    from services.alert_service import start_alert_engine

    app.state.alert_engine_task = start_alert_engine()

    # EN: Metrics downsampling (rollup) background daily task.
    # JA: メトリクスのダウンサンプリング (ロールアップ) 日次ジョブ。
    from services.metrics_downsample import rollup_loop

    metrics_rollup_task = asyncio.create_task(rollup_loop())
    app.state.metrics_rollup_task = metrics_rollup_task

    scheduler_service = SchedulerService()
    app.state.scheduler = scheduler_service
    scheduler_service.start()
    await scheduler_service.reload_from_db()

    # EN: Background watcher for temporary permission grant expiry and notifications.
    # JA: 期限付き権限の自動失効 / 失効前通知ウォッチャー。
    from services.grant_expiry_service import grant_expiry_loop

    grant_expiry_task = asyncio.create_task(grant_expiry_loop())

    # EN: Cleanup expired file download tickets periodically.
    # JA: ダウンロードチケットの期限切れクリーンアップ (30 秒間隔)。
    from services import download_ticket_service

    download_ticket_task = asyncio.create_task(download_ticket_service.cleanup_loop())

    # EN: Startup recovery and garbage collection loop for server import sessions.
    # JA: インポートセッションの起動時復旧と GC ループ。
    from services import import_session_service as import_session_svc

    try:
        await import_session_svc.recover_sessions_on_startup()
    except Exception:  # noqa: BLE001
        logger.warning("インポートセッションの起動時復旧に失敗しました", exc_info=True)
    import_gc_task = asyncio.create_task(import_session_svc.gc_loop())

    discord_service = DiscordService()
    app.state.discord = discord_service
    discord_boot_task = asyncio.create_task(discord_service.auto_start_bots_on_boot())

    try:
        from services.sftp_service import SFTPService

        sftp = SFTPService()
        app.state.sftp = sftp

        async def _sftp_auth(username: str, password: str):
            """
            EN: Authenticate SFTP username, password, and per-server file scopes for active users.
            JA: アクティブユーザーの SFTP 資格情報およびサーバー単位のファイルスコープを認証・解決する。
            """
            from core.security import verify_password
            from database import AsyncSessionLocal
            from models import User
            from services.sftp_service import build_sftp_server_scopes
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(select(User).where(User.username == username, User.is_active))
                user = result.scalar_one_or_none()
                if not user or not verify_password(password, user.hashed_password):
                    return None
                is_admin = user.role == "admin"
                server_scopes = []
                if not is_admin:
                    server_scopes = await build_sftp_server_scopes(db, user, settings.SERVERS_DIR)
                    if not server_scopes:
                        return None
                return {
                    "is_admin": is_admin,
                    "mfa_required": bool(user.mfa_enabled and user.mfa_secret),
                    "language": user.language_preference or "",
                    "server_scopes": server_scopes,
                }

        async def _sftp_mfa(username: str, code: str) -> bool:
            """
            EN: Verify SFTP second-factor TOTP or one-time recovery code against the user record.
            JA: SFTP の二要素認証として TOTP またはワンタイムリカバリーコードを検証する。
            """
            from database import AsyncSessionLocal
            from models import User
            from services import audit_service, mfa_service
            from services import security_notification_service as secnotify
            from services.audit_service import AuditAction
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(select(User).where(User.username == username, User.is_active))
                user = result.scalar_one_or_none()
                if not user or not user.mfa_enabled or not user.mfa_secret:
                    return False
                if mfa_service.verify_totp(user.mfa_secret, code):
                    return True
                ok, updated_json = mfa_service.verify_and_consume_recovery_code(
                    getattr(user, "mfa_recovery_codes_json", "[]") or "[]",
                    code,
                )
                if not ok:
                    return False
                user.mfa_recovery_codes_json = updated_json
                audit_service.record(
                    db,
                    AuditAction.MFA_RECOVERY_USED,
                    actor=user,
                    target=user.username,
                    detail={"channel": "sftp", "remaining": mfa_service.count_remaining_recovery_codes(updated_json)},
                )
                await db.commit()
                await secnotify.notify_mfa_recovery_used(db, user, channel="sftp")
                return True

        asyncio.create_task(sftp.start(_sftp_auth, _sftp_mfa))
    except Exception as e:  # noqa: BLE001
        logger.warning(f"SFTP server could not start: {e}")

    # EN: Launch boot-time auto-start servers in background task to avoid blocking API startup.
    # JA: API起動をブロックしないよう、起動時自動起動サーバーをバックグラウンドタスクで順次起動する。
    from services.server_lifecycle_service import auto_start_servers_on_boot

    boot_auto_start_task = asyncio.create_task(auto_start_servers_on_boot())
    app.state.boot_auto_start_task = boot_auto_start_task

    # EN: Start CPU-adaptive background worker for synthesizing 3D item icons.
    # JA: 3Dアイテムアイコン合成用のCPU負荷適応型バックグラウンドワーカーを起動する。
    from services.item_icon_queue import ItemIconQueue

    ItemIconQueue.start_worker()

    mark_ready()
    logger.info("SectorTail Backend ready!")
    yield

    mark_shutting_down()
    logger.info("SectorTail Backend shutting down...")
    try:
        from services.server_orphan_recovery import stop_managed_servers_on_shutdown

        await stop_managed_servers_on_shutdown()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to stop managed servers cleanly during shutdown: %s", exc)
    await ItemIconQueue.stop_worker()
    from services.alert_service import stop_alert_engine

    await stop_alert_engine()
    metrics_collector.stop()
    scheduler_service.stop()
    grant_expiry_task.cancel()
    download_ticket_task.cancel()
    metrics_retention_task.cancel()
    metrics_rollup_task.cancel()
    import_gc_task.cancel()
    discord_boot_task.cancel()
    if hasattr(app.state, "boot_auto_start_task") and not app.state.boot_auto_start_task.done():
        app.state.boot_auto_start_task.cancel()
    for _task in (
        grant_expiry_task,
        download_ticket_task,
        metrics_retention_task,
        metrics_rollup_task,
        import_gc_task,
        discord_boot_task,
    ):
        try:
            await _task
        except asyncio.CancelledError:
            pass
    await discord_service.close()
    if hasattr(app.state, "sftp"):
        await app.state.sftp.stop()


app = FastAPI(
    title=f"{APP_NAME} API",
    description="Minecraft Server Management Platform",
    version=APP_VERSION,
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# EN: Configure CORS middleware origins and allowed HTTP methods.
# JA: CORS 許可オリジンおよび許可 HTTP メソッドを設定。
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Reauth-Token",
        "X-Chunk-Index",
        "X-Chunk-SHA256",
        "X-Chunk-Size",
        "X-File-Path",
        "X-File-Size",
        "X-File-Last-Modified",
    ],
    expose_headers=["X-Total-Count", "Content-Disposition"],
)

# EN: Reverse proxy client IP handling middleware.
# JA: ProxyHeadersMiddleware (リバースプロキシ配下でのクライアント IP 解釈)。
_proxy_trusted_hosts = [h.strip() for h in settings.PROXY_TRUSTED_HOSTS.split(",") if h.strip()]
app.add_middleware(
    ProxyHeadersMiddleware,
    trusted_hosts=_proxy_trusted_hosts or ["127.0.0.1", "::1"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """
    EN: Attach defense-in-depth HTTP security headers to all outbound responses.
    JA: すべてのレスポンスに多層防御用の HTTP セキュリティヘッダーを付与する。
    """
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response


app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
# EN: Mount users_me_router before users.router to avoid path matching shadowing.
# JA: users_me_router は users.router より先に登録する (先勝ちマッチ回避)。
app.include_router(users_me_router, prefix="/api/users", tags=["users"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(roles.router, prefix="/api/roles", tags=["roles"])
app.include_router(groups.router, prefix="/api/groups", tags=["groups"])
app.include_router(delegation.router, prefix="/api/delegation", tags=["delegation"])
app.include_router(security.router, prefix="/api/security", tags=["security"])
# EN: Mount server_tags_router before servers.router because it defines /api/servers/tags.
# JA: server_tags_router は /api/servers/tags を持つため、servers.router より先に登録する。
app.include_router(server_tags_router, prefix="/api/servers", tags=["server-tags"])
app.include_router(servers.router, prefix="/api/servers", tags=["servers"])
app.include_router(server_mods_router, prefix="/api/servers", tags=["server-mods"])
app.include_router(server_mods_search_router, prefix="/api/servers", tags=["server-mods-search"])
app.include_router(server_mods_updates_router, prefix="/api/servers", tags=["server-mods-updates"])
app.include_router(console.router, prefix="/api/console", tags=["console"])
app.include_router(files.router, prefix="/api/files", tags=["files"])
app.include_router(backup.router, prefix="/api/backup", tags=["backup"])
app.include_router(players.router, prefix="/api/players", tags=["players"])
# EN: Register player item icons, 3D render spec, and Write-Back cache endpoints.
# JA: プレイヤーアイテムアイコン、3Dレンダースペック、および Write-Back キャッシュルーターを登録する。
app.include_router(player_item_icons_router, prefix="/api/servers", tags=["player-icons"])
# EN: Register asset resolution and texture streaming router for Minecraft items.
# JA: Minecraft アイテムのアセット解決およびテクスチャ配信ルーターを登録する。
app.include_router(item_assets.router, prefix="/api/assets", tags=["assets"])
app.include_router(java.router, prefix="/api/java", tags=["java"])
app.include_router(discord_bot.router, prefix="/api/discord", tags=["discord"])
app.include_router(discord_credentials.router, prefix="/api/discord", tags=["discord-credentials"])
app.include_router(discord_credentials.server_router, prefix="/api/servers", tags=["discord-credentials"])
app.include_router(scheduler.router, prefix="/api/scheduler", tags=["scheduler"])
# EN: Register saved metrics views route before parameterized /api/metrics/{server_id}.
# JA: 保存済みビューは /api/metrics/{server_id} より先に登録する。
app.include_router(metrics_views.router, prefix="/api/metrics/views", tags=["metrics-views"])
# EN: Organization aggregates, metrics retention policies, and privacy APIs.
# JA: 組織集計・保持ポリシー・プライバシー API。
app.include_router(metrics_admin.router, prefix="/api/metrics", tags=["metrics-admin"])
app.include_router(metrics.router, prefix="/api/metrics", tags=["metrics"])
app.include_router(metrics_export.router, prefix="/api/metrics", tags=["metrics-export"])
app.include_router(reports.router, prefix="/api/metrics", tags=["metrics-reports"])
app.include_router(reports.direct_router, prefix="/api/reports", tags=["reports"])
app.include_router(alerts.router, prefix="/api/alerts", tags=["alerts"])
app.include_router(audit.router, prefix="/api/audit", tags=["audit"])
app.include_router(admin_logs_router, prefix="/api/admin/logs", tags=["admin-logs"])
app.include_router(transfer.router, prefix="/api/transfer", tags=["transfer"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["dashboard"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["notifications"])
app.include_router(settings_router, prefix="/api/settings", tags=["settings"])
app.include_router(system_router, prefix="/api/system", tags=["system"])
app.include_router(tasks_router, prefix="/api/tasks", tags=["tasks"])
app.include_router(i18n_router, prefix="/api/i18n", tags=["i18n"])
app.include_router(licenses_router, prefix="/api/licenses", tags=["licenses"])
app.include_router(server_scope_router, prefix="/api/server-scope", tags=["server-scope"])
app.include_router(sftp_router, prefix="/api/sftp", tags=["sftp"])
app.include_router(import_sessions.router, prefix="/api/v1/import", tags=["import"])
app.include_router(import_local.router, prefix="/api/v1/import", tags=["import"])


@app.get("/api/health")
async def health_check():
    """
    EN: Return health status, startup readiness, and application metadata.
    JA: ヘルスチェック状態、起動完了フラグ、およびアプリケーションメタデータを返す。
    """
    snap = get_startup_snapshot()
    return {
        "status": "ok" if snap.get("ready") else "starting",
        "ready": bool(snap.get("ready")),
        "phase": str(snap.get("phase") or "ready"),
        "checks": dict(snap.get("checks") or {}),
        "app": APP_NAME,
        "version": APP_VERSION,
    }


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    EN: Global unhandled exception handler logging critical error trace and returning 500 JSON.
    JA: 捕捉されなかった例外をログ記録し 500 JSON レスポンスを返すグローバル例外ハンドラー。
    """
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.APP_DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
        log_config=None,
    )
