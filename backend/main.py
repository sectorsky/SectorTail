# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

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
from core.csrf import CSRF_HEADER_NAME, CSRFMiddleware, PeerIpCaptureMiddleware  # noqa: E402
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
    automations,
    backup,
    console,
    dashboard,
    datapacks,
    delegation,
    discord_bot,
    discord_credentials,
    discord_templates,
    events,
    file_uploads,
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
    security,
    server_groups,
    servers,
    transfer,
    users,
    world_resets,
)
from routers.admin_logs import router as admin_logs_router  # noqa: E402
from routers.community import router as community_router  # noqa: E402
from routers.i18n import router as i18n_router  # noqa: E402
from routers.licenses import (  # noqa: E402
    router as licenses_router,
)
from routers.network import (  # noqa: E402
    router as network_router,
)
from routers.network import (  # noqa: E402
    server_network_router,
)
from routers.passkeys import (  # noqa: E402
    admin_webauthn_router as passkeys_admin_webauthn_router,
)
from routers.passkeys import (  # noqa: E402
    auth_router as passkeys_auth_router,
)
from routers.passkeys import (  # noqa: E402
    security_router as passkeys_security_router,
)
from routers.player_item_icons import router as player_item_icons_router  # noqa: E402
from routers.server_mods import router as server_mods_router  # noqa: E402
from routers.server_mods_search import router as server_mods_search_router  # noqa: E402
from routers.server_mods_updates import router as server_mods_updates_router  # noqa: E402
from routers.server_scope import router as server_scope_router  # noqa: E402
from routers.server_tags import router as server_tags_router  # noqa: E402
from routers.settings import router as settings_router  # noqa: E402
from routers.sso import (  # noqa: E402
    admin_router as sso_admin_router,
)
from routers.sso import (  # noqa: E402
    auth_router as sso_auth_router,
)
from routers.sso import (  # noqa: E402
    security_router as sso_security_router,
)
from routers.system import router as system_router  # noqa: E402
from routers.tasks import router as tasks_router  # noqa: E402
from routers.users_me import me_router as users_me_router  # noqa: E402
from services.automation_service import AutomationService  # noqa: E402
from services.discord_service import DiscordService  # noqa: E402
from services.metrics_retention import retention_cleanup_loop  # noqa: E402
from services.metrics_service import MetricsCollector  # noqa: E402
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
    # EN: Enforce runtime secret strength and CORS policy before initializing database and services.
    # JA: DB や各種サービスの初期化前に秘密鍵の強度および CORS ポリシーを厳格に検証する。
    try:
        settings.validate_runtime_security()
    except RuntimeError as exc:
        logger.fatal("%s", exc)
        raise
    if settings.APP_DEBUG and settings.is_weak_secret:
        logger.warning("SECRET_KEY is weak or using default placeholder. Allowed only in debug mode.")
    await init_db()
    await migrate_metrics_retention_days()
    from database import AsyncSessionLocal as _ASL
    from services import permission_service as _perm_svc
    from services import runtime_settings

    # EN: Settings changed in the app must be in effect before any service reads them.
    # JA: アプリで変更した設定は、どのサービスが読むよりも前に反映しておく。
    async with _ASL() as _db:
        await runtime_settings.load(_db)
    set_startup_phase("seeding", database="ok", services="starting")
    await create_default_admin()
    # EN: Seed initial permissions and system roles; associate system admin role to admin user.
    # JA: 初期 permission と system role をシード投入し、既存 admin ユーザーに system admin ロールを紐付ける。
    await create_default_roles_and_permissions()
    async with _ASL() as _db:
        await _perm_svc.seed_metrics_read_compatibility(_db)
        await _perm_svc.seed_alert_permissions_compatibility(_db)
        await _perm_svc.seed_metrics_export_permissions_compatibility(_db)

    # EN: Process optional one-shot startup admin emergency recovery trigger before launching services.
    # JA: サービス起動前に任意のワンショット管理者緊急回復トリガー (<DATA_DIR>/RESET_ADMIN_REQUEST) を安全に処理する。
    try:
        from services.admin_recovery_service import consume_startup_recovery_trigger_if_present

        await consume_startup_recovery_trigger_if_present()
    except Exception as exc:  # noqa: BLE001
        logger.error("Startup admin recovery trigger execution failed: %s", str(exc))

    # EN: Reconcile any orphaned Minecraft processes left behind by a prior ungraceful shutdown.
    # JA: 前回の異常終了等で残存した孤立 Minecraft サーバープロセスを起動前およびステータス初期化前に安全回収する。
    try:
        from services.server_orphan_recovery import reconcile_orphaned_servers_on_boot

        recovered_orphans = await reconcile_orphaned_servers_on_boot()
        if recovered_orphans:
            logger.info("Recovered %d orphaned server process(es) on boot.", len(recovered_orphans))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Orphan server recovery skipped on startup: %s", exc)

    # EN: Undo or finish world resets cut short by a crash before anything can start a server.
    # JA: サーバーが起動できる状態になる前に、異常終了で中断したワールドリセットを取り消すか完了させる。
    try:
        from services.world_reset.service import recover_on_boot

        await recover_on_boot()
    except Exception as exc:  # noqa: BLE001
        logger.error("Interrupted world resets could not be checked on startup: %s", str(exc))

    # EN: Put back files of interrupted restores and close backups that ended with the previous process.
    # JA: 中断した復元のファイルを元に戻し、前回のプロセスとともに終わったバックアップの記録を閉じる。
    from services import backup_recovery

    try:
        await backup_recovery.recover_on_boot()
    except Exception as exc:  # noqa: BLE001
        logger.error("Interrupted backups could not be checked on startup: %s", str(exc))
    backup_cleanup_task = asyncio.create_task(backup_recovery.clean_destinations())
    app.state.backup_cleanup_task = backup_cleanup_task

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
    try:
        from services.server_group_runner import close_interrupted_notifications

        await close_interrupted_notifications()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Interrupted group operations could not be closed on startup: %s", str(exc))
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

    automation_service = AutomationService()
    app.state.automation = automation_service
    automation_service.start()
    await automation_service.reload_from_db()
    # EN: Reservations missed while SectorTail was off must exist before the boot auto-start below.
    # JA: SectorTail の停止中に取りこぼした予約は、後続の自動起動より前に作成しておく。
    await automation_service.recover_missed_world_resets()

    # EN: Background watcher for temporary permission grant expiry and notifications.
    # JA: 期限付き権限の自動失効 / 失効前通知ウォッチャー。
    from services.grant_expiry_service import grant_expiry_loop

    grant_expiry_task = asyncio.create_task(grant_expiry_loop())

    # EN: Cleanup expired file download and WebSocket authentication tickets periodically.
    # JA: ダウンロードおよび WebSocket 認証チケットの期限切れクリーンアップループを起動する。
    from services import download_ticket_service, ws_ticket_service

    download_ticket_task = asyncio.create_task(download_ticket_service.cleanup_loop())
    ws_ticket_task = asyncio.create_task(ws_ticket_service.cleanup_loop())

    try:
        from services import server_removal

        await server_removal.resume_on_boot()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Interrupted deletions of server files could not be resumed: %s", str(exc))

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

        async def _sftp_auth(username: str, password: str, peer_ip: str = "sftp"):
            """
            EN: Authenticate SFTP username, password, lockout status, and per-server file scopes for active users.
            JA: ロックアウト状態を含めてアクティブユーザーの SFTP 資格情報およびサーバー単位のファイルスコープを認証・解決する。
            """
            from datetime import datetime, timezone

            from core.security import verify_password
            from database import AsyncSessionLocal
            from models import User
            from services import login_lockout_service
            from services.sftp_service import build_sftp_server_scopes
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                if await login_lockout_service.is_login_locked(db, username, peer_ip):
                    logger.warning("SFTP authentication locked out for %s (%s)", username, peer_ip)
                    return None
                result = await db.execute(select(User).where(User.username == username, User.is_active))
                user = result.scalar_one_or_none()
                if not user or not verify_password(password, user.hashed_password):
                    await login_lockout_service.record_login_failure_db(db, username, peer_ip)
                    return None
                if getattr(user, "must_change_password", False):
                    logger.warning("SFTP authentication denied for %s: password change required", username)
                    return {"must_change_password": True}
                rec_exp = getattr(user, "recovery_password_expires_at", None)
                if rec_exp is not None:
                    exp_utc = rec_exp.replace(tzinfo=timezone.utc) if rec_exp.tzinfo is None else rec_exp.astimezone(timezone.utc)
                    if exp_utc <= datetime.now(timezone.utc):
                        logger.warning("SFTP authentication denied for %s: temporary recovery password expired", username)
                        return {"must_change_password": True}
                if user.mfa_enabled and not user.mfa_secret:
                    logger.warning("SFTP authentication denied for %s: MFA enabled without secret", username)
                    return None
                mfa_required = bool(user.mfa_enabled and user.mfa_secret)
                if not mfa_required:
                    await login_lockout_service.clear_login_failures_db(db, username, peer_ip)
                    await db.commit()
                is_admin = user.role == "admin"
                server_scopes = []
                if not is_admin:
                    server_scopes = await build_sftp_server_scopes(db, user, settings.SERVERS_DIR)
                    if not server_scopes:
                        return None
                return {
                    "is_admin": is_admin,
                    "mfa_required": mfa_required,
                    "language": user.language_preference or "",
                    "server_scopes": server_scopes,
                }

        async def _sftp_mfa(username: str, code: str, peer_ip: str = "sftp") -> bool:
            """
            EN: Verify SFTP second-factor TOTP or one-time recovery code against the user record with lockout tracking.
            JA: ロックアウト追跡を伴い SFTP の二要素認証として TOTP またはワンタイムリカバリーコードを検証する。
            """
            from database import AsyncSessionLocal
            from models import User
            from services import audit_service, login_lockout_service, mfa_service
            from services import security_notification_service as secnotify
            from services.audit_service import AuditAction
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                if await login_lockout_service.is_login_locked(db, username, peer_ip):
                    logger.warning("SFTP MFA locked out for %s (%s)", username, peer_ip)
                    return False
                result = await db.execute(select(User).where(User.username == username, User.is_active))
                user = result.scalar_one_or_none()
                if (
                    not user
                    or not user.mfa_enabled
                    or not user.mfa_secret
                    or getattr(user, "must_change_password", False)
                ):
                    return False
                ok_totp, matched_step = mfa_service.verify_totp_with_step(
                    user.mfa_secret,
                    code,
                    getattr(user, "mfa_last_used_step", None),
                )
                if ok_totp:
                    if matched_step is not None:
                        user.mfa_last_used_step = matched_step
                    await login_lockout_service.clear_login_failures_db(db, username, peer_ip)
                    await db.commit()
                    return True
                ok, updated_json = mfa_service.verify_and_consume_recovery_code(
                    getattr(user, "mfa_recovery_codes_json", "[]") or "[]",
                    code,
                )
                if not ok:
                    await login_lockout_service.record_login_failure_db(db, username, peer_ip)
                    return False
                user.mfa_recovery_codes_json = updated_json
                remaining = mfa_service.count_remaining_recovery_codes(updated_json)
                await login_lockout_service.clear_login_failures_db(db, username, peer_ip)
                audit_service.record(
                    db,
                    AuditAction.MFA_RECOVERY_USED,
                    actor=user,
                    target=user.username,
                    detail={"channel": "sftp", "remaining": remaining},
                )
                await db.commit()
                await secnotify.notify_mfa_recovery_used(user.id, remaining=remaining, channel="sftp")
                return True

        async def _sftp_revalidate(username: str):
            """
            EN: Periodically refresh user active status, admin role, and authorized server scopes for open SFTP sessions.
            JA: 確立済み SFTP セッション向けにユーザーの有効状態・管理者属性・許可サーバースコープを定期的に再評価する。
            """
            from database import AsyncSessionLocal
            from models import User
            from services.sftp_service import build_sftp_server_scopes
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(select(User).where(User.username == username, User.is_active))
                user = result.scalar_one_or_none()
                if not user or getattr(user, "must_change_password", False):
                    return None
                is_admin = user.role == "admin"
                server_scopes = []
                if not is_admin:
                    server_scopes = await build_sftp_server_scopes(db, user, settings.SERVERS_DIR)
                    if not server_scopes:
                        return None
                return {
                    "is_active": True,
                    "is_admin": is_admin,
                    "server_scopes": server_scopes,
                }

        sftp.configure_callbacks(_sftp_auth, _sftp_mfa, revalidate_callback=_sftp_revalidate)
        if settings.SFTP_ENABLED:
            asyncio.create_task(sftp.start(_sftp_auth, _sftp_mfa, revalidate_callback=_sftp_revalidate))
        else:
            logger.info("Embedded SFTP server disabled by configuration (SFTP_ENABLED=False)")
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

    # EN: Start UPnP/NAT-PMP lease renewal background loop and opt-in panel/tunnel auto-start tasks.
    # JA: UPnP/NAT-PMP 定期リース更新ループおよび任意設定済みパネル開放・自動起動トンネルを開始する。
    from services import port_mapping_manager, tunnel_manager

    network_lease_task = asyncio.create_task(port_mapping_manager.lease_renewal_loop())
    network_panel_sync_task = asyncio.create_task(port_mapping_manager.sync_panel_upnp())
    tunnel_auto_start_task = asyncio.create_task(tunnel_manager.auto_start_tunnels())

    mark_ready()
    logger.info("SectorTail Backend ready!")
    yield

    mark_shutting_down()
    logger.info("SectorTail Backend shutting down...")
    try:
        from services import server_group_runner
        from services.server_orphan_recovery import stop_managed_servers_on_shutdown

        await server_group_runner.shutdown()
        await stop_managed_servers_on_shutdown()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to stop managed servers cleanly during shutdown: %s", exc)
    network_lease_task.cancel()
    network_panel_sync_task.cancel()
    tunnel_auto_start_task.cancel()
    for _ntask in (network_lease_task, network_panel_sync_task, tunnel_auto_start_task):
        try:
            await _ntask
        except asyncio.CancelledError:
            pass
    try:
        from services.event_bus import event_bus

        await event_bus.close_all()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to close realtime event bus cleanly during shutdown: %s", exc)
    try:
        await port_mapping_manager.shutdown_all_mappings()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to release UPnP mappings during shutdown: %s", exc)
    try:
        await tunnel_manager.stop_all_tunnels()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to stop active tunnels during shutdown: %s", exc)
    await ItemIconQueue.stop_worker()
    from services.alert_service import stop_alert_engine

    await stop_alert_engine()
    metrics_collector.stop()
    automation_service.stop()
    grant_expiry_task.cancel()
    download_ticket_task.cancel()
    ws_ticket_task.cancel()
    metrics_retention_task.cancel()
    backup_cleanup_task.cancel()
    metrics_rollup_task.cancel()
    import_gc_task.cancel()
    discord_boot_task.cancel()
    if hasattr(app.state, "boot_auto_start_task") and not app.state.boot_auto_start_task.done():
        app.state.boot_auto_start_task.cancel()
    for _task in (
        grant_expiry_task,
        download_ticket_task,
        ws_ticket_task,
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
    docs_url="/api/docs" if settings.APP_DEBUG else None,
    redoc_url="/api/redoc" if settings.APP_DEBUG else None,
    openapi_url="/openapi.json" if settings.APP_DEBUG else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# EN: Register middleware from innermost to outermost (Starlette wraps last-registered outermost):
#     CSRFMiddleware -> CORSMiddleware -> SecurityHeaders -> ProxyHeadersMiddleware.
# JA: ミドルウェアを内側から外側の順に登録する (Starlette は後登録が最外層):
#     CSRFMiddleware -> CORSMiddleware -> SecurityHeaders -> ProxyHeadersMiddleware。
app.add_middleware(CSRFMiddleware)

# EN: Configure CORS middleware origins, credentials, and allowed HTTP headers including CSRF.
# JA: Cookie 認証対応の CORS 許可オリジンおよび CSRF ヘッダーを含む許可ヘッダーを設定。
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        CSRF_HEADER_NAME,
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


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """
    EN: Attach defense-in-depth HTTP security headers (CSP, conditional HSTS) to all outbound responses.
    JA: すべてのレスポンスに多層防御用の HTTP セキュリティヘッダー（CSP および条件付き HSTS）を付与する。
    """
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    path = request.url.path.rstrip("/") or "/"
    # EN: Prevent intermediate proxies or browsers from caching sensitive authentication or security payloads.
    # JA: 認証状態やセキュリティ設定のレスポンスがブラウザや中継プロキシにキャッシュされないよう no-store を付与する。
    if (
        path == "/api/auth"
        or path.startswith("/api/auth/")
        or path == "/api/security"
        or path.startswith("/api/security/")
        or path == "/api/admin/sso"
        or path.startswith("/api/admin/sso/")
    ):
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("Pragma", "no-cache")
    if settings.APP_DEBUG and path in {"/api/docs", "/api/redoc"}:
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self' https://cdn.jsdelivr.net; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "img-src 'self' data: https://fastapi.tiangolo.com; "
            "frame-ancestors 'none'; base-uri 'self'",
        )
    else:
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
    if settings.HSTS_ENABLED and (request.url.scheme == "https" or bool(settings.SSL_CERTFILE)):
        response.headers["Strict-Transport-Security"] = f"max-age={settings.HSTS_MAX_AGE}; includeSubDomains"
    return response


# EN: Outermost proxy header normalization so X-Forwarded-Proto/For apply before security checks and cookies.
# JA: セキュリティヘッダー判定・Cookie Secure 判定・レート制限の前に X-Forwarded-* を解決する最外層ミドルウェア。
_proxy_trusted_hosts = [h.strip() for h in settings.PROXY_TRUSTED_HOSTS.split(",") if h.strip()]
app.add_middleware(
    ProxyHeadersMiddleware,
    trusted_hosts=_proxy_trusted_hosts or ["127.0.0.1", "::1"],
)
# EN: Capture the direct TCP peer IP outside ProxyHeadersMiddleware so CSRF/WebAuthn still recognize trusted proxies.
# JA: ProxyHeadersMiddleware が接続元 IP を上書きする前に直接の接続元 IP を記録し、CSRF・WebAuthn の信頼済みプロキシ判定を保つ。
app.add_middleware(PeerIpCaptureMiddleware)


app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(passkeys_auth_router, prefix="/api/auth/passkeys", tags=["passkeys"])
app.include_router(sso_auth_router, prefix="/api/auth/sso", tags=["sso"])
# EN: Mount users_me_router before users.router to avoid path matching shadowing.
# JA: users_me_router は users.router より先に登録する (先勝ちマッチ回避)。
app.include_router(users_me_router, prefix="/api/users", tags=["users"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(roles.router, prefix="/api/roles", tags=["roles"])
app.include_router(groups.router, prefix="/api/groups", tags=["groups"])
app.include_router(delegation.router, prefix="/api/delegation", tags=["delegation"])
app.include_router(security.router, prefix="/api/security", tags=["security"])
app.include_router(passkeys_security_router, prefix="/api/security/passkeys", tags=["passkeys"])
app.include_router(passkeys_admin_webauthn_router, prefix="/api/security/webauthn", tags=["webauthn"])
app.include_router(sso_security_router, prefix="/api/security/sso", tags=["sso"])
app.include_router(sso_admin_router, prefix="/api/admin/sso", tags=["sso-admin"])
# EN: Mount server_tags_router before servers.router because it defines /api/servers/tags.
# JA: server_tags_router は /api/servers/tags を持つため、servers.router より先に登録する。
app.include_router(server_tags_router, prefix="/api/servers", tags=["server-tags"])
app.include_router(servers.router, prefix="/api/servers", tags=["servers"])
app.include_router(server_mods_router, prefix="/api/servers", tags=["server-mods"])
app.include_router(server_mods_search_router, prefix="/api/servers", tags=["server-mods-search"])
app.include_router(server_mods_updates_router, prefix="/api/servers", tags=["server-mods-updates"])
app.include_router(datapacks.router, prefix="/api/servers", tags=["server-datapacks"])
app.include_router(world_resets.router, prefix="/api/servers", tags=["world-resets"])
app.include_router(server_network_router, prefix="/api/servers", tags=["server-network"])
app.include_router(network_router, prefix="/api/network", tags=["network"])
app.include_router(server_groups.router, prefix="/api/server-groups", tags=["server-groups"])
app.include_router(console.router, prefix="/api/console", tags=["console"])
app.include_router(files.router, prefix="/api/files", tags=["files"])
app.include_router(file_uploads.router, prefix="/api/files", tags=["files"])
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
app.include_router(discord_templates.router, prefix="/api/discord", tags=["discord-templates"])
app.include_router(discord_templates.server_router, prefix="/api/servers", tags=["discord-templates"])
app.include_router(automations.router, prefix="/api/automations", tags=["automations"])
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
app.include_router(events.router, prefix="/api/events", tags=["events"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["notifications"])
app.include_router(settings_router, prefix="/api/settings", tags=["settings"])
app.include_router(system_router, prefix="/api/system", tags=["system"])
app.include_router(tasks_router, prefix="/api/tasks", tags=["tasks"])
app.include_router(i18n_router, prefix="/api/i18n", tags=["i18n"])
app.include_router(licenses_router, prefix="/api/licenses", tags=["licenses"])
app.include_router(community_router, prefix="/api/community", tags=["community"])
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
        proxy_headers=False,
    )
