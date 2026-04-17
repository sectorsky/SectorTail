import asyncio
import os
from ftplib import FTP, FTP_TLS

from services.storage.base import BaseStorageAdapter, UploadResult


class FtpStorageAdapter(BaseStorageAdapter):
    storage_type = "ftp"
    use_tls = False

    def connect(self):
        client = FTP_TLS() if self.use_tls else FTP()
        client.connect(self.credentials["host"], int(self.credentials.get("port", 21)), timeout=60)
        client.login(self.credentials.get("username", "anonymous"), self.credentials.get("password", ""))
        if self.use_tls and isinstance(client, FTP_TLS):
            client.prot_p()
        return client

    def store_binary(self, file_path: str) -> tuple[str, int]:
        remote_dir = self.remote_path.strip("/")
        with self.connect() as client, open(file_path, "rb") as file_handle:
            for part in filter(None, remote_dir.split("/")):
                try:
                    client.mkd(part)
                except Exception:
                    pass
                client.cwd(part)
            name = os.path.basename(file_path)
            client.storbinary(f"STOR {name}", file_handle)
            size = int(client.size(name) or 0)
            return f"{self.storage_type}://{self.credentials['host']}/{remote_dir}/{name}", size

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        location, size = await asyncio.to_thread(self.store_binary, file_path)
        verified = size == os.path.getsize(file_path)
        return UploadResult(True, location, verified, "remote-size-check")

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        current = self.remote_path
        self.remote_path = "/".join(part for part in [current.strip("/"), directory.strip("/")] if part)
        try:
            await asyncio.to_thread(self.store_binary, temp_path)
        finally:
            self.remote_path = current


class FtpsStorageAdapter(FtpStorageAdapter):
    storage_type = "ftps"
    use_tls = True


class SftpStorageAdapter(BaseStorageAdapter):
    storage_type = "sftp"

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        import asyncssh

        conn = await asyncssh.connect(
            self.credentials["host"],
            port=int(self.credentials.get("port", 22)),
            username=self.credentials.get("username"),
            password=self.credentials.get("password"),
            known_hosts=None,
        )
        async with conn:
            sftp = await conn.start_sftp_client()
            remote_dir = self.remote_path.strip("/")
            current = ""
            for part in filter(None, remote_dir.split("/")):
                current = f"{current}/{part}" if current else part
                try:
                    await sftp.mkdir(current)
                except Exception:
                    pass
            remote_file = f"{remote_dir}/{os.path.basename(file_path)}" if remote_dir else os.path.basename(file_path)
            await sftp.put(file_path, remote_file)
            size = (await sftp.stat(remote_file)).size
        verified = size == os.path.getsize(file_path)
        return UploadResult(True, f"sftp://{self.credentials['host']}/{remote_file}", verified, "remote-size-check")

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        current = self.remote_path
        self.remote_path = "/".join(part for part in [current.strip("/"), directory.strip("/")] if part)
        try:
            await self.upload_file(temp_path, "", "")
        finally:
            self.remote_path = current


class SmbStorageAdapter(BaseStorageAdapter):
    storage_type = "smb"

    def build_remote(self, file_name: str) -> str:
        share = self.credentials["share"]
        prefix = self.remote_path.replace("/", "\\").strip("\\")
        suffix = f"\\{prefix}" if prefix else ""
        return f"\\\\{self.credentials['server']}\\{share}{suffix}\\{file_name}"

    def write_remote(self, file_path: str) -> int:
        import smbclient

        remote = self.build_remote(os.path.basename(file_path))
        smbclient.register_session(
            self.credentials["server"],
            username=self.credentials.get("username"),
            password=self.credentials.get("password"),
            port=int(self.credentials.get("port", 445)),
        )
        smbclient.makedirs(os.path.dirname(remote), exist_ok=True)
        with open(file_path, "rb") as src, smbclient.open_file(remote, mode="wb") as dst:
            dst.write(src.read())
        return int(smbclient.stat(remote).st_size)

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        size = await asyncio.to_thread(self.write_remote, file_path)
        verified = size == os.path.getsize(file_path)
        return UploadResult(True, self.build_remote(os.path.basename(file_path)), verified, "remote-size-check")

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        current = self.remote_path
        self.remote_path = "/".join(part for part in [current.strip("/"), directory.strip("/")] if part)
        try:
            await asyncio.to_thread(self.write_remote, temp_path)
        finally:
            self.remote_path = current
