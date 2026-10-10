"""後方互換のための再エクスポート。"""

from services.storage import (
    ADAPTERS,
    SUPPORTED_TYPES,
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    UploadResult,
    ValidationResult,
    resolve_adapter,
)

__all__ = [
    "ADAPTERS",
    "SUPPORTED_TYPES",
    "BaseStorageAdapter",
    "UploadResult",
    "ConnectionTestResult",
    "RemoteEntry",
    "BrowseResult",
    "ValidationResult",
    "resolve_adapter",
]
