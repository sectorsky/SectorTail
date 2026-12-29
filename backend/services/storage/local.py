# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Storage adapter for a folder on this machine, such as an external disk or a mounted share.
JA: 外付けディスクやマウント済みの共有など、SectorTail が動いている端末のフォルダを使うストレージアダプタ。
"""

from __future__ import annotations

import asyncio
import os
import shutil
import time
from pathlib import Path
from typing import Any

from services.path_safety import UnsafePathError, resolve_within, validate_local_backup_path
from services.storage.base import (
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    RemoteRef,
    ValidationResult,
    checksum_file_name,
)
from services.storage.streams import FileRangeReader, Journal, RangeReader, RemoteWriter, StoredFile, partial_name


def _is_safe_absolute(path: str) -> bool:
    if not path:
        return False
    try:
        p = Path(path)
    except (TypeError, ValueError):
        return False
    if not p.is_absolute():
        return False
    # 相対走査要素が途中に含まれる場合は拒否
    return ".." not in p.parts


class LocalWriter(RemoteWriter):
    """
    EN: Writes next to the final path and renames at the end, so a half-written archive never carries the real name.
    JA: 最終的な場所の隣に書き、最後に名前を変える。書きかけのアーカイブが本来の名前を持つことはない。
    """

    def __init__(self, target: Path, *, journal: Journal, temporary: bool):
        super().__init__()
        self._target = target
        self._path = target.with_name(partial_name(target.name)) if temporary else target
        journal({"kind": "file", "path": str(self._path)})
        self._handle = open(self._path, "xb" if temporary else "wb")  # noqa: SIM115

    def _send(self, data: bytes) -> None:
        self._handle.write(data)

    def commit(self, *, md5: str = "", sha256: str = "") -> StoredFile:
        self._handle.flush()
        os.fsync(self._handle.fileno())
        self._handle.close()
        size = self._path.stat().st_size
        if size == self.size:
            os.replace(self._path, self._target)
        return StoredFile(str(self._target), f"file://{self._target}", size)

    def abort(self) -> None:
        self._handle.close()


class LocalStorageAdapter(BaseStorageAdapter):
    storage_type = "local"
    required_credentials: tuple[str, ...] = ()
    direct_write = True
    range_read = True
    keeps_checksum_file = True

    # ------------------------------------------------------------------
    def _resolve_root(self) -> Path:
        root = self.remote_path or self.credentials.get("path") or ""
        if not _is_safe_absolute(root):
            raise ValueError(f"Unsafe or non-absolute local path: {root!r}")
        return validate_local_backup_path(root)

    def _auto_create(self) -> bool:
        return bool(self.credentials.get("auto_create", True))

    # ------------------------------------------------------------------
    def validate_config(self) -> ValidationResult:
        errors: list[str] = []
        root = self.remote_path or self.credentials.get("path") or ""
        if not root:
            errors.append("missing credential: path")
        elif not _is_safe_absolute(root):
            errors.append("path must be an absolute path without '..'")
        else:
            try:
                validate_local_backup_path(root)
            except UnsafePathError as exc:
                errors.append(str(exc))
        return ValidationResult(ok=not errors, errors=errors)

    async def test_connection(self) -> ConnectionTestResult:
        start = time.monotonic()
        try:
            root = self._resolve_root()
            if not root.exists():
                if self._auto_create():
                    root.mkdir(parents=True, exist_ok=True)
                else:
                    return ConnectionTestResult(False, f"path not found: {root}", 0, "error")
            if not root.is_dir():
                return ConnectionTestResult(False, f"not a directory: {root}", 0, "error")
            if not os.access(root, os.W_OK):
                return ConnectionTestResult(False, f"not writable: {root}", 0, "error")
            latency = int((time.monotonic() - start) * 1000)
            return ConnectionTestResult(True, "writable local path", latency, "authenticated")
        except Exception as exc:  # noqa: BLE001
            return ConnectionTestResult(False, str(exc), 0, "error")

    async def list_directory(self, path: str | None = None) -> BrowseResult:
        root = self._resolve_root().resolve()
        if path:
            raw_path = str(path).strip()
            p = Path(raw_path)
            if p.is_absolute():
                if ".." in p.parts:
                    raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
                target = validate_local_backup_path(raw_path)
                if not target.is_relative_to(root):
                    raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
            else:
                target = resolve_within(root, raw_path)
        else:
            target = root
        if not target.exists():
            raise ValueError(f"Directory not found: {target}")
        if not target.is_dir() or target.is_symlink():
            raise ValueError(f"Not a directory: {target}")
        entries: list[RemoteEntry] = []
        for child in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            if child.is_symlink():
                continue
            try:
                st = child.stat(follow_symlinks=False)
                is_dir = child.is_dir()
            except OSError:
                continue
            entries.append(
                RemoteEntry(
                    name=child.name,
                    path=str(child),
                    is_dir=is_dir,
                    size=int(st.st_size) if not is_dir else 0,
                    modified=float(st.st_mtime),
                    display_path=str(child),
                )
            )
        parent_candidate = target.parent
        parent = (
            str(parent_candidate)
            if target != root and parent_candidate.is_relative_to(root)
            else None
        )
        return BrowseResult(current=str(target), parent=parent, entries=entries)

    # ------------------------------------------------------------------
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
        root = self._resolve_root()
        if not root.exists() and self._auto_create():
            root.mkdir(parents=True, exist_ok=True)
        if not root.is_dir() or root.is_symlink():
            raise ValueError(f"not a directory: {root}")
        target = resolve_within(root, os.path.basename(name))
        if target.is_symlink():
            raise ValueError("symlink destination rejected")
        return LocalWriter(target, journal=journal, temporary=temporary)

    def _resolve_ref(self, ref: RemoteRef) -> Path:
        raw = ref.file_id.removeprefix("file://").strip()
        path = validate_local_backup_path(raw) if raw else resolve_within(self._resolve_root(), ref.filename)
        if raw and Path(raw).is_symlink():
            raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
        if not path.is_file():
            raise FileNotFoundError(f"local source not found: {path}")
        return path

    def open_reader(self, ref: RemoteRef, loop: asyncio.AbstractEventLoop) -> RangeReader:
        path = self._resolve_ref(ref)
        return FileRangeReader(open(path, "rb"), path.stat().st_size)  # noqa: SIM115

    async def discard_partial(self, entry: dict[str, Any]) -> bool:
        try:
            path = validate_local_backup_path(str(entry.get("path") or ""))
            path.unlink(missing_ok=True)
        except (OSError, ValueError):
            return False
        return True

    async def free_bytes(self) -> int | None:
        try:
            folder = self._resolve_root()
            while not folder.exists():
                folder = folder.parent
            return int(shutil.disk_usage(folder).free)
        except (OSError, ValueError):
            return None

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Delete an archive copy stored inside the configured local destination directory.
        JA: 設定されたローカル保存先ディレクトリ配下に格納されたアーカイブコピーを削除する。
        """
        try:
            root = self._resolve_root().resolve()
        except ValueError:
            return False

        raw_target = (file_id_or_path or "").strip()
        if raw_target.startswith("file://"):
            raw_target = raw_target[len("file://") :]

        candidate: Path | None = None
        if raw_target:
            p = Path(raw_target)
            if p.is_absolute():
                if ".." in p.parts:
                    return False
                candidate = p.resolve()
            else:
                if ".." in p.parts:
                    return False
                candidate = (root / p).resolve()
        elif remote_filename:
            name = os.path.basename(remote_filename)
            if not name or name in (".", ".."):
                return False
            candidate = (root / name).resolve()

        if candidate is None:
            return False
        if not candidate.is_relative_to(root):
            return False
        if candidate.is_symlink() or not candidate.exists() or not candidate.is_file():
            return False
        try:
            candidate.unlink()
            checksum_sidecar = candidate.with_name(checksum_file_name(candidate.name))
            if checksum_sidecar.exists() and checksum_sidecar.is_file() and not checksum_sidecar.is_symlink():
                checksum_sidecar.unlink()
            return True
        except OSError:
            return False

    async def put_small_file(self, name: str, content: bytes) -> None:
        await asyncio.to_thread(resolve_within(self._resolve_root(), name).write_bytes, content)


__all__ = ["LocalStorageAdapter"]
