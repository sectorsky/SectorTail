"""
SFTP Server - asyncssh ベースの内蔵SFTPサーバー
SectorTailのユーザー認証と連携し、各サーバーディレクトリへのアクセスを提供

[AUDIT-03 修正] MFA (多要素認証) の迂回を防止:
  旧実装は ID + パスワード (verify_password) しか検証していなかったため、
  Web パネルで MFA を必須化していても、内蔵 SFTP サーバー経由では
  パスワードだけでファイル改ざんが可能だった (MFA バイパス)。

  本修正では SSH 標準の Keyboard-Interactive 認証を使い、
  MFA 有効 (mfa_enabled=True) のユーザーにはパスワード検証成功後に
  「認証コード (Verification Code)」の入力を求めるチャレンジを返し、
  入力された TOTP コードを mfa_service.verify_totp で検証してから
  初めてセッション確立を許可する。FileZilla / WinSCP / OpenSSH sftp
  などの主要クライアントは Keyboard-Interactive に対応しており、
  接続時にコード入力プロンプトが表示される。

  プロンプトの文言は接続ユーザーの言語設定 (users.language_preference)
  に応じて日本語 / 英語を出し分ける (i18n 要件対応)。

  プラットフォーム互換: asyncssh は pure Python 実装のため、
  Windows / Ubuntu / Termux で同一コードパスで動作する。
"""
import asyncio
import logging
import os
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import asyncssh

from core.config import settings

logger = logging.getLogger(__name__)

# MFA コード入力プロンプトの文言 (ユーザー言語別)。
_SFTP_MFA_TEXT = {
    "ja": {
        "instructions": "二要素認証 (2FA) が有効です。認証アプリに表示されている 6 桁のコードを入力してください。",
        "prompt": "認証コード (Verification Code): ",
    },
    "en": {
        "instructions": "Two-factor authentication (2FA) is enabled. Enter the 6-digit code shown in your authenticator app.",
        "prompt": "Verification Code: ",
    },
}


def _mfa_text(language: str) -> dict:
    """言語コード ("ja_JP" 等) から MFA プロンプト文言を返す。既定は英語。"""
    lang = (language or "").lower()
    if lang.startswith("ja"):
        return _SFTP_MFA_TEXT["ja"]
    return _SFTP_MFA_TEXT["en"]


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
    """Sector-Tail認証を使ったSSHサーバー (Keyboard-Interactive MFA 対応)"""

    def __init__(self, auth_callback, mfa_callback=None):
        self.auth_callback = auth_callback
        # [AUDIT-03] MFA 検証コールバック (username, code) -> bool。
        self.mfa_callback = mfa_callback
        self._username: Optional[str] = None
        self._is_admin: bool = False
        self._language: str = ""
        # パスワード検証済みだが MFA コード待ちの状態フラグ
        self._mfa_pending: bool = False

    def connection_made(self, conn):
        peer = conn.get_extra_info("peername")
        logger.info(f"SFTP connection from {peer}")
        self._conn = conn

    def connection_lost(self, exc):
        if exc:
            logger.warning(f"SFTP connection error: {exc}")

    def password_auth_supported(self):
        return True

    def kbdint_auth_supported(self):
        # [AUDIT-03] Keyboard-Interactive 認証を有効化
        # (MFA コードのチャレンジレスポンスに使用)。
        return True

    async def validate_password(self, username, password):
        """パスワード検証。MFA 有効ユーザーは Keyboard-Interactive へ誘導する。"""
        result = await self.auth_callback(username, password)
        if not result:
            return False
        self._username = username
        self._is_admin = result.get("is_admin", False)
        self._language = result.get("language", "") or ""
        if result.get("mfa_required"):
            # パスワードは正しいが、MFA コードの検証がまだ。
            # False を返すと asyncssh が Keyboard-Interactive 認証へフォールスルー
            # し、クライアントにコード入力プロンプトが表示される。
            self._mfa_pending = True
            logger.info(f"SFTP: password accepted for {username}, awaiting MFA code")
            return False
        return True

    def get_kbdint_challenge(self, username, lang, submethods):
        """[AUDIT-03] TOTP コード入力のチャレンジを返す。"""
        if not self._mfa_pending or self._username != username:
            return None
        text = _mfa_text(self._language)
        # (name, instructions, lang, prompts) — prompts は (prompt, echo) のリスト。
        # echo=False でコード入力を画面に表示しない。
        return ("", text["instructions"], "", [(text["prompt"], False)])

    async def validate_kbdint_response(self, username, responses):
        """[AUDIT-03] 入力された TOTP コードを検証する。"""
        if not self._mfa_pending or self._username != username:
            return False
        if not responses:
            return False
        code = (responses[0] or "").strip()
        if not code or not self.mfa_callback:
            return False
        ok = await self.mfa_callback(username, code)
        if ok:
            self._mfa_pending = False
            logger.info(f"SFTP: MFA verification succeeded for {username}")
            return True
        logger.warning(f"SFTP: MFA verification failed for {username}")
        # 失敗時は False。asyncssh が再度チャレンジを送る
        # (get_kbdint_challenge が呼ばれ再入力できる)。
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
        self._auth_callback = None
        self._mfa_callback = None
        self.last_error: Optional[str] = None
        self.started_at: Optional[str] = None
        self.host_keys_loaded = False

    async def start(self, auth_callback, mfa_callback=None) -> bool:
        """Start the SFTP service and retain a machine-readable failure state."""
        if self._running:
            return True
        self._auth_callback = auth_callback
        self._mfa_callback = mfa_callback
        self.last_error = None
        try:
            host_key_path = os.path.join(settings.DATA_DIR, "sftp_host_key")
            if not os.path.exists(host_key_path):
                key = asyncssh.generate_private_key("ssh-rsa")
                key.write_private_key(host_key_path)
                logger.info("SFTP host key generated: %s", host_key_path)

            servers_dir = os.path.abspath(settings.SERVERS_DIR)
            os.makedirs(servers_dir, exist_ok=True)

            def sftp_factory(conn):
                username = getattr(conn, "_username", "unknown")
                is_admin = getattr(conn, "_is_admin", False)
                return SectorTailSFTPServer(conn, servers_dir, username, is_admin)

            self._server = await asyncssh.create_server(
                lambda: _create_server_handler(auth_callback, servers_dir, mfa_callback),
                host=settings.SFTP_HOST,
                port=settings.SFTP_PORT,
                server_host_keys=[host_key_path],
                sftp_factory=sftp_factory,
                allow_scp=True,
            )
            self._running = True
            self.host_keys_loaded = True
            self.started_at = datetime.now(timezone.utc).isoformat()
            logger.info("SFTP server started on %s:%s", settings.SFTP_HOST, settings.SFTP_PORT)
            return True
        except (OSError, asyncssh.Error, ValueError) as exc:
            self._running = False
            self._server = None
            self.host_keys_loaded = False
            self.last_error = str(exc) or exc.__class__.__name__
            logger.error("SFTP server start failed: %s", self.last_error)
            return False

    async def restart(self) -> bool:
        if self._auth_callback is None:
            self.last_error = "i18n:sftp.auth_callback_not_configured"
            logger.error("SFTP server restart requested before initialisation")
            return False
        await self.stop()
        return await self.start(self._auth_callback, self._mfa_callback)

    async def stop(self):
        server = self._server
        self._server = None
        self._running = False
        self.host_keys_loaded = False
        if server:
            server.close()
            await server.wait_closed()
        logger.info("SFTP server stopped")

    def status(self) -> dict:
        return {
            "running": self._running,
            "port": settings.SFTP_PORT,
            "host": settings.SFTP_HOST,
            "host_keys_loaded": self.host_keys_loaded,
            "last_error": self.last_error,
            "started_at": self.started_at,
            "enabled": True,
            "connect_info": f"sftp://your-server:{settings.SFTP_PORT}",
        }


def _create_server_handler(auth_callback, servers_dir: str, mfa_callback=None):
    """SSHサーバーハンドラのファクトリ (Keyboard-Interactive MFA 対応)"""

    class _Handler(asyncssh.SSHServer):
        def __init__(self):
            self._username = None
            self._is_admin = False
            self._language = ""
            self._mfa_pending = False

        def connection_made(self, conn):
            peer = conn.get_extra_info("peername")
            logger.info(f"SFTP connection from {peer}")
            self._conn = conn

        def password_auth_supported(self):
            return True

        def kbdint_auth_supported(self):
            # [AUDIT-03] Keyboard-Interactive 認証を有効化
            return True

        async def validate_password(self, username, password):
            result = await auth_callback(username, password)
            if not result:
                return False
            self._username = username
            self._is_admin = result.get("is_admin", False)
            self._language = result.get("language", "") or ""
            if result.get("mfa_required"):
                # パスワードは正しい。MFA コード検証のため
                # Keyboard-Interactive 認証へフォールスルーさせる。
                self._mfa_pending = True
                logger.info(
                    f"SFTP: password accepted for {username}, awaiting MFA code"
                )
                return False
            return True

        def get_kbdint_challenge(self, username, lang, submethods):
            """[AUDIT-03] TOTP コード入力のチャレンジを返す。"""
            if not self._mfa_pending or self._username != username:
                return None
            text = _mfa_text(self._language)
            return ("", text["instructions"], "", [(text["prompt"], False)])

        async def validate_kbdint_response(self, username, responses):
            """[AUDIT-03] 入力された TOTP コードを検証する。"""
            if not self._mfa_pending or self._username != username:
                return False
            if not responses:
                return False
            code = (responses[0] or "").strip()
            if not code or not mfa_callback:
                return False
            ok = await mfa_callback(username, code)
            if ok:
                self._mfa_pending = False
                logger.info(f"SFTP: MFA verification succeeded for {username}")
                return True
            logger.warning(f"SFTP: MFA verification failed for {username}")
            return False

    return _Handler()


# ─────────────────────────────────────────────────────────────
# SFTP router (status endpoint)
# ─────────────────────────────────────────────────────────────

from fastapi import APIRouter, Depends, Request
from core.security import require_admin

sftp_router = APIRouter()


@sftp_router.get("/status")
async def sftp_status(request: Request, current_user=Depends(require_admin)):
    service = getattr(request.app.state, "sftp", None)
    if service is None:
        return {
            "running": False,
            "port": settings.SFTP_PORT,
            "host": settings.SFTP_HOST,
            "host_keys_loaded": False,
            "last_error": "i18n:sftp.not_initialised",
            "started_at": None,
            "enabled": True,
        }
    return service.status()


@sftp_router.post("/restart")
async def restart_sftp(request: Request, current_user=Depends(require_admin)):
    service = getattr(request.app.state, "sftp", None)
    if service is None:
        return {"success": False, "running": False}
    success = await service.restart()
    return {"success": success, **service.status()}
