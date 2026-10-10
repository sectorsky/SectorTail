"""
保存先アダプタの共通基底と共通データ構造。

各保存先アダプタは本クラスを継承して、以下の抽象メソッドを実装する。
    - upload_file
    - upload_temp_file
    - list_directory
    - test_connection
    - validate_config
OAuth を使うアダプタは refresh_auth を追加で実装する。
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
    ファイルマネージャー風 UI で表示する 1 エントリ。

    path        : 親から子へ遷移する際に使う識別子。クラウド系ではフォルダ ID を入れる。
    display_path: UI に表示するパス（ヒューマンリーダブル）。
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
    # 修正: Google Drive など folder ID ベースの保存先で「人間が読めるパス」
    #       (例: "My Drive / backups / server1") を UI に伝えるためのフィールド。
    #       未対応アダプタでは空文字のまま。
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
        # 修正: 従来は `credentials_json` を優先して json.loads() していたため、
        #       `normalize_targets` が返す dict を受けても
        #       `credentials_json` (= 「暗号化済み文字列」 enc:v1:...) を先に拾ってしまい、
        #       JSONDecodeError で self.credentials = {} になってしまうバグがあった。
        #       これが「Google Drive アップロード時に access_token が見えない」という
        #       不具合の根本原因 (bug ②)。
        #       今回は credentials フィールド (復号済み dict) を **最優先** で採用し、
        #       それが無い場合に限り credentials_json をパースする。
        #       credentials_json が `enc:v1:` で始まる場合は StorageService の復号を使う。
        creds_field = target.get("credentials")
        if isinstance(creds_field, dict) and creds_field:
            # normalize_targets が付与した復号済み dict。そのまま使う。
            self.credentials = dict(creds_field)
        else:
            raw = target.get("credentials_json") or creds_field or "{}"
            if isinstance(raw, dict):
                self.credentials = dict(raw)
            elif isinstance(raw, str):
                if raw.startswith("enc:v1:"):
                    # DB 保存値がそのまま渡されてきたケース (テスト以外の実行路では
                    # normalize_targets を通して使うことが望ましいが、安全網として)。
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

    async def list_directory(self, path: str | None = None) -> BrowseResult:
        """保存先のディレクトリ一覧を返す。未対応アダプタはサブクラスで raise する。"""
        raise NotImplementedError("list_directory is not implemented for this storage type")

    async def test_connection(self) -> ConnectionTestResult:
        """最低限の疎通確認。デフォルト実装は list_directory を試行する。"""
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
        """OAuth トークンの更新。OAuth を使わないアダプタは None を返す。"""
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
        with tempfile.TemporaryDirectory(prefix="sector-tail-") as temp_dir:
            temp_path = Path(temp_dir) / f"{file_name}.checksums.json"
            temp_path.write_bytes(payload)
            try:
                await self.upload_temp_file(str(temp_path), "")
            except Exception:  # noqa: BLE001
                # マニフェスト保存失敗はアップロード失敗にしない
                pass


__all__ = [
    "BaseStorageAdapter",
    "UploadResult",
    "ConnectionTestResult",
    "RemoteEntry",
    "BrowseResult",
    "ValidationResult",
]
