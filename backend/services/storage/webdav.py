# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: WebDAV storage adapter with SSRF-guarded endpoint validation and XXE-safe XML directory parsing.
JA: SSRF 検証および XXE 対策済み XML 解析を備えた WebDAV 外部ストレージアダプタ。
"""

from __future__ import annotations

import os
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlparse

import httpx

from services.storage.base import (
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    UploadResult,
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


async def _ensure_dav_dirs(client: httpx.AsyncClient, base_url: str, dir_rel: str) -> None:
    cur = base_url.rstrip("/")
    for seg in str(dir_rel or "").replace("\\", "/").split("/"):
        if not seg or seg in {".", ".."}:
            continue
        cur = f"{cur}/{quote(seg, safe='-_.~')}"
        resp = await client.request("MKCOL", f"{cur}/")
        if resp.status_code not in {200, 201, 204, 301, 405, 409}:
            if resp.status_code >= 400:
                raise RuntimeError(f"WebDAV MKCOL failed ({resp.status_code}) at {cur}/")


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


class WebDavStorageAdapter(BaseStorageAdapter):
    """
    EN: Storage adapter supporting Nextcloud, ownCloud, Synology NAS, and generic WebDAV servers.
    JA: Nextcloud / ownCloud / Synology NAS および汎用 WebDAV サーバーに対応する外部ストレージアダプタ。
    """

    storage_type = "webdav"
    required_credentials: tuple[str, ...] = ("url", "username", "password")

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

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        try:
            base_url = self._base_url()
        except ValueError as exc:
            return UploadResult(False, "", False, str(exc))

        filename = os.path.basename(file_path)
        remote_dir = (self.remote_path or "").strip("/")
        rel_key = "/".join(part for part in [remote_dir, filename] if part)
        target_url = _join_dav_url(base_url, rel_key)
        expected_size = os.path.getsize(file_path)

        async def _iter_chunks():
            with open(file_path, "rb") as fh:
                while chunk := fh.read(1024 * 1024):
                    yield chunk

        try:
            async with httpx.AsyncClient(**_build_dav_client_kwargs(self.credentials)) as client:
                if remote_dir:
                    await _ensure_dav_dirs(client, base_url, remote_dir)
                put_resp = await client.put(target_url, content=_iter_chunks())
                if put_resp.status_code not in {200, 201, 204}:
                    return UploadResult(False, target_url, False, f"webdav PUT failed: HTTP {put_resp.status_code}")
                head_resp = await client.head(target_url)
                remote_len_hdr = head_resp.headers.get("Content-Length") if head_resp.status_code == 200 else None
                verified = (int(remote_len_hdr) == expected_size) if remote_len_hdr is not None else True
                return UploadResult(True, target_url, verified, "webdav-put", file_id=rel_key)
        except Exception as exc:  # noqa: BLE001
            return UploadResult(False, "", False, f"webdav upload error: {exc}")

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        base_url = self._base_url()
        remote_dir = "/".join(p for p in [(self.remote_path or "").strip("/"), directory.strip("/")] if p)
        target_url = _join_dav_url(base_url, remote_dir, os.path.basename(temp_path))
        data = Path(temp_path).read_bytes()
        async with httpx.AsyncClient(**_build_dav_client_kwargs(self.credentials)) as client:
            if remote_dir:
                await _ensure_dav_dirs(client, base_url, remote_dir)
            resp = await client.put(target_url, content=data)
            if resp.status_code >= 400:
                raise RuntimeError(f"WebDAV temp upload failed: HTTP {resp.status_code}")

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        try:
            base_url = self._base_url()
        except ValueError:
            return False
        raw = str(file_id_or_path or "").strip()
        if raw.startswith("http://") or raw.startswith("https://"):
            validated = validate_storage_url(raw)
            base_p = urlparse(base_url)
            tgt_p = urlparse(validated)
            if (
                base_p.scheme.lower() != tgt_p.scheme.lower()
                or (base_p.hostname or "").lower() != (tgt_p.hostname or "").lower()
                or (base_p.port or (443 if base_p.scheme.lower() == "https" else 80))
                != (tgt_p.port or (443 if tgt_p.scheme.lower() == "https" else 80))
            ):
                return False
            target_url = validated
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


async def webdav_download_file(destination: dict[str, Any], remote_key: str, local_path: str) -> None:
    """
    EN: Stream-download a remote WebDAV archive to a local path with SSRF endpoint validation.
    JA: SSRF 検証付きで WebDAV サーバーからローカルパスへアーカイブをストリームダウンロードする。
    """
    adapter = WebDavStorageAdapter(destination)
    base_url = adapter._base_url()
    if remote_key.startswith(("http://", "https://")):
        validated = validate_storage_url(remote_key)
        base_p = urlparse(base_url)
        tgt_p = urlparse(validated)
        if (
            base_p.scheme.lower() != tgt_p.scheme.lower()
            or (base_p.hostname or "").lower() != (tgt_p.hostname or "").lower()
            or (base_p.port or (443 if base_p.scheme.lower() == "https" else 80))
            != (tgt_p.port or (443 if tgt_p.scheme.lower() == "https" else 80))
        ):
            raise ValueError("i18n:api.storage.unsafe_endpoint_url")
        target_url = validated
    else:
        target_url = _join_dav_url(base_url, remote_key)
    async with httpx.AsyncClient(**_build_dav_client_kwargs(adapter.credentials)) as client:
        async with client.stream("GET", target_url) as resp:
            if resp.status_code >= 400:
                raise FileNotFoundError(f"WebDAV download HTTP {resp.status_code}")
            with open(local_path, "wb") as out_fh:
                async for chunk in resp.aiter_bytes(1024 * 1024):
                    out_fh.write(chunk)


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
