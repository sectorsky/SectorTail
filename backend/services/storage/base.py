import json
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class UploadResult:
    success: bool
    location: str
    verified: bool
    detail: str


class BaseStorageAdapter(ABC):
    storage_type = "base"

    def __init__(self, target: dict[str, Any]):
        self.target = target
        raw = target.get("credentials_json") or "{}"
        self.credentials = json.loads(raw) if isinstance(raw, str) else raw
        self.remote_path = str(target.get("remote_path") or "")

    @abstractmethod
    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        raise NotImplementedError

    async def copy_checksum_manifest(self, file_name: str, md5: str, sha256: str) -> None:
        payload = json.dumps({"file": file_name, "md5": md5, "sha256": sha256}, ensure_ascii=False).encode()
        with tempfile.TemporaryDirectory(prefix="sector-tail-") as temp_dir:
            temp_path = Path(temp_dir) / f"{file_name}.checksums.json"
            temp_path.write_bytes(payload)
            await self.upload_temp_file(str(temp_path), "")

    @abstractmethod
    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        raise NotImplementedError
