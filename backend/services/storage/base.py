# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Common base class and data structures for external and local storage adapters.
JA: 外部およびローカル保存先ストレージアダプタの共通基底クラスと共通データ構造。
"""

from __future__ import annotations

import asyncio
import json
import os
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from typing import Any

import httpx
from core.logging import get_logger

from services.path_safety import UnsafePathError
from services.storage.streams import (
    BLOCK_BYTES,
    ByteSink,
    Journal,
    RangeReader,
    RemoteWriter,
    RenameUnsupportedError,
    StoredFile,
    pump,
)

logger = get_logger("tasks.backup")

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class UploadResult:
    success: bool
    location: str
    verified: bool
    detail: str
    file_id: str = ""
    # EN: False when trying again cannot help, such as after a rejected login.
    # JA: ログインの拒否など、やり直しても結果が変わらない場合は False にする。
    retryable: bool = True


@dataclass(frozen=True)
class RemoteRef:
    """
    EN: Identifies one stored archive. file_id is what the upload recorded; without it the filename is looked up in the
        configured folder.
    JA: 保存済みアーカイブ 1 件を示す。file_id は送信時に記録した値で、ない場合は設定中のフォルダから名前で探す。
    """

    file_id: str
    filename: str


@dataclass
class ConnectionTestResult:
    success: bool
    message: str
    latency_ms: int = 0
    auth_state: str = "authenticated"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RemoteEntry:
    """
    EN: Single file or directory entry for file manager UI display.
    JA: ファイルマネージャー風UIで表示するファイルまたはディレクトリエントリ。
    """

    name: str
    path: str
    is_dir: bool
    size: int = 0
    modified: float = 0.0
    display_path: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BrowseResult:
    current: str
    parent: str | None
    entries: list[RemoteEntry] = field(default_factory=list)
    # EN: Human-readable display path for folder-ID based storages (e.g. Google Drive).
    # JA: Google Drive等のフォルダIDベースの保存先でUIに表示する可読パス。
    current_display_path: str = ""
    parent_display_path: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "current": self.current,
            "parent": self.parent,
            "current_display_path": self.current_display_path,
            "parent_display_path": self.parent_display_path,
            "entries": [entry.to_dict() for entry in self.entries],
        }


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Base adapter
# ---------------------------------------------------------------------------


@contextmanager
def http_errors_as_os_errors(storage_type: str) -> Iterator[None]:
    """
    EN: Report a failed HTTP connection the same way as any other lost connection.
    JA: HTTP の接続エラーを、ほかの接続の切断と同じ種類の例外として扱う。
    """
    try:
        yield
    except httpx.HTTPError as exc:
        raise OSError(f"{storage_type}: {exc or type(exc).__name__}") from exc


class BaseStorageAdapter(ABC):
    storage_type: str = "base"
    required_credentials: tuple[str, ...] = ()
    # EN: Whether a file of unknown size can be written, and whether parts of a file can be read.
    # JA: サイズが未確定のファイルを書き込めるか、およびファイルの一部だけを読み取れるか。
    direct_write: bool = False
    range_read: bool = False
    # EN: Whether a small file with the checksums is stored next to each archive.
    # JA: アーカイブの隣に、チェックサムを書いた小さなファイルも保存するか。
    keeps_checksum_file: bool = False

    def __init__(self, target: dict[str, Any]):
        self.target = target
        # EN: Called with the bytes sent so far; an exception raised here stops the transfer.
        # JA: 送信済みのバイト数を受け取る。ここで例外を送出すると転送が止まる。
        self.on_progress: Callable[[int], None] | None = None
        # EN: Reference of an unfinished upload that still exists at the destination.
        # JA: 保存先にまだ残っている、書きかけのファイルの情報。
        self.leftover: dict[str, Any] | None = None
        # EN: Size of the file that store() wrote last.
        # JA: store() が最後に書き込んだファイルのサイズ。
        self.last_sent = 0
        # EN: Prefer decrypted credentials dictionary if present, falling back to credentials_json parsing.
        # JA: 復号済み辞書が存在する場合は最優先で採用し、未設定時はcredentials_jsonをパースする。
        creds_field = target.get("credentials")
        if isinstance(creds_field, dict) and creds_field:
            self.credentials = dict(creds_field)
        else:
            raw = target.get("credentials_json") or creds_field or "{}"
            if isinstance(raw, dict):
                self.credentials = dict(raw)
            elif isinstance(raw, str):
                if raw.startswith("enc:v1:"):
                    try:
                        from services.storage_service import _decrypt_credentials  # local import

                        self.credentials = _decrypt_credentials(raw) or {}
                    except Exception:  # noqa: BLE001
                        self.credentials = {}
                else:
                    try:
                        self.credentials = json.loads(raw) if raw else {}
                    except (TypeError, json.JSONDecodeError):
                        self.credentials = {}
            else:
                self.credentials = {}
        self.remote_path = str(target.get("remote_path") or "")

    # -- Required capabilities ------------------------------------------------
    @abstractmethod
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
        """
        EN: Start writing a file into the configured folder. Blocks, so call it from a worker thread. With temporary
            the data goes to a hidden name first and is renamed by commit().
        JA: 設定中のフォルダへの書き込みを始める。処理をブロックするため、ワーカースレッドから呼ぶ。temporary を指定すると
            隠しファイルへ書き、commit() で名前を変える。
        """

    def open_reader(self, ref: RemoteRef, loop: asyncio.AbstractEventLoop) -> RangeReader:
        """
        EN: Open a stored file for random access. Blocks, so call it from a worker thread.
        JA: 保存済みファイルを、任意の位置から読めるように開く。処理をブロックするため、ワーカースレッドから呼ぶ。
        """
        raise NotImplementedError(f"{self.storage_type} cannot read parts of a file")

    def fetch(self, ref: RemoteRef, sink: ByteSink, loop: asyncio.AbstractEventLoop) -> None:
        """
        EN: Blocking form of download(), for use inside a worker thread.
        JA: download() の同期版。ワーカースレッドの中で使う。
        """
        with self.open_reader(ref, loop) as reader:
            pump(reader, sink)

    async def download(self, ref: RemoteRef, sink: ByteSink) -> None:
        """
        EN: Pass the whole file to sink from a worker thread. An exception raised by sink stops the transfer.
        JA: ファイル全体をワーカースレッドから sink へ渡す。sink が例外を送出すると転送を止める。
        """
        with http_errors_as_os_errors(self.storage_type):
            await asyncio.to_thread(self.fetch, ref, sink, asyncio.get_running_loop())

    async def discard_partial(self, entry: dict[str, Any]) -> bool:
        """
        EN: Remove what an interrupted upload left behind, using the entry its writer passed to the journal. Returns
            False when that could not be done.
        JA: 中断した送信が残したものを、書き込み時に記録した情報から取り除く。できなかった場合は False を返す。
        """
        return True

    async def free_bytes(self) -> int | None:
        """
        EN: Return the free space of the destination, or None when it is unknown.
        JA: 保存先の空き容量を返す。分からない場合は None を返す。
        """
        return None

    async def upload_file(self, file_path: str, md5: str, sha256: str, *, journal: Journal | None = None) -> UploadResult:
        """
        EN: Upload a local file and confirm its size, and its content where the service reports a checksum.
        JA: ローカルのファイルを送信し、サイズを確認する。サービスがチェックサムを返す場合は内容も照合する。
        """
        local_size = os.path.getsize(file_path)

        def _send(writer: RemoteWriter) -> None:
            with open(file_path, "rb") as source:
                while chunk := source.read(BLOCK_BYTES):
                    writer.write(chunk)
                    if self.on_progress is not None:
                        self.on_progress(writer.size)

        try:
            stored = await self.store(
                os.path.basename(file_path),
                _send,
                journal=journal,
                total_size=local_size,
                size_hint=local_size,
                checksums=lambda: {"md5": md5, "sha256": sha256},
            )
        except OSError as exc:
            detail = f"{self.storage_type} upload error: {exc}"
            return UploadResult(False, "", False, detail, retryable=not isinstance(exc, PermissionError))
        except UnsafePathError:
            raise
        except ValueError as exc:
            return UploadResult(False, "", False, str(exc), retryable=False)
        result = self.result_of(stored, local_size)
        if result.success and self.keeps_checksum_file:
            await self.copy_checksum_manifest(os.path.basename(file_path), md5, sha256)
        return result

    async def store(
        self,
        name: str,
        produce: Callable[[RemoteWriter], None],
        *,
        journal: Journal | None = None,
        total_size: int | None = None,
        size_hint: int = 0,
        checksums: Callable[[], dict[str, str]] = dict,
        temporary: bool = True,
        repeatable: bool = True,
    ) -> StoredFile:
        """
        EN: Write one file whose content produce() supplies from a worker thread. On any failure the unfinished file is
            removed; if that fails too, self.leftover keeps the entry needed to try again later. Unless repeatable is
            False, produce() may run a second time for a server that cannot rename files.
        JA: produce() がワーカースレッドで渡す内容から、ファイルを 1 つ書き込む。失敗した場合は書きかけを取り除き、それにも
            失敗したときは、後でやり直すための情報を self.leftover に残す。名前を変更できないサーバーでは produce() を
            もう一度実行する。repeatable が False の場合は実行せず、例外を送出する。
        """
        loop = asyncio.get_running_loop()

        def _record(entry: dict[str, Any]) -> None:
            self.leftover = entry
            if journal is not None:
                journal(entry)

        def _write(temporary: bool) -> StoredFile:
            writer = self.open_writer(
                name, journal=_record, loop=loop, total_size=total_size, size_hint=size_hint, temporary=temporary,
                checksums=checksums(),
            )
            try:
                produce(writer)
                self.last_sent = writer.size
                return writer.commit(**checksums())
            except BaseException:
                writer.abort()
                raise

        while True:
            try:
                with http_errors_as_os_errors(self.storage_type):
                    stored = await asyncio.to_thread(_write, temporary)
            except BaseException as exc:
                if self.leftover is not None and await asyncio.shield(self.discard_partial(self.leftover)):
                    self.leftover = None
                if temporary and repeatable and isinstance(exc, RenameUnsupportedError):
                    # EN: The server refuses to rename, so send the file again straight to its final name.
                    # JA: サーバーが名前の変更を受け付けないため、最終的な名前で直接送り直す。
                    temporary = False
                    continue
                raise
            self.leftover = None
            return stored

    def result_of(self, stored: StoredFile, sent_bytes: int) -> UploadResult:
        """
        EN: Judge a finished upload: a different size is a failure, an unknown size is a success that is not verified.
        JA: 送信結果を判定する。サイズが違えば失敗とし、サイズが分からない場合は「未確認の成功」とする。
        """
        if stored.remote_size is None:
            return UploadResult(True, stored.location, False, "remote-size-unknown", file_id=stored.file_id)
        if stored.remote_size != sent_bytes:
            detail = f"{self.storage_type} upload size mismatch (local={sent_bytes}, remote={stored.remote_size})"
            return UploadResult(False, stored.location, False, detail, file_id=stored.file_id)
        detail = "remote-content-check" if stored.content_checked else "remote-size-check"
        return UploadResult(True, stored.location, True, detail, file_id=stored.file_id)

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Delete an uploaded archive file from the remote destination when supported.
        JA: 対応する保存先ストレージからアップロード済みのアーカイブファイルを削除する。
        """
        return False

    async def list_directory(self, path: str | None = None) -> BrowseResult:
        """
        EN: Return directory entries for target path, raising NotImplementedError if unsupported.
        JA: 指定パスのディレクトリエントリ一覧を返し、未対応アダプタではNotImplementedErrorを送出する。
        """
        raise NotImplementedError("list_directory is not implemented for this storage type")

    async def test_connection(self) -> ConnectionTestResult:
        """
        EN: Test basic connectivity, defaulting to attempting directory listing.
        JA: 基本的な疎通確認を実行し、既定実装ではディレクトリ一覧の取得を試行する。
        """
        import time

        start = time.monotonic()
        try:
            await self.list_directory(self.remote_path or None)
            latency = int((time.monotonic() - start) * 1000)
            return ConnectionTestResult(True, "connection ok", latency, "authenticated")
        except NotImplementedError as exc:
            return ConnectionTestResult(False, str(exc), 0, "error")
        except Exception as exc:  # noqa: BLE001
            latency = int((time.monotonic() - start) * 1000)
            return ConnectionTestResult(False, str(exc), latency, "error")

    # -- Optional OAuth hooks -------------------------------------------------
    async def refresh_auth(self) -> dict[str, Any]:
        """
        EN: Refresh OAuth access token, returning empty dict for non-OAuth adapters.
        JA: OAuthアクセストークンを更新し、OAuthを使用しないアダプタでは空の辞書を返す。
        """
        return {}

    def validate_config(self) -> ValidationResult:
        errors: list[str] = []
        for key in self.required_credentials:
            if not self.credentials.get(key):
                errors.append(f"missing credential: {key}")
        return ValidationResult(ok=not errors, errors=errors)

    # -- Helpers --------------------------------------------------------------
    async def copy_checksum_manifest(self, file_name: str, md5: str, sha256: str) -> None:
        payload = json.dumps({"file": file_name, "md5": md5, "sha256": sha256}, ensure_ascii=False).encode()
        try:
            await self.put_small_file(checksum_file_name(file_name), payload)
        except Exception as exc:  # noqa: BLE001
            # EN: The archive itself is safe, so a missing checksum file is only worth a log entry.
            # JA: アーカイブ自体は保存できているため、チェックサムのファイルがないことは記録だけに留める。
            logger.info("%s: checksum file was not stored: %s", self.storage_type, str(exc))

    async def put_small_file(self, name: str, content: bytes) -> None:
        raise NotImplementedError


def checksum_file_name(archive_name: str) -> str:
    return f"{archive_name}.checksums.json"


__all__ = [
    "BaseStorageAdapter",
    "RemoteRef",
    "UploadResult",
    "ConnectionTestResult",
    "RemoteEntry",
    "BrowseResult",
    "ValidationResult",
    "checksum_file_name",
]
