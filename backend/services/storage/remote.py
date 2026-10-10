"""
ファイル転送プロトコル系アダプタ (FTP / FTPS / SFTP / SMB/CIFS)。

- ディレクトリ列挙（ファイルマネージャー風 UI 用）
- アップロード
- 接続確認
- SFTP の秘密鍵認証 / passphrase / Host Key 検証
- FTPS の Explicit / Implicit / TLS 証明書検証

修正 (不具合 ⑥):
  各アダプタで「接続確認は成功するが実保存が完了しない」ケースを潰すため、
  upload_file 内で必ず以下の post-upload 検証を行う。
    1. リモートサイズ取得 (stat / size)
    2. ローカルサイズと一致確認
    3. 不一致の場合は `UploadResult(success=False, ...)` を返す
       (旧実装: success=True, verified=False を返していたため、上位は
        「成功扱い」で通知してしまっていた → 不具合 ⑥ の根本原因)
  特に SMB は smbclient.register_session のセッション再利用や、書き込み権限が
  無いシェアでも listdir は通るケースを想定する。

追加修正 (SMB/CIFS 実保存バグ):
  ブラウザ UI ( DestinationBrowserModal ) で SMB のフォルダを選択すると、
  `entries[].path` には UNC 形式の絶対パス (例: \\\\server\\share\\sub) が入って返り、
  そのまま `target.remote_path` に保存されてしまっていた。
  従来の `_smb_path()` は `remote_path.strip("\\")` した結果を素朴に
  `\\\\server\\share` の後ろに連結していたため、保存時のパスが
  `\\\\server\\share\\server\\share\\sub\\file.zip` のように
  サーバー名/シェア名が二重連結された無効 UNC になり、makedirs/open_file が
  失敗していた (= 接続テストは通っても実保存だけ失敗する症状の本体)。
  → `_smb_path()` 側で remote_path に含まれる先頭の `\\\\server\\share` を
     除去し、share 配下の相対パスのみに正規化する。

  さらに、FTP / SFTP でも同様の症状を予防するため、
  remote_path が絶対パス (先頭 `/`) で来た場合に `client.cwd("/")`
  → 部分 cwd を行うようにし、ログイン時 cwd を起点とする相対走査の
  暗黙仮定をやめる。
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
        """ファイルを送信し、(URI, リモートサイズ) を返す。

        修正 (不具合 ⑥):
          リモートサイズ取得は post-upload 検証用に必須。
          取得失敗時は明示的に例外を投げ、呼び出し元で `success=False` 扱いにさせる。

        追加修正 (実保存バグ):
          remote_path が `/srv/backups` のように先頭 `/` の絶対パスで
          指定された場合、従来は `.strip("/")` してから 1 階層ずつ cwd していたため、
          ログイン時 cwd を起点とする相対パスで解釈されてしまい、
          ユーザー想定と異なる場所に保存されたり、書き込み失敗を起こしていた。
          → 先頭が `/` なら一度 `cwd("/")` してから階層を辿る。
        """
        raw_remote = self.remote_path or ""
        is_absolute = raw_remote.startswith("/")
        remote_dir = raw_remote.strip("/")
        with self.connect() as client, open(file_path, "rb") as fh:
            if is_absolute:
                # 絶対パス指定なら一度 root に降りてから階層を辿る
                try:
                    client.cwd("/")
                except Exception:  # noqa: BLE001
                    pass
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
        # 修正 (不具合 ⑥):
        #   サイズ不明 (-1) も含め、ローカルサイズと一致しなければ失敗扱い。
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
        return UploadResult(True, location, True, "remote-size-check")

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

        client_keys: list[Any] = []
        pk = self.credentials.get("private_key")
        if pk:
            try:
                client_keys.append(
                    asyncssh.import_private_key(pk, passphrase=self.credentials.get("passphrase") or None)
                )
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
        local_size = os.path.getsize(file_path)
        conn = await self._connect()
        # 追加修正 (実保存バグ予防):
        #   remote_path が絶対パス ("/srv/backups") で指定された場合は、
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
                # 修正 (不具合 ⑥): post-upload に存在確認 + サイズ確認。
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
        )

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
        """SMB セッションを (再)登録する。

        修正 (不具合 ⑥):
          smbprotocol の register_session は同一サーバーへの session を
          プロセス内でキャッシュする。test_connection の直後に異なる
          credentials で upload_file を呼ばれるとキャッシュが残ったままになり、
          意図しない (古い) 接続で書き込みが行われたり、無権限で silently
          失敗するケースがあった。
          本実装では `connection_cache=None` を毎回付与する強引な手は使わず、
          確実に毎回 `register_session` を呼ぶことで認証情報を上書きする。
        """
        import smbclient

        smbclient.register_session(
            self.credentials["server"],
            username=self.credentials.get("username"),
            password=self.credentials.get("password"),
            port=int(self.credentials.get("port", 445)),
        )

    def _smb_path(self, sub_path: str = "") -> str:
        """`\\\\<server>\\<share>\\<rel...>` 形式の UNC パスを安全に組み立てる。

        追加修正 (SMB/CIFS 実保存バグ):
          UI のフォルダブラウザは `entries[].path` に UNC 絶対パス
          (例: `\\\\server\\share\\sub`) を返してくる。
          ユーザーがそれを「このフォルダを使う」で確定すると、
          `target.remote_path` に UNC がそのまま保存される。
          旧実装はこの UNC を strip("\\") するだけだったため、
          結果として `\\\\<server>\\<share>\\<server>\\<share>\\<sub>\\<file>`
          のようにサーバー名 / シェア名が二重連結された不正パスが生成され、
          `smbclient.makedirs` / `smbclient.open_file` がエラーになって
          実保存が失敗していた。 (接続確認は remote_path が空の状態で行われると
          通ってしまうため、テストは成功・実保存は失敗、という現象だった。)

          本修正では、remote_path 先頭の `\\\\<server>\\<share>` を取り除き、
          share 配下の相対パスだけに正規化してから合成する。
          異なる server/share の UNC が紛れ込んだ場合 (例: 設定保存後に
          server/share を変更した) も、share より上位の部分は安全に捨てる。
        """
        share = self.credentials["share"]
        server = self.credentials["server"]
        raw_remote = (self.remote_path or "").replace("/", "\\")

        # 1) 自分自身の UNC プレフィックスは取り除く (大小文字無視)
        unc_self = f"\\\\{server}\\{share}".lower()
        if raw_remote.lower().startswith(unc_self):
            raw_remote = raw_remote[len(unc_self) :]
        elif raw_remote.startswith("\\\\"):
            # 2) 別 server/share の UNC が混入していた場合は、share 部分まで切り捨てる。
            #    (古い設定や他環境からのコピーに対する安全網)
            tail = raw_remote.lstrip("\\")
            seg = tail.split("\\", 2)
            raw_remote = ("\\" + seg[2]) if len(seg) >= 3 else ""

        base_prefix = raw_remote.strip("\\")
        sub = (sub_path or "").replace("/", "\\").strip("\\")
        parts = [part for part in [base_prefix, sub] if part]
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

    def write_remote(self, file_path: str) -> tuple[str, int]:
        """SMB へ書き込み、`(remote_path, 実書き込みサイズ)` を返す。

        修正 (不具合 ⑥):
          - 親ディレクトリ作成失敗を `silently pass` していたが、
            ENOENT/PermissionError 等は致命的なので例外を再送する。
            (ただし「既に存在する」エラーは無視する)。
          - 書き込み完了後に必ず stat でサイズ確認 (post-upload verification)。
          - 書き込み中に socket 切断などが起きると smbclient は
            "wrote 0 bytes" 状態でも例外を投げない場合があるため、
            手動で `bytes_written` をカウントしてサイズ照合を二重チェック。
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

        # 修正 (不具合 ⑥): 書き込み直後に必ずサーバーから stat を取って実体確認。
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
        return UploadResult(True, remote, True, "remote-size-check")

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
