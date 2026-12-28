# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Puts the files of a finished upload into an existing folder, all of them or none.
JA: 送り終えたファイルを、すでにあるフォルダへ配置する。全部を配置するか、まったく配置しないかのどちらかにする。

EN: Files wait in a working folder on the same volume, so placing one is a rename and needs no extra space. A replaced
    file is set aside until the end. What has been done can be read from the disk itself: a file still in the working
    folder has not been placed, and one that was set aside has a replacement. After a crash the placement therefore
    continues, and after an error it is undone, without writing a record for every file.
JA: ファイルは同じボリュームの作業フォルダで待つため、配置は名前の変更だけで済み、余分な容量は要らない。置き換える
    元のファイルは、最後まで別に残しておく。どこまで進んだかはディスクの状態から分かる。作業フォルダに残っている
    ファイルは未配置で、別に残したファイルには置き換え先がある。そのため、1 件ごとに記録しなくても、強制終了の後は
    続きから行い、エラーのときは元に戻せる。
"""

from __future__ import annotations

import logging
import os
import shutil
import sqlite3
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from services.import_state_store import ImportStateStore, _target_key
from services.path_safety import UnsafePathError, is_protected_launch_file, is_work_folder

logger = logging.getLogger(__name__)

POLICIES = ("overwrite", "skip", "keep_both")
_REPLACED_DIR_NAME = "replaced"
_LISTED_NAMES = 100

_PLAN_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS plan (file_id INTEGER PRIMARY KEY, replaces INTEGER NOT NULL)",
    "CREATE TABLE IF NOT EXISTS new_folders (position INTEGER PRIMARY KEY, path TEXT NOT NULL)",
)


@dataclass
class Review:
    """
    EN: What stands in the way of placing the listed files. Only the first names are kept.
    JA: 一覧のファイルを配置するうえで支障になるもの。名前は先頭の一部だけを保持する。
    """

    conflicts: int = 0
    conflict_names: list[str] = field(default_factory=list)
    blocked: int = 0
    blocked_names: list[tuple[str, str]] = field(default_factory=list)

    @property
    def clear(self) -> bool:
        return not self.conflicts and not self.blocked


class NeedsAnswer(Exception):
    """
    EN: The destination changed since the user was asked, so the files cannot be placed without a new answer.
    JA: 利用者に尋ねた後に送り先が変わり、もう一度答えてもらわないと配置できない。
    """

    def __init__(self, review: Review):
        super().__init__("destination changed")
        self.review = review


class PlacementFailed(Exception):
    """
    EN: A file could not be placed. Everything placed before it has been put back.
    JA: 配置できないファイルがあった。それまでに配置した分は、すべて元に戻してある。
    """

    def __init__(self, path: str, cause: OSError):
        super().__init__(f"{path}: {cause}")
        self.path = path
        self.cause = cause


class DestinationView:
    """
    EN: Tells what already exists at the destination. Each folder is listed once, however many files go into it.
    JA: 送り先にすでにあるものを調べる。何件のファイルを入れる場合でも、各フォルダの一覧は 1 回だけ読む。
    """

    def __init__(self, root: Path, *, allow_launch_files: bool, top_level: bool):
        self._root = root
        self._allow_launch_files = allow_launch_files
        self._top_level = top_level
        self._folders: dict[str, dict[str, str] | str | None] = {"": self._list("")}

    def _list(self, folder: str) -> dict[str, str] | None:
        try:
            with os.scandir(self._root / folder) as entries:
                return {_target_key(entry.name): self._kind(entry) for entry in entries}
        except FileNotFoundError:
            return None

    @staticmethod
    def _kind(entry: os.DirEntry[str]) -> str:
        if entry.is_symlink():
            return "link"
        if entry.is_dir(follow_symlinks=False):
            return "folder"
        return "file" if entry.is_file(follow_symlinks=False) else "link"

    def _folder(self, path: str) -> dict[str, str] | str | None:
        """
        EN: Return the names in a folder, None when it does not exist yet, or why nothing can be put below it.
        JA: フォルダ内の名前を返す。まだなければ None、その下に何も置けない場合は理由を返す。
        """
        if path not in self._folders:
            parent, _, name = path.rpartition("/")
            above = self._folder(parent)
            if not isinstance(above, dict):
                found: dict[str, str] | str | None = above
            else:
                kind = above.get(_target_key(name))
                if kind is None:
                    found = None
                elif kind == "folder":
                    found = self._list(path)
                else:
                    found = "link" if kind == "link" else "parent"
            self._folders[path] = found
        return self._folders[path]

    def state(self, target: str) -> Optional[str]:
        """
        EN: Return None for a free name, "file" for one that can be replaced, or why the file cannot be placed:
            "launch", "reserved", "link", "folder", or "parent" (a file where a folder is needed).
        JA: 空いている名前なら None、置き換えられるファイルがあれば "file"、配置できない場合は理由を返す。理由は
            "launch"・"reserved"・"link"・"folder"・"parent"（フォルダが必要な場所にファイルがある）のいずれか。
        """
        if not self._allow_launch_files and is_protected_launch_file(target):
            return "launch"
        if self._top_level and is_work_folder(target.split("/", 1)[0]):
            return "reserved"
        parent, _, name = target.rpartition("/")
        names = self._folder(parent)
        if isinstance(names, dict):
            return names.get(_target_key(name))
        return names

    def exists(self, folder: str) -> bool:
        parent, _, name = folder.rpartition("/")
        names = self._folder(parent)
        return isinstance(names, str) or (isinstance(names, dict) and _target_key(name) in names)


def _numbered(target: str, taken: Callable[[str], bool]) -> str:
    folder, slash, name = target.rpartition("/")
    stem, dot, suffix = name.rpartition(".")
    counter = 2
    while True:
        renamed = f"{stem} ({counter}).{suffix}" if dot and stem else f"{name} ({counter})"
        if not taken(f"{folder}{slash}{renamed}"):
            return f"{folder}{slash}{renamed}"
        counter += 1


class PlacementStore(ImportStateStore):
    """
    EN: Upload store that also decides about existing files and places what was received.
    JA: 既存のファイルの扱いを決め、受信したファイルを配置するところまで行う、アップロードのストア。
    """

    @property
    def _replaced(self) -> Path:
        return self.staging / _REPLACED_DIR_NAME

    def create(self) -> None:
        super().create()
        with self._transaction() as conn:
            for statement in _PLAN_SCHEMA:
                conn.execute(statement)

    def review(self, view: DestinationView) -> Review:
        with self._transaction() as conn:
            return self._review(conn, view)

    @staticmethod
    def _review(conn: sqlite3.Connection, view: DestinationView) -> Review:
        review = Review()
        for path, target in conn.execute("SELECT path, target FROM files WHERE state != 2 ORDER BY id"):
            state = view.state(target)
            if state == "file":
                review.conflicts += 1
                if len(review.conflict_names) < _LISTED_NAMES:
                    review.conflict_names.append(path)
            elif state is not None:
                review.blocked += 1
                if len(review.blocked_names) < _LISTED_NAMES:
                    review.blocked_names.append((path, state))
        return review

    def settle(self, view: DestinationView, policy: str) -> list[int]:
        """
        EN: Apply the user's answer to the whole list, and return the files that need not be sent. Files that cannot be
            placed are left out; the user has seen them before answering.
        JA: 利用者の答えを一覧全体に適用し、送る必要のないファイルを返す。配置できないファイルも除く。利用者は、
            それらを確認したうえで答えている。
        """
        left_out: list[int] = []
        with self._transaction() as conn:
            for file_id, target in conn.execute("SELECT id, target FROM files WHERE state != 2 ORDER BY id").fetchall():
                state = view.state(target)
                if state is None or (state == "file" and policy == "overwrite"):
                    continue
                if state == "file" and policy == "keep_both":
                    self._rename_target(conn, view, file_id, target)
                else:
                    self._destination(target).unlink(missing_ok=True)
                    conn.execute("UPDATE files SET state = 2, received = 0 WHERE id = ?", (file_id,))
                    left_out.append(file_id)
            self._recount(conn)
        return left_out

    def _rename_target(self, conn: sqlite3.Connection, view: DestinationView, file_id: int, target: str) -> None:
        def taken(candidate: str) -> bool:
            listed = conn.execute("SELECT 1 FROM files WHERE target_key = ?", (_target_key(candidate),)).fetchone()
            return listed is not None or view.state(candidate) is not None

        renamed = _numbered(target, taken)
        if self._destination(target).exists():
            os.replace(self._destination(target), self._destination(renamed))
        conn.execute(
            "UPDATE files SET target = ?, target_key = ? WHERE id = ?", (renamed, _target_key(renamed), file_id)
        )

    def prepare(self, view: DestinationView, policy: Optional[str]) -> list[str]:
        """
        EN: Decide what will be moved, and return the files that will be replaced. Without an answer that covers the
            present state of the destination, nothing is decided.
        JA: 移動する内容を決め、置き換えるファイルを返す。送り先の現在の状態に対する答えがなければ、何も決めない。
        """
        with self._transaction() as conn:
            review = self._review(conn, view)
        if review.blocked or (review.conflicts and policy is None):
            raise NeedsAnswer(review)
        if review.conflicts and policy != "overwrite":
            self.settle(view, policy or "skip")
        with self._transaction() as conn:
            conn.execute("DELETE FROM plan")
            conn.execute("DELETE FROM new_folders")
            replaced: list[str] = []
            plan: list[tuple[int, int]] = []
            for file_id, target in conn.execute("SELECT id, target FROM files WHERE state = 1 ORDER BY id"):
                replaces = view.state(target) == "file"
                plan.append((file_id, int(replaces)))
                if replaces:
                    replaced.append(target)
            conn.executemany("INSERT INTO plan VALUES (?, ?)", plan)
            folders = [(folder,) for folder in self._payload_folders() if not view.exists(folder)]
            conn.executemany("INSERT INTO new_folders (path) VALUES (?)", folders)
            return replaced

    def _payload_folders(self) -> Iterable[str]:
        for current, folders, _ in os.walk(self.payload):
            relative = Path(current).relative_to(self.payload)
            for name in folders:
                yield (relative / name).as_posix()

    def _read_plan(self) -> tuple[list[tuple[int, str, bool]], list[str]]:
        with self._transaction() as conn:
            moves = conn.execute(
                "SELECT files.id, files.target, plan.replaces FROM plan JOIN files ON files.id = plan.file_id ORDER BY files.id"
            ).fetchall()
            folders = [row[0] for row in conn.execute("SELECT path FROM new_folders ORDER BY position")]
        return [(file_id, target, bool(replaces)) for file_id, target, replaces in moves], folders

    def planned_replacements(self) -> list[str]:
        moves, _ = self._read_plan()
        return [target for _, target, replaces in moves if replaces]

    def place(self, root: Path) -> None:
        """
        EN: Move everything to the destination, continuing where an interrupted attempt stopped. On an error, put
            everything back and raise PlacementFailed.
        JA: すべてを送り先へ移す。中断した試行があれば、止まったところから続ける。エラーのときは、すべてを元に戻して
            PlacementFailed を送出する。
        """
        moves, folders = self._read_plan()
        self._replaced.mkdir(exist_ok=True)
        current = ""
        try:
            root.mkdir(parents=True, exist_ok=True)
            safe_folders: set[Path] = set()
            for current in folders:
                (root / current).mkdir(exist_ok=True)
            for file_id, current, replaces in moves:
                source, destination = self._destination(current), root / current
                if not source.exists():
                    continue
                if destination.parent not in safe_folders:
                    self._require_inside(root, destination.parent, current)
                    safe_folders.add(destination.parent)
                if replaces:
                    self._set_aside(destination, self._replaced / str(file_id), source)
                os.replace(source, destination)
        except OSError as exc:
            self.undo(root)
            raise PlacementFailed(current, exc) from exc

    @staticmethod
    def _require_inside(root: Path, folder: Path, path: str) -> None:
        """
        EN: Look again right before writing, because a folder may have been replaced by a link in the meantime.
        JA: その間にフォルダがリンクに置き換えられている場合があるため、書き込む直前にもう一度確認する。
        """
        if Path(os.path.realpath(folder)) != Path(os.path.realpath(root)) / folder.relative_to(root):
            raise PermissionError(None, "the destination leads outside the chosen folder", path)

    @staticmethod
    def _set_aside(original: Path, kept: Path, replacement: Path) -> None:
        if kept.exists() or not original.exists():
            return
        shutil.copymode(original, replacement)
        try:
            # EN: A second name keeps the original in place until it is replaced, so programs never see it missing.
            # JA: 別名を付けるだけなら、置き換える瞬間まで元のファイルが残り、ほかのプログラムから消えて見えない。
            os.link(original, kept)
        except OSError:
            os.replace(original, kept)

    def undo(self, root: Path) -> None:
        moves, folders = self._read_plan()
        for file_id, target, _ in reversed(moves):
            source, destination, kept = self._destination(target), root / target, self._replaced / str(file_id)
            try:
                if not source.exists() and destination.exists():
                    source.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(destination, source)
                if kept.exists():
                    if destination.exists():
                        kept.unlink()
                    else:
                        os.replace(kept, destination)
            except OSError:
                # EN: Go on with the others. The plan stays, so the next attempt repairs this file too.
                # JA: 残りを続ける。計画は残るため、次の試行でこのファイルも修復される。
                logger.error("Upload: could not put back %s", destination, exc_info=True)
        for folder in reversed(folders):
            try:
                (root / folder).rmdir()
            except OSError:
                logger.debug("Upload: kept a folder that is in use: %s", folder)

    def restore(self, root: Path) -> None:
        """
        EN: Finish undoing an attempt that could not put every original back. The working folder must not be deleted or
            used for a new plan while it holds the only copy of somebody's file.
        JA: 元のファイルを戻しきれなかった試行の後始末を終える。利用者のファイルの唯一のコピーが作業フォルダに残って
            いる間は、作業フォルダを削除したり、新しい計画に使ったりしてはならない。
        """
        if not self._replaced.is_dir() or not any(self._replaced.iterdir()):
            return
        self.undo(root)
        remaining = next(self._replaced.iterdir(), None)
        if remaining is not None:
            raise PlacementFailed(str(root), OSError(None, "originals could not be put back"))

    def names(self, limit: int) -> list[str]:
        with self._transaction() as conn:
            rows = conn.execute("SELECT target FROM files WHERE state = 1 ORDER BY id LIMIT ?", (limit,))
            return [row[0] for row in rows]


def require_destination(base: Path, folder: Path) -> None:
    """
    EN: Refuse a destination that is not a folder, or that an uploaded file would have to replace.
    JA: フォルダではない送り先や、送ったファイルで置き換えることになる送り先を拒否する。
    """
    if folder.exists() and not folder.is_dir():
        raise UnsafePathError(f"not a folder: {folder.relative_to(base)}")
