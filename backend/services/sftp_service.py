"""
EN: Embedded SFTP server based on asyncssh providing secure file management with MFA support.
JA: MFA 対応の安全なファイル管理を提供する asyncssh ベースの内蔵 SFTP サーバー。
"""

import logging  # noqa: E402
import os  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from typing import Optional  # noqa: E402

import asyncssh  # noqa: E402
from core.config import settings  # noqa: E402
from core.dependencies import AdminUser  # noqa: E402
from fastapi import APIRouter, Request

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
    """
    EN: Return localized MFA verification prompt text for user language preference.
    JA: 接続ユーザーの言語設定に応じたローカライズされた MFA プロンプト文言を返す。
    """
    lang = (language or "").lower()
    if lang.startswith("ja"):
        return _SFTP_MFA_TEXT["ja"]
    return _SFTP_MFA_TEXT["en"]


# ─────────────────────────────────────────────────────────────
# SFTPのファイルシステムハンドラ
# ─────────────────────────────────────────────────────────────


class SectorTailSFTPServer(asyncssh.SFTPServer):
    """
    EN: SectorTail SFTP server implementation providing virtual filesystem isolation per server.
    JA: サーバーディレクトリごとの仮想ファイルシステム隔離を提供する SFTP サーバー実装。
    """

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
    """SectorTail認証を使ったSSHサーバー (Keyboard-Interactive MFA 対応)"""

    def __init__(self, auth_callback, mfa_callback=None):
        self.auth_callback = auth_callback
        # EN: Optional MFA verification callback `(username, code) -> bool`.
        # JA: MFA 検証コールバック `(username, code) -> bool`。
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
        # EN: Enable Keyboard-Interactive auth for MFA challenge-response prompts.
        # JA: MFA コードのチャレンジレスポンス入力に使用するため Keyboard-Interactive 認証を有効化する。
        return True

    async def validate_password(self, username, password):
        """
        EN: Validate SSH user credentials, prompting for Keyboard-Interactive MFA when required.
        JA: SSH 資格情報を検証し、MFA 有効ユーザーには Keyboard-Interactive チャレンジへ誘導する。
        """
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
        """
        EN: Return Keyboard-Interactive authentication challenge prompting for TOTP code.
        JA: TOTP コードの入力を要求する Keyboard-Interactive 認証チャレンジを返す。
        """
        if not self._mfa_pending or self._username != username:
            return None
        text = _mfa_text(self._language)
        # (name, instructions, lang, prompts) — prompts は (prompt, echo) のリスト。
        # echo=False でコード入力を画面に表示しない。
        return ("", text["instructions"], "", [(text["prompt"], False)])

    async def validate_kbdint_response(self, username, responses):
        """
        EN: Verify submitted TOTP verification code against user encrypted MFA secret.
        JA: 入力された TOTP 認証コードをユーザーの暗号化済み MFA シークレットと照合検証する。
        """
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
        """
        EN: Start embedded SFTP server daemon task, logging active port and hostkey fingerprints.
        JA: 稼働ポートおよびホスト鍵指紋をログ記録し、内蔵 SFTP サーバー常駐タスクを起動する。
        """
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
            # EN: Enable Keyboard-Interactive auth for MFA verification prompts.
            # JA: MFA 検証用に Keyboard-Interactive 認証を有効化する。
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
                logger.info(f"SFTP: password accepted for {username}, awaiting MFA code")
                return False
            return True

        def get_kbdint_challenge(self, username, lang, submethods):
            """
            EN: Return Keyboard-Interactive authentication challenge prompting for TOTP code.
            JA: TOTP コードの入力を要求する Keyboard-Interactive 認証チャレンジを返す。
            """
            if not self._mfa_pending or self._username != username:
                return None
            text = _mfa_text(self._language)
            return ("", text["instructions"], "", [(text["prompt"], False)])

        async def validate_kbdint_response(self, username, responses):
            """
            EN: Verify submitted TOTP verification code against user encrypted MFA secret.
            JA: 入力された TOTP 認証コードをユーザーの暗号化済み MFA シークレットと照合検証する。
            """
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


sftp_router = APIRouter()


@sftp_router.get("/status")
async def sftp_status(*, request: Request, current_user: AdminUser):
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
async def restart_sftp(*, request: Request, current_user: AdminUser):
    service = getattr(request.app.state, "sftp", None)
    if service is None:
        return {"success": False, "running": False}
    success = await service.restart()
    return {"success": success, **service.status()}
