"""
SFTP Server - asyncssh ベースの内蔵SFTPサーバー
SectorTailのユーザー認証と連携し、各サーバーディレクトリへのアクセスを提供
"""
import asyncio
import logging
import os
import stat
from pathlib import Path
from typing import Optional

import asyncssh

from core.config import settings

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# SFTPのファイルシステムハンドラ
# ─────────────────────────────────────────────────────────────

class SectorTailSFTPServer(asyncssh.SFTPServer):
    """SectorTailのサーバーディレクトリへのアクセスを提供するSFTPサーバー"""

    def __init__(self, conn, servers_dir: str, username: str, is_admin: bool):
        # ルートディレクトリをサーバーディレクトリに設定
        root = servers_dir if is_admin else servers_dir
        super().__init__(conn, chroot=root)
        self.servers_dir = servers_dir
        self.username = username
        self.is_admin = is_admin
        logger.info(f"SFTP session opened: user={username}, root={root}")


# ─────────────────────────────────────────────────────────────
# SSH接続ハンドラ
# ─────────────────────────────────────────────────────────────

class SectorTailSSHServer(asyncssh.SSHServer):
    """Sector-Tail認証を使ったSSHサーバー"""

    def __init__(self, auth_callback):
        self.auth_callback = auth_callback
        self._username: Optional[str] = None
        self._is_admin: bool = False

    def connection_made(self, conn):
        peer = conn.get_extra_info("peername")
        logger.info(f"SFTP connection from {peer}")
        self._conn = conn

    def connection_lost(self, exc):
        if exc:
            logger.warning(f"SFTP connection error: {exc}")

    def password_auth_supported(self):
        return True

    def validate_password(self, username, password):
        """Sector-Tailのユーザー認証を使用"""
        import asyncio
        result = asyncio.get_event_loop().run_until_complete(
            self.auth_callback(username, password)
        )
        if result:
            self._username = username
            self._is_admin = result.get("is_admin", False)
            return True
        return False

    def session_requested(self):
        return True

    def server_requested(self):
        return asyncssh.SFTPServer


# ─────────────────────────────────────────────────────────────
# SFTPサービスクラス
# ─────────────────────────────────────────────────────────────

class SFTPService:
    """SFTPサーバーのライフサイクル管理"""

    def __init__(self):
        self._server: Optional[asyncssh.SSHAcceptor] = None
        self._running = False

    async def start(self, auth_callback):
        """SFTPサーバーを起動"""
        if self._running:
            return

        host_key_path = os.path.join(settings.DATA_DIR, "sftp_host_key")
        if not os.path.exists(host_key_path):
            # ホストキーを生成
            key = asyncssh.generate_private_key("ssh-rsa")
            key.write_private_key(host_key_path)
            logger.info(f"SFTP host key generated: {host_key_path}")

        servers_dir = os.path.abspath(settings.SERVERS_DIR)
        os.makedirs(servers_dir, exist_ok=True)

        def sftp_factory(conn):
            username = getattr(conn, "_username", "unknown")
            is_admin = getattr(conn, "_is_admin", False)
            return SectorTailSFTPServer(conn, servers_dir, username, is_admin)

        try:
            self._server = await asyncssh.create_server(
                lambda: _create_server_handler(auth_callback, servers_dir),
                host=settings.SFTP_HOST,
                port=settings.SFTP_PORT,
                server_host_keys=[host_key_path],
                sftp_factory=sftp_factory,
                allow_scp=True,
            )
            self._running = True
            logger.info(
                f"✅ SFTP server started on {settings.SFTP_HOST}:{settings.SFTP_PORT}"
            )
        except Exception as e:
            logger.error(f"Failed to start SFTP server: {e}")

    async def stop(self):
        if self._server:
            self._server.close()
            await self._server.wait_closed()
            self._running = False
            logger.info("SFTP server stopped")


def _create_server_handler(auth_callback, servers_dir: str):
    """SSHサーバーハンドラのファクトリ"""

    class _Handler(asyncssh.SSHServer):
        def __init__(self):
            self._username = None
            self._is_admin = False

        def connection_made(self, conn):
            peer = conn.get_extra_info("peername")
            logger.info(f"SFTP connection from {peer}")
            self._conn = conn

        def password_auth_supported(self):
            return True

        async def validate_password(self, username, password):
            result = await auth_callback(username, password)
            if result:
                self._username = username
                self._is_admin = result.get("is_admin", False)
                return True
            return False

    return _Handler()


# ─────────────────────────────────────────────────────────────
# SFTP router (status endpoint)
# ─────────────────────────────────────────────────────────────

from fastapi import APIRouter, Depends
from core.security import require_admin

sftp_router = APIRouter()


@sftp_router.get("/status")
async def sftp_status(current_user=Depends(require_admin)):
    from core.config import settings
    return {
        "host": settings.SFTP_HOST,
        "port": settings.SFTP_PORT,
        "enabled": True,
        "connect_info": f"sftp://your-server:{settings.SFTP_PORT}",
    }
