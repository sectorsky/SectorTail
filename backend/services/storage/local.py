# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
Local Disk 保存先アダプタ。

- 指定絶対パスへのアップロード
- ディレクトリ列挙（ファイルマネージャー風 UI 用）
- 書き込み可否と存在確認
- auto_create が true の場合は、存在しないパスを自動生成
- パストラバーサル（".."）の検知と拒否
"""

from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

from services.path_safety import UnsafePathError, resolve_within, validate_local_backup_path
from services.storage.base import (
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    UploadResult,
    ValidationResult,
)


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


class LocalStorageAdapter(BaseStorageAdapter):
    storage_type = "local"
    required_credentials: tuple[str, ...] = ()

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
    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        root = self._resolve_root()
        if not root.exists() and self._auto_create():
            root.mkdir(parents=True, exist_ok=True)
        if not root.is_dir() or root.is_symlink():
            return UploadResult(False, "", False, f"not a directory: {root}")
        dst = resolve_within(root, os.path.basename(file_path))
        if dst.is_symlink():
            return UploadResult(False, "", False, "symlink destination rejected")
        shutil.copyfile(file_path, dst)
        verified = dst.stat().st_size == os.path.getsize(file_path)
        if verified:
            await self.copy_checksum_manifest(os.path.basename(file_path), md5, sha256)
        return UploadResult(True, f"file://{dst}", verified, "local-size-check", file_id=str(dst))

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
            checksum_sidecar = candidate.with_name(f"{candidate.name}.checksums.json")
            if checksum_sidecar.exists() and checksum_sidecar.is_file() and not checksum_sidecar.is_symlink():
                checksum_sidecar.unlink()
            return True
        except OSError:
            return False

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        root = self._resolve_root()
        sub = resolve_within(root, directory) if directory else root
        sub.mkdir(parents=True, exist_ok=True)
        dst = resolve_within(sub, os.path.basename(temp_path))
        shutil.copyfile(temp_path, dst)


__all__ = ["LocalStorageAdapter"]
