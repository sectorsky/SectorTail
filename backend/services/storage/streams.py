# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Streaming primitives shared by the storage adapters: writers that publish a file only once it is complete, and
    readers that fetch just the requested part. All of them block, so they belong in a worker thread.
JA: ストレージアダプタが共有するストリーム部品。完成するまでファイルを公開しない書き込みと、必要な部分だけを取得する
    読み取りを提供する。いずれも処理をブロックするため、ワーカースレッドで使う。
"""

from __future__ import annotations

import io
import os
import uuid
from abc import ABC, abstractmethod
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

BLOCK_BYTES = 1024 * 1024

# EN: A network operation that makes no progress for this long is given up.
# JA: この時間まったく進まない通信は打ち切る。
IDLE_TIMEOUT_SECONDS = 120.0

PARTIAL_SUFFIX = ".partial"

# EN: Receives the reference of an unfinished remote file, so that it can still be removed after a crash.
# JA: 書きかけの遠隔ファイルを示す情報を受け取る。異常終了した後でも削除できるようにするためのもの。
Journal = Callable[[dict[str, Any]], None]
ByteSink = Callable[[bytes], None]


class RenameUnsupportedError(RuntimeError):
    """
    EN: The destination cannot rename files, so a file cannot be written under a temporary name first.
    JA: 保存先がファイル名の変更に対応せず、仮の名前で書いてから公開する方法を使えない。
    """


@dataclass
class StoredFile:
    """
    EN: A finished remote file. remote_size is None when the destination cannot report it.
    JA: 書き込みを終えた遠隔ファイル。保存先がサイズを返せない場合、remote_size は None になる。
    """

    file_id: str
    location: str
    remote_size: int | None
    content_checked: bool = False


def partial_name(name: str) -> str:
    """
    EN: Return a unique temporary name that cannot be mistaken for a finished archive.
    JA: 完成したアーカイブと見間違えない、一意な仮の名前を返す。
    """
    return f".{name}.{uuid.uuid4().hex[:8]}{PARTIAL_SUFFIX}"


class RemoteWriter(ABC):
    """
    EN: Sequential writer. Nothing appears under the final name before commit(), and abort() removes what was sent.
    JA: 先頭から順に書き込む。commit() までは最終的な名前のファイルを作らず、abort() で送信済みの分を取り除く。
    """

    def __init__(self) -> None:
        self.size = 0

    def write(self, data: bytes) -> int:
        if data:
            self._send(bytes(data))
            self.size += len(data)
        return len(data)

    @abstractmethod
    def _send(self, data: bytes) -> None: ...

    @abstractmethod
    def commit(self, *, md5: str = "", sha256: str = "") -> StoredFile: ...

    @abstractmethod
    def abort(self) -> None: ...


class RangeReader(io.RawIOBase):
    """
    EN: Read-only file object backed by ranged requests. Reading on doubles the request size, while a jump, such as to
        the list of files at the end of a ZIP, fetches only a little.
    JA: 範囲指定の取得を使う、読み取り専用のファイルオブジェクト。続けて読む間は取得量を倍に増やし、ZIP の末尾にある
        一覧などへ移動したときは少しだけ取得する。
    """

    _MIN_FETCH = 256 * 1024
    _MAX_FETCH = 8 * 1024 * 1024
    _CACHED_BLOCKS = 4

    def __init__(self, size: int):
        super().__init__()
        self._size = int(size)
        self._pos = 0
        self._blocks: OrderedDict[int, bytes] = OrderedDict()
        self._next_offset = -1
        self._fetch_size = self._MIN_FETCH

    @abstractmethod
    def _fetch(self, offset: int, length: int) -> bytes: ...

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def seek(self, offset: int, whence: int = os.SEEK_SET) -> int:
        base = {os.SEEK_SET: 0, os.SEEK_CUR: self._pos, os.SEEK_END: self._size}[whence]
        self._pos = max(0, base + offset)
        return self._pos

    def _block_at(self, pos: int) -> tuple[int, bytes]:
        for start, data in reversed(self._blocks.items()):
            if start <= pos < start + len(data):
                self._blocks.move_to_end(start)
                return start, data
        self._fetch_size = min(self._MAX_FETCH, self._fetch_size * 2) if pos == self._next_offset else self._MIN_FETCH
        wanted = min(self._fetch_size, self._size - pos)
        data = self._fetch(pos, wanted)
        if len(data) != wanted:
            raise OSError(f"remote read returned {len(data)} of {wanted} bytes at {pos}")
        self._blocks[pos] = data
        while len(self._blocks) > self._CACHED_BLOCKS:
            self._blocks.popitem(last=False)
        self._next_offset = pos + len(data)
        return pos, data

    def readinto(self, buffer: Any) -> int:
        view = memoryview(buffer).cast("B")
        if self._pos >= self._size or not len(view):
            return 0
        start, data = self._block_at(self._pos)
        part = data[self._pos - start : self._pos - start + len(view)]
        view[: len(part)] = part
        self._pos += len(part)
        return len(part)


class FileRangeReader(RangeReader):
    """
    EN: Range reader over a seekable file object, such as an opened SMB file.
    JA: SMB で開いたファイルなど、シークできるファイルオブジェクトを使う範囲読み取り。
    """

    def __init__(self, handle: Any, size: int):
        super().__init__(size)
        self._handle = handle

    def _fetch(self, offset: int, length: int) -> bytes:
        self._handle.seek(offset)
        parts: list[bytes] = []
        while length > 0:
            chunk = self._handle.read(length)
            if not chunk:
                break
            parts.append(chunk)
            length -= len(chunk)
        return b"".join(parts)

    def close(self) -> None:
        if not self.closed:
            self._handle.close()
        super().close()


def pump(handle: Any, sink: ByteSink, block: int = BLOCK_BYTES) -> int:
    """
    EN: Pass a readable file object to sink block by block and return the number of bytes.
    JA: 読み取り可能なファイルオブジェクトを一定量ずつ sink へ渡し、合計バイト数を返す。
    """
    total = 0
    while chunk := handle.read(block):
        sink(chunk)
        total += len(chunk)
    return total


__all__ = [
    "BLOCK_BYTES",
    "ByteSink",
    "FileRangeReader",
    "IDLE_TIMEOUT_SECONDS",
    "Journal",
    "PARTIAL_SUFFIX",
    "RangeReader",
    "RemoteWriter",
    "RenameUnsupportedError",
    "StoredFile",
    "partial_name",
    "pump",
]
