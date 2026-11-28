# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: File transfer protocol storage adapters (FTP, FTPS, SFTP, SMB/CIFS).
JA: ファイル転送プロトコル系ストレージアダプタ（FTP、FTPS、SFTP、SMB/CIFS）。
"""

from __future__ import annotations

import asyncio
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
)
from services.storage.url_guard import validate_storage_host


def _ensure_safe_ftp_arg(value: str, field_name: str = "path") -> str:
    """
    EN: Reject CR, LF, and null bytes from FTP paths and filenames to prevent command injection.
    JA: FTP コマンドインジェクションを防止するため、パスやファイル名から CR/LF/NULL 文字を拒否する。
    """
    if "\r" in value or "\n" in value or "\x00" in value:
        raise ValueError(f"Unsafe FTP {field_name}: control characters are not allowed")
    return value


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
        _ensure_safe_ftp_arg(target, "path")

        def _run() -> list[dict[str, Any]]:
            with self.connect() as client:
                client.cwd(target)
                names = client.nlst()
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

    def store_binary(self, file_path: str) -> tuple[str, int]:
        """
        EN: Upload binary file over FTP/FTPS and verify uploaded file size.
        JA: FTP/FTPS経由でバイナリファイルをアップロードし、リモートのファイルサイズを検証する。
        """
        raw_remote = self.remote_path or ""
        _ensure_safe_ftp_arg(raw_remote, "remote_path")
        is_absolute = raw_remote.startswith("/")
        remote_dir = raw_remote.strip("/")
        name = os.path.basename(file_path)
        _ensure_safe_ftp_arg(name, "filename")
        with self.connect() as client, open(file_path, "rb") as fh:
            if is_absolute:
                # 絶対パス指定なら一度 root に降りてから階層を辿る
                try:
                    client.cwd("/")
                except Exception:  # noqa: BLE001
                    pass
            for part in filter(None, remote_dir.split("/")):
                _ensure_safe_ftp_arg(part, "remote_dir")
                try:
                    client.mkd(part)
                except Exception:  # noqa: BLE001
                    pass
                client.cwd(part)
            client.storbinary(f"STOR {name}", fh)
            try:
                size = int(client.size(name) or 0)
            except Exception:  # noqa: BLE001
                # FTP サーバーが SIZE コマンドに対応しない場合あり。
                # その際は LIST で確認を試みる。
                try:
                    listing: list[str] = []
                    client.retrlines(f"LIST {name}", listing.append)
                    if listing:
                        # 例: "-rw-r--r-- 1 user user 1234 Jan 01 12:00 file.zip"
                        parts = listing[0].split()
                        for p in reversed(parts):
                            if p.isdigit():
                                size = int(p)
                                break
                except Exception:  # noqa: BLE001
                    size = -1
            location_path = f"/{remote_dir}/{name}" if remote_dir else f"/{name}"
            return f"{self.storage_type}://{self.credentials['host']}{location_path}", size

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        local_size = os.path.getsize(file_path)
        try:
            location, remote_size = await asyncio.to_thread(self.store_binary, file_path)
        except Exception as exc:  # noqa: BLE001
            return UploadResult(False, "", False, f"{self.storage_type} upload error: {exc}")
        # EN: Fail verification if the remote server cannot confirm an exact byte size match.
        # JA: サイズ不明 (-1) も含め、ローカルサイズと一致しなければ失敗扱いとする。
        if remote_size < 0:
            return UploadResult(
                False,
                location,
                False,
                f"{self.storage_type} upload finished but remote size could not be verified",
            )
        verified = remote_size == local_size
        if not verified:
            return UploadResult(
                False,
                location,
                False,
                f"{self.storage_type} upload size mismatch (local={local_size}, remote={remote_size})",
            )
        prefix = f"{self.storage_type}://{self.credentials.get('host', '')}"
        remote_id = location[len(prefix) :] if location.startswith(prefix) else location
        return UploadResult(True, location, True, "remote-size-check", file_id=remote_id)

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Delete an archive file over FTP/FTPS.
        JA: FTP/FTPS 経由でリモート上のアーカイブファイルを削除する。
        """
        raw = (file_id_or_path or "").strip()
        for scheme in ("ftp://", "ftps://"):
            if raw.startswith(scheme):
                rest = raw[len(scheme) :]
                raw = "/" + rest.split("/", 1)[1] if "/" in rest else ""
                break
        if not raw and remote_filename:
            raw = _join_ftp(self.remote_path or "", os.path.basename(remote_filename))
        if not raw:
            return False
        try:
            _ensure_safe_ftp_arg(raw, "delete_path")
        except ValueError:
            return False

        def _delete() -> bool:
            try:
                with self.connect() as client:
                    client.delete(raw)
                return True
            except Exception:  # noqa: BLE001
                return False

        return await asyncio.to_thread(_delete)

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

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        local_size = os.path.getsize(file_path)
        conn = await self._connect()
        #         #   remote_path が絶対パス ("/srv/backups") で指定された場合は、
        #   asyncssh.SFTPClient の CWD (デフォルトはユーザー home) を起点とする
        #   相対パスとして解釈させると意図したディレクトリに保存されない。
        #   ここでは絶対パスの場合 leading "/" を保ったまま mkdir / put する。
        raw_remote = self.remote_path or ""
        is_absolute = raw_remote.startswith("/")
        remote_dir_clean = raw_remote.strip("/")
        try:
            async with conn:
                sftp = await conn.start_sftp_client()
                if remote_dir_clean:
                    current = "/" if is_absolute else ""
                    for part in filter(None, remote_dir_clean.split("/")):
                        current = f"{current.rstrip('/')}/{part}" if current else part
                        try:
                            await sftp.mkdir(current)
                        except Exception:  # noqa: BLE001
                            pass
                base_dir = ("/" + remote_dir_clean) if is_absolute else remote_dir_clean
                if base_dir:
                    remote_file = f"{base_dir.rstrip('/')}/{os.path.basename(file_path)}"
                else:
                    remote_file = os.path.basename(file_path)
                await sftp.put(file_path, remote_file)
                # post-upload に存在確認 + サイズ確認。
                attr = await sftp.stat(remote_file)
                size = int(attr.size or 0)
        except Exception as exc:  # noqa: BLE001
            return UploadResult(False, "", False, f"sftp upload error: {exc}")
        verified = size == local_size
        if not verified:
            return UploadResult(
                False,
                f"sftp://{self.credentials['host']}{remote_file if remote_file.startswith('/') else '/' + remote_file}",
                False,
                f"sftp upload size mismatch (local={local_size}, remote={size})",
            )
        return UploadResult(
            True,
            f"sftp://{self.credentials['host']}{remote_file if remote_file.startswith('/') else '/' + remote_file}",
            True,
            "remote-size-check",
            file_id=remote_file,
        )

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Remove an uploaded archive file over SFTP.
        JA: SFTP 経由でアップロード済みアーカイブファイルを削除する。
        """
        raw = (file_id_or_path or "").strip()
        if raw.startswith("sftp://"):
            rest = raw[len("sftp://") :]
            raw = "/" + rest.split("/", 1)[1] if "/" in rest else ""
        if not raw and remote_filename:
            name = os.path.basename(remote_filename)
            raw = _join_posix(self.remote_path or "", name) if self.remote_path else name
        if not raw or "\x00" in raw or ".." in raw.split("/"):
            return False
        try:
            conn = await self._connect()
            async with conn:
                sftp = await conn.start_sftp_client()
                await sftp.remove(raw)
            return True
        except Exception:  # noqa: BLE001
            return False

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

    def write_remote(self, file_path: str) -> tuple[str, int]:
        """
        EN: Upload archive to SMB share and return `(remote_path, actual_bytes_written)`.
        JA: SMB 共有へアーカイブを書き込み、`(remote_path, 実書き込みサイズ)` を返す。

        Propagates non-already-exists directory creation failures, manually counts
        streamed bytes, and runs post-upload remote stat size verification.
        """
        import smbclient

        self._register()
        remote = self._smb_path(os.path.basename(file_path))
        parent = "\\".join(remote.split("\\")[:-1])

        # 親ディレクトリを安全に作成。既存なら OK。
        try:
            smbclient.makedirs(parent, exist_ok=True)
        except FileExistsError:
            pass
        except Exception as exc:  # noqa: BLE001
            # ENOENT 系・権限不足はそのまま例外として伝搬させ、上位で
            # `success=False` 扱いにさせる。
            raise RuntimeError(f"smb makedirs failed for {parent}: {exc}") from exc

        bytes_written = 0
        with open(file_path, "rb") as src, smbclient.open_file(remote, mode="wb") as dst:
            while True:
                chunk = src.read(8 * 1024 * 1024)
                if not chunk:
                    break
                dst.write(chunk)
                bytes_written += len(chunk)

        # 書き込み直後に必ずサーバーから stat を取って実体確認。
        try:
            st = smbclient.stat(remote)
            stat_size = int(st.st_size)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"smb upload finished but remote stat failed for {remote}: {exc}") from exc

        # ローカルから読み出したバイト数 vs リモート上のサイズ vs ローカルファイルサイズ
        # の三者一致を確認 (silent 0-byte 書き込みを検出)。
        local_size = os.path.getsize(file_path)
        if not (bytes_written == local_size == stat_size):
            raise RuntimeError(
                f"smb upload size mismatch: local={local_size}, written={bytes_written}, remote={stat_size}"
            )
        return remote, stat_size

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        local_size = os.path.getsize(file_path)
        try:
            remote, remote_size = await asyncio.to_thread(self.write_remote, file_path)
        except Exception as exc:  # noqa: BLE001
            return UploadResult(False, "", False, f"smb upload error: {exc}")
        verified = remote_size == local_size
        if not verified:
            return UploadResult(
                False,
                remote,
                False,
                f"smb upload size mismatch (local={local_size}, remote={remote_size})",
            )
        return UploadResult(True, remote, True, "remote-size-check", file_id=remote)

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Remove an uploaded archive file from SMB/CIFS share.
        JA: SMB/CIFS 共有上からアップロード済みアーカイブファイルを削除する。
        """
        raw = (file_id_or_path or "").strip()
        if not raw and remote_filename:
            raw = self._smb_path(os.path.basename(remote_filename))
        elif raw and not raw.startswith("\\\\"):
            raw = self._smb_path(raw)
        elif raw and raw.startswith("\\\\"):
            raw = self._validate_unc_within_share(raw)
        if not raw:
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
