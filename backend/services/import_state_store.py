# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Per-session store of the file list and received bytes of a folder import, kept beside the received files.
JA: フォルダ取り込みのファイル一覧と受信済みバイト数を、受信したファイルの隣にセッション単位で保持するストア。

EN: The list can hold hundreds of thousands of rows. Keeping it out of the main database means that receiving one
    batch touches only the rows of that batch, and polling the progress never reads the list. All methods block on
    disk access, so call them from a worker thread.
JA: 一覧は数十万行になりうる。主データベースの外に置くことで、1 回の受信ではその分の行だけを更新し、進捗の
    取得では一覧を読まずに済む。どのメソッドもディスク処理で待つため、ワーカースレッドから呼び出す。
"""

from __future__ import annotations

import errno
import logging
import os
import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

from core.platform_utils import is_windows

from services.import_engine.safety import sanitize_windows_name

logger = logging.getLogger(__name__)

STATE_FILE_NAME = "state.db"
PAYLOAD_DIR_NAME = "payload"
ARCHIVE_FILE_NAME = "archive.bin"

_PENDING = 0
_DONE = 1
_SKIPPED = 2

_SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    target TEXT NOT NULL,
    target_key TEXT NOT NULL UNIQUE,
    size INTEGER NOT NULL,
    mtime REAL NOT NULL,
    received INTEGER NOT NULL DEFAULT 0,
    state INTEGER NOT NULL DEFAULT 0,
    scan TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    scan TEXT NOT NULL DEFAULT '',
    listed INTEGER NOT NULL DEFAULT 0,
    total_files INTEGER NOT NULL DEFAULT 0,
    total_bytes INTEGER NOT NULL DEFAULT 0,
    received_files INTEGER NOT NULL DEFAULT 0,
    received_bytes INTEGER NOT NULL DEFAULT 0,
    skipped_files INTEGER NOT NULL DEFAULT 0
);
INSERT OR IGNORE INTO meta (id) VALUES (1);
"""


class UnsafeListedPath(ValueError):
    """
    EN: A listed path is empty or would leave the folder being received.
    JA: 一覧のパスが空、または受信先フォルダの外に出る。
    """


class UnknownFile(ValueError):
    """
    EN: The request refers to a file that is not in the list.
    JA: 一覧にないファイルが指定された。
    """


class SourceChanged(ValueError):
    """
    EN: The size or modification time differs from the list.
    JA: サイズまたは更新日時が一覧と異なる。
    """


class UnexpectedOffset(ValueError):
    """
    EN: A part starts after the bytes received so far.
    JA: 受信済みの位置より後ろから始まる部分が届いた。
    """

    def __init__(self, file_id: int, expected: int):
        super().__init__(f"file {file_id} expects offset {expected}")
        self.file_id = file_id
        self.expected = expected


class StorageFull(OSError):
    """
    EN: The volume ran out of space while a file was being written.
    JA: ファイルの書き込み中に保存先の空き容量がなくなった。
    """


@dataclass(frozen=True)
class ListedFile:
    path: str
    size: int
    mtime: float


@dataclass(frozen=True)
class BatchPart:
    file_id: int
    offset: int
    length: int


@dataclass(frozen=True)
class Summary:
    """
    EN: Totals of the list. Files that the user chose to leave out are not part of the totals.
    JA: 一覧の集計。利用者が除外したファイルは合計に含めない。
    """

    listed: bool
    total_files: int
    total_bytes: int
    received_files: int
    received_bytes: int
    skipped_files: int

    @property
    def complete(self) -> bool:
        return self.listed and self.total_files > 0 and self.received_files >= self.total_files


def normalize_listed_path(raw: str) -> str:
    """
    EN: Return the path with forward slashes, rejecting anything that could leave the destination folder.
    JA: パスをスラッシュ区切りに直し、受信先フォルダの外に出るものを拒否する。
    """
    parts = [part for part in raw.replace("\\", "/").split("/") if part not in ("", ".")]
    if not parts or "\x00" in raw or ".." in parts:
        raise UnsafeListedPath(raw)
    return "/".join(parts)


def _target_for(path: str) -> str:
    """
    EN: Return the path to write. Windows would otherwise open devices such as CON or hidden streams for "a:b".
    JA: 書き込み先のパスを返す。Windows では、CON などのデバイスや「a:b」の隠しストリームが開かれるのを防ぐ。
    """
    if not is_windows():
        return path
    return "/".join(sanitize_windows_name(part)[0] for part in path.split("/"))


def _target_key(target: str) -> str:
    """
    EN: Return the key under which two targets are the same file on this operating system.
    JA: この OS で同じファイルとみなされる書き込み先どうしが一致するキーを返す。
    """
    return target.casefold() if is_windows() else target


class ImportStateStore:
    """
    EN: File list, received bytes, and received files of one upload session. Received files go to the payload folder
        unless another one is given.
    JA: 1 つのアップロードセッションの、ファイル一覧・受信済みバイト数・受信ファイル。受信したファイルは、
        別の場所を指定しない限り payload フォルダに置く。
    """

    def __init__(self, staging: Path, payload: Path | None = None):
        self.staging = staging
        self.payload = payload or staging / PAYLOAD_DIR_NAME
        self._db_path = staging / STATE_FILE_NAME

    def exists(self) -> bool:
        return self._db_path.is_file()

    def create(self) -> None:
        self.payload.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self._db_path)) as conn:
            # EN: The write-ahead log is unavailable on network drives, where servers may be stored.
            # JA: サーバーの保存先になりうるネットワークドライブでは、WAL を使えない。
            conn.execute("PRAGMA journal_mode=TRUNCATE")
            conn.executescript(_SCHEMA)

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        # EN: Opening a missing database would silently create an empty one after the session was cancelled.
        # JA: 存在しない DB を開くと、キャンセル後のセッションに空の DB が作られてしまう。
        if not self.exists():
            raise FileNotFoundError(self._db_path)
        with closing(sqlite3.connect(self._db_path, timeout=30, isolation_level=None)) as conn:
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                # EN: SQLite has already rolled back by itself after errors such as a full disk.
                # JA: ディスク満杯などのエラーでは、SQLite がすでに自動でロールバックしている。
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            conn.execute("COMMIT")

    @staticmethod
    def _summary(conn: sqlite3.Connection) -> Summary:
        row = conn.execute(
            "SELECT listed, total_files, total_bytes, received_files, received_bytes, skipped_files FROM meta"
        ).fetchone()
        return Summary(bool(row[0]), *row[1:])

    @staticmethod
    def _recount(conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            UPDATE meta SET (total_files, total_bytes, received_files, received_bytes, skipped_files) = (
                SELECT COALESCE(SUM(state != 2), 0),
                       COALESCE(SUM(CASE WHEN state != 2 THEN size END), 0),
                       COALESCE(SUM(state = 1), 0),
                       COALESCE(SUM(CASE WHEN state != 2 THEN received END), 0),
                       COALESCE(SUM(state = 2), 0)
                FROM files
            )
            """
        )

    def summary(self) -> Summary:
        with self._transaction() as conn:
            return self._summary(conn)

    def register(
        self, scan: str, files: Sequence[ListedFile], dirs: Iterable[str], *, final: bool
    ) -> tuple[list[tuple[int, int]], Summary]:
        """
        EN: Add one page of the list and return the id and received bytes of each file, in the given order.
            An empty file always reports 0 bytes, so the sender has to include it again.
            A new scan id starts the list over: files that match the previous list keep what was received, and files
            missing from the finished list are removed.
        JA: 一覧の 1 ページを登録し、各ファイルの ID と受信済みバイト数を渡された順に返す。
            空のファイルは常に 0 バイトと返すため、送信側はもう一度含める必要がある。
            新しい scan を指定すると一覧を作り直す。前回と一致するファイルは受信済みの内容を引き継ぎ、完成した
            一覧にないファイルは削除する。
        """
        paths = [normalize_listed_path(item.path) for item in files]
        folders = [normalize_listed_path(item) for item in dirs]
        known: list[tuple[int, int]] = []
        with self._transaction() as conn:
            if conn.execute("SELECT scan FROM meta").fetchone()[0] != scan:
                # EN: Check before the first page is answered, because the answers tell the sender what to leave out.
                # JA: 送信側は応答を見て送る範囲を決めるため、最初のページに答える前に確認する。
                self._forget_damaged(conn)
                conn.execute("UPDATE meta SET scan = ?, listed = 0", (scan,))
            for path, item in zip(paths, files, strict=True):
                known.append(self._register_one(conn, scan, path, item))
            for folder in folders:
                self._destination(_target_for(folder)).mkdir(parents=True, exist_ok=True)
            if final:
                self._drop_unlisted(conn, scan)
                self._recount(conn)
                conn.execute("UPDATE meta SET listed = 1")
            return known, self._summary(conn)

    def _register_one(self, conn: sqlite3.Connection, scan: str, path: str, item: ListedFile) -> tuple[int, int]:
        row = conn.execute("SELECT id, size, mtime, received, state FROM files WHERE path = ?", (path,)).fetchone()
        if row is None:
            target = self._free_target(conn, _target_for(path))
            cursor = conn.execute(
                "INSERT INTO files (path, target, target_key, size, mtime, scan) VALUES (?, ?, ?, ?, ?, ?)",
                (path, target, _target_key(target), item.size, item.mtime, scan),
            )
            return int(cursor.lastrowid or 0), 0
        file_id, size, mtime, received, state = row
        if size != item.size or mtime != item.mtime or state == _SKIPPED:
            received, state = 0, _PENDING
        conn.execute(
            "UPDATE files SET size = ?, mtime = ?, received = ?, state = ?, scan = ? WHERE id = ?",
            (item.size, item.mtime, received, state, scan, file_id),
        )
        return file_id, received

    @staticmethod
    def _free_target(conn: sqlite3.Connection, target: str) -> str:
        """
        EN: Return a target not used by another listed file, adding " (2)" before the extension when needed.
        JA: 一覧の別ファイルと重ならない書き込み先を返す。必要なら拡張子の前に「 (2)」を付ける。
        """
        folder, slash, name = target.rpartition("/")
        stem, dot, suffix = name.rpartition(".")
        candidate, counter = target, 2
        while conn.execute("SELECT 1 FROM files WHERE target_key = ?", (_target_key(candidate),)).fetchone():
            renamed = f"{stem} ({counter}).{suffix}" if dot and stem else f"{name} ({counter})"
            candidate = f"{folder}{slash}{renamed}"
            counter += 1
        return candidate

    def _drop_unlisted(self, conn: sqlite3.Connection, scan: str) -> None:
        for (target,) in conn.execute("SELECT target FROM files WHERE scan != ?", (scan,)):
            self._destination(target).unlink(missing_ok=True)
        conn.execute("DELETE FROM files WHERE scan != ?", (scan,))

    def _forget_damaged(self, conn: sqlite3.Connection) -> None:
        """
        EN: Request files again when a power failure left less on disk than was recorded as received.
        JA: 停電などで、記録より少ない内容しかディスクに残っていないファイルを、受信し直す対象に戻す。
        """
        damaged = [
            (file_id,)
            for file_id, target, received in conn.execute(
                "SELECT id, target, received FROM files WHERE state = 1 OR received > 0"
            )
            if self._size_on_disk(target) < received
        ]
        conn.executemany("UPDATE files SET received = 0, state = 0 WHERE id = ?", damaged)
        if damaged:
            logger.warning("Import: %d received files were incomplete on disk and will be sent again", len(damaged))

    def _size_on_disk(self, target: str) -> int:
        try:
            return self._destination(target).stat().st_size
        except OSError:
            return -1

    def _destination(self, target: str) -> Path:
        return self.payload.joinpath(*target.split("/"))

    def write_batch(self, parts: Sequence[BatchPart], body: memoryview) -> tuple[Summary, dict[int, str]]:
        """
        EN: Write consecutive parts and record them once at the end. Sending the same part again is harmless.
            Returns the totals and the files that this system cannot store, with the reason.
        JA: 連続した部分を書き込み、最後に 1 回だけ記録する。同じ部分を再送しても結果は変わらない。
            集計と、この端末では保存できないファイルおよび理由を返す。
        """
        with self._transaction() as conn:
            rows = self._load_rows(conn, parts)
            failed: dict[int, str] = {}
            position = 0
            for part in parts:
                target, size, received, state = rows[part.file_id]
                data = body[position : position + part.length]
                position += part.length
                if state != _PENDING or part.file_id in failed:
                    continue
                end = max(received, part.offset + part.length)
                try:
                    self._write_part(target, part.offset, data, final_size=size if end >= size else None)
                except OSError as exc:
                    if exc.errno in (errno.ENOSPC, errno.EDQUOT):
                        raise StorageFull(exc.errno, "no space left") from exc
                    logger.warning("Import: could not store %s: %s", target, str(exc))
                    failed[part.file_id] = errno.errorcode.get(exc.errno or 0, "EIO")
                    continue
                done = end >= size
                rows[part.file_id] = (target, size, end, _DONE if done else _PENDING)
                conn.execute(
                    "UPDATE files SET received = ?, state = ? WHERE id = ?",
                    (end, _DONE if done else _PENDING, part.file_id),
                )
                conn.execute(
                    "UPDATE meta SET received_bytes = received_bytes + ?, received_files = received_files + ?",
                    (end - received, int(done)),
                )
            return self._summary(conn), failed

    @staticmethod
    def _load_rows(conn: sqlite3.Connection, parts: Sequence[BatchPart]) -> dict[int, tuple[str, int, int, int]]:
        """
        EN: Check every part before anything is written, so that a rejected batch leaves no trace.
        JA: 拒否したまとまりが何も残さないよう、書き込む前にすべての部分を検査する。
        """
        rows: dict[int, tuple[str, int, int, int]] = {}
        expected: dict[int, int] = {}
        for part in parts:
            if part.file_id not in rows:
                row = conn.execute(
                    "SELECT target, size, received, state FROM files WHERE id = ?", (part.file_id,)
                ).fetchone()
                if row is None:
                    raise UnknownFile(str(part.file_id))
                rows[part.file_id] = row
                expected[part.file_id] = row[2]
            if part.offset + part.length > rows[part.file_id][1]:
                raise SourceChanged(str(part.file_id))
            if part.offset > expected[part.file_id]:
                raise UnexpectedOffset(part.file_id, expected[part.file_id])
            expected[part.file_id] = max(expected[part.file_id], part.offset + part.length)
        return rows

    def _write_part(self, target: str, offset: int, data: memoryview, *, final_size: int | None) -> None:
        path = self._destination(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        # EN: Do not truncate on open. A repeated part must never shorten a file that is already complete.
        # JA: 開くときに切り詰めない。再送された部分が、受信済みのファイルを短くしてはならない。
        with os.fdopen(os.open(path, flags, 0o666), "r+b") as handle:
            handle.seek(offset)
            handle.write(data)
            if final_size is not None:
                handle.truncate(final_size)

    def write_whole(self, path: str, size: int, mtime: float, data: bytes) -> Summary:
        """
        EN: Store one complete file addressed by its path.
        JA: パスで指定された 1 ファイル全体を保存する。
        """
        with self._transaction() as conn:
            row = conn.execute("SELECT id, size, mtime FROM files WHERE path = ?", (path,)).fetchone()
        if row is None:
            raise UnknownFile(path)
        if row[1] != size or len(data) != size:
            raise SourceChanged("size_mismatch")
        if row[2] != mtime:
            raise SourceChanged("mtime_mismatch")
        summary, failed = self.write_batch([BatchPart(row[0], 0, size)], memoryview(data))
        if failed:
            raise OSError(getattr(errno, failed[row[0]], errno.EIO), "could not store the file")
        return summary

    def skip(self, file_ids: Sequence[int]) -> tuple[list[str], Summary]:
        """
        EN: Leave out files that were not received and return their paths. Received files are kept.
        JA: 受信できていないファイルを除外し、そのパスを返す。受信済みのファイルは残す。
        """
        skipped: list[str] = []
        with self._transaction() as conn:
            for file_id in file_ids:
                row = conn.execute("SELECT path, target FROM files WHERE id = ? AND state = 0", (file_id,)).fetchone()
                if row is None:
                    continue
                try:
                    self._destination(row[1]).unlink(missing_ok=True)
                except OSError:
                    logger.warning("Import: could not remove a partial file: %s", row[1], exc_info=True)
                conn.execute("UPDATE files SET state = 2, received = 0 WHERE id = ?", (file_id,))
                skipped.append(row[0])
            self._recount(conn)
            return skipped, self._summary(conn)

    def differing(self, parts: Sequence[BatchPart], body: memoryview, *, discard: bool) -> list[int]:
        """
        EN: Compare samples of the sender's files with what was received, and return the files that differ. A file of
            the same name, size, and date can still have other contents, and continuing it would damage it.
            With discard, the differing files are received from the start again.
        JA: 送信側のファイルの一部を受信済みの内容と比べ、異なるファイルを返す。名前・サイズ・日時が同じでも中身が
            違うことはあり、そのまま続きを受け取ると壊れたファイルになるため。
            discard を指定すると、異なるファイルは最初から受信し直す。
        """
        with self._transaction() as conn:
            rows = self._load_rows(conn, parts)
            differing: set[int] = set()
            position = 0
            for part in parts:
                sample = body[position : position + part.length]
                position += part.length
                try:
                    with open(self._destination(rows[part.file_id][0]), "rb") as handle:
                        handle.seek(part.offset)
                        same = handle.read(part.length) == sample
                except OSError:
                    same = False
                if not same:
                    differing.add(part.file_id)
            if discard and differing:
                conn.executemany(
                    "UPDATE files SET received = 0, state = 0 WHERE id = ?", [(file_id,) for file_id in differing]
                )
                self._recount(conn)
            return sorted(differing)

    def adopt_partial(self, path: str, received: int) -> None:
        """
        EN: Record how much of a listed file was received before this store existed.
        JA: このストアができる前に受信していた、一覧のファイルのバイト数を記録する。
        """
        with self._transaction() as conn:
            row = conn.execute("SELECT id, target, size FROM files WHERE path = ?", (path,)).fetchone()
            if row is not None:
                usable = min(received, row[2], max(0, self._size_on_disk(row[1])))
                conn.execute("UPDATE files SET received = ?, state = ? WHERE id = ?", (usable, usable >= row[2], row[0]))
            self._recount(conn)

    def adopt(self, paths: Iterable[str]) -> None:
        """
        EN: Mark files that are already in the payload folder as received, if their size matches the list.
        JA: すでに payload フォルダにあるファイルのうち、サイズが一覧と一致するものを受信済みにする。
        """
        with self._transaction() as conn:
            for path in paths:
                row = conn.execute("SELECT id, target, size FROM files WHERE path = ?", (path,)).fetchone()
                if row is not None and self._size_on_disk(row[1]) == row[2]:
                    conn.execute("UPDATE files SET received = size, state = 1 WHERE id = ?", (row[0],))
            self._recount(conn)

    def received_paths(self) -> list[str]:
        with self._transaction() as conn:
            return [row[0] for row in conn.execute("SELECT path FROM files WHERE state = 1 ORDER BY id")]

    def renamed(self, limit: int = 1000) -> list[dict[str, str]]:
        """
        EN: Return files stored under another name because Windows cannot use the original one.
        JA: 元の名前を Windows で使えないため、別の名前で保存したファイルを返す。
        """
        with self._transaction() as conn:
            rows = conn.execute("SELECT path, target FROM files WHERE path != target AND state = 1 LIMIT ?", (limit,))
            return [{"from": path, "to": target} for path, target in rows]
