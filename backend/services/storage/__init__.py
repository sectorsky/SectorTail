# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Storage destination adapter registry and resolver mapping supported storage types.
JA: 保存先アダプタレジストリおよびサポートされるストレージ種別の解決モジュール。
"""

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
from services.storage.webdav import WebDavStorageAdapter

# EN: Mapping from storage type identifier to adapter implementation class.
#     SMB and CIFS are distinct UI categories but share the same underlying adapter.
# JA: 保存先種別識別子からアダプタ実装クラスへの解決マップ。
#     SMBとCIFSはUI上で区分されるが実装上は同一のアダプタを共有する。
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
    "webdav": WebDavStorageAdapter,
}

SUPPORTED_TYPES: tuple[str, ...] = tuple(ADAPTERS.keys())


def resolve_adapter(storage_type: str, target: dict) -> BaseStorageAdapter:
    """
    EN: Return corresponding storage adapter instance for given storage type.
    JA: 指定された保存先種別に対応するストレージアダプタインスタンスを返す。
    """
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
