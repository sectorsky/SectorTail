import asyncio
import json
import mimetypes
import os
import posixpath
from pathlib import Path

import httpx

from services.storage.base import BaseStorageAdapter, UploadResult


class S3StorageAdapter(BaseStorageAdapter):
    storage_type = "s3"

    def _client(self):
        import boto3

        return boto3.client(
            "s3",
            aws_access_key_id=self.credentials.get("access_key_id"),
            aws_secret_access_key=self.credentials.get("secret_access_key"),
            region_name=self.credentials.get("region"),
            endpoint_url=self.credentials.get("endpoint_url"),
        )

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        bucket = self.credentials["bucket"]
        prefix = self.remote_path.strip("/")
        key = "/".join(part for part in [prefix, os.path.basename(file_path)] if part)

        def _run() -> tuple[str, int]:
            client = self._client()
            client.upload_file(file_path, bucket, key, ExtraArgs={"Metadata": {"md5": md5, "sha256": sha256}})
            size = client.head_object(Bucket=bucket, Key=key)["ContentLength"]
            return f"s3://{bucket}/{key}", int(size)

        location, size = await asyncio.to_thread(_run)
        verified = size == os.path.getsize(file_path)
        return UploadResult(True, location, verified, "remote-size-check")

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        bucket = self.credentials["bucket"]
        prefix = "/".join(part for part in [self.remote_path.strip("/"), directory.strip("/"), os.path.basename(temp_path)] if part)
        await asyncio.to_thread(self._client().upload_file, temp_path, bucket, prefix)


class DriveStorageAdapter(BaseStorageAdapter):
    storage_type = "google_drive"

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        token = self.credentials["access_token"]
        folder_id = self.credentials.get("folder_id")
        name = os.path.basename(file_path)
        mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
        metadata = {"name": name, **({"parents": [folder_id]} if folder_id else {})}
        with open(file_path, "rb") as file_handle:
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(
                    "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,size",
                    headers={"Authorization": f"Bearer {token}"},
                    files={
                        "metadata": (None, json.dumps(metadata), "application/json"),
                        "file": (name, file_handle, mime),
                    },
                )
        data = response.json() if response.content else {}
        verified = response.is_success and int(data.get("size", 0)) == os.path.getsize(file_path)
        if response.is_success and verified:
            await self.copy_checksum_manifest(name, md5, sha256)
        return UploadResult(response.is_success, f"gdrive://{data.get('id', '')}", verified, response.text)

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        token = self.credentials["access_token"]
        with open(temp_path, "rb") as file_handle:
            async with httpx.AsyncClient(timeout=120) as client:
                await client.post(
                    "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart",
                    headers={"Authorization": f"Bearer {token}"},
                    files={
                        "metadata": (None, json.dumps({"name": os.path.basename(temp_path)}), "application/json"),
                        "file": (os.path.basename(temp_path), file_handle, "application/json"),
                    },
                )


class OneDriveStorageAdapter(BaseStorageAdapter):
    storage_type = "onedrive"

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        token = self.credentials["access_token"]
        remote = posixpath.join(self.remote_path.strip("/"), os.path.basename(file_path)).strip("/")
        url = f"https://graph.microsoft.com/v1.0/me/drive/root:/{remote}:/content"
        content = Path(file_path).read_bytes()
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.put(url, headers={"Authorization": f"Bearer {token}"}, content=content)
        data = response.json() if response.content else {}
        verified = response.is_success and int(data.get("size", 0)) == len(content)
        if response.is_success and verified:
            await self.copy_checksum_manifest(os.path.basename(file_path), md5, sha256)
        return UploadResult(response.is_success, data.get("webUrl", remote), verified, response.text)

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        token = self.credentials["access_token"]
        remote = posixpath.join(self.remote_path.strip("/"), directory.strip("/"), os.path.basename(temp_path)).strip("/")
        url = f"https://graph.microsoft.com/v1.0/me/drive/root:/{remote}:/content"
        async with httpx.AsyncClient(timeout=120) as client:
            await client.put(url, headers={"Authorization": f"Bearer {token}"}, content=Path(temp_path).read_bytes())


class DropboxStorageAdapter(BaseStorageAdapter):
    storage_type = "dropbox"

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        token = self.credentials["access_token"]
        remote = "/" + posixpath.join(self.remote_path.strip("/"), os.path.basename(file_path)).strip("/")
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                "https://content.dropboxapi.com/2/files/upload",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Dropbox-API-Arg": json.dumps({"path": remote, "mode": "overwrite"}),
                    "Content-Type": "application/octet-stream",
                },
                content=Path(file_path).read_bytes(),
            )
        data = response.json() if response.content else {}
        verified = response.is_success and int(data.get("size", 0)) == os.path.getsize(file_path)
        if response.is_success and verified:
            await self.copy_checksum_manifest(os.path.basename(file_path), md5, sha256)
        return UploadResult(response.is_success, f"dropbox://{remote}", verified, response.text)

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        token = self.credentials["access_token"]
        remote = "/" + posixpath.join(self.remote_path.strip("/"), directory.strip("/"), os.path.basename(temp_path)).strip("/")
        async with httpx.AsyncClient(timeout=120) as client:
            await client.post(
                "https://content.dropboxapi.com/2/files/upload",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Dropbox-API-Arg": json.dumps({"path": remote, "mode": "overwrite"}),
                    "Content-Type": "application/octet-stream",
                },
                content=Path(temp_path).read_bytes(),
            )
