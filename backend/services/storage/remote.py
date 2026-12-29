# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: File transfer protocol storage adapters (FTP, FTPS, SFTP, SMB/CIFS).
JA: ファイル転送プロトコル系ストレージアダプタ（FTP、FTPS、SFTP、SMB/CIFS）。
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import os
import re
import ssl
import stat
import time
from collections.abc import Awaitable
from ftplib import FTP, FTP_TLS, Error, all_errors, error_perm
from typing import Any

from core.logging import get_logger

from services.storage.base import (
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    RemoteRef,
)
from services.storage.streams import (
    BLOCK_BYTES,
    IDLE_TIMEOUT_SECONDS,
    ByteSink,
    FileRangeReader,
    Journal,
    RangeReader,
    RemoteWriter,
    RenameUnsupportedError,
    StoredFile,
    partial_name,
)
from services.storage.url_guard import validate_storage_host

logger = get_logger("tasks.backup")


def _ensure_safe_ftp_arg(value: str, field_name: str = "path") -> str:
    """
    EN: Reject CR, LF, and null bytes from FTP paths and filenames to prevent command injection.
    JA: FTP コマンドインジェクションを防止するため、パスやファイル名から CR/LF/NULL 文字を拒否する。
    """
    if "\r" in value or "\n" in value or "\x00" in value:
        raise ValueError(f"Unsafe FTP {field_name}: control characters are not allowed")
    return value


def _file_name(path: str) -> str:
    return path.replace("\\", "/").rsplit("/", 1)[-1]


# ---------------------------------------------------------------------------
# FTP
# ---------------------------------------------------------------------------
# EN: Size column of a UNIX listing, and of the listing that Windows servers send.
# JA: UNIX 形式の一覧と、Windows のサーバーが返す一覧における、サイズの列。
_LISTED_SIZE = (re.compile(r"^-\S*\s+\d+\s+\S+\s+\S+\s+(\d+)\s"), re.compile(r"^\d\S*\s+\S+\s+(\d+)\s"))


def ftp_file_size(client: FTP, name: str) -> int | None:
    """
    EN: Return the size of a file in the current directory, or None when the server cannot tell. Many servers answer
        SIZE only in binary mode, which a new connection is not in.
    JA: 現在のディレクトリにあるファイルのサイズを返す。サーバーが答えられない場合は None を返す。多くのサーバーは
        バイナリモードでしか SIZE に答えないが、接続直後はそのモードではない。
    """
    client.voidcmd("TYPE I")
    try:
        size = client.size(name)
        if size is not None:
            return int(size)
    except error_perm as exc:
        if not str(exc).startswith(("500", "501", "502", "504")):
            raise FileNotFoundError(f"ftp file not found: {name}") from exc
    lines: list[str] = []
    try:
        client.retrlines(f"LIST {name}", lines.append)
    except error_perm as exc:
        raise FileNotFoundError(f"ftp file not found: {name}") from exc
    if not lines:
        raise FileNotFoundError(f"ftp file not found: {name}")
    for pattern in _LISTED_SIZE:
        if found := pattern.match(lines[0]):
            return int(found.group(1))
    return None


class FtpWriter(RemoteWriter):
    """
    EN: Sends one STOR over the data connection and checks the size before giving the file its real name.
    JA: データ接続で 1 回の STOR として送り、サイズを確かめてから本来の名前に変える。
    """

    def __init__(self, adapter: FtpStorageAdapter, name: str, *, journal: Journal, temporary: bool):
        super().__init__()
        self._adapter = adapter
        self._name = _ensure_safe_ftp_arg(name, "filename")
        self._temp = partial_name(name) if temporary else name
        self._client = adapter.connect()
        try:
            adapter.enter_directory(self._client, adapter.remote_path, create=True)
            self._client.voidcmd("TYPE I")
            journal({"kind": "file", "path": adapter.join(self._temp)})
            self._data = self._client.transfercmd(f"STOR {self._temp}")
        except BaseException:
            self._client.close()
            raise

    def _send(self, data: bytes) -> None:
        self._data.sendall(data)

    def commit(self, *, md5: str = "", sha256: str = "") -> StoredFile:
        try:
            if isinstance(self._data, ssl.SSLSocket):
                self._data.unwrap()
            self._data.close()
            self._client.voidresp()
            size = ftp_file_size(self._client, self._temp)
            if self._temp != self._name and size in (None, self.size):
                try:
                    self._client.rename(self._temp, self._name)
                except error_perm as exc:
                    raise RenameUnsupportedError(f"ftp rename failed: {exc}") from exc
        except EOFError as exc:
            raise OSError("ftp: the server closed the connection") from exc
        except all_errors as exc:
            raise OSError(f"ftp: {exc}") from exc
        self._client.close()
        file_id = self._adapter.join(self._name)
        host = self._adapter.credentials["host"]
        return StoredFile(file_id, f"{self._adapter.storage_type}://{host}/{file_id.lstrip('/')}", size)

    def abort(self) -> None:
        self._data.close()
        self._client.close()


class FtpStorageAdapter(BaseStorageAdapter):
    storage_type = "ftp"
    required_credentials: tuple[str, ...] = ("host",)
    direct_write = True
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
        validate_storage_host(host, port=port)
        implicit = bool(self.credentials.get("implicit_tls", False))
        if self.use_tls:
            if implicit:
                client = _ImplicitFTPTLS(context=self._ssl_context())
            else:
                client = FTP_TLS(context=self._ssl_context())
        else:
            client = FTP()
        client.connect(host, port, timeout=int(self.credentials.get("timeout", 60)))
        try:
            client.login(self.credentials.get("username", "anonymous"), self.credentials.get("password", ""))
        except error_perm as exc:
            client.close()
            raise PermissionError(str(exc)) from exc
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
        _ensure_safe_ftp_arg(target, "path")

        def _run() -> list[dict[str, Any]]:
            with self.connect() as client:
                client.cwd(target)
                names = client.nlst()
                client.voidcmd("TYPE I")
                out: list[dict[str, Any]] = []
                for n in names:
                    if n in (".", ".."):
                        continue
                    try:
                        _ensure_safe_ftp_arg(n, "entry")
                        size = client.size(n) or 0
                        is_dir = False
                    except ValueError:
                        continue
                    except Exception:  # noqa: BLE001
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

    def join(self, name: str) -> str:
        """
        EN: Return the path of a file in the configured folder, relative to the login directory unless the folder is
            absolute.
        JA: 設定中のフォルダにあるファイルのパスを返す。フォルダが絶対パスでない限り、ログイン先からの相対パスになる。
        """
        folder = self.remote_path.strip("/")
        prefix = "/" if self.remote_path.startswith("/") else ""
        return f"{prefix}{folder}/{name}" if folder else f"{prefix}{name}"

    @staticmethod
    def enter_directory(client: FTP, folder: str, *, create: bool = False) -> None:
        _ensure_safe_ftp_arg(folder, "remote_path")
        if folder.startswith("/"):
            try:
                client.cwd("/")
            except error_perm:
                pass
        for part in filter(None, folder.split("/")):
            if create:
                try:
                    client.mkd(part)
                except error_perm:
                    pass
            client.cwd(part)

    def path_of(self, ref: RemoteRef) -> str:
        """
        EN: Return the path of a stored file. Older records always start with a slash, even when the configured folder
            is relative to the login directory.
        JA: 保存済みファイルのパスを返す。以前の記録は、設定中のフォルダがログイン先からの相対パスでも、必ず
            スラッシュで始まっている。
        """
        raw = ref.file_id.strip()
        for scheme in ("ftp://", "ftps://"):
            if raw.startswith(scheme):
                raw = "/" + raw[len(scheme) :].partition("/")[2]
        if not raw:
            raw = self.join(os.path.basename(ref.filename))
        elif raw.startswith("/") and not self.remote_path.startswith("/"):
            raw = raw.lstrip("/")
        return _ensure_safe_ftp_arg(raw, "path")

    def enter_parent(self, client: FTP, path: str) -> str:
        folder, _, name = path.rpartition("/")
        self.enter_directory(client, f"{folder}/" if path.startswith("/") else folder)
        return name

    def open_writer(
        self,
        name: str,
        *,
        journal: Journal,
        loop: asyncio.AbstractEventLoop,
        total_size: int | None = None,
        size_hint: int = 0,
        temporary: bool = True,
        checksums: dict[str, str] | None = None,
    ) -> RemoteWriter:
        try:
            return FtpWriter(self, os.path.basename(name), journal=journal, temporary=temporary)
        except (EOFError, Error) as exc:
            raise OSError(f"{self.storage_type}: {exc}") from exc

    def fetch(self, ref: RemoteRef, sink: ByteSink, loop: asyncio.AbstractEventLoop) -> None:
        path = self.path_of(ref)
        client = self.connect()
        try:
            name = self.enter_parent(client, path)
            client.retrbinary(f"RETR {name}", sink, blocksize=BLOCK_BYTES)
        except error_perm as exc:
            raise FileNotFoundError(f"{self.storage_type}: {exc}") from exc
        except (EOFError, Error) as exc:
            raise OSError(f"{self.storage_type}: {exc or 'the server closed the connection'}") from exc
        finally:
            client.close()

    def _delete(self, path: str) -> bool:
        try:
            client = self.connect()
        except (*all_errors, ValueError):
            return False
        try:
            client.delete(self.enter_parent(client, path))
            return True
        except all_errors:
            return False
        finally:
            client.close()

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Delete an archive file over FTP/FTPS.
        JA: FTP/FTPS 経由でリモート上のアーカイブファイルを削除する。
        """
        if not file_id_or_path and not remote_filename:
            return False
        try:
            path = self.path_of(RemoteRef(file_id_or_path, remote_filename or ""))
        except ValueError:
            return False
        return await asyncio.to_thread(self._delete, path)

    async def discard_partial(self, entry: dict[str, Any]) -> bool:
        path = str(entry.get("path") or "")

        def _discard() -> bool:
            if self._delete(path):
                return True
            try:
                with self.connect() as client:
                    ftp_file_size(client, self.enter_parent(client, path))
            except (FileNotFoundError, error_perm):
                return True
            except (*all_errors, ValueError):
                return False
            return False

        return await asyncio.to_thread(_discard)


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
_CLOSE_TIMEOUT_SECONDS = 5.0


class _LoopBridge:
    """
    EN: Runs coroutines of the SFTP client, which belongs to the event loop, from a worker thread.
    JA: イベントループに属する SFTP クライアントのコルーチンを、ワーカースレッドから実行する。
    """

    def __init__(self, loop: asyncio.AbstractEventLoop):
        self._loop = loop

    def run(self, call: Awaitable[Any], timeout: float = IDLE_TIMEOUT_SECONDS) -> Any:
        async def _await() -> Any:
            return await call

        future = asyncio.run_coroutine_threadsafe(_await(), self._loop)
        try:
            return future.result(timeout)
        except concurrent.futures.TimeoutError:
            future.cancel()
            raise OSError("sftp: the connection stopped responding") from None
        except (OSError, ValueError, RenameUnsupportedError):
            raise
        except Exception as exc:  # noqa: BLE001
            raise _sftp_error(exc) from exc

    def close(self, connection: Any) -> None:
        """
        EN: Close a connection on the event loop it belongs to, and wait until that is done.
        JA: 接続を、それが属するイベントループ上で閉じ、終わるまで待つ。
        """

        async def _close() -> None:
            connection.close()
            try:
                await asyncio.wait_for(connection.wait_closed(), _CLOSE_TIMEOUT_SECONDS)
            except asyncio.TimeoutError:
                connection.abort()

        try:
            if asyncio.get_running_loop() is self._loop:
                # EN: Waiting here would block the very loop that has to do the work.
                # JA: ここで待つと、処理を行うはずのループ自体を止めてしまう。
                connection.close()
                return
        except RuntimeError:
            pass
        if self._loop.is_closed():
            return
        try:
            self.run(_close())
        except OSError as exc:
            logger.debug("sftp: the connection did not close cleanly: %s", str(exc))


def _sftp_error(exc: Exception) -> OSError:
    import asyncssh

    if isinstance(exc, asyncssh.SFTPNoSuchFile):
        return FileNotFoundError(f"sftp: {exc}")
    if isinstance(exc, asyncssh.PermissionDenied):
        return PermissionError("sftp: the login was rejected")
    return OSError(f"sftp: {exc}")


class SftpWriter(RemoteWriter):
    """
    EN: Gathers blocks before sending, because the client splits a large write into parallel requests.
    JA: ある程度まとめてから送る。クライアントは、大きな書き込みを並列のリクエストに分割するためである。
    """

    _BATCH = 4 * 1024 * 1024

    def __init__(self, adapter: SftpStorageAdapter, name: str, *, journal: Journal, bridge: _LoopBridge, temporary: bool):
        super().__init__()
        self._adapter = adapter
        self._bridge = bridge
        self._pending = bytearray()
        self._path = adapter.join(name)
        self._temp = adapter.join(partial_name(name)) if temporary else self._path
        self._conn = bridge.run(adapter._connect())
        try:
            self._sftp = bridge.run(self._conn.start_sftp_client())
            bridge.run(self._make_folders())
            journal({"kind": "file", "path": self._temp})
            self._handle = bridge.run(self._sftp.open(self._temp, "wb"))
        except BaseException:
            self._bridge.close(self._conn)
            raise

    async def _make_folders(self) -> None:
        import asyncssh

        folder = self._path.rpartition("/")[0]
        current = "/" if folder.startswith("/") else ""
        for part in filter(None, folder.split("/")):
            current = f"{current}{part}"
            try:
                await self._sftp.mkdir(current)
            except asyncssh.SFTPError:
                pass
            current = f"{current}/"

    def _send(self, data: bytes) -> None:
        self._pending += data
        if len(self._pending) >= self._BATCH:
            self._flush()

    def _flush(self) -> None:
        if self._pending:
            self._bridge.run(self._handle.write(bytes(self._pending)))
            self._pending.clear()

    def commit(self, *, md5: str = "", sha256: str = "") -> StoredFile:
        self._flush()
        self._bridge.run(self._handle.close())
        size = self._bridge.run(self._sftp.stat(self._temp)).size
        if self._temp != self._path and size in (None, self.size):
            self._bridge.run(self._rename())
        self._bridge.close(self._conn)
        host = self._adapter.credentials["host"]
        return StoredFile(self._path, f"sftp://{host}/{self._path.lstrip('/')}", None if size is None else int(size))

    async def _rename(self) -> None:
        import asyncssh

        try:
            await self._sftp.posix_rename(self._temp, self._path)
        except asyncssh.SFTPError:
            try:
                await self._sftp.rename(self._temp, self._path)
            except asyncssh.SFTPError as exc:
                raise RenameUnsupportedError(f"sftp rename failed: {exc}") from exc

    def abort(self) -> None:
        self._bridge.close(self._conn)


class SftpRangeReader(RangeReader):
    def __init__(self, adapter: SftpStorageAdapter, path: str, bridge: _LoopBridge):
        super().__init__(0)
        self._bridge = bridge
        self._conn: Any = None
        self._conn = bridge.run(adapter._connect())
        try:
            sftp = bridge.run(self._conn.start_sftp_client())
            size = bridge.run(sftp.stat(path)).size
            if size is None:
                raise OSError("sftp: the server does not report the file size")
            self._handle = bridge.run(sftp.open(path, "rb"))
            self._size = int(size)
        except BaseException:
            self._bridge.close(self._conn)
            raise

    def _fetch(self, offset: int, length: int) -> bytes:
        return self._bridge.run(self._handle.read(length, offset))

    def close(self) -> None:
        connection, self._conn = self._conn, None
        if connection is not None:
            self._bridge.close(connection)
        super().close()


class SftpStorageAdapter(BaseStorageAdapter):
    storage_type = "sftp"
    required_credentials: tuple[str, ...] = ("host", "username")
    direct_write = True
    range_read = True

    def _known_hosts(self) -> Any:
        if not bool(self.credentials.get("strict_host_key", False)):
            return None
        host_key = self.credentials.get("host_key")
        if not host_key:
            return ()
        try:
            import asyncssh

            return asyncssh.import_known_hosts(host_key)
        except Exception:  # noqa: BLE001
            return ()

    async def _connect(self):
        import asyncssh

        host = str(self.credentials["host"])
        port = int(self.credentials.get("port", 22))
        await asyncio.to_thread(validate_storage_host, host, port=port)

        client_keys: list[Any] = []
        pk = self.credentials.get("private_key")
        if pk:
            try:
                client_keys.append(
                    asyncssh.import_private_key(pk, passphrase=self.credentials.get("passphrase") or None)
                )
            except Exception as exc:  # noqa: BLE001
                raise ValueError(f"invalid private key: {exc}") from exc
        timeout = float(self.credentials.get("timeout", 30))
        return await asyncio.wait_for(
            asyncssh.connect(
                host,
                port=port,
                username=self.credentials["username"],
                password=self.credentials.get("password") or None,
                client_keys=client_keys or None,
                passphrase=self.credentials.get("passphrase") or None,
                known_hosts=self._known_hosts(),
            ),
            timeout=timeout,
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

    def join(self, name: str) -> str:
        folder = self.remote_path.strip()
        if folder in ("", ".", "./"):
            return name
        return f"/{name}" if folder == "/" else f"{folder.rstrip('/')}/{name}"

    def path_of(self, ref: RemoteRef) -> str:
        raw = ref.file_id.strip()
        if raw.startswith("sftp://"):
            raw = "/" + raw[len("sftp://") :].partition("/")[2]
        raw = raw or self.join(os.path.basename(ref.filename))
        if "\x00" in raw or ".." in raw.split("/"):
            raise ValueError("Unsafe SFTP path")
        return raw

    def open_writer(
        self,
        name: str,
        *,
        journal: Journal,
        loop: asyncio.AbstractEventLoop,
        total_size: int | None = None,
        size_hint: int = 0,
        temporary: bool = True,
        checksums: dict[str, str] | None = None,
    ) -> RemoteWriter:
        return SftpWriter(self, os.path.basename(name), journal=journal, bridge=_LoopBridge(loop), temporary=temporary)

    def open_reader(self, ref: RemoteRef, loop: asyncio.AbstractEventLoop) -> RangeReader:
        return SftpRangeReader(self, self.path_of(ref), _LoopBridge(loop))

    async def discard_partial(self, entry: dict[str, Any]) -> bool:
        import asyncssh

        try:
            async with await self._connect() as conn:
                sftp = await conn.start_sftp_client()
                await sftp.remove(str(entry.get("path") or ""))
        except asyncssh.SFTPNoSuchFile:
            return True
        except Exception:  # noqa: BLE001
            return False
        return True

    async def free_bytes(self) -> int | None:
        try:
            async with await self._connect() as conn:
                sftp = await conn.start_sftp_client()
                volume = await sftp.statvfs(self.remote_path or ".")
                return int(volume.bavail * volume.frsize)
        except Exception:  # noqa: BLE001
            return None

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Remove an uploaded archive file over SFTP.
        JA: SFTP 経由でアップロード済みアーカイブファイルを削除する。
        """
        if not file_id_or_path and not remote_filename:
            return False
        try:
            raw = self.path_of(RemoteRef(file_id_or_path, remote_filename or ""))
        except ValueError:
            return False
        try:
            conn = await self._connect()
            async with conn:
                sftp = await conn.start_sftp_client()
                await sftp.remove(raw)
            return True
        except Exception:  # noqa: BLE001
            return False


# ---------------------------------------------------------------------------
# SMB / CIFS
# ---------------------------------------------------------------------------
class SmbWriter(RemoteWriter):
    def __init__(self, path: str, *, journal: Journal, temporary: bool):
        import smbclient

        super().__init__()
        folder, _, name = path.rpartition("\\")
        try:
            smbclient.makedirs(folder, exist_ok=True)
        except FileExistsError:
            pass
        self._path = path
        self._temp = f"{folder}\\{partial_name(name)}" if temporary else path
        journal({"kind": "file", "path": self._temp})
        self._handle = smbclient.open_file(self._temp, mode="wb", buffering=BLOCK_BYTES)

    def _send(self, data: bytes) -> None:
        self._handle.write(data)

    def commit(self, *, md5: str = "", sha256: str = "") -> StoredFile:
        import smbclient

        self._handle.close()
        size = int(smbclient.stat(self._temp).st_size)
        if self._temp != self._path and size == self.size:
            try:
                smbclient.replace(self._temp, self._path)
            except OSError as exc:
                raise RenameUnsupportedError(f"smb rename failed: {exc}") from exc
        return StoredFile(self._path, self._path, size)

    def abort(self) -> None:
        try:
            self._handle.close()
        except Exception:  # noqa: BLE001
            # EN: Closing flushes data over a connection that may be the very thing that failed.
            # JA: 閉じる処理は残りのデータを送るため、切れた接続では失敗することがある。
            pass


class SmbStorageAdapter(BaseStorageAdapter):
    storage_type = "smb"
    required_credentials: tuple[str, ...] = ("server", "share")
    direct_write = True
    range_read = True

    def _register(self) -> None:
        """
        EN: Register or re-register an authenticated SMB session after validating destination host safety.
        JA: 接続先ホストの安全性検証後に認証済み SMB セッションを登録または再登録する。
        """
        import smbclient

        server = str(self.credentials["server"])
        port = int(self.credentials.get("port", 445))
        validate_storage_host(server, port=port)
        smbclient.register_session(
            server,
            username=self.credentials.get("username"),
            password=self.credentials.get("password"),
            port=port,
        )

    def _validate_unc_within_share(self, unc_path: str) -> str:
        """
        EN: Verify an explicit SMB UNC path remains strictly under the configured server and share without traversal.
        JA: 明示指定された SMB UNC パスが構成済みのサーバー・共有配下に留まりトラバーサルを含まないことを検証する。
        """
        norm = str(unc_path or "").replace("/", "\\").strip()
        if "\x00" in norm:
            raise ValueError("Unsafe SMB path: NUL byte not allowed")
        share_prefix = f"\\\\{self.credentials['server']}\\{self.credentials['share']}"
        norm_l = norm.lower()
        prefix_l = share_prefix.lower()
        if norm_l != prefix_l and not norm_l.startswith(prefix_l + "\\"):
            raise ValueError("Unsafe SMB path: cross-share UNC redirection rejected")
        tail = norm[len(share_prefix) :].strip("\\")
        if any(seg == ".." for seg in tail.split("\\") if seg):
            raise ValueError("Unsafe SMB path: traversal segment '..' rejected")
        return norm

    def _smb_path(self, sub_path: str = "") -> str:
        """
        EN: Construct a normalized UNC path safely without duplicate server, share prefixes, or traversal segments.
        JA: サーバー名・共有名の重複および '..' トラバーサルを排除し、正規化済み UNC パスを安全に構築する。
        """
        share = self.credentials["share"]
        server = self.credentials["server"]
        raw_remote = (self.remote_path or "").replace("/", "\\")

        # 1) 自分自身の UNC プレフィックスは取り除く (大小文字無視)
        unc_self = f"\\\\{server}\\{share}".lower()
        if raw_remote.lower().startswith(unc_self):
            raw_remote = raw_remote[len(unc_self) :]
        elif raw_remote.startswith("\\\\"):
            # 2) 別 server/share の UNC が混入していた場合は拒否または安全範囲に限定する
            raise ValueError("Unsafe SMB path: mismatched server or share in remote_path")

        if "\x00" in raw_remote or "\x00" in (sub_path or ""):
            raise ValueError("Unsafe SMB path: NUL byte not allowed")
        base_prefix = raw_remote.strip("\\")
        sub = (sub_path or "").replace("/", "\\").strip("\\")
        parts = [part for part in [base_prefix, sub] if part]
        if any(part == ".." for part in "\\".join(parts).split("\\") if part):
            raise ValueError("Unsafe SMB path: traversal segment '..' rejected")
        suffix = ("\\" + "\\".join(parts)) if parts else ""
        return f"\\\\{server}\\{share}{suffix}"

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
        if target.startswith("\\\\"):
            target = self._validate_unc_within_share(target)
        else:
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

    def path_of(self, ref: RemoteRef) -> str:
        raw = ref.file_id.strip().replace("/", "\\")
        if raw.startswith("\\\\"):
            return self._validate_unc_within_share(raw)
        return self._smb_path(raw or _file_name(ref.filename))

    def open_writer(
        self,
        name: str,
        *,
        journal: Journal,
        loop: asyncio.AbstractEventLoop,
        total_size: int | None = None,
        size_hint: int = 0,
        temporary: bool = True,
        checksums: dict[str, str] | None = None,
    ) -> RemoteWriter:
        self._register()
        return SmbWriter(self._smb_path(_file_name(name)), journal=journal, temporary=temporary)

    def open_reader(self, ref: RemoteRef, loop: asyncio.AbstractEventLoop) -> RangeReader:
        import smbclient

        path = self.path_of(ref)
        self._register()
        size = int(smbclient.stat(path).st_size)
        return FileRangeReader(smbclient.open_file(path, mode="rb", buffering=0, share_access="r"), size)

    async def discard_partial(self, entry: dict[str, Any]) -> bool:
        def _discard() -> bool:
            import smbclient

            try:
                path = self._validate_unc_within_share(str(entry.get("path") or ""))
                self._register()
                smbclient.remove(path)
            except FileNotFoundError:
                return True
            except Exception:  # noqa: BLE001
                return False
            return True

        return await asyncio.to_thread(_discard)

    async def free_bytes(self) -> int | None:
        def _free() -> int | None:
            import smbclient

            try:
                self._register()
                share = f"\\\\{self.credentials['server']}\\{self.credentials['share']}"
                return int(smbclient.stat_volume(share).caller_available_size)
            except Exception:  # noqa: BLE001
                return None

        return await asyncio.to_thread(_free)

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Remove an uploaded archive file from SMB/CIFS share.
        JA: SMB/CIFS 共有上からアップロード済みアーカイブファイルを削除する。
        """
        if not file_id_or_path and not remote_filename:
            return False
        try:
            raw = self.path_of(RemoteRef(file_id_or_path, remote_filename or ""))
        except ValueError:
            return False

        def _delete() -> bool:
            try:
                import smbclient

                self._register()
                smbclient.remove(raw)
                return True
            except Exception:  # noqa: BLE001
                return False

        return await asyncio.to_thread(_delete)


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
    "ftp_file_size",
    "FtpStorageAdapter",
    "FtpsStorageAdapter",
    "SftpStorageAdapter",
    "SmbStorageAdapter",
]
