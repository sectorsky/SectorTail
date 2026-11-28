# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Common base class and data structures for external and local storage adapters.
JA: 外部およびローカル保存先ストレージアダプタの共通基底クラスと共通データ構造。
"""

from __future__ import annotations

import json
import tempfile
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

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


class BaseStorageAdapter(ABC):
    storage_type: str = "base"
    required_credentials: tuple[str, ...] = ()

    def __init__(self, target: dict[str, Any]):
        self.target = target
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
    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        raise NotImplementedError

    @abstractmethod
    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        raise NotImplementedError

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
        with tempfile.TemporaryDirectory(prefix="sectortail-") as temp_dir:
            temp_path = Path(temp_dir) / f"{file_name}.checksums.json"
            temp_path.write_bytes(payload)
            try:
                await self.upload_temp_file(str(temp_path), "")
            except Exception:  # noqa: BLE001
                # EN: Checksum manifest upload failure does not invalidate main file upload.
                # JA: チェックサムマニフェスト保存の失敗はメインファイルのアップロード失敗とはみなさない。
                pass


__all__ = [
    "BaseStorageAdapter",
    "UploadResult",
    "ConnectionTestResult",
    "RemoteEntry",
    "BrowseResult",
    "ValidationResult",
]
