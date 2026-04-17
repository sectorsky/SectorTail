import asyncio
import json
import logging
from typing import Any, Dict, List

from services.storage_adapters import ADAPTERS, UploadResult

logger = logging.getLogger(__name__)


class StorageService:
    @staticmethod
    def normalize_targets(raw_targets: str | list[dict[str, Any]] | None) -> List[dict[str, Any]]:
        if not raw_targets:
            return []
        if isinstance(raw_targets, str):
            try:
                targets = json.loads(raw_targets)
            except json.JSONDecodeError:
                return []
        else:
            targets = raw_targets
        normalized: list[dict[str, Any]] = []
        for index, target in enumerate(targets):
            if not isinstance(target, dict):
                continue
            normalized.append(
                {
                    "id": target.get("id") or f"target-{index}",
                    "name": target.get("name") or target.get("storage_type", "storage"),
                    "storage_type": target.get("storage_type", "s3"),
                    "remote_path": target.get("remote_path", ""),
                    "priority": int(target.get("priority", index + 1)),
                    "is_enabled": bool(target.get("is_enabled", True)),
                    "credentials_json": target.get("credentials_json", "{}"),
                }
            )
        return sorted(normalized, key=lambda item: (item["priority"], item["name"]))

    @staticmethod
    async def upload_serial(file_path: str, targets: List[dict[str, Any]], checksums: Dict[str, str]) -> List[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        queue = [target for target in targets if target.get("is_enabled")]
        for target in queue:
            result = await StorageService._upload_once(file_path, target, checksums)
            results.append(result)
        return results

    @staticmethod
    async def _upload_once(file_path: str, target: dict[str, Any], checksums: Dict[str, str]) -> dict[str, Any]:
        storage_type = target.get("storage_type", "")
        adapter_cls = ADAPTERS.get(storage_type)
        if not adapter_cls:
            return StorageService._result_dict(target, UploadResult(False, "", False, "unsupported-storage-type"))
        try:
            adapter = adapter_cls(target)
            result = await adapter.upload_file(file_path, checksums["md5"], checksums["sha256"])
            return StorageService._result_dict(target, result)
        except Exception as exc:
            logger.error("Storage upload failed for %s: %s", target.get("name"), exc)
            return StorageService._result_dict(target, UploadResult(False, "", False, str(exc)))

    @staticmethod
    def _result_dict(target: dict[str, Any], result: UploadResult) -> dict[str, Any]:
        return {
            "id": target.get("id"),
            "name": target.get("name"),
            "storage_type": target.get("storage_type"),
            "success": result.success,
            "location": result.location,
            "verified": result.verified,
            "detail": result.detail,
        }

    @staticmethod
    async def upload(file_path: str, storage_config: dict) -> bool:
        targets = StorageService.normalize_targets([storage_config])
        if not targets:
            return False
        checksums = storage_config.get("checksums") or {"md5": "", "sha256": ""}
        result = await StorageService.upload_serial(file_path, targets, checksums)
        return all(item.get("success") for item in result)
