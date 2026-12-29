# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Upload sessions of the cloud services. Each one shows the file only when it is complete, which makes a temporary
    name unnecessary. Google Drive, Dropbox, and S3 accept a file of unknown size; OneDrive needs the size in advance.
JA: クラウドサービスの分割送信。どのサービスも完成するまでファイルを表示しないため、仮の名前は要らない。Google Drive・
    Dropbox・S3 はサイズが未確定でも送信できるが、OneDrive は事前にサイズが必要になる。
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
from collections import deque
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from typing import Any

import httpx

from services.storage.http_io import (
    RETRY_DELAYS_SECONDS,
    is_retryable,
    raise_for_remote,
    transfer_client,
    with_retries,
)
from services.storage.streams import Journal, RemoteWriter, StoredFile

_MIB = 1024 * 1024


class _BufferedWriter(RemoteWriter):
    """
    EN: Collects data into fixed-size chunks and always holds back the last one, because services mark it as final.
    JA: 一定量ごとにまとめて送る。最後のかたまりは終端として送る必要があるため、常に 1 つ分を手元に残す。
    """

    chunk_bytes = 8 * _MIB

    def __init__(self) -> None:
        super().__init__()
        self._pending = bytearray()
        self._offset = 0

    def _send(self, data: bytes) -> None:
        self._pending += data
        while len(self._pending) > self.chunk_bytes:
            chunk = bytes(self._pending[: self.chunk_bytes])
            self._send_chunk(chunk)
            self._offset += len(chunk)
            del self._pending[: self.chunk_bytes]

    def _send_chunk(self, chunk: bytes) -> None:
        raise NotImplementedError


class DriveWriter(_BufferedWriter):
    """
    EN: Google Drive resumable upload. An unfinished session is invisible and expires by itself after a week.
    JA: Google Drive の再開可能なアップロード。未完了のセッションは表示されず、1 週間で自動的に失効する。
    """

    _URL = "https://www.googleapis.com/upload/drive/v3/files"

    def __init__(self, token: str, metadata: dict[str, Any], mime: str):
        super().__init__()
        self._client = transfer_client()
        try:
            response = self._client.post(
                self._URL,
                params={"uploadType": "resumable", "fields": "id,name,size,md5Checksum", "supportsAllDrives": "true"},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json; charset=UTF-8",
                    "X-Upload-Content-Type": mime,
                },
                content=json.dumps(metadata).encode("utf-8"),
            )
            raise_for_remote(response, "google_drive upload")
            self._session = response.headers.get("Location") or ""
            if not self._session:
                raise OSError("google_drive upload: no session URL was returned")
        except BaseException:
            self._client.close()
            raise

    def _put(self, chunk: bytes, total: int | None) -> dict[str, Any] | None:
        start, end = self._offset, self._offset + len(chunk)
        position = start
        total_text = "*" if total is None else str(total)
        for attempt in range(len(RETRY_DELAYS_SECONDS) + 1):
            try:
                if position < end:
                    content_range = f"bytes {position}-{end - 1}/{total_text}"
                    response = self._client.put(
                        self._session, headers={"Content-Range": content_range}, content=chunk[position - start :]
                    )
                else:
                    response = self._query(total_text)
                if is_retryable(response):
                    time.sleep(RETRY_DELAYS_SECONDS[min(attempt, len(RETRY_DELAYS_SECONDS) - 1)])
                    response = self._query(total_text)
            except httpx.TransportError:
                time.sleep(RETRY_DELAYS_SECONDS[min(attempt, len(RETRY_DELAYS_SECONDS) - 1)])
                try:
                    response = self._query(total_text)
                except httpx.TransportError:
                    continue
            if response.status_code in (200, 201):
                return response.json()
            if response.status_code != 308:
                raise_for_remote(response, "google_drive upload")
                raise OSError(f"google_drive upload: unexpected HTTP {response.status_code}")
            received = re.match(r"bytes=0-(\d+)", response.headers.get("Range") or "")
            position = max(start, int(received.group(1)) + 1 if received else 0)
            if position >= end and total is None:
                return None
        raise OSError("google_drive upload: the connection kept failing")

    def _query(self, total_text: str) -> httpx.Response:
        return self._client.put(self._session, headers={"Content-Range": f"bytes */{total_text}"}, content=b"")

    def _send_chunk(self, chunk: bytes) -> None:
        if self._put(chunk, None) is not None:
            raise OSError("google_drive upload: the session ended early")

    def commit(self, *, md5: str = "", sha256: str = "") -> StoredFile:
        data = self._put(bytes(self._pending), self.size)
        self._client.close()
        if not data or not data.get("id"):
            raise OSError("google_drive upload: the upload did not finish")
        remote_md5 = str(data.get("md5Checksum") or "")
        file_id = str(data["id"])
        if md5 and remote_md5 and remote_md5 != md5:
            raise OSError("google_drive upload: checksum mismatch")
        size = data.get("size")
        return StoredFile(
            file_id, f"gdrive://{file_id}", int(size) if size is not None else None, bool(md5 and remote_md5)
        )

    def abort(self) -> None:
        try:
            self._client.delete(self._session)
        except httpx.HTTPError:
            pass
        finally:
            self._client.close()


class OneDriveWriter(_BufferedWriter):
    """
    EN: OneDrive upload session, which must be told the exact size before the first byte.
    JA: OneDrive のアップロードセッション。最初の 1 バイトを送る前に、正確なサイズを伝える必要がある。
    """

    # EN: Chunks must be a multiple of 320 KiB. JA: 320 KiB の倍数で送る必要がある。
    chunk_bytes = 32 * 320 * 1024

    def __init__(self, token: str, create_url: str, total_size: int):
        super().__init__()
        self._total = int(total_size)
        self._client = transfer_client()
        try:
            response = self._client.post(
                create_url,
                headers={"Authorization": f"Bearer {token}"},
                json={"item": {"@microsoft.graph.conflictBehavior": "replace"}},
            )
            raise_for_remote(response, "onedrive upload")
            self._session = str(response.json()["uploadUrl"])
        except BaseException:
            self._client.close()
            raise

    def _put(self, chunk: bytes) -> dict[str, Any] | None:
        start, end = self._offset, self._offset + len(chunk)
        position = start
        for attempt in range(len(RETRY_DELAYS_SECONDS) + 1):
            try:
                response = self._client.put(
                    self._session,
                    headers={"Content-Range": f"bytes {position}-{end - 1}/{self._total}"},
                    content=chunk[position - start :],
                )
            except httpx.TransportError:
                response = None
            if response is not None and response.status_code in (200, 201):
                return response.json()
            if response is not None and response.status_code == 202:
                return None
            if response is not None and response.status_code != 416 and not is_retryable(response):
                raise_for_remote(response, "onedrive upload")
            time.sleep(RETRY_DELAYS_SECONDS[min(attempt, len(RETRY_DELAYS_SECONDS) - 1)])
            position = max(start, self._received(position))
            if position >= end:
                return None
        raise OSError("onedrive upload: the connection kept failing")

    def _received(self, fallback: int) -> int:
        try:
            state = self._client.get(self._session)
            expected = (state.json() or {}).get("nextExpectedRanges") or []
            return int(str(expected[0]).split("-", 1)[0])
        except (httpx.HTTPError, ValueError, IndexError):
            return fallback

    def _send_chunk(self, chunk: bytes) -> None:
        self._put(chunk)

    def commit(self, *, md5: str = "", sha256: str = "") -> StoredFile:
        if self.size != self._total:
            raise OSError(f"onedrive upload: expected {self._total} bytes, got {self.size}")
        data = self._put(bytes(self._pending))
        self._client.close()
        if not data or not data.get("id"):
            raise OSError("onedrive upload: the upload did not finish")
        return onedrive_stored_file(data, sha256)

    def abort(self) -> None:
        try:
            self._client.delete(self._session)
        except httpx.HTTPError:
            pass
        finally:
            self._client.close()


def onedrive_stored_file(data: dict[str, Any], sha256: str) -> StoredFile:
    """
    EN: Build the result from a finished item, comparing SHA-256 for the accounts whose service reports it.
    JA: 完成した項目から結果を作る。SHA-256 を返す種類のアカウントでは、その値も照合する。
    """
    remote_sha = str((((data.get("file") or {}).get("hashes")) or {}).get("sha256Hash") or "").lower()
    if sha256 and remote_sha and remote_sha != sha256.lower():
        raise OSError("onedrive upload: checksum mismatch")
    size = data.get("size")
    return StoredFile(
        str(data.get("id") or ""),
        str(data.get("webUrl") or data.get("name") or ""),
        int(size) if size is not None else None,
        bool(sha256 and remote_sha),
    )


class DropboxContentHash:
    """
    EN: Dropbox checksum: the SHA-256 of the SHA-256 digests of consecutive 4 MiB blocks.
    JA: Dropbox のチェックサム。4 MiB ごとの SHA-256 をつなげたものの SHA-256。
    """

    _BLOCK = 4 * _MIB

    def __init__(self) -> None:
        self._overall = hashlib.sha256()
        self._block = hashlib.sha256()
        self._filled = 0

    def update(self, data: bytes) -> None:
        view = memoryview(data)
        while view:
            part = view[: self._BLOCK - self._filled]
            self._block.update(part)
            self._filled += len(part)
            view = view[len(part) :]
            if self._filled == self._BLOCK:
                self._overall.update(self._block.digest())
                self._block, self._filled = hashlib.sha256(), 0

    def hexdigest(self) -> str:
        overall = self._overall.copy()
        if self._filled:
            overall.update(self._block.digest())
        return overall.hexdigest()


class DropboxWriter(_BufferedWriter):
    """
    EN: Dropbox upload session. Long uploads may outlive the access token, so refresh_token supplies a new one.
    JA: Dropbox のアップロードセッション。長い送信では途中でトークンが失効し得るため、refresh_token で取り直す。
    """

    _BASE = "https://content.dropboxapi.com/2/files/upload_session"

    def __init__(self, token: str, path: str, refresh_token: Callable[[], str]):
        super().__init__()
        self._token = token
        self._path = path
        self._refresh_token = refresh_token
        self._hash = DropboxContentHash()
        self._client = transfer_client()
        try:
            self._session = str(self._call("start", {"close": False}, b"").json()["session_id"])
        except BaseException:
            self._client.close()
            raise

    def _call(self, action: str, argument: dict[str, Any], content: bytes) -> httpx.Response:
        def _send() -> httpx.Response:
            return self._client.post(
                f"{self._BASE}/{action}",
                headers={
                    "Authorization": f"Bearer {self._token}",
                    "Dropbox-API-Arg": json.dumps(argument),
                    "Content-Type": "application/octet-stream",
                },
                content=content,
            )

        response = with_retries(_send)
        if response.status_code == 401:
            self._token = self._refresh_token() or self._token
            response = with_retries(_send)
        if response.status_code == 409 and action == "append_v2":
            # EN: A repeated request whose first attempt did arrive is reported as an offset that is already ahead.
            # JA: 実は届いていたリクエストを繰り返すと、すでに先へ進んだ位置として報告される。
            detail = response.json().get("error") or {}
            if (detail.get("correct_offset") or 0) == self._offset + len(content):
                return response
        raise_for_remote(response, "dropbox upload")
        return response

    def _send_chunk(self, chunk: bytes) -> None:
        self._hash.update(chunk)
        self._call("append_v2", {"cursor": {"session_id": self._session, "offset": self._offset}, "close": False}, chunk)

    def commit(self, *, md5: str = "", sha256: str = "") -> StoredFile:
        last = bytes(self._pending)
        self._hash.update(last)
        argument = {
            "cursor": {"session_id": self._session, "offset": self._offset},
            "commit": {"path": self._path, "mode": "overwrite"},
        }
        data = self._call("finish", argument, last).json()
        self._client.close()
        remote_hash = str(data.get("content_hash") or "")
        if remote_hash and remote_hash != self._hash.hexdigest():
            raise OSError("dropbox upload: checksum mismatch")
        size = data.get("size")
        return StoredFile(
            str(data.get("id") or self._path),
            f"dropbox://{self._path}",
            int(size) if size is not None else None,
            bool(remote_hash),
        )

    def abort(self) -> None:
        # EN: Unfinished sessions are never shown and need no cleanup.
        # JA: 未完了のセッションは表示されないため、後始末は要らない。
        self._client.close()


@contextmanager
def s3_errors() -> Iterator[None]:
    """
    EN: Translate boto3 errors into the exceptions that name their cause.
    JA: boto3 のエラーを、原因が分かる例外に読み替える。
    """
    from botocore.exceptions import BotoCoreError, ClientError

    try:
        yield
    except ClientError as exc:
        code = str((exc.response or {}).get("Error", {}).get("Code", ""))
        if code in {"404", "NoSuchKey", "NoSuchUpload", "NotFound"}:
            raise FileNotFoundError(f"s3: {code}") from exc
        if code in {"401", "403", "AccessDenied", "InvalidAccessKeyId", "SignatureDoesNotMatch", "ExpiredToken"}:
            raise PermissionError(f"s3: {code}") from exc
        raise OSError(f"s3: {exc}") from exc
    except BotoCoreError as exc:
        raise OSError(f"s3: {exc}") from exc


class S3Writer(RemoteWriter):
    """
    EN: S3 multipart upload. Unfinished parts are invisible but billed, so the upload ID goes to the journal first.
    JA: S3 のマルチパートアップロード。未完了のパートは見えないまま課金されるため、最初にアップロード ID を記録する。
    """

    MIN_PART = 8 * _MIB
    MAX_PARTS = 10_000
    _PARALLEL = 3

    def __init__(
        self,
        client: Any,
        bucket: str,
        key: str,
        *,
        journal: Journal,
        size_hint: int = 0,
        single_put_limit: int = 16 * _MIB,
        extra: dict[str, Any] | None = None,
    ):
        super().__init__()
        self._client = client
        self._bucket = bucket
        self._key = key
        self._journal = journal
        self._extra = dict(extra or {})
        self._part_bytes = self.part_size(size_hint)
        self._limit = max(self._part_bytes, int(single_put_limit))
        self._pending = bytearray()
        self._upload_id = ""
        self._parts: list[dict[str, Any]] = []
        self._pool: ThreadPoolExecutor | None = None
        self._running: deque[Future[dict[str, Any]]] = deque()

    @classmethod
    def part_size(cls, size_hint: int) -> int:
        """
        EN: Choose parts large enough that even an archive bigger than expected stays below the limit of 10,000.
        JA: 想定より大きなアーカイブでも上限の 10,000 個に収まる大きさを選ぶ。
        """
        needed = math.ceil(max(0, size_hint) * 1.2 / cls.MAX_PARTS / _MIB) * _MIB
        return max(cls.MIN_PART, needed)

    def _start(self) -> None:
        response = self._client.create_multipart_upload(Bucket=self._bucket, Key=self._key, **self._extra)
        self._upload_id = str(response["UploadId"])
        self._journal({"kind": "multipart", "key": self._key, "upload_id": self._upload_id})
        self._pool = ThreadPoolExecutor(max_workers=self._PARALLEL, thread_name_prefix="s3-part")

    def _upload_part(self, number: int, body: bytes) -> dict[str, Any]:
        response = self._client.upload_part(
            Bucket=self._bucket, Key=self._key, UploadId=self._upload_id, PartNumber=number, Body=body
        )
        part = {"PartNumber": number, "ETag": response["ETag"]}
        # EN: Checksums that boto3 added to the part have to be repeated when the upload is completed.
        # JA: boto3 がパートに付けたチェックサムは、完了時にも同じ値を渡す必要がある。
        part.update({name: value for name, value in response.items() if name.startswith("Checksum") and name != "ChecksumType"})
        return part

    def _submit(self, body: bytes) -> None:
        if self._pool is None:
            self._start()
        assert self._pool is not None
        while len(self._running) >= self._PARALLEL:
            self._parts.append(self._running.popleft().result())
        number = len(self._parts) + len(self._running) + 1
        if number > self.MAX_PARTS:
            raise OSError("s3 upload: the archive needs more than 10,000 parts")
        self._running.append(self._pool.submit(self._upload_part, number, body))

    def _send(self, data: bytes) -> None:
        self._pending += data
        if self._pool is None and len(self._pending) <= self._limit:
            return
        with s3_errors():
            while len(self._pending) > self._part_bytes:
                self._submit(bytes(self._pending[: self._part_bytes]))
                del self._pending[: self._part_bytes]

    def commit(self, *, md5: str = "", sha256: str = "") -> StoredFile:
        with s3_errors():
            return self._finish()

    def _finish(self) -> StoredFile:
        if self._pool is None:
            self._client.put_object(Bucket=self._bucket, Key=self._key, Body=bytes(self._pending), **self._extra)
        else:
            self._submit(bytes(self._pending))
            while self._running:
                self._parts.append(self._running.popleft().result())
            self._pool.shutdown()
            self._client.complete_multipart_upload(
                Bucket=self._bucket, Key=self._key, UploadId=self._upload_id, MultipartUpload={"Parts": self._parts}
            )
        self._pending.clear()
        head = self._client.head_object(Bucket=self._bucket, Key=self._key)
        return StoredFile(self._key, f"s3://{self._bucket}/{self._key}", int(head["ContentLength"]))

    def abort(self) -> None:
        self._pending.clear()
        if self._pool is not None:
            self._pool.shutdown(wait=True, cancel_futures=True)


__all__ = [
    "DriveWriter",
    "DropboxContentHash",
    "DropboxWriter",
    "OneDriveWriter",
    "S3Writer",
    "onedrive_stored_file",
    "s3_errors",
]
