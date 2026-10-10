"""保存先アダプタレジストリ。"""

from services.storage.base import (
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    UploadResult,
    ValidationResult,
)
from services.storage.cloud import (
    DriveStorageAdapter,
    DropboxStorageAdapter,
    OneDriveStorageAdapter,
    S3StorageAdapter,
)
from services.storage.local import LocalStorageAdapter
from services.storage.remote import (
    FtpsStorageAdapter,
    FtpStorageAdapter,
    SftpStorageAdapter,
    SmbStorageAdapter,
)

# 保存先種別 → アダプタクラスの解決表。
# SMB と CIFS は UI 上は別カテゴリ扱いだが、実装上は同一アダプタを使う。
ADAPTERS: dict[str, type[BaseStorageAdapter]] = {
    "local": LocalStorageAdapter,
    "s3": S3StorageAdapter,
    "google_drive": DriveStorageAdapter,
    "onedrive": OneDriveStorageAdapter,
    "dropbox": DropboxStorageAdapter,
    "ftp": FtpStorageAdapter,
    "ftps": FtpsStorageAdapter,
    "sftp": SftpStorageAdapter,
    "smb": SmbStorageAdapter,
    "cifs": SmbStorageAdapter,
}

SUPPORTED_TYPES: tuple[str, ...] = tuple(ADAPTERS.keys())


def resolve_adapter(storage_type: str, target: dict) -> BaseStorageAdapter:
    """指定された保存先種別に対応するアダプタを返す。"""
    cls = ADAPTERS.get(storage_type)
    if not cls:
        raise ValueError(f"Unsupported storage type: {storage_type!r}")
    return cls(target)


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
