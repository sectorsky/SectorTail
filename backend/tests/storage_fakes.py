# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Stand-ins for every backup destination. The adapters speak their real protocols against small servers, except for
    SMB, whose client library is replaced by one that works on a folder.
JA: すべてのバックアップ保存先の代役。アダプタは小さなサーバーに対して本物のプロトコルで通信する。SMB だけは、クライアント
    ライブラリをフォルダ上で動くものに置き換える。
"""

from __future__ import annotations

import asyncio
import datetime
import hashlib
import json
import re
import shutil
import socket
import socketserver
import ssl
import sys
import threading
import time
import types
import uuid
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse
from xml.sax.saxutils import escape

import httpx

ALL_KINDS = ("local", "google_drive", "s3", "onedrive", "dropbox", "ftp", "ftps", "sftp", "smb", "webdav")
DIRECT_KINDS = tuple(kind for kind in ALL_KINDS if kind != "onedrive")


@dataclass
class Faults:
    """
    EN: Switches that make a destination misbehave.
    JA: 保存先に不具合を起こさせるためのスイッチ。
    """

    # EN: Break the connection once this many bytes have arrived. JA: この量を受け取ったら接続を切る。
    cut_after: int | None = None
    unauthorized: bool = False
    unreachable: bool = False
    refuse_rename: bool = False
    refuse_delete: bool = False
    hide_size: bool = False
    ignore_ranges: bool = False
    free_bytes: int | None = None


@dataclass
class Destination:
    kind: str
    target: dict[str, Any]
    files: Callable[[], dict[str, bytes]]
    faults: Faults
    remove: Callable[[str], None]
    corrupt: Callable[[str, bytes], None]
    # EN: Names of unfinished uploads that only the service itself can see. JA: サービス内部にだけ見える、未完了の送信。
    pending: Callable[[], list[str]] = list
    downloaded: list[int] = field(default_factory=list)

    def archives(self) -> dict[str, bytes]:
        return {name: data for name, data in self.files().items() if not name.endswith(".checksums.json")}


def _tree(root: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def _folder_destination(kind: str, target: dict[str, Any], root: Path, faults: Faults) -> Destination:
    def _path(name: str) -> Path:
        return next(path for path in root.rglob("*") if path.name == name)

    return Destination(
        kind, target, lambda: _tree(root), faults, lambda name: _path(name).unlink(),
        lambda name, data: _path(name).write_bytes(data) and None,
    )


class _Cut(ConnectionError):
    pass


# ---------------------------------------------------------------------------
# HTTP services
# ---------------------------------------------------------------------------
class CloudService:
    """
    EN: Google Drive, OneDrive, and Dropbox behind one request handler. Items are addressed by ID.
    JA: Google Drive・OneDrive・Dropbox を 1 つのリクエスト処理で再現する。項目は ID で指定する。
    """

    def __init__(self, faults: Faults):
        self.faults = faults
        self.items: dict[str, dict[str, Any]] = {}
        self.sessions: dict[str, dict[str, Any]] = {}
        self.requests: list[tuple[str, str]] = []
        self.served: list[int] = []

    def add(self, name: str, parent: str, data: bytes) -> str:
        for item_id, item in self.items.items():
            if (item["name"], item["parent"]) == (name, parent):
                item["data"] = data
                return item_id
        item_id = f"id{uuid.uuid4().hex}"
        self.items[item_id] = {"name": name, "parent": parent, "data": data}
        return item_id

    def _receive(self, request: httpx.Request) -> bytes:
        body = request.read()
        self.received = getattr(self, "received", 0) + len(body)
        if self.faults.cut_after is not None and self.received > self.faults.cut_after:
            raise httpx.ConnectError("connection lost")
        return body

    def _serve(self, request: httpx.Request, data: bytes) -> httpx.Response:
        found = re.match(r"bytes=(\d+)-(\d+)", request.headers.get("Range", ""))
        if found and not self.faults.ignore_ranges:
            data = data[int(found.group(1)) : int(found.group(2)) + 1]
            self.served.append(len(data))
            return httpx.Response(206, content=data)
        self.served.append(len(data))
        return httpx.Response(200, content=data)

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append((request.method, str(request.url)))
        if self.faults.unreachable:
            raise httpx.ConnectError("no route to host")
        host = request.url.host
        if self.faults.unauthorized and not host.startswith("session."):
            return httpx.Response(401, json={"error": "expired"})
        if host.endswith("googleapis.com") or host == "session.drive.test":
            return self._drive(request)
        if host.endswith("microsoft.com") or host in {"session.onedrive.test", "content.onedrive.test"}:
            return self._onedrive(request)
        if host.endswith("dropboxapi.com"):
            return self._dropbox(request)
        return httpx.Response(404)

    # -- Google Drive -------------------------------------------------------
    def _drive_view(self, item_id: str) -> dict[str, Any]:
        item = self.items[item_id]
        return {
            "id": item_id, "name": item["name"], "size": str(len(item["data"])),
            "md5Checksum": hashlib.md5(item["data"]).hexdigest(),
        }

    def _drive(self, request: httpx.Request) -> httpx.Response:
        path, query = request.url.path, dict(request.url.params)
        if request.url.host == "session.drive.test":
            return self._drive_session(request)
        if path.startswith("/upload/"):
            if query.get("uploadType") == "resumable":
                key = uuid.uuid4().hex
                self.sessions[key] = {**json.loads(request.read()), "data": bytearray()}
                return httpx.Response(200, headers={"Location": f"https://session.drive.test/{key}"})
            body = self._receive(request)
            boundary = request.headers["Content-Type"].split("boundary=")[1].encode()
            parts = [part.split(b"\r\n\r\n", 1)[1][:-2] for part in body.split(b"--" + boundary)[1:-1]]
            meta = json.loads(parts[0])
            return httpx.Response(200, json=self._drive_view(self.add(meta["name"], self._drive_parent(meta), parts[1])))
        if path == "/drive/v3/about":
            free = self.faults.free_bytes
            return httpx.Response(200, json={"storageQuota": {} if free is None else {"limit": str(free), "usage": "0"}})
        if path == "/drive/v3/files":
            parent, name = re.match(r"'(.*?)' in parents and name = '(.*?)' and", query["q"]).groups()
            found = [i for i, item in self.items.items() if (item["name"], item["parent"]) == (name, parent)]
            return httpx.Response(200, json={"files": [{"id": i, "size": len(self.items[i]["data"])} for i in found]})
        item_id = path.rsplit("/", 1)[1]
        if item_id not in self.items:
            return httpx.Response(404, json={})
        if request.method == "DELETE":
            if self.faults.refuse_delete:
                return httpx.Response(403)
            del self.items[item_id]
            return httpx.Response(204)
        if query.get("alt") == "media":
            return self._serve(request, bytes(self.items[item_id]["data"]))
        return httpx.Response(200, json=self._drive_view(item_id))

    @staticmethod
    def _drive_parent(meta: dict[str, Any]) -> str:
        return (meta.get("parents") or ["root"])[0]

    def _drive_session(self, request: httpx.Request) -> httpx.Response:
        key = request.url.path.strip("/")
        session = self.sessions.get(key)
        if session is None:
            return httpx.Response(404)
        if request.method == "DELETE":
            del self.sessions[key]
            return httpx.Response(499)
        start, total = re.match(r"bytes (\*|\d+-\d+)/(\*|\d+)", request.headers["Content-Range"]).groups()
        body = self._receive(request)
        if start != "*":
            assert int(start.split("-")[0]) == len(session["data"])
            assert total != "*" or len(body) % (256 * 1024) == 0, "chunks must be a multiple of 256 KiB"
            session["data"] += body
        if total != "*" and int(total) == len(session["data"]):
            del self.sessions[key]
            item_id = self.add(session["name"], self._drive_parent(session), bytes(session["data"]))
            return httpx.Response(200, json=self._drive_view(item_id))
        size = len(session["data"])
        return httpx.Response(308, headers={"Range": f"bytes=0-{size - 1}"} if size else {})

    # -- OneDrive -----------------------------------------------------------
    def _onedrive_view(self, item_id: str) -> dict[str, Any]:
        item = self.items[item_id]
        return {
            "id": item_id, "name": item["name"], "size": len(item["data"]), "webUrl": f"https://od.test/{item['name']}",
            "file": {"hashes": {"sha256Hash": hashlib.sha256(item["data"]).hexdigest().upper()}},
            "@microsoft.graph.downloadUrl": f"https://content.onedrive.test/{item_id}",
        }

    def _onedrive(self, request: httpx.Request) -> httpx.Response:
        path = unquote(request.url.path)
        if request.url.host == "content.onedrive.test":
            assert "Authorization" not in request.headers, "the token must not reach the content host"
            return self._serve(request, bytes(self.items[path.strip("/")]["data"]))
        if request.url.host == "session.onedrive.test":
            return self._onedrive_session(request)
        if path == "/v1.0/me/drive":
            free = self.faults.free_bytes
            return httpx.Response(200, json={} if free is None else {"quota": {"remaining": free}})
        action = ""
        if found := re.match(r"(.*):/(content|createUploadSession)$", path):
            path, action = found.groups()
        if found := re.match(r"/v1\.0/me/drive/items/([^:/]+):/(.+)$", path):
            parent, name = found.groups()
        elif found := re.match(r"/v1\.0/me/drive/root:/(.+)$", path):
            folder, _, name = found.group(1).rpartition("/")
            parent = folder or "root"
        else:
            parent, name = "", ""
        if action == "createUploadSession":
            key = uuid.uuid4().hex
            self.sessions[key] = {"name": name, "parent": parent, "data": bytearray(), "total": None}
            return httpx.Response(200, json={"uploadUrl": f"https://session.onedrive.test/{key}"})
        if action == "content" and request.method == "PUT":
            return httpx.Response(201, json=self._onedrive_view(self.add(name, parent, self._receive(request))))
        if name:
            item_id = next((i for i, item in self.items.items() if (item["name"], item["parent"]) == (name, parent)), "")
        else:
            item_id = path.rsplit("/", 1)[1]
        if item_id not in self.items:
            return httpx.Response(404, json={})
        if request.method == "DELETE":
            if self.faults.refuse_delete:
                return httpx.Response(403)
            del self.items[item_id]
            return httpx.Response(204)
        return httpx.Response(200, json=self._onedrive_view(item_id))

    def _onedrive_session(self, request: httpx.Request) -> httpx.Response:
        key = request.url.path.strip("/")
        session = self.sessions.get(key)
        if session is None:
            return httpx.Response(404)
        if request.method == "DELETE":
            del self.sessions[key]
            return httpx.Response(204)
        size = len(session["data"])
        if request.method == "GET":
            return httpx.Response(200, json={"nextExpectedRanges": [f"{size}-"]})
        start, total = re.match(r"bytes (\d+)-\d+/(\d+)", request.headers["Content-Range"]).groups()
        assert session["total"] in (None, total), "every request must state the same total size"
        session["total"] = total
        body = self._receive(request)
        if int(start) != size:
            return httpx.Response(416)
        session["data"] += body
        if len(session["data"]) == int(total):
            del self.sessions[key]
            item_id = self.add(session["name"], session["parent"], bytes(session["data"]))
            return httpx.Response(201, json=self._onedrive_view(item_id))
        assert len(body) % (320 * 1024) == 0, "chunks must be a multiple of 320 KiB"
        return httpx.Response(202, json={"nextExpectedRanges": [f"{len(session['data'])}-"]})

    # -- Dropbox ------------------------------------------------------------
    @staticmethod
    def _content_hash(data: bytes) -> str:
        step = 4 * 1024 * 1024
        blocks = b"".join(hashlib.sha256(data[i : i + step]).digest() for i in range(0, len(data), step))
        return hashlib.sha256(blocks).hexdigest()

    def _dropbox_view(self, item_id: str) -> dict[str, Any]:
        item = self.items[item_id]
        return {
            ".tag": "file", "id": f"id:{item_id}", "name": item["name"], "size": len(item["data"]),
            "content_hash": self._content_hash(bytes(item["data"])),
        }

    def _dropbox_find(self, path: str) -> str:
        if path.startswith("id:"):
            return path[3:] if path[3:] in self.items else ""
        parent, _, name = path.rpartition("/")
        return next((i for i, item in self.items.items() if (item["name"], item["parent"]) == (name, parent)), "")

    def _dropbox(self, request: httpx.Request) -> httpx.Response:
        action = request.url.path.removeprefix("/2/")
        argument = json.loads(request.headers.get("Dropbox-API-Arg") or "{}")
        if action == "users/get_space_usage":
            free = self.faults.free_bytes
            return httpx.Response(200, json={} if free is None else {"used": 0, "allocation": {"allocated": free}})
        if action == "files/upload":
            parent, _, name = argument["path"].rpartition("/")
            return httpx.Response(200, json=self._dropbox_view(self.add(name, parent, self._receive(request))))
        if action.startswith("files/upload_session/"):
            return self._dropbox_session(request, action.rsplit("/", 1)[1], argument)
        path = argument.get("path") or json.loads(request.read() or b"{}").get("path", "")
        item_id = self._dropbox_find(path)
        if not item_id:
            return httpx.Response(409, json={"error": {".tag": "path", "path": {".tag": "not_found"}}})
        if action == "files/delete_v2":
            if self.faults.refuse_delete:
                return httpx.Response(403)
            del self.items[item_id]
            return httpx.Response(200, json={})
        if action == "files/download":
            return self._serve(request, bytes(self.items[item_id]["data"]))
        return httpx.Response(200, json=self._dropbox_view(item_id))

    def _dropbox_session(self, request: httpx.Request, step: str, argument: dict[str, Any]) -> httpx.Response:
        body = self._receive(request)
        if step == "start":
            key = uuid.uuid4().hex
            self.sessions[key] = {"name": key, "data": bytearray(body)}
            return httpx.Response(200, json={"session_id": key})
        cursor = argument["cursor"]
        session = self.sessions[cursor["session_id"]]
        if cursor["offset"] != len(session["data"]):
            return httpx.Response(409, json={"error": {".tag": "incorrect_offset", "correct_offset": len(session["data"])}})
        session["data"] += body
        if step != "finish":
            return httpx.Response(200, content=b"null")
        del self.sessions[cursor["session_id"]]
        parent, _, name = argument["commit"]["path"].rpartition("/")
        return httpx.Response(200, json=self._dropbox_view(self.add(name, parent, bytes(session["data"]))))


def _cloud(kind: str, monkeypatch, faults: Faults) -> Destination:
    from services.storage import cloud, cloud_transfer

    service = CloudService(faults)
    original = httpx.AsyncClient

    class _AsyncClient(original):
        def __init__(self, *args: Any, **kwargs: Any):
            kwargs.setdefault("transport", httpx.MockTransport(service.handle))
            super().__init__(*args, **kwargs)

    def _transfer_client(**kwargs: Any) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(service.handle), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", _AsyncClient)
    monkeypatch.setattr(cloud, "transfer_client", _transfer_client)
    monkeypatch.setattr(cloud_transfer, "transfer_client", _transfer_client)
    monkeypatch.setattr("services.storage.http_io.RETRY_DELAYS_SECONDS", (0.0, 0.0))
    monkeypatch.setattr(cloud_transfer, "RETRY_DELAYS_SECONDS", (0.0, 0.0))

    def _find(name: str) -> dict[str, Any]:
        return next(item for item in service.items.values() if item["name"] == name)

    def _remove(name: str) -> None:
        service.items = {i: item for i, item in service.items.items() if item["name"] != name}

    folder = "/backups" if kind == "dropbox" else "folderA"
    destination = Destination(
        kind,
        {"remote_path": folder, "credentials": {"access_token": "token", "client_id": "cid"}},
        lambda: {item["name"]: bytes(item["data"]) for item in service.items.values()},
        faults,
        _remove,
        lambda name, data: _find(name).update(data=data),
        lambda: list(service.sessions),
        service.served,
    )
    destination.service = service  # type: ignore[attr-defined]
    return destination


class _HttpHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args: Any) -> None:
        pass

    @property
    def state(self) -> Any:
        return self.server.state  # type: ignore[attr-defined]

    def _body(self) -> bytes:
        limit = self.state.faults.cut_after
        data = bytearray()

        def _take(count: int) -> None:
            while count:
                chunk = self.rfile.read(min(count, 65536))
                if not chunk:
                    raise _Cut
                data.extend(chunk)
                count -= len(chunk)
                self.state.received += len(chunk)
                if limit is not None and self.state.received > limit:
                    raise _Cut

        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            while size := int(self.rfile.readline().split(b";")[0], 16):
                _take(size)
                self.rfile.readline()
            self.rfile.readline()
        else:
            _take(int(self.headers.get("Content-Length") or 0))
        return bytes(data)

    def _reply(self, status: int, body: bytes = b"", headers: dict[str, str] | None = None, *, length: int | None = None) -> None:
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        if length != -1:
            self.send_header("Content-Length", str(len(body) if length is None else length))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_file(self, data: bytes) -> None:
        found = re.match(r"bytes=(\d+)-(\d+)", self.headers.get("Range") or "")
        if found and not self.state.faults.ignore_ranges:
            data = data[int(found.group(1)) : int(found.group(2)) + 1]
        self.state.served.append(len(data))
        self._reply(206 if found and not self.state.faults.ignore_ranges else 200, data)

    def handle_one_request(self) -> None:
        try:
            super().handle_one_request()
        except (_Cut, ConnectionError):
            self.close_connection = True
            # EN: Drop the connection without an answer, as a lost network would.
            # JA: ネットワークが切れたときと同じく、応答を返さずに接続を落とす。
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class _WebDavHandler(_HttpHandler):
    def _path(self, raw: str | None = None) -> Path:
        return self.state.root / unquote(urlparse(raw or self.path).path).strip("/").removeprefix("dav").strip("/")

    def _run(self) -> None:
        faults: Faults = self.state.faults
        if faults.unauthorized:
            self._body()
            self._reply(401)
            return
        path = self._path()
        if self.command == "MKCOL":
            self._reply(405 if path.is_dir() else 201)
            path.mkdir(exist_ok=True)
        elif self.command == "PUT":
            path.write_bytes(b"")
            path.write_bytes(self._body())
            self._reply(201)
        elif self.command == "MOVE":
            if faults.refuse_rename:
                self._reply(405)
                return
            path.replace(self._path(self.headers["Destination"]))
            self._reply(201)
        elif self.command == "DELETE":
            if faults.refuse_delete:
                self._reply(403)
                return
            found = path.is_file()
            path.unlink(missing_ok=True)
            self._reply(204 if found else 404)
        elif self.command == "PROPFIND":
            self._body()
            size = path.stat().st_size if path.is_file() and not faults.hide_size else ""
            free = "" if faults.free_bytes is None else faults.free_bytes
            xml = (
                f'<D:multistatus xmlns:D="DAV:"><D:response><D:href>{escape(self.path)}</D:href><D:propstat><D:prop>'
                f"<D:getcontentlength>{size}</D:getcontentlength>"
                f"<D:quota-available-bytes>{free}</D:quota-available-bytes>"
                "</D:prop></D:propstat></D:response></D:multistatus>"
            )
            self._reply(207, xml.encode())
        elif not path.is_file():
            self._reply(404)
        elif self.command == "HEAD":
            self._reply(200, length=-1 if faults.hide_size else path.stat().st_size)
        else:
            self._send_file(path.read_bytes())

    do_MKCOL = do_PUT = do_MOVE = do_DELETE = do_PROPFIND = do_HEAD = do_GET = _run


class _S3Handler(_HttpHandler):
    def _run(self) -> None:
        state = self.state
        url = urlparse(self.path)
        key = unquote(url.path).split("/", 2)[2]
        query = {name: values[0] for name, values in parse_qs(url.query, keep_blank_values=True).items()}
        body = self._body()
        if state.faults.unauthorized:
            self._reply(403, b"<Error><Code>AccessDenied</Code></Error>")
        elif self.command == "POST" and "uploads" in query:
            upload = uuid.uuid4().hex
            state.uploads[upload] = {}
            self._reply(200, f"<R><Bucket>b</Bucket><Key>{key}</Key><UploadId>{upload}</UploadId></R>".encode())
        elif self.command == "PUT" and "partNumber" in query:
            state.uploads[query["uploadId"]][int(query["partNumber"])] = body
            self._reply(200, headers={"ETag": f'"{hashlib.md5(body).hexdigest()}"'})
        elif self.command == "POST" and "uploadId" in query:
            parts = state.uploads.pop(query["uploadId"])
            assert all(len(part) >= 5 * 1024 * 1024 for _, part in sorted(parts.items())[:-1])
            state.objects[key] = b"".join(part for _, part in sorted(parts.items()))
            self._reply(200, f"<R><Key>{key}</Key><ETag>x</ETag></R>".encode())
        elif self.command == "DELETE" and "uploadId" in query:
            found = state.uploads.pop(query["uploadId"], None)
            self._reply(204 if found is not None else 404, b"" if found is not None else b"<Error><Code>NoSuchUpload</Code></Error>")
        elif self.command == "DELETE":
            if state.faults.refuse_delete:
                self._reply(403, b"<Error><Code>AccessDenied</Code></Error>")
                return
            state.objects.pop(key, None)
            self._reply(204)
        elif self.command == "PUT":
            state.objects[key] = body
            self._reply(200, headers={"ETag": '"x"'})
        elif key not in state.objects:
            self._reply(404, b"<Error><Code>NoSuchKey</Code></Error>")
        elif self.command == "HEAD":
            self._reply(200, length=len(state.objects[key]))
        else:
            self._send_file(state.objects[key])

    do_PUT = do_POST = do_DELETE = do_HEAD = do_GET = _run


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        if not isinstance(sys.exc_info()[1], (ConnectionError, ValueError)):
            super().handle_error(request, client_address)


@asynccontextmanager
async def _serving(server: socketserver.BaseServer):
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        await asyncio.to_thread(server.shutdown)
        server.server_close()
        thread.join()


# ---------------------------------------------------------------------------
# FTP / FTPS
# ---------------------------------------------------------------------------
def _unlink_when_closed(path: Path) -> None:
    """
    EN: Windows refuses to delete a file that another connection is still receiving, so wait until that has ended.
    JA: Windows では、別の接続がまだ受信中のファイルを削除できないため、受信が終わるのを待つ。
    """
    deadline = time.monotonic() + 10
    while True:
        try:
            path.unlink()
            return
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.02)


class _FtpHandler(socketserver.StreamRequestHandler):
    """
    EN: FTP server that, like ProFTPD, answers SIZE only in binary mode and starts below the root folder.
    JA: ProFTPD と同じく、バイナリモードでだけ SIZE に答え、ルートより下のフォルダから始まる FTP サーバー。
    """

    timeout = 20
    listener: socket.socket | None = None

    def finish(self) -> None:
        super().finish()
        self.connection.close()
        if self.listener is not None:
            self.listener.close()

    def _say(self, text: str) -> None:
        self.wfile.write(f"{text}\r\n".encode())

    def _resolve(self, raw: str) -> Path:
        base = self.root if raw.startswith("/") else self.cwd
        return base / raw.strip("/") if raw.strip("/") else base

    def _data(self) -> socket.socket:
        conn, _ = self.listener.accept()
        self.listener.close()
        if self.protect:
            conn = self.server.tls.wrap_socket(conn, server_side=True)
        return conn

    def _finish(self, conn: socket.socket) -> None:
        if isinstance(conn, ssl.SSLSocket):
            try:
                conn = conn.unwrap()
            except (OSError, ssl.SSLError):
                pass
        conn.close()

    def handle(self) -> None:
        self.root = self.server.state.root
        self.cwd = self.root / "home"
        self.binary = self.protect = False
        self.rename_from: Path | None = None
        faults: Faults = self.server.state.faults
        self._say("220 ready")
        while line := self.rfile.readline():
            command, _, argument = line.decode().strip().partition(" ")
            command = command.upper()
            if command == "QUIT":
                self._say("221 bye")
                return
            if command == "AUTH":
                self._say("234 ok")
                self.connection = self.server.tls.wrap_socket(self.connection, server_side=True)
                self.rfile = self.connection.makefile("rb")
                self.wfile = self.connection.makefile("wb", buffering=0)
            elif command == "PASS":
                self._say("530 Login incorrect" if faults.unauthorized else "230 ok")
            elif command == "TYPE":
                self.binary = argument.upper().startswith("I")
                self._say("200 ok")
            elif command == "PROT":
                self.protect = argument.upper() == "P"
                self._say("200 ok")
            elif command in {"PASV", "EPSV"}:
                if self.listener is not None:
                    self.listener.close()
                self.listener = socket.create_server(("127.0.0.1", 0))
                port = self.listener.getsockname()[1]
                if command == "PASV":
                    self._say(f"227 Entering Passive Mode (127,0,0,1,{port >> 8},{port & 255})")
                else:
                    self._say(f"229 Entering Extended Passive Mode (|||{port}|)")
            elif command == "CWD":
                found = self._resolve(argument)
                self.cwd = found if found.is_dir() else self.cwd
                self._say("250 ok" if found.is_dir() else "550 no such folder")
            elif command == "MKD":
                exists = self._resolve(argument).exists()
                self._resolve(argument).mkdir(exist_ok=True)
                self._say("550 exists" if exists else "257 created")
            elif command == "SIZE":
                path = self._resolve(argument)
                if faults.hide_size:
                    self._say("502 not implemented")
                elif not self.binary:
                    self._say("550 SIZE not allowed in ASCII mode")
                else:
                    self._say(f"213 {path.stat().st_size}" if path.is_file() else "550 not found")
            elif command == "STOR":
                self._say("150 send")
                conn, received = self._data(), 0
                with open(self._resolve(argument), "wb") as target:
                    try:
                        while chunk := conn.recv(65536):
                            target.write(chunk)
                            received += len(chunk)
                            if faults.cut_after is not None and received > faults.cut_after:
                                conn.close()
                                self.connection.close()
                                return
                    except (ConnectionError, ssl.SSLError):
                        pass
                self._finish(conn)
                self._say("226 stored")
            elif command == "RETR":
                path = self._resolve(argument)
                if not path.is_file():
                    self._say("550 not found")
                    continue
                self._say("150 sending")
                conn = self._data()
                self.server.state.served.append(path.stat().st_size)
                try:
                    conn.sendall(path.read_bytes())
                except OSError:
                    pass
                self._finish(conn)
                self._say("226 done")
            elif command == "LIST":
                path = self._resolve(argument)
                self._say("150 list")
                conn = self._data()
                if path.is_file():
                    conn.sendall(f"-rw-r--r-- 1 user user {path.stat().st_size} Jan 01 12:00 {path.name}\r\n".encode())
                self._finish(conn)
                self._say("226 done")
            elif command == "DELE":
                path = self._resolve(argument)
                if faults.refuse_delete or not path.is_file():
                    self._say("550 failed")
                else:
                    _unlink_when_closed(path)
                    self._say("250 deleted")
            elif command == "RNFR":
                self.rename_from = self._resolve(argument)
                self._say("550 not permitted" if faults.refuse_rename else "350 to?")
            elif command == "RNTO":
                self.rename_from.replace(self._resolve(argument))
                self._say("250 renamed")
            elif command in {"USER", "PBSZ", "NOOP"}:
                self._say("331 password" if command == "USER" else "200 ok")
            else:
                self._say("502 not implemented")


class _FtpServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        if not isinstance(sys.exc_info()[1], (ConnectionError, ValueError, OSError)):
            super().handle_error(request, client_address)


_TLS_FILES: dict[str, Path] = {}


def _server_tls(tmp_path: Path) -> ssl.SSLContext:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=1)).sign(key, hashes.SHA256())
    )
    pem = tmp_path / "ftps.pem"
    pem.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        ) + cert.public_bytes(serialization.Encoding.PEM)
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(pem)
    return context


# ---------------------------------------------------------------------------
# SMB
# ---------------------------------------------------------------------------
def _install_smb(monkeypatch, root: Path, state: Any) -> None:
    """
    EN: Replace smbclient with functions that map \\\\nas\\share to a folder.
    JA: smbclient を、\\\\nas\\share をフォルダに対応させる関数群に置き換える。
    """
    faults: Faults = state.faults

    def _path(unc: str) -> Path:
        if faults.unreachable:
            raise ValueError("Failed to connect to 'nas:445'")
        if faults.unauthorized:
            raise PermissionError("STATUS_LOGON_FAILURE")
        assert unc.lower().startswith("\\\\nas\\share"), unc
        return root / unc[len("\\\\nas\\share") :].strip("\\").replace("\\", "/")

    class _File:
        def __init__(self, path: Path, mode: str):
            self._handle = open(path, mode)  # noqa: SIM115
            self._written = 0

        def write(self, data: bytes) -> int:
            self._written += len(data)
            if faults.cut_after is not None and self._written > faults.cut_after:
                self._handle.write(data[: len(data) // 2])
                self._handle.flush()
                raise ConnectionError("connection reset")
            return self._handle.write(data)

        def read(self, count: int = -1) -> bytes:
            data = self._handle.read(min(count, 65536) if count >= 0 else count)
            state.served.append(len(data))
            return data

        def seek(self, *args: int) -> int:
            return self._handle.seek(*args)

        def close(self) -> None:
            self._handle.close()

        def __enter__(self):
            return self

        def __exit__(self, *_args: Any) -> None:
            self.close()

    def _replace(source: str, target: str) -> None:
        if faults.refuse_rename:
            raise PermissionError("STATUS_ACCESS_DENIED")
        _path(source).replace(_path(target))

    def _remove(unc: str) -> None:
        if faults.refuse_delete:
            raise PermissionError("STATUS_ACCESS_DENIED")
        _path(unc).unlink()

    module = types.ModuleType("smbclient")
    module.register_session = lambda server, **_kwargs: _path(f"\\\\{server}\\share") and None
    module.makedirs = lambda unc, exist_ok=False: _path(unc).mkdir(parents=True, exist_ok=exist_ok)
    module.open_file = lambda unc, mode="rb", **_kwargs: _File(_path(unc), mode)
    module.stat = lambda unc: _path(unc).stat()
    module.listdir = lambda unc: [entry.name for entry in _path(unc).iterdir()]
    module.replace = _replace
    module.remove = _remove
    module.stat_volume = lambda _unc: types.SimpleNamespace(
        caller_available_size=shutil.disk_usage(root).free if faults.free_bytes is None else faults.free_bytes
    )
    monkeypatch.setitem(sys.modules, "smbclient", module)


# ---------------------------------------------------------------------------
# SFTP
# ---------------------------------------------------------------------------
@asynccontextmanager
async def _sftp_server(root: Path, state: Any):
    import asyncssh

    faults: Faults = state.faults
    host_key = asyncssh.generate_private_key("ssh-ed25519")

    connections: list[Any] = []

    class _Auth(asyncssh.SSHServer):
        def connection_made(self, conn: Any) -> None:
            connections.append(conn)

        def begin_auth(self, _username: str) -> bool:
            return True

        def password_auth_supported(self) -> bool:
            return True

        def validate_password(self, _username: str, password: str) -> bool:
            return password == "secret" and not faults.unauthorized

    class _Files(asyncssh.SFTPServer):
        def __init__(self, channel: Any):
            super().__init__(channel, chroot=str(root).encode())
            self._channel = channel
            self._received = 0

        def write(self, file_obj: Any, offset: int, data: bytes) -> int:
            self._received += len(data)
            if faults.cut_after is not None and self._received > faults.cut_after:
                self._channel.get_connection().abort()
                raise asyncssh.SFTPConnectionLost("gone")
            return super().write(file_obj, offset, data)

        def read(self, file_obj: Any, offset: int, size: int) -> bytes:
            data = super().read(file_obj, offset, size)
            state.served.append(len(data))
            return data

        def remove(self, path: bytes) -> None:
            if faults.refuse_delete:
                raise asyncssh.SFTPPermissionDenied("no")
            super().remove(path)

        def rename(self, old: bytes, new: bytes) -> None:
            if faults.refuse_rename:
                raise asyncssh.SFTPPermissionDenied("no")
            super().rename(old, new)

        def posix_rename(self, old: bytes, new: bytes) -> None:
            if faults.refuse_rename:
                raise asyncssh.SFTPPermissionDenied("no")
            super().posix_rename(old, new)

    server = await asyncssh.listen("127.0.0.1", 0, server_factory=_Auth, server_host_keys=[host_key], sftp_factory=_Files)
    try:
        yield server.sockets[0].getsockname()[1]
    finally:
        server.close()
        for conn in connections:
            conn.close()
            await conn.wait_closed()
        await server.wait_closed()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
@asynccontextmanager
async def destination(kind: str, tmp_path: Path, monkeypatch, *, target_id: str = "", remote_path: str | None = None):
    """
    EN: Provide a working destination of the given type, together with a view of what it stores.
    JA: 指定した種別の動作する保存先と、保存内容を確認する手段を提供する。
    """
    from core.config import settings

    faults = Faults()
    root = tmp_path / f"remote-{kind}-{uuid.uuid4().hex[:6]}"
    root.mkdir()
    state = types.SimpleNamespace(root=root, faults=faults, received=0, served=[], objects={}, uploads={})
    monkeypatch.setattr("services.storage.remote.validate_storage_host", lambda host, **_kwargs: [host])
    monkeypatch.setattr("services.storage.webdav.validate_storage_url", lambda url, **_kwargs: url)
    monkeypatch.setattr("services.storage.url_guard.validate_storage_url", lambda url, **_kwargs: url)

    @asynccontextmanager
    async def _open():
        if kind == "local":
            roots = f"{settings.BACKUP_ALLOWED_LOCAL_ROOTS},{root}".strip(",")
            monkeypatch.setattr(settings, "BACKUP_ALLOWED_LOCAL_ROOTS", roots)
            yield _folder_destination(kind, {"remote_path": str(root / "disk"), "credentials": {}}, root, faults)
        elif kind in {"google_drive", "onedrive", "dropbox"}:
            yield _cloud(kind, monkeypatch, faults)
        elif kind == "smb":
            _install_smb(monkeypatch, root, state)
            yield _folder_destination(
                kind, {"remote_path": "minecraft/backups", "credentials": {"server": "nas", "share": "share"}}, root, faults
            )
        elif kind == "sftp":
            async with _sftp_server(root, state) as port:
                credentials = {"host": "127.0.0.1", "port": port, "username": "user", "password": "secret"}
                yield _folder_destination(kind, {"remote_path": "backups/mc", "credentials": credentials}, root, faults)
        elif kind in {"ftp", "ftps"}:
            (root / "home").mkdir()
            server = _FtpServer(("127.0.0.1", 0), _FtpHandler)
            server.state = state
            server.tls = _server_tls(tmp_path) if kind == "ftps" else None
            async with _serving(server) as port:
                credentials = {
                    "host": "127.0.0.1", "port": port, "username": "user", "password": "secret", "tls_verify": False,
                }
                yield _folder_destination(kind, {"remote_path": "backups/mc", "credentials": credentials}, root, faults)
        elif kind == "webdav":
            server = _Server(("127.0.0.1", 0), _WebDavHandler)
            server.state = state
            async with _serving(server) as port:
                credentials = {"url": f"http://127.0.0.1:{port}/dav", "username": "user", "password": "secret"}
                yield _folder_destination(kind, {"remote_path": "backups/mc", "credentials": credentials}, root, faults)
        else:
            monkeypatch.setenv("AWS_MAX_ATTEMPTS", "1")
            server = _Server(("127.0.0.1", 0), _S3Handler)
            server.state = state
            async with _serving(server) as port:
                credentials = {
                    "access_key_id": "key", "secret_access_key": "secret", "bucket": "bucket", "region": "us-east-1",
                    "endpoint_url": f"http://127.0.0.1:{port}", "force_path_style": True,
                }
                yield Destination(
                    kind,
                    {"remote_path": "backups/mc", "credentials": credentials},
                    lambda: {key.rsplit("/", 1)[-1]: data for key, data in state.objects.items()},
                    faults,
                    lambda name: state.objects.pop(f"backups/mc/{name}") and None,
                    lambda name, data: state.objects.update({f"backups/mc/{name}": data}),
                    lambda: list(state.uploads),
                )

    async with _open() as opened:
        opened.target.update(
            {
                "id": target_id or f"dst-{kind}", "name": f"My {kind}", "storage_type": kind, "is_enabled": True,
                "priority": 1,
            }
        )
        if remote_path is not None:
            opened.target["remote_path"] = remote_path
        if not opened.downloaded:
            opened.downloaded = state.served if kind not in {"google_drive", "onedrive", "dropbox"} else opened.downloaded
        yield opened
