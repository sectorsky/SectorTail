"""
EN: Server lifecycle coordination service handling boot-time auto-start and port availability checks.
JA: 起動時自動起動およびネットワークポート空き状態の検証を統括するサーバーライフサイクル管理サービス。
"""

from __future__ import annotations

import asyncio
import socket
from typing import Optional

from core.logging import get_logger
from database import AsyncSessionLocal
from models import MinecraftServer
from sqlalchemy import select

from services.minecraft_control import find_active_port_conflict, perform_server_start
from services.notification_service import NotificationService

logger = get_logger(__name__)


def is_port_in_use(port: int, host: str = "0.0.0.0") -> bool:
    """
    EN: Check whether a local TCP or UDP port is already bound by an operating system process.
    JA: 指定された TCP/UDP ポートが OS レベルで既に使用中であるかを検証する。
    """
    if not (1 <= port <= 65535):
        return True

    # EN: Verify TCP socket binding availability. / JA: TCP ソケットバインド可否の検査。
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
        except OSError:
            return True

    # EN: Verify UDP socket binding availability (Minecraft Bedrock & query protocols).
    # JA: UDP ソケットバインド可否の検査（Minecraft 統合版および Query プロトコル用）。
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
        except OSError:
            return True

    return False


async def auto_start_servers_on_boot(db: Optional[Any] = None) -> None:
    """
    EN: Background task executed during backend startup to launch configured servers sequentially with port safety.
    JA: バックエンド起動時に実行され、ポート競合を安全に回避しながら自動起動対象サーバーを順次起動するバックグラウンドタスク。
    """
    logger.info("Checking servers configured for automatic startup on boot...")
    try:
        if db is not None:
            result = await db.execute(
                select(MinecraftServer)
                .where(MinecraftServer.auto_start_on_boot)
                .order_by(MinecraftServer.name)
            )
            servers = list(result.scalars().all())
        else:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(MinecraftServer)
                    .where(MinecraftServer.auto_start_on_boot)
                    .order_by(MinecraftServer.name)
                )
                servers = list(result.scalars().all())

        if not servers:
            logger.info("No servers configured for auto-start on boot.")
            return

        logger.info("Found %d server(s) configured for auto-start on boot.", len(servers))

        for server in servers:
            if db is not None:
                session = db
                # EN: Check for active port conflicts with running servers.
                # JA: 稼働中の他サーバーとのポート競合検査。
                conflict = await find_active_port_conflict(session, server)
                if conflict is not None:
                    logger.warning(
                        "Skipping boot auto-start for server '%s' (%s): port %d conflicts with active server '%s'",
                        server.name,
                        server.id,
                        server.port,
                        conflict.name,
                    )
                    await NotificationService.create(
                        session,
                        type="server_auto_start",
                        title=f"i18n:notifications.auto_start_skipped_title?server={server.name}",
                        message=f"i18n:notifications.auto_start_skipped_conflict?server={server.name}&port={server.port}&conflict={conflict.name}",
                        server_id=server.id,
                    )
                    await session.commit()
                    continue

                if is_port_in_use(server.port):
                    logger.warning(
                        "Skipping boot auto-start for server '%s' (%s): port %d is already bound by host",
                        server.name,
                        server.id,
                        server.port,
                    )
                    await NotificationService.create(
                        session,
                        type="server_auto_start",
                        title=f"i18n:notifications.auto_start_skipped_title?server={server.name}",
                        message=f"i18n:notifications.auto_start_skipped_port_in_use?server={server.name}&port={server.port}",
                        server_id=server.id,
                    )
                    await session.commit()
                    continue

                res = await perform_server_start(session, server.id)
                if res.ok:
                    logger.info("Boot auto-started server '%s' (%s)", server.name, server.id)
                else:
                    logger.warning(
                        "Boot auto-start failed for server '%s' (%s): %s",
                        server.name,
                        server.id,
                        res.message,
                    )
            else:
                async with AsyncSessionLocal() as session:
                    conflict = await find_active_port_conflict(session, server)
                    if conflict is not None:
                        logger.warning(
                            "Skipping boot auto-start for server '%s' (%s): port %d conflicts with active server '%s'",
                            server.name,
                            server.id,
                            server.port,
                            conflict.name,
                        )
                        await NotificationService.create(
                            session,
                            type="server_auto_start",
                            title=f"i18n:notifications.auto_start_skipped_title?server={server.name}",
                            message=f"i18n:notifications.auto_start_skipped_conflict?server={server.name}&port={server.port}&conflict={conflict.name}",
                            server_id=server.id,
                        )
                        await session.commit()
                        continue

                    if is_port_in_use(server.port):
                        logger.warning(
                            "Skipping boot auto-start for server '%s' (%s): port %d is already bound by host",
                            server.name,
                            server.id,
                            server.port,
                        )
                        await NotificationService.create(
                            session,
                            type="server_auto_start",
                            title=f"i18n:notifications.auto_start_skipped_title?server={server.name}",
                            message=f"i18n:notifications.auto_start_skipped_port_in_use?server={server.name}&port={server.port}",
                            server_id=server.id,
                        )
                        await session.commit()
                        continue

                    res = await perform_server_start(session, server.id)
                    if res.ok:
                        logger.info("Boot auto-started server '%s' (%s)", server.name, server.id)
                    else:
                        logger.warning(
                            "Boot auto-start failed for server '%s' (%s): %s",
                            server.name,
                            server.id,
                            res.message,
                        )

            await asyncio.sleep(1.5)

    except Exception as exc:  # noqa: BLE001
        logger.error("Unexpected error in auto_start_servers_on_boot: %s", exc)
