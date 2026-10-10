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
from typing import Any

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
        return Path(root)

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
        target = Path(path) if path else self._resolve_root()
        if not _is_safe_absolute(str(target)):
            raise ValueError(f"Unsafe local path: {target!r}")
        if not target.exists() and self._auto_create():
            target.mkdir(parents=True, exist_ok=True)
        if not target.is_dir():
            raise ValueError(f"Not a directory: {target}")
        entries: list[RemoteEntry] = []
        for child in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            try:
                stat = child.stat()
            except OSError:
                continue
            entries.append(
                RemoteEntry(
                    name=child.name,
                    path=str(child),
                    is_dir=child.is_dir(),
                    size=int(stat.st_size) if not child.is_dir() else 0,
                    modified=float(stat.st_mtime),
                    display_path=str(child),
                )
            )
        parent = str(target.parent) if target.parent != target else None
        return BrowseResult(current=str(target), parent=parent, entries=entries)

    # ------------------------------------------------------------------
    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        root = self._resolve_root()
        if not root.exists() and self._auto_create():
            root.mkdir(parents=True, exist_ok=True)
        if not root.is_dir():
            return UploadResult(False, "", False, f"not a directory: {root}")
        dst = root / os.path.basename(file_path)
        shutil.copyfile(file_path, dst)
        verified = dst.stat().st_size == os.path.getsize(file_path)
        if verified:
            await self.copy_checksum_manifest(os.path.basename(file_path), md5, sha256)
        return UploadResult(True, f"file://{dst}", verified, "local-size-check")

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        root = self._resolve_root()
        sub = root / directory if directory else root
        sub.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(temp_path, sub / os.path.basename(temp_path))


__all__ = ["LocalStorageAdapter"]
