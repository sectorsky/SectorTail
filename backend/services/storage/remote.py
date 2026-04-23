"""
ファイル転送プロトコル系アダプタ (FTP / FTPS / SFTP / SMB/CIFS)。

- ディレクトリ列挙（ファイルマネージャー風 UI 用）
- アップロード
- 接続確認
- SFTP の秘密鍵認証 / passphrase / Host Key 検証
- FTPS の Explicit / Implicit / TLS 証明書検証
"""
from __future__ import annotations

import asyncio
import io
import os
import ssl
import stat
import time
from ftplib import FTP, FTP_TLS
from typing import Any

from services.storage.base import (
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    UploadResult,
    ValidationResult,
)


# ---------------------------------------------------------------------------
# FTP
# ---------------------------------------------------------------------------
class FtpStorageAdapter(BaseStorageAdapter):
    storage_type = "ftp"
    required_credentials: tuple[str, ...] = ("host",)
    use_tls = False

    # -- connection helpers --------------------------------------------------
    def _ssl_context(self) -> ssl.SSLContext:
        ctx = ssl.create_default_context()
        if not bool(self.credentials.get("tls_verify", True)):
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        return ctx

    def connect(self) -> FTP:
        host = self.credentials["host"]
        port = int(self.credentials.get("port", 21))
        implicit = bool(self.credentials.get("implicit_tls", False))
        if self.use_tls:
            if implicit:
                client = _ImplicitFTPTLS(context=self._ssl_context())
            else:
                client = FTP_TLS(context=self._ssl_context())
        else:
            client = FTP()
        client.connect(host, port, timeout=int(self.credentials.get("timeout", 60)))
        client.login(self.credentials.get("username", "anonymous"), self.credentials.get("password", ""))
        if self.use_tls and isinstance(client, FTP_TLS):
            client.prot_p()
        if not bool(self.credentials.get("active_mode", False)):
            client.set_pasv(True)
        return client

    # -- required capabilities ----------------------------------------------
    async def test_connection(self) -> ConnectionTestResult:
        start = time.monotonic()

        def _check() -> str:
            with self.connect() as client:
                client.voidcmd("NOOP")
            return "ok"

        try:
            await asyncio.to_thread(_check)
            latency = int((time.monotonic() - start) * 1000)
            return ConnectionTestResult(True, f"{self.storage_type} ok", latency, "authenticated")
        except Exception as exc:  # noqa: BLE001
            return ConnectionTestResult(False, str(exc), 0, "error")

    async def list_directory(self, path: str | None = None) -> BrowseResult:
        target = (path or self.remote_path or "/").strip() or "/"

        def _run() -> list[dict[str, Any]]:
            with self.connect() as client:
                client.cwd(target)
                names = client.nlst()
                out: list[dict[str, Any]] = []
                for n in names:
                    if n in (".", ".."):
                        continue
                    try:
                        size = client.size(n) or 0
                        is_dir = False
                    except Exception:  # noqa: BLE001
                        # size 取得失敗 → ディレクトリとみなす
                        size = 0
                        is_dir = True
                    out.append({"name": n, "size": int(size or 0), "is_dir": is_dir})
                return out

        raw = await asyncio.to_thread(_run)
        entries = [
            RemoteEntry(
                name=item["name"],
                path=_join_ftp(target, item["name"]),
                is_dir=bool(item["is_dir"]),
                size=int(item["size"]),
                display_path=_join_ftp(target, item["name"]),
            )
            for item in raw
        ]
        entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
        parent = _parent_ftp(target)
        return BrowseResult(current=target, parent=parent, entries=entries)

    def store_binary(self, file_path: str) -> tuple[str, int]:
        remote_dir = (self.remote_path or "").strip("/")
        with self.connect() as client, open(file_path, "rb") as fh:
            for part in filter(None, remote_dir.split("/")):
                try:
                    client.mkd(part)
                except Exception:  # noqa: BLE001
                    pass
                client.cwd(part)
            name = os.path.basename(file_path)
            client.storbinary(f"STOR {name}", fh)
            try:
                size = int(client.size(name) or 0)
            except Exception:  # noqa: BLE001
                size = os.path.getsize(file_path)
            return f"{self.storage_type}://{self.credentials['host']}/{remote_dir}/{name}", size

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        try:
            location, size = await asyncio.to_thread(self.store_binary, file_path)
        except Exception as exc:  # noqa: BLE001
            return UploadResult(False, "", False, str(exc))
        verified = size == os.path.getsize(file_path)
        return UploadResult(True, location, verified, "remote-size-check")

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        current = self.remote_path
        self.remote_path = "/".join(part for part in [(current or "").strip("/"), (directory or "").strip("/")] if part)
        try:
            await asyncio.to_thread(self.store_binary, temp_path)
        finally:
            self.remote_path = current


class _ImplicitFTPTLS(FTP_TLS):
    """Implicit FTPS (通常 990 ポート)。接続直後に SSL ラップする。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._sock = None  # type: ignore[assignment]

    @property
    def sock(self):
        return self._sock

    @sock.setter
    def sock(self, value):
        if value is not None and not isinstance(value, ssl.SSLSocket):
            value = self.context.wrap_socket(value, server_hostname=self.host)
        self._sock = value


# ---------------------------------------------------------------------------
# FTPS (明示 / 暗黙 TLS)
# ---------------------------------------------------------------------------
class FtpsStorageAdapter(FtpStorageAdapter):
    storage_type = "ftps"
    use_tls = True


# ---------------------------------------------------------------------------
# SFTP
# ---------------------------------------------------------------------------
class SftpStorageAdapter(BaseStorageAdapter):
    storage_type = "sftp"
    required_credentials: tuple[str, ...] = ("host", "username")

    def _known_hosts(self) -> Any:
        """known_hosts 設定を解決する。

        - strict_host_key=true + host_key 指定あり → それを known_hosts として使う
        - strict_host_key=false → None（検証無効）
        """
        if not bool(self.credentials.get("strict_host_key", False)):
            return None
        host_key = self.credentials.get("host_key")
        if not host_key:
            return ()  # 空タプル = 既知ホストなし → 厳格検証で弾く
        try:
            import asyncssh

            return asyncssh.import_known_hosts(host_key)
        except Exception:  # noqa: BLE001
            return ()

    async def _connect(self):
        import asyncssh

        client_keys: list[Any] = []
        pk = self.credentials.get("private_key")
        if pk:
            try:
                client_keys.append(asyncssh.import_private_key(pk, passphrase=self.credentials.get("passphrase") or None))
            except Exception as exc:  # noqa: BLE001
                raise ValueError(f"invalid private key: {exc}") from exc
        return await asyncssh.connect(
            self.credentials["host"],
            port=int(self.credentials.get("port", 22)),
            username=self.credentials["username"],
            password=self.credentials.get("password") or None,
            client_keys=client_keys or None,
            passphrase=self.credentials.get("passphrase") or None,
            known_hosts=self._known_hosts(),
        )

    async def test_connection(self) -> ConnectionTestResult:
        start = time.monotonic()
        try:
            conn = await self._connect()
            async with conn:
                sftp = await conn.start_sftp_client()
                await sftp.listdir(self.remote_path or ".")
            latency = int((time.monotonic() - start) * 1000)
            return ConnectionTestResult(True, "sftp ok", latency, "authenticated")
        except Exception as exc:  # noqa: BLE001
            return ConnectionTestResult(False, str(exc), 0, "error")

    async def list_directory(self, path: str | None = None) -> BrowseResult:
        target = path or self.remote_path or "."
        conn = await self._connect()
        entries: list[RemoteEntry] = []
        async with conn:
            sftp = await conn.start_sftp_client()
            names = await sftp.listdir(target)
            for name in names:
                if name in (".", ".."):
                    continue
                full = _join_posix(target, name)
                try:
                    attr = await sftp.stat(full)
                except Exception:  # noqa: BLE001
                    continue
                is_dir = stat.S_ISDIR(int(attr.permissions or 0))
                entries.append(
                    RemoteEntry(
                        name=name,
                        path=full,
                        is_dir=is_dir,
                        size=int(attr.size or 0) if not is_dir else 0,
                        modified=float(attr.mtime or 0.0),
                        display_path=full,
                    )
                )
        entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
        parent = _parent_posix(target) if target != "/" else None
        return BrowseResult(current=target, parent=parent, entries=entries)

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        conn = await self._connect()
        try:
            async with conn:
                sftp = await conn.start_sftp_client()
                remote_dir = (self.remote_path or "").strip("/")
                if remote_dir:
                    current = ""
                    for part in filter(None, remote_dir.split("/")):
                        current = f"{current}/{part}" if current else part
                        try:
                            await sftp.mkdir(current)
                        except Exception:  # noqa: BLE001
                            pass
                remote_file = f"{remote_dir}/{os.path.basename(file_path)}" if remote_dir else os.path.basename(file_path)
                await sftp.put(file_path, remote_file)
                attr = await sftp.stat(remote_file)
                size = int(attr.size or 0)
        except Exception as exc:  # noqa: BLE001
            return UploadResult(False, "", False, str(exc))
        verified = size == os.path.getsize(file_path)
        return UploadResult(True, f"sftp://{self.credentials['host']}/{remote_file}", verified, "remote-size-check")

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        current = self.remote_path
        self.remote_path = "/".join(part for part in [(current or "").strip("/"), (directory or "").strip("/")] if part)
        try:
            await self.upload_file(temp_path, "", "")
        finally:
            self.remote_path = current


# ---------------------------------------------------------------------------
# SMB / CIFS
# ---------------------------------------------------------------------------
class SmbStorageAdapter(BaseStorageAdapter):
    storage_type = "smb"
    required_credentials: tuple[str, ...] = ("server", "share")

    def _register(self) -> None:
        import smbclient

        smbclient.register_session(
            self.credentials["server"],
            username=self.credentials.get("username"),
            password=self.credentials.get("password"),
            port=int(self.credentials.get("port", 445)),
        )

    def _smb_path(self, sub_path: str = "") -> str:
        share = self.credentials["share"]
        base_prefix = (self.remote_path or "").replace("/", "\\").strip("\\")
        sub = (sub_path or "").replace("/", "\\").strip("\\")
        # `\\server\share\...` 形式に組み立てる
        parts = [part for part in [base_prefix, sub] if part]
        suffix = ("\\" + "\\".join(parts)) if parts else ""
        return f"\\\\{self.credentials['server']}\\{share}{suffix}"

    async def test_connection(self) -> ConnectionTestResult:
        start = time.monotonic()

        def _check() -> str:
            import smbclient

            self._register()
            smbclient.listdir(self._smb_path())
            return "ok"

        try:
            await asyncio.to_thread(_check)
            latency = int((time.monotonic() - start) * 1000)
            return ConnectionTestResult(True, "smb ok", latency, "authenticated")
        except Exception as exc:  # noqa: BLE001
            return ConnectionTestResult(False, str(exc), 0, "error")

    async def list_directory(self, path: str | None = None) -> BrowseResult:
        share_root = self._smb_path()
        target = path or share_root
        if not target.startswith("\\\\"):
            target = self._smb_path(target)

        def _run() -> list[dict[str, Any]]:
            import smbclient

            self._register()
            out: list[dict[str, Any]] = []
            for name in smbclient.listdir(target):
                full = target.rstrip("\\") + "\\" + name
                try:
                    st = smbclient.stat(full)
                    is_dir = stat.S_ISDIR(st.st_mode)
                    size = 0 if is_dir else int(st.st_size)
                    mtime = float(st.st_mtime)
                except Exception:  # noqa: BLE001
                    is_dir = False
                    size = 0
                    mtime = 0.0
                out.append({"name": name, "path": full, "is_dir": is_dir, "size": size, "modified": mtime})
            return out

        raw = await asyncio.to_thread(_run)
        entries = [
            RemoteEntry(
                name=item["name"],
                path=item["path"],
                is_dir=bool(item["is_dir"]),
                size=int(item["size"]),
                modified=float(item["modified"]),
                display_path=item["path"],
            )
            for item in raw
        ]
        entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
        parent = "\\".join(target.split("\\")[:-1]) if target.count("\\") > 3 else None
        return BrowseResult(current=target, parent=parent, entries=entries)

    def write_remote(self, file_path: str) -> int:
        import smbclient

        self._register()
        remote = self._smb_path(os.path.basename(file_path))
        parent = "\\".join(remote.split("\\")[:-1])
        try:
            smbclient.makedirs(parent, exist_ok=True)
        except Exception:  # noqa: BLE001
            pass
        with open(file_path, "rb") as src, smbclient.open_file(remote, mode="wb") as dst:
            while True:
                chunk = src.read(8 * 1024 * 1024)
                if not chunk:
                    break
                dst.write(chunk)
        return int(smbclient.stat(remote).st_size)

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        try:
            size = await asyncio.to_thread(self.write_remote, file_path)
        except Exception as exc:  # noqa: BLE001
            return UploadResult(False, "", False, str(exc))
        verified = size == os.path.getsize(file_path)
        return UploadResult(True, self._smb_path(os.path.basename(file_path)), verified, "remote-size-check")

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        current = self.remote_path
        self.remote_path = "/".join(part for part in [(current or "").strip("/"), (directory or "").strip("/")] if part)
        try:
            await asyncio.to_thread(self.write_remote, temp_path)
        finally:
            self.remote_path = current


# ---------------------------------------------------------------------------
# tiny helpers
# ---------------------------------------------------------------------------
def _join_ftp(base: str, name: str) -> str:
    if not base or base == "/":
        return "/" + name
    return base.rstrip("/") + "/" + name


def _parent_ftp(path: str) -> str | None:
    if not path or path == "/":
        return None
    trimmed = path.rstrip("/")
    parent = "/".join(trimmed.split("/")[:-1])
    return parent or "/"


def _join_posix(base: str, name: str) -> str:
    if base in ("", "."):
        return name
    return base.rstrip("/") + "/" + name


def _parent_posix(path: str) -> str | None:
    if path in ("", ".", "/"):
        return None
    parts = path.rstrip("/").split("/")
    if len(parts) <= 1:
        return "/" if path.startswith("/") else "."
    return "/".join(parts[:-1]) or "/"


__all__ = [
    "FtpStorageAdapter",
    "FtpsStorageAdapter",
    "SftpStorageAdapter",
    "SmbStorageAdapter",
]
