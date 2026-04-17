from services.storage.base import BaseStorageAdapter, UploadResult
from services.storage.cloud import (
    DriveStorageAdapter,
    DropboxStorageAdapter,
    OneDriveStorageAdapter,
    S3StorageAdapter,
)
from services.storage.remote import (
    FtpStorageAdapter,
    FtpsStorageAdapter,
    SftpStorageAdapter,
    SmbStorageAdapter,
)

ADAPTERS = {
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

__all__ = ["ADAPTERS", "BaseStorageAdapter", "UploadResult"]
