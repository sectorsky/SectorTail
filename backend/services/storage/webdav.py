# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: WebDAV storage adapter with SSRF-guarded endpoint validation and XXE-safe XML directory parsing.
JA: SSRF 検証および XXE 対策済み XML 解析を備えた WebDAV 外部ストレージアダプタ。
"""

from __future__ import annotations

import asyncio
import os
import queue
import threading
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import quote, unquote, urlparse

import httpx

from services.storage.base import (
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    RemoteRef,
)
from services.storage.http_io import HttpRangeReader, raise_for_remote, stream_to_sink, transfer_client
from services.storage.streams import (
    IDLE_TIMEOUT_SECONDS,
    ByteSink,
    Journal,
    RangeReader,
    RemoteWriter,
    RenameUnsupportedError,
    StoredFile,
    partial_name,
)
from services.storage.url_guard import validate_storage_url

_MAX_XML_BYTES = 2 * 1024 * 1024

_PROPFIND_BODY = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<D:propfind xmlns:D="DAV:">'
    "<D:prop><D:resourcetype/><D:getcontentlength/><D:getlastmodified/></D:prop>"
    "</D:propfind>"
)


def parse_safe_dav_xml(payload: bytes) -> ET.Element:
    """
    EN: Parse WebDAV XML payload after rejecting oversized documents and prohibited DOCTYPE/ENTITY declarations.
    JA: 巨大ペイロードおよび DOCTYPE / ENTITY 宣言を拒否した上で WebDAV XML 応答を安全にパースする。
    """
    if len(payload) > _MAX_XML_BYTES:
        raise ValueError("Unsafe WebDAV XML payload size")
    lower = payload.lower()
    if b"<!doctype" in lower or b"<!entity" in lower:
        raise ValueError("Prohibited XML DOCTYPE or ENTITY declaration")
    return ET.fromstring(payload)


def _join_dav_url(base_url: str, *parts: str) -> str:
    clean_base = base_url.rstrip("/")
    segs: list[str] = []
    for part in parts:
        for seg in str(part or "").replace("\\", "/").split("/"):
            if seg and seg != "." and seg != "..":
                segs.append(quote(seg, safe="-_.~"))
    if not segs:
        return f"{clean_base}/"
    return f"{clean_base}/{'/'.join(segs)}"


def _build_dav_client_kwargs(creds: dict[str, Any]) -> dict[str, Any]:
    username = str(creds.get("username") or "").strip()
    secret = str(creds.get("password") or creds.get("app_password") or creds.get("token") or "")
    verify_ssl = bool(creds.get("verify_ssl", True))
    kwargs: dict[str, Any] = {
        "verify": verify_ssl,
        "follow_redirects": False,
        "timeout": httpx.Timeout(30.0, read=180.0),
    }
    if username or secret:
        kwargs["auth"] = (username, secret)
    return kwargs


def _dav_dir_urls(base_url: str, dir_rel: str) -> list[str]:
    urls: list[str] = []
    cur = base_url.rstrip("/")
    for seg in str(dir_rel or "").replace("\\", "/").split("/"):
        if seg and seg not in {".", ".."}:
            cur = f"{cur}/{quote(seg, safe='-_.~')}"
            urls.append(f"{cur}/")
    return urls


def _check_mkcol(response: httpx.Response, url: str) -> None:
    # EN: 301, 405, and 409 are how servers report a folder that already exists.
    # JA: 301・405・409 は、フォルダがすでに存在することを示す応答として使われる。
    if response.status_code >= 400 and response.status_code not in {405, 409}:
        raise OSError(f"WebDAV MKCOL failed ({response.status_code}) at {url}")


def _same_origin(first: str, second: str) -> bool:
    a, b = urlparse(first), urlparse(second)
    ports = [p.port or (443 if p.scheme.lower() == "https" else 80) for p in (a, b)]
    return (
        a.scheme.lower() == b.scheme.lower()
        and (a.hostname or "").lower() == (b.hostname or "").lower()
        and ports[0] == ports[1]
    )


def _extract_dav_text(element: ET.Element, tag_suffix: str) -> str:
    for node in element.iter():
        if node.tag.endswith(f"}}{tag_suffix}") or node.tag == tag_suffix:
            return (node.text or "").strip()
    return ""


def _is_dav_collection(element: ET.Element) -> bool:
    for node in element.iter():
        if node.tag.endswith("}collection") or node.tag == "collection":
            return True
    return False


class WebDavWriter(RemoteWriter):
    """
    EN: Feeds a single PUT request from a queue, because the archive is produced piece by piece in another thread.
    JA: アーカイブは別のスレッドで少しずつ作られるため、キューを通して 1 つの PUT リクエストへ流し込む。
    """

    def __init__(self, adapter: WebDavStorageAdapter, name: str, *, journal: Journal, total: int | None, temporary: bool):
        super().__init__()
        self._adapter = adapter
        self._key = "/".join(part for part in [adapter.folder, name] if part)
        self._temp_key = "/".join(part for part in [adapter.folder, partial_name(name)] if part) if temporary else self._key
        base = adapter._base_url()
        self._url = _join_dav_url(base, self._key)
        self._temp_url = _join_dav_url(base, self._temp_key)
        self._queue: queue.Queue[bytes | None] = queue.Queue(maxsize=4)
        self._error: BaseException | None = None
        self._stopped = threading.Event()
        self._client = adapter.client()
        try:
            for url in _dav_dir_urls(base, adapter.folder):
                _check_mkcol(self._client.request("MKCOL", url), url)
        except BaseException:
            self._client.close()
            raise
        journal({"kind": "file", "path": self._temp_key})
        headers = {"Content-Length": str(total)} if total is not None else {}
        self._thread = threading.Thread(target=self._put, args=(headers,), name="webdav-put", daemon=True)
        self._thread.start()

    def _chunks(self):
        while (chunk := self._queue.get()) is not None:
            if self._stopped.is_set():
                raise OSError("webdav upload: stopped")
            yield chunk

    def _put(self, headers: dict[str, str]) -> None:
        try:
            response = self._client.put(self._temp_url, content=self._chunks(), headers=headers)
            raise_for_remote(response, "webdav PUT")
            if response.status_code not in {200, 201, 204}:
                raise OSError(f"webdav PUT failed: HTTP {response.status_code}")
        except BaseException as exc:  # noqa: BLE001
            self._error = exc
        finally:
            self._stopped.set()

    def _enqueue(self, item: bytes | None) -> None:
        deadline = time.monotonic() + IDLE_TIMEOUT_SECONDS
        while not self._stopped.is_set():
            try:
                self._queue.put(item, timeout=0.5)
                return
            except queue.Full:
                if time.monotonic() > deadline:
                    raise OSError("webdav upload: the server stopped accepting data") from None

    def _send(self, data: bytes) -> None:
        self._enqueue(data)
        if self._stopped.is_set():
            raise OSError(f"webdav upload error: {self._error or 'the server closed the request early'}")

    def commit(self, *, md5: str = "", sha256: str = "") -> StoredFile:
        self._enqueue(None)
        self._thread.join()
        try:
            if self._error is not None:
                raise OSError(f"webdav upload error: {self._error}")
            size = self._adapter.remote_size(self._client, self._temp_url)
            if self._temp_url != self._url and size in (None, self.size):
                headers = {"Destination": self._url, "Overwrite": "T"}
                response = self._client.request("MOVE", self._temp_url, headers=headers)
                if response.status_code in {405, 501}:
                    raise RenameUnsupportedError("webdav MOVE is not supported")
                raise_for_remote(response, "webdav MOVE")
            return StoredFile(self._key, self._url, size)
        finally:
            self._client.close()

    def abort(self) -> None:
        self._stopped.set()
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        self._thread.join(timeout=5)
        self._client.close()


class WebDavStorageAdapter(BaseStorageAdapter):
    """
    EN: Storage adapter supporting Nextcloud, ownCloud, Synology NAS, and generic WebDAV servers.
    JA: Nextcloud / ownCloud / Synology NAS および汎用 WebDAV サーバーに対応する外部ストレージアダプタ。
    """

    storage_type = "webdav"
    required_credentials: tuple[str, ...] = ("url", "username", "password")
    direct_write = True
    range_read = True

    @property
    def folder(self) -> str:
        return (self.remote_path or "").strip("/")

    def client(self) -> httpx.Client:
        kwargs = _build_dav_client_kwargs(self.credentials)
        kwargs["timeout"] = httpx.Timeout(IDLE_TIMEOUT_SECONDS, connect=30.0)
        return transfer_client(**kwargs)

    def _base_url(self) -> str:
        raw = str(
            self.credentials.get("url")
            or self.credentials.get("endpoint_url")
            or self.credentials.get("base_url")
            or ""
        ).strip()
        return validate_storage_url(raw).rstrip("/")

    async def test_connection(self) -> ConnectionTestResult:
        start = time.monotonic()
        try:
            base_url = self._base_url()
        except ValueError as exc:
            return ConnectionTestResult(False, str(exc), 0, "error")

        username = str(self.credentials.get("username") or "").strip()
        secret = str(self.credentials.get("password") or self.credentials.get("app_password") or self.credentials.get("token") or "")
        if not username or not secret:
            return ConnectionTestResult(False, "missing credentials", 0, "not_configured")

        target_url = _join_dav_url(base_url, self.remote_path)
        kwargs = _build_dav_client_kwargs(self.credentials)
        try:
            async with httpx.AsyncClient(**kwargs) as client:
                resp = await client.request(
                    "PROPFIND",
                    target_url,
                    headers={"Depth": "0", "Content-Type": "application/xml; charset=utf-8"},
                    content=_PROPFIND_BODY,
                )
            latency = int((time.monotonic() - start) * 1000)
            if resp.status_code in {200, 204, 207}:
                parse_safe_dav_xml(resp.content or b"<multistatus/>")
                return ConnectionTestResult(True, "WebDAV reachable", latency, "authenticated")
            auth_state = "unauthorized" if resp.status_code in {401, 403} else "error"
            return ConnectionTestResult(False, f"WebDAV HTTP {resp.status_code}", latency, auth_state)
        except Exception as exc:  # noqa: BLE001
            return ConnectionTestResult(False, str(exc), 0, "error")

    async def list_directory(self, path: str | None = None) -> BrowseResult:
        base_url = self._base_url()
        target_rel = (path if path is not None else self.remote_path or "").strip("/")
        target_url = _join_dav_url(base_url, target_rel)
        base_path = urlparse(base_url).path.rstrip("/")
        req_path = urlparse(target_url).path.rstrip("/")

        async with httpx.AsyncClient(**_build_dav_client_kwargs(self.credentials)) as client:
            resp = await client.request(
                "PROPFIND",
                target_url,
                headers={"Depth": "1", "Content-Type": "application/xml; charset=utf-8"},
                content=_PROPFIND_BODY,
            )
            if resp.status_code not in {200, 207}:
                raise ValueError(f"WebDAV PROPFIND failed with HTTP {resp.status_code}")

        root = parse_safe_dav_xml(resp.content)
        entries: list[RemoteEntry] = []
        for elem in root.iter():
            if not (elem.tag.endswith("}response") or elem.tag == "response"):
                continue
            href = unquote(_extract_dav_text(elem, "href")).rstrip("/")
            if not href or href == req_path:
                continue
            rel_item = href
            if base_path and rel_item.startswith(base_path):
                rel_item = rel_item[len(base_path) :]
            rel_item = rel_item.strip("/")
            if not rel_item or rel_item == target_rel:
                continue
            is_dir = _is_dav_collection(elem)
            size_text = _extract_dav_text(elem, "getcontentlength")
            mod_text = _extract_dav_text(elem, "getlastmodified")
            modified = 0.0
            if mod_text:
                try:
                    modified = parsedate_to_datetime(mod_text).timestamp()
                except (TypeError, ValueError):
                    modified = 0.0
            entries.append(
                RemoteEntry(
                    name=rel_item.split("/")[-1],
                    path=rel_item,
                    is_dir=is_dir,
                    size=0 if is_dir else int(size_text or 0),
                    modified=modified,
                    display_path=f"webdav://{rel_item}",
                )
            )
        parent = "/".join(target_rel.split("/")[:-1]) if target_rel else None
        return BrowseResult(current=target_rel, parent=parent, entries=entries)

    def open_writer(
        self,
        name: str,
        *,
        journal: Journal,
        loop: asyncio.AbstractEventLoop,
        total_size: int | None = None,
        size_hint: int = 0,
        temporary: bool = True,
        checksums: dict[str, str] | None = None,
    ) -> RemoteWriter:
        return WebDavWriter(self, os.path.basename(name), journal=journal, total=total_size, temporary=temporary)

    def remote_size(self, client: httpx.Client, url: str) -> int | None:
        """
        EN: Return the size of a stored file, or None when the server does not report one.
        JA: 保存済みファイルのサイズを返す。サーバーが返さない場合は None とする。
        """
        head = client.head(url, headers={"Accept-Encoding": "identity"})
        raise_for_remote(head, "webdav HEAD")
        length = head.headers.get("Content-Length") or ""
        if length.isdigit():
            return int(length)
        found = client.request(
            "PROPFIND", url, headers={"Depth": "0", "Content-Type": "application/xml; charset=utf-8"}, content=_PROPFIND_BODY
        )
        if found.status_code != 207:
            return None
        length = _extract_dav_text(parse_safe_dav_xml(found.content), "getcontentlength")
        return int(length) if length.isdigit() else None

    def _ref_url(self, ref: RemoteRef) -> str:
        base_url = self._base_url()
        raw = ref.file_id.strip()
        if raw.startswith(("http://", "https://")):
            if not _same_origin(base_url, validate_storage_url(raw)):
                raise ValueError("i18n:api.storage.unsafe_endpoint_url")
            return raw
        return _join_dav_url(base_url, raw) if raw else _join_dav_url(base_url, self.folder, os.path.basename(ref.filename))

    def open_reader(self, ref: RemoteRef, loop: asyncio.AbstractEventLoop) -> RangeReader:
        url = self._ref_url(ref)
        client = self.client()
        try:
            size = self.remote_size(client, url)
            if size is None:
                raise OSError("webdav: the server does not report the file size")
            return HttpRangeReader(client, url, size, what="webdav download", headers={"Accept-Encoding": "identity"})
        except BaseException:
            client.close()
            raise

    def fetch(self, ref: RemoteRef, sink: ByteSink, loop: asyncio.AbstractEventLoop) -> None:
        url = self._ref_url(ref)
        with self.client() as client:
            stream_to_sink(client, "GET", url, sink, what="webdav download", headers={"Accept-Encoding": "identity"})

    async def discard_partial(self, entry: dict[str, Any]) -> bool:
        return await self.delete_file(str(entry.get("path") or ""))

    async def free_bytes(self) -> int | None:
        body = (
            '<?xml version="1.0" encoding="utf-8"?><D:propfind xmlns:D="DAV:"><D:prop>'
            "<D:quota-available-bytes/></D:prop></D:propfind>"
        )
        headers = {"Depth": "0", "Content-Type": "application/xml; charset=utf-8"}
        try:
            async with httpx.AsyncClient(**_build_dav_client_kwargs(self.credentials)) as client:
                url = _join_dav_url(self._base_url(), self.folder)
                response = await client.request("PROPFIND", url, headers=headers, content=body)
            value = _extract_dav_text(parse_safe_dav_xml(response.content), "quota-available-bytes")
        except (httpx.HTTPError, ET.ParseError, ValueError):
            return None
        # EN: Negative values mean "unlimited" or "unknown" on Nextcloud.
        # JA: Nextcloud では、負の値が「無制限」や「不明」を表す。
        return int(value) if value.isdigit() else None

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        try:
            base_url = self._base_url()
        except ValueError:
            return False
        raw = str(file_id_or_path or "").strip()
        if raw.startswith("http://") or raw.startswith("https://"):
            target_url = validate_storage_url(raw)
            if not _same_origin(base_url, target_url):
                return False
        elif raw:
            target_url = _join_dav_url(base_url, raw)
        elif remote_filename:
            target_url = _join_dav_url(base_url, self.remote_path, os.path.basename(remote_filename))
        else:
            return False
        try:
            async with httpx.AsyncClient(**_build_dav_client_kwargs(self.credentials)) as client:
                resp = await client.delete(target_url)
                return resp.status_code in {200, 202, 204, 404}
        except Exception:  # noqa: BLE001
            return False


async def webdav_check_exists(creds: dict[str, Any], remote_key: str) -> tuple[bool | None, str | None, int | None]:
    """
    EN: Probe WebDAV object existence and byte size via HEAD request.
    JA: WebDAV 上の対象ファイルの存在とバイトサイズを HEAD リクエストで確認する。
    """
    if not remote_key:
        return (None, "unsupported", None)
    try:
        adapter = WebDavStorageAdapter({"credentials": creds})
        base_url = adapter._base_url()
    except ValueError:
        return (None, "unauthorized", None)
    target_url = _join_dav_url(base_url, remote_key)
    try:
        async with httpx.AsyncClient(**_build_dav_client_kwargs(creds)) as client:
            resp = await client.head(target_url)
        if resp.status_code == 200:
            cl = resp.headers.get("Content-Length")
            return (True, None, int(cl) if cl and cl.isdigit() else None)
        if resp.status_code == 404:
            return (False, "missing", None)
        if resp.status_code in {401, 403}:
            return (None, "unauthorized", None)
        return (None, "network_error", None)
    except Exception:  # noqa: BLE001
        return (None, "network_error", None)
