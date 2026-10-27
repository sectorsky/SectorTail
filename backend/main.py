import warnings  # noqa: E402

warnings.filterwarnings("ignore", message=".*ARC4 has been moved.*", category=DeprecationWarning)
warnings.filterwarnings("ignore", message=".*TripleDES has been moved.*", category=DeprecationWarning)

import asyncio  # noqa: E402
import logging  # noqa: E402
from contextlib import asynccontextmanager  # noqa: E402

from core.config import APP_VERSION, settings  # noqa: E402
from core.logging import get_logger, setup_logging, unify_uvicorn_loggers  # noqa: E402
from core.rate_limiter import limiter  # [F-021] slowapi Limiter の共有インスタンス  # noqa: E402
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
    delegation,
    discord_bot,
    discord_credentials,
    files,
    # [今回追加] グループ管理 / 委任管理ルーター
    groups,
    import_local,  # [今回追加: インポート刷新 Part 04] ローカル登録 (directory/orphan) API
    import_sessions,  # [今回追加: インポート刷新 Part 02] 共通 Import Session 管理 API
    java,
    metrics,
    # [第6回追加: 最終品質仕上げ] 組織集計 / 保持ポリシー / プライバシー API
    metrics_admin,
    # [第5回追加: 監査 Phase4] エクスポート / 集計 / ベースライン / 予測 / イベント登録、
    # 保存済みビュー、日次・週次レポートのルーター。
    metrics_export,
    metrics_views,
    notifications,
    players,
    reports,
    # [今回追加] ロール管理ルーター
    roles,
    scheduler,
    # [今回追加] MFA / 再認証 / セッション管理ルーター
    security,
    servers,
    transfer,
    users,
)
from routers.admin_logs import router as admin_logs_router  # noqa: E402
from routers.i18n import router as i18n_router  # noqa: E402
from routers.licenses import (  # noqa: E402
    router as licenses_router,  # [今回追加] ライセンス配信 API (公開・読み取り専用)
)
from routers.mods import router as mods_router  # noqa: E402
from routers.server_mods import router as server_mods_router  # noqa: E402
from routers.server_mods_search import router as server_mods_search_router  # noqa: E402
from routers.server_mods_updates import router as server_mods_updates_router  # noqa: E402
from routers.server_scope import router as server_scope_router  # [今回追加] サーバースコープ補助 API  # noqa: E402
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

# 修正 (HTTPS / nginx Proxy Manager 配下対応)
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware  # noqa: E402

setup_logging()
logger = get_logger(__name__)

# [F-021] Limiter は core.rate_limiter の共有インスタンスを使用する


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not logging.getLogger().handlers:
        setup_logging()
    else:
        unify_uvicorn_loggers()
    logger.info("Sector-Tail Backend starting up...")
    # [F-020] 本番モード (APP_DEBUG=false) で既定 SECRET_KEY のままなら起動を拒否する。
    if settings.is_default_secret:
        if settings.APP_DEBUG:
            logger.warning("SECRET_KEY is using the DEFAULT value. Allowed only in debug mode.")
        else:
            logger.fatal(
                "SECRET_KEY must be overridden in production mode. Set a random SECRET_KEY in your .env file."
            )
            raise RuntimeError(
                "SECRET_KEY must be overridden in production mode. Set a random SECRET_KEY in your .env file."
            )
    await init_db()
    await migrate_metrics_retention_days()
    await create_default_admin()
    # [今回追加] 初期 permission と system role をシード投入し、既存 admin ユーザーに
    # system admin ロールを紐付ける。冪等なので毎回起動時に実行して問題ない。
    await create_default_roles_and_permissions()
    # [今回追加: 監査 改修10] 既存ロールへ server.metrics.read の後方互換付与を行う。
    from database import AsyncSessionLocal as _ASL
    from services import permission_service as _perm_svc

    async with _ASL() as _db:
        await _perm_svc.seed_metrics_read_compatibility(_db)
        # [第4回追加: 監査 Phase2] アラート運用権限の後方互換シード (冪等)。
        await _perm_svc.seed_alert_permissions_compatibility(_db)
        # [第5回追加: 監査 Phase4] エクスポート権限の後方互換シード (冪等)。
        await _perm_svc.seed_metrics_export_permissions_compatibility(_db)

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
    # [今回追加: 監査 改修7] 古いメトリクス削除を収集ループから分離した日次ジョブ。
    # 削除失敗が計測処理を止めないよう、ループ内で例外を捕捉する設計。
    metrics_retention_task = asyncio.create_task(retention_cleanup_loop())
    app.state.metrics_retention_task = metrics_retention_task

    # [第4回追加: 監査 Phase2 / 改修8] アラート評価エンジン。
    # メトリクス収集ループとは別の専用 asyncio タスクで動作し、
    # 評価・通知送信が収集処理をブロックしない。追加プロセスは生成しない
    # (Termux のプロセス制約 / Windows サービス運用に配慮)。
    from services.alert_service import start_alert_engine

    app.state.alert_engine_task = start_alert_engine()

    # [第5回追加: 監査 F-09 / 改修4] ダウンサンプリング (ロールアップ) 日次ジョブ。
    # 起動直後に 1 回バックフィルを行い、以後 24 時間周期で追加分のみ再計算する。
    # 失敗しても計測・保持・アラート処理を停止させない (ループ内で例外捕捉)。
    from services.metrics_downsample import rollup_loop

    metrics_rollup_task = asyncio.create_task(rollup_loop())
    app.state.metrics_rollup_task = metrics_rollup_task

    scheduler_service = SchedulerService()
    app.state.scheduler = scheduler_service
    scheduler_service.start()
    await scheduler_service.reload_from_db()

    # [今回追加] 期限付き権限の自動失効 / 失効前通知ウォッチャー
    # (Windows / Ubuntu / Termux 共通: asyncio タスクのみ使用)
    from services.grant_expiry_service import grant_expiry_loop

    grant_expiry_task = asyncio.create_task(grant_expiry_loop())

    # [F-002] ダウンロードチケットの期限切れクリーンアップ (30 秒間隔)
    from services import download_ticket_service

    download_ticket_task = asyncio.create_task(download_ticket_service.cleanup_loop())

    # [今回追加: インポート刷新 Part 05] インポートセッションの起動時復旧 (REQ-007)
    # と GC ループ (REQ-023)。
    #   - 復旧は起動時に 1 回だけ実行する: Phase 4 実行中だったセッション
    #     (extracting/processing/registering) のみ maybe_dispatch_phase4 で自動再開し、
    #     uploading 系は interrupted 化する。失敗しても起動自体は継続する
    #     (既存の SFTP 起動失敗時と同じ安全側の扱い)。
    #   - GC は IMPORT_GC_INTERVAL_SECONDS 周期で gc_import_sessions() を呼ぶ
    #     バックグラウンドループ。例外はループ内で捕捉し、イベントループを
    #     ブロックしない (物理削除は gc 側で asyncio.to_thread。§11/§17)。
    from services import import_session_service as import_session_svc

    try:
        await import_session_svc.recover_sessions_on_startup()
    except Exception:  # noqa: BLE001
        logger.warning("インポートセッションの起動時復旧に失敗しました", exc_info=True)
    import_gc_task = asyncio.create_task(import_session_svc.gc_loop())

    discord_service = DiscordService()
    app.state.discord = discord_service

    try:
        from services.sftp_service import SFTPService

        sftp = SFTPService()
        app.state.sftp = sftp

        async def _sftp_auth(username: str, password: str):
            # [AUDIT-03] MFA 有効ユーザーには mfa_required=True を返し、
            # sftp_service 側が Keyboard-Interactive 認証で TOTP コードを
            # 追加要求するようにした (パスワード単独での MFA バイパスを防止)。
            from core.security import verify_password
            from database import AsyncSessionLocal
            from models import User
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(select(User).where(User.username == username, User.is_active))
                user = result.scalar_one_or_none()
                if user and verify_password(password, user.hashed_password):
                    return {
                        "is_admin": user.role == "admin",
                        "mfa_required": bool(user.mfa_enabled and user.mfa_secret),
                        # プロンプト文言の言語出し分け用
                        "language": user.language_preference or "",
                    }
            return None

        async def _sftp_mfa(username: str, code: str) -> bool:
            # [AUDIT-03] Keyboard-Interactive で入力された TOTP コードを検証する。
            from database import AsyncSessionLocal
            from models import User
            from services import mfa_service
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(select(User).where(User.username == username, User.is_active))
                user = result.scalar_one_or_none()
                if not user or not user.mfa_enabled or not user.mfa_secret:
                    return False
                return bool(mfa_service.verify_totp(user.mfa_secret, code))

        asyncio.create_task(sftp.start(_sftp_auth, _sftp_mfa))
    except Exception as e:  # noqa: BLE001
        logger.warning(f"SFTP server could not start: {e}")

    logger.info("Sector-Tail Backend ready!")
    yield

    logger.info("Sector-Tail Backend shutting down...")
    # [第4回追加] アラート評価エンジンの停止
    from services.alert_service import stop_alert_engine

    await stop_alert_engine()
    metrics_collector.stop()
    scheduler_service.stop()
    # [今回追加] 期限付き権限ウォッチャーの停止
    grant_expiry_task.cancel()
    download_ticket_task.cancel()
    metrics_retention_task.cancel()
    metrics_rollup_task.cancel()
    # [今回追加: インポート刷新 Part 05] インポート GC ループの停止
    import_gc_task.cancel()
    for _task in (grant_expiry_task, download_ticket_task, metrics_retention_task, metrics_rollup_task, import_gc_task):
        try:
            await _task
        except asyncio.CancelledError:
            pass
    await discord_service.close()
    if hasattr(app.state, "sftp"):
        await app.state.sftp.stop()


app = FastAPI(
    title="Sector-Tail API",
    description="Minecraft Server Management Platform",
    # [今回修正: TSK-01] バージョンを共通定数化 (licenses API との不整合を防止)
    version=APP_VERSION,
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# [F-019] CORS ロックダウン: ワイルドカードを廃止し、config の明示
# ホワイトリストのみ許可。許可メソッド / ヘッダも必要最小限に限定する。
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
)

# [F-203] trusted_hosts="*" (全クライアント信頼 = 監査ログ IP 偽装が可能) を
# 廃止し、設定値 (既定: ループバックのみ) に限定する。HTTPS リバースプロキシ
# (nginx / Proxy Manager を同一マシンに置く構成) は既定値のまま動作する。
_proxy_trusted_hosts = [h.strip() for h in settings.PROXY_TRUSTED_HOSTS.split(",") if h.strip()]
app.add_middleware(
    ProxyHeadersMiddleware,
    trusted_hosts=_proxy_trusted_hosts or ["127.0.0.1", "::1"],
)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
# users_me_router は users.router より先に登録する (先勝ちマッチ回避)。
app.include_router(users_me_router, prefix="/api/users", tags=["users"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
# [今回追加] ロール管理 CRUD ルータ。/api/roles/... 配下。
app.include_router(roles.router, prefix="/api/roles", tags=["roles"])
# [今回追加] グループ管理 / 委任管理ルーター
app.include_router(groups.router, prefix="/api/groups", tags=["groups"])
app.include_router(delegation.router, prefix="/api/delegation", tags=["delegation"])
# [今回追加] MFA / 再認証 / セッション管理 API (/api/security/...)
app.include_router(security.router, prefix="/api/security", tags=["security"])
# [先勝ちマッチ回避] server_tags_router は /api/servers/tags (全タグ集約) を持つため、
# servers.router (/api/servers/{server_id}) より先に登録する。
app.include_router(server_tags_router, prefix="/api/servers", tags=["server-tags"])
app.include_router(servers.router, prefix="/api/servers", tags=["servers"])
app.include_router(server_mods_router, prefix="/api/servers", tags=["server-mods"])
app.include_router(server_mods_search_router, prefix="/api/servers", tags=["server-mods-search"])
app.include_router(server_mods_updates_router, prefix="/api/servers", tags=["server-mods-updates"])
app.include_router(console.router, prefix="/api/console", tags=["console"])
app.include_router(files.router, prefix="/api/files", tags=["files"])
app.include_router(backup.router, prefix="/api/backup", tags=["backup"])
app.include_router(players.router, prefix="/api/players", tags=["players"])
app.include_router(java.router, prefix="/api/java", tags=["java"])
app.include_router(discord_bot.router, prefix="/api/discord", tags=["discord"])
app.include_router(discord_credentials.router, prefix="/api/discord", tags=["discord-credentials"])
app.include_router(discord_credentials.server_router, prefix="/api/servers", tags=["discord-credentials"])
app.include_router(scheduler.router, prefix="/api/scheduler", tags=["scheduler"])
# [第5回追加] 保存済みビューは /api/metrics/{server_id} より先に登録する
# (先勝ちマッチで "/api/metrics/views" が server_id="views" と誤解釈されるのを防ぐ)。
app.include_router(metrics_views.router, prefix="/api/metrics/views", tags=["metrics-views"])
# [第6回追加] 組織集計・保持ポリシー・プライバシー API。
# /api/metrics/{server_id} より先に登録する (先勝ちマッチ回避)。
app.include_router(metrics_admin.router, prefix="/api/metrics", tags=["metrics-admin"])
app.include_router(metrics.router, prefix="/api/metrics", tags=["metrics"])
# [第5回追加: 監査 Phase4] エクスポート / 集計 / ベースライン / 予測 / イベント / レポート
app.include_router(metrics_export.router, prefix="/api/metrics", tags=["metrics-export"])
app.include_router(reports.router, prefix="/api/metrics", tags=["metrics-reports"])
app.include_router(reports.direct_router, prefix="/api/reports", tags=["reports"])
# [第4回追加: 監査 Phase2] アラート運用 API (/api/alerts/...)
app.include_router(alerts.router, prefix="/api/alerts", tags=["alerts"])
app.include_router(audit.router, prefix="/api/audit", tags=["audit"])
app.include_router(admin_logs_router, prefix="/api/admin/logs", tags=["admin-logs"])
app.include_router(transfer.router, prefix="/api/transfer", tags=["transfer"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["notifications"])
app.include_router(settings_router, prefix="/api/settings", tags=["settings"])
app.include_router(system_router, prefix="/api/system", tags=["system"])
app.include_router(mods_router, prefix="/api/mods", tags=["mods"])
app.include_router(tasks_router, prefix="/api/tasks", tags=["tasks"])
app.include_router(i18n_router, prefix="/api/i18n", tags=["i18n"])
# [今回追加: TSK-01] ライセンス配信 API (/api/licenses/...)。認証不要の公開 API。
app.include_router(licenses_router, prefix="/api/licenses", tags=["licenses"])
# [今回追加] サーバースコープ (サーバー単位アクセス制御) 補助 API
app.include_router(server_scope_router, prefix="/api/server-scope", tags=["server-scope"])
app.include_router(sftp_router, prefix="/api/sftp", tags=["sftp"])
# [今回追加: インポート刷新 Part 02] 新インポート基盤 API (/api/v1/import/...)。
# 既存ルータの順序・prefix は変更しない。旧 /api/servers/import/* は Part 06 まで現行維持。
app.include_router(import_sessions.router, prefix="/api/v1/import", tags=["import"])
# [今回追加: インポート刷新 Part 04] POST /api/v1/import/local (directory/orphan 登録)。
app.include_router(import_local.router, prefix="/api/v1/import", tags=["import"])


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "app": "Sector-Tail", "version": APP_VERSION}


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
        log_level=settings.LOG_LEVEL.lower(),
        log_config=None,
    )
