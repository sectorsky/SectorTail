# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Cloud storage destination adapters (S3 compatible, Google Drive, OneDrive, Dropbox).
JA: クラウド系ストレージ保存先アダプタ（S3互換、Google Drive、OneDrive、Dropbox）。
"""

from __future__ import annotations

import asyncio
import json
import logging
import mimetypes
import os
import posixpath
import re as _re
import time
from contextlib import closing
from typing import Any
from urllib.parse import quote as urlquote

import httpx

from services.storage.base import (
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    RemoteRef,
    UploadResult,
    checksum_file_name,
)
from services.storage.cloud_transfer import (
    DriveWriter,
    DropboxWriter,
    OneDriveWriter,
    S3Writer,
    onedrive_stored_file,
    s3_errors,
)
from services.storage.http_io import (
    HttpRangeReader,
    raise_for_remote,
    stream_to_sink,
    transfer_client,
)
from services.storage.streams import BLOCK_BYTES, ByteSink, Journal, RangeReader, RemoteWriter, pump

logger = logging.getLogger(__name__)

# Google Drive ルートの表示名 (UI 侧で上書き可能だが、
# サーバー返しの display_path に含めるべース名)
_DRIVE_ROOT_DISPLAY_NAME = "My Drive"
_DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"


# OAuth 系で access_token 欠落を検知したときに出す共通メッセージ。
_NO_ACCESS_TOKEN_MSG = (
    "OAuth access_token is not set. Please complete OAuth login and save the destination configuration first."
)

# 「マイドライブ」「root」など、UI から渡されうる「ルート相当」の別名。
#       いずれも Google Drive API では `"root"` という特別なエイリアスに解決する。
_DRIVE_ROOT_ALIASES = {"", "root", "my drive", "mydrive", "/", "/root"}

# Google Drive folder ID として使える文字は
#       Base64-url セーフな ASCII のみ。
#       以前の保存データ上、うっかり表示パスや日本語フォルダ名が
#       remote_path / folder_id に動いていると、httpx が URL パスを
#       latin-1 にコーデックしようとして 'ascii' codec can't encode エラーを
#       起こす。safe な parent ID かどうかを事前チェックし、
#       不正なら root にフォールバックさせる。


_DRIVE_ID_SAFE_RE = _re.compile(r"^[A-Za-z0-9_\-]+$")


def _is_safe_drive_id(value: str | None) -> bool:
    if not value:
        return False
    s = value.strip()
    if not s:
        return False
    return bool(_DRIVE_ID_SAFE_RE.match(s))


def _safe_url_segment(value: str) -> str:
    """
    修正: URL パスセグメントにユニコードをそのまま挿入した際に httpx が
          'ascii' codec エラーを出さないよう、パーセントエンコードして返す。
          主に Google Drive folder ID セグメントに対して使う。
    """
    return urlquote(str(value or ""), safe="")


def _require_access_token(credentials: dict) -> str:
    """
    EN: Ensure that an OAuth access token exists in credentials and return it.
    JA: 認証情報内にOAuthアクセストークンが存在することを保証して返す。
    """
    token = credentials.get("access_token")
    if not token:
        # ValueError は /destinations/browse 側で HTTPException(400) に包まれる。
        # UI では humanizeBackendError で「アクセストークンが見つかりません...」
        # という日本語に置換される。
        raise ValueError(_NO_ACCESS_TOKEN_MSG)
    return token


# ---------------------------------------------------------------------------
# S3 (S3 compatible)
# ---------------------------------------------------------------------------
def build_s3_client(credentials: dict[str, Any]):
    """
    EN: Construct an S3 boto3 client honoring custom endpoint SSRF guards, addressing style, and TLS verification.
    JA: カスタムエンドポイント SSRF 検証、パススタイル、および SSL 検証設定を反映した S3 クライアントを生成する。
    """
    import boto3
    from botocore.config import Config

    from services.storage.url_guard import validate_storage_url

    endpoint = str(credentials.get("endpoint_url") or "").strip() or None
    if endpoint:
        endpoint = validate_storage_url(endpoint)

    addressing_style = str(credentials.get("addressing_style") or "").strip().lower()
    if credentials.get("force_path_style"):
        addressing_style = "path"
    if addressing_style not in {"auto", "path", "virtual"}:
        addressing_style = "auto"

    verify_ssl = bool(credentials.get("verify_ssl", True))
    cfg = Config(s3={"addressing_style": addressing_style})
    return boto3.client(
        "s3",
        aws_access_key_id=credentials.get("access_key_id"),
        aws_secret_access_key=credentials.get("secret_access_key"),
        region_name=credentials.get("region"),
        endpoint_url=endpoint,
        verify=verify_ssl,
        config=cfg,
    )


class S3RangeReader(RangeReader):
    def __init__(self, client: Any, bucket: str, key: str):
        super().__init__(int(client.head_object(Bucket=bucket, Key=key)["ContentLength"]))
        self._client, self._bucket, self._key = client, bucket, key

    def _fetch(self, offset: int, length: int) -> bytes:
        with s3_errors():
            response = self._client.get_object(
                Bucket=self._bucket, Key=self._key, Range=f"bytes={offset}-{offset + length - 1}"
            )
            return response["Body"].read()


class S3StorageAdapter(BaseStorageAdapter):
    storage_type = "s3"
    required_credentials: tuple[str, ...] = ("access_key_id", "secret_access_key", "bucket")

    direct_write = True
    range_read = True

    MULTIPART_THRESHOLD = 16 * 1024 * 1024

    def _client(self):
        return build_s3_client(self.credentials)

    # ------------------------------------------------------------------
    async def test_connection(self) -> ConnectionTestResult:
        start = time.monotonic()
        # 必須 credential が抜けている場合は not_configured を返す
        for key in self.required_credentials:
            if not self.credentials.get(key):
                return ConnectionTestResult(False, f"missing credential: {key}", 0, "not_configured")
        bucket = self.credentials.get("bucket")

        def _check() -> str:
            client = self._client()
            client.head_bucket(Bucket=bucket)
            prefix = (self.remote_path or "").strip("/")
            if prefix:
                client.list_objects_v2(Bucket=bucket, Prefix=prefix, MaxKeys=1)
            return "ok"

        try:
            await asyncio.to_thread(_check)
            latency = int((time.monotonic() - start) * 1000)
            return ConnectionTestResult(True, "bucket reachable", latency, "authenticated")
        except Exception as exc:  # noqa: BLE001
            return ConnectionTestResult(False, str(exc), 0, "error")

    async def list_directory(self, path: str | None = None) -> BrowseResult:
        # 必須 credential 欠落時は ValueError にして上位で 400 Bad Request にする
        for key in self.required_credentials:
            if not self.credentials.get(key):
                raise ValueError(f"S3 credential is missing: {key}")
        bucket = self.credentials["bucket"]
        prefix = (path or "").strip("/")
        if prefix:
            prefix += "/"

        def _run() -> list[dict[str, Any]]:
            client = self._client()
            paginator = client.get_paginator("list_objects_v2")
            pages = paginator.paginate(Bucket=bucket, Prefix=prefix, Delimiter="/")
            out: list[dict[str, Any]] = []
            for page in pages:
                for common in page.get("CommonPrefixes") or []:
                    out.append({"dir": True, "key": common["Prefix"]})
                for item in page.get("Contents") or []:
                    if item["Key"] == prefix:
                        continue
                    out.append(
                        {
                            "dir": False,
                            "key": item["Key"],
                            "size": int(item.get("Size", 0)),
                            "modified": item["LastModified"].timestamp() if item.get("LastModified") else 0.0,
                        }
                    )
            return out

        raw = await asyncio.to_thread(_run)
        entries: list[RemoteEntry] = []
        for item in raw:
            key = item["key"]
            name = key.rstrip("/").split("/")[-1] or key
            entries.append(
                RemoteEntry(
                    name=name,
                    path=key.rstrip("/") if item["dir"] else key,
                    is_dir=bool(item["dir"]),
                    size=int(item.get("size", 0)),
                    modified=float(item.get("modified", 0.0)),
                    display_path=f"s3://{bucket}/{key}",
                )
            )
        parent_path = "/".join(prefix.rstrip("/").split("/")[:-1]) if prefix else None
        return BrowseResult(current=prefix.rstrip("/"), parent=parent_path, entries=entries)

    def key_of(self, ref: RemoteRef) -> str:
        raw = ref.file_id.strip().removeprefix(f"s3://{self.credentials.get('bucket')}/").lstrip("/")
        return raw or self._key(os.path.basename(ref.filename))

    def _key(self, name: str) -> str:
        return "/".join(part for part in [(self.remote_path or "").strip("/"), name] if part)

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
        try:
            limit = int(self.credentials.get("multipart_threshold_mb") or 0) * 1024 * 1024
        except (TypeError, ValueError):
            limit = 0
        extra: dict[str, Any] = {}
        if checksums and checksums.get("sha256"):
            extra["Metadata"] = {"md5": checksums.get("md5", ""), "sha256": checksums["sha256"]}
        if storage_class := str(self.credentials.get("storage_class") or "").strip():
            extra["StorageClass"] = storage_class
        return S3Writer(
            self._client(),
            self.credentials["bucket"],
            self._key(os.path.basename(name)),
            journal=journal,
            size_hint=total_size or size_hint,
            single_put_limit=limit if limit > 0 else self.MULTIPART_THRESHOLD,
            extra=extra,
        )

    def open_reader(self, ref: RemoteRef, loop: asyncio.AbstractEventLoop) -> RangeReader:
        with s3_errors():
            return S3RangeReader(self._client(), self.credentials["bucket"], self.key_of(ref))

    def fetch(self, ref: RemoteRef, sink: ByteSink, loop: asyncio.AbstractEventLoop) -> None:
        with s3_errors():
            body = self._client().get_object(Bucket=self.credentials["bucket"], Key=self.key_of(ref))["Body"]
            pump(body, sink)

    async def discard_partial(self, entry: dict[str, Any]) -> bool:
        def _abort() -> bool:
            try:
                with s3_errors():
                    self._client().abort_multipart_upload(
                        Bucket=self.credentials["bucket"], Key=str(entry["key"]), UploadId=str(entry["upload_id"])
                    )
            except FileNotFoundError:
                return True
            except Exception:  # noqa: BLE001
                return False
            return True

        return await asyncio.to_thread(_abort)

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Delete an uploaded object from S3 or S3-compatible bucket.
        JA: S3 または S3 互換バケットからアップロード済みオブジェクトを削除する。
        """
        bucket = self.credentials.get("bucket")
        if not bucket:
            return False
        if not file_id_or_path and not remote_filename:
            return False
        key = self.key_of(RemoteRef(file_id_or_path, remote_filename or ""))
        if not key:
            return False

        def _delete() -> bool:
            try:
                self._client().delete_object(Bucket=bucket, Key=key)
                return True
            except Exception:  # noqa: BLE001
                return False

        return await asyncio.to_thread(_delete)


# ---------------------------------------------------------------------------
# Google Drive
# ---------------------------------------------------------------------------
class DriveStorageAdapter(BaseStorageAdapter):
    storage_type = "google_drive"
    required_credentials: tuple[str, ...] = ("access_token",)

    AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    # マイドライブ全体を列挙できるよう、`drive` (full access) を既定スコープにする。
    #       旧: "https://www.googleapis.com/auth/drive.file"  ← アプリ作成ファイルしか見えない
    #       新: "https://www.googleapis.com/auth/drive"        ← マイドライブ全体を列挙・作成可
    DEFAULT_SCOPE = "https://www.googleapis.com/auth/drive"
    direct_write = True
    range_read = True
    keeps_checksum_file = True
    RESUMABLE_THRESHOLD = 5 * 1024 * 1024  # 5 MB

    @staticmethod
    def _normalize_parent(value: str | None, credentials: dict[str, Any]) -> str:
        """
        EN: Normalize Drive parent reference (e.g. "root", "My Drive", or ID) and fall back to "root" when invalid.
        JA: UI や設定から渡される親フォルダ参照文字列（"root" / "My Drive" / ID）を正規化し、
            URL エンコード不適合な値が混入している場合は安全のため "root" へフォールバックする。
        """
        candidate = (value or credentials.get("folder_id") or "").strip()
        if candidate.lower() in _DRIVE_ROOT_ALIASES:
            return "root"
        if not _is_safe_drive_id(candidate):
            # 保存された display_path (例: "My Drive / backups / サーバ1") が
            # 誤って folder_id フィールドに流れ込んだケースや、
            # 日本語フォルダ名がセットされていたケースに備えて、
            # ここで root に退避させる。
            logger.warning(
                'Google Drive parent identifier looks unsafe ("%s") - falling back to root',
                candidate[:40],
            )
            return "root"
        return candidate

    @staticmethod
    async def _resolve_display_chain(
        client: httpx.AsyncClient,
        token: str,
        file_id: str,
        cache: dict[str, dict[str, Any]] | None = None,
        max_depth: int = 32,
    ) -> list[str]:
        """
        修正: 指定された folder/file ID からroot までの "name chain" を返す。
               UI の「人間が読める保存先パス」に使う。
        キャッシュ: 1 リクエスト中に同じ ID を何度も参照しないよう dict で受け取る。
        長さ 0 は root、それ以外は [root_name, ..., target_name] を返す。
        """
        cache = cache if cache is not None else {}
        chain: list[str] = []
        current = (file_id or "").strip()
        if not current or current.lower() in _DRIVE_ROOT_ALIASES:
            return [_DRIVE_ROOT_DISPLAY_NAME]
        for _ in range(max_depth):
            if not _is_safe_drive_id(current):
                # サニタイズして中断
                break
            cached = cache.get(current)
            if cached is None:
                try:
                    r = await client.get(
                        f"https://www.googleapis.com/drive/v3/files/{_safe_url_segment(current)}",
                        params={"fields": "id,name,parents", "supportsAllDrives": "true"},
                        headers={"Authorization": f"Bearer {token}"},
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.warning("resolve display chain: GET files/%s failed: %s", current[:20], exc)
                    break
                if r.status_code == 401:
                    # トークン期限切れは上位で処理されるので、ここでは表示チェーンを諸訲しない
                    break
                if not r.is_success:
                    break
                data = r.json()
                cached = {
                    "name": data.get("name") or current,
                    "parents": list(data.get("parents") or []),
                }
                cache[current] = cached
            chain.append(cached["name"])
            parents = cached["parents"]
            if not parents:
                break
            current = parents[0]
        chain.append(_DRIVE_ROOT_DISPLAY_NAME)
        chain.reverse()
        return chain

    async def refresh_auth(self) -> dict[str, Any]:
        """
        EN: Refresh Google Drive OAuth access token while preserving existing refresh_token if omitted in response.
        JA: Google Drive OAuth アクセストークンを更新する。レスポンスに refresh_token が含まれない場合も
            既存の refresh_token を保持し、エラーログへ機密値を含めない。
        """
        refresh = self.credentials.get("refresh_token")
        client_id = self.credentials.get("client_id")
        client_secret = self.credentials.get("client_secret")
        if not (refresh and client_id and client_secret):
            return {}
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                self.TOKEN_URL,
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": refresh,
                    "grant_type": "refresh_token",
                },
            )
        if r.is_success:
            payload = r.json()
            if payload.get("access_token"):
                self.credentials["access_token"] = payload["access_token"]
            if payload.get("expires_in"):
                self.credentials["expires_at"] = int(time.time()) + int(payload["expires_in"])
            # Google は refresh レスポンスで refresh_token を返さないことが多い。
            #       返ってきたときだけ上書きし、それ以外は既存を保つ。
            if payload.get("refresh_token"):
                self.credentials["refresh_token"] = payload["refresh_token"]
            logger.info("google_drive token refreshed successfully")
            return payload
        # ログにはステータスコードだけ、body は出さない (シークレット漏洩防止)。
        logger.warning("google_drive token refresh failed: status=%s", r.status_code)
        return {}

    async def test_connection(self) -> ConnectionTestResult:
        token = self.credentials.get("access_token")
        if not token:
            return ConnectionTestResult(False, "missing access_token", 0, "not_configured")
        folder_id = self._normalize_parent(self.remote_path, self.credentials) or "root"
        # folder_id に万一ユニコードが混ざると httpx が
        #       'ascii' codec エラーを起こすため、パーセントエンコードしておく。
        url = f"https://www.googleapis.com/drive/v3/files/{_safe_url_segment(folder_id)}"
        start = time.monotonic()
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(
                url,
                params={"fields": "id,name,mimeType", "supportsAllDrives": "true"},
                headers={"Authorization": f"Bearer {token}"},
            )
        if r.status_code == 401:
            return ConnectionTestResult(False, "token expired", 0, "expired")
        if not r.is_success:
            return ConnectionTestResult(False, r.text, 0, "error")
        latency = int((time.monotonic() - start) * 1000)
        return ConnectionTestResult(True, "drive folder reachable", latency, "authenticated")

    async def list_directory(self, path: str | None = None) -> BrowseResult:
        """
        修正:
          - path=None/空/"root"/"My Drive" は「マイドライブのルート」として扱う。
          - spaces=drive + supportsAllDrives + includeItemsFromAllDrives + corpora=user
            を指定し、ユーザーのマイドライブ・共有ドライブ双方で安定して列挙できる。
          - Drive API のページング (nextPageToken) を処理して、200 件以上でも列挙し切る。
          - 親 ID を entries の `parents[0]` から拾い、`BrowseResult.parent` に詰める
            (UI の「上へ」ナビゲーションを成立させるため)。
        """
        # アクセストークン欠落時は丁寧なメッセージを投げる。
        token = _require_access_token(self.credentials)
        parent = self._normalize_parent(path, self.credentials)
        if not parent:
            parent = "root"

        q = f"'{parent}' in parents and trashed = false"
        url = "https://www.googleapis.com/drive/v3/files"
        entries: list[RemoteEntry] = []
        parent_of_parent: str | None = None

        page_token: str | None = None
        # 表示用パスと親の表示パスを両方計算するためのキャッシュ。
        chain_cache: dict[str, dict[str, Any]] = {}
        current_display_path = _DRIVE_ROOT_DISPLAY_NAME
        parent_display_path = ""
        async with httpx.AsyncClient(timeout=30) as client:
            # まず parent 自体のメタデータを取得し、その親 ID を pick しておく
            # (UI の breadcrumb / 「上へ」用)。root の場合は親なし。
            if parent != "root":
                try:
                    meta = await client.get(
                        f"https://www.googleapis.com/drive/v3/files/{_safe_url_segment(parent)}",
                        params={"fields": "id,name,parents", "supportsAllDrives": "true"},
                        headers={"Authorization": f"Bearer {token}"},
                    )
                    if meta.is_success:
                        data = meta.json()
                        parents_list = data.get("parents") or []
                        if parents_list:
                            parent_of_parent = parents_list[0]
                        else:
                            # マイドライブ直下のフォルダならその親は root として扱う
                            parent_of_parent = "root"
                        # キャッシュに詰めておく
                        chain_cache[parent] = {
                            "name": data.get("name") or parent,
                            "parents": parents_list,
                        }
                except Exception:  # noqa: BLE001
                    parent_of_parent = None
                # current の表示パスを解決 (チェーン取得)
                try:
                    chain = await self._resolve_display_chain(client, token, parent, chain_cache)
                    if chain:
                        current_display_path = " / ".join(chain)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("failed to resolve display chain: %s", exc)
                # parent の表示パス (= current のひとつ上)
                if parent_of_parent and parent_of_parent != "root":
                    try:
                        pchain = await self._resolve_display_chain(client, token, parent_of_parent, chain_cache)
                        parent_display_path = " / ".join(pchain)
                    except Exception:  # noqa: BLE001
                        parent_display_path = _DRIVE_ROOT_DISPLAY_NAME
                elif parent_of_parent == "root":
                    parent_display_path = _DRIVE_ROOT_DISPLAY_NAME

            while True:
                params: dict[str, Any] = {
                    "q": q,
                    "fields": ("nextPageToken,files(id,name,mimeType,size,modifiedTime,parents)"),
                    "pageSize": 1000,
                    "spaces": "drive",
                    "supportsAllDrives": "true",
                    "includeItemsFromAllDrives": "true",
                    "corpora": "user",
                    "orderBy": "folder,name",
                }
                if page_token:
                    params["pageToken"] = page_token
                r = await client.get(
                    url,
                    params=params,
                    headers={"Authorization": f"Bearer {token}"},
                )
                # 401 はトークン期限切れとして扱う
                if r.status_code == 401:
                    raise ValueError("Google Drive token expired (401). Please re-login.")
                r.raise_for_status()
                payload = r.json()
                for f in payload.get("files", []) or []:
                    is_dir = f.get("mimeType") == "application/vnd.google-apps.folder"
                    modified = 0.0
                    if f.get("modifiedTime"):
                        try:
                            # RFC3339 → epoch seconds
                            from datetime import datetime

                            modified = datetime.fromisoformat(f["modifiedTime"].replace("Z", "+00:00")).timestamp()
                        except Exception:  # noqa: BLE001
                            modified = 0.0
                    # 子エントリの display_path は
                    #       「<current_display_path> / <name>」 として UI に出し、
                    #       フォルダ ID そのものは path として伝える。
                    name = f.get("name", "")
                    display_path = f"{current_display_path} / {name}" if current_display_path else name
                    entries.append(
                        RemoteEntry(
                            name=name,
                            path=f.get("id", ""),
                            is_dir=is_dir,
                            size=int(f.get("size", 0)) if f.get("size") else 0,
                            modified=modified,
                            display_path=display_path,
                        )
                    )
                page_token = payload.get("nextPageToken")
                if not page_token:
                    break

        # folder 優先、次に名前の自然順でソート。
        entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
        return BrowseResult(
            current=parent,
            parent=parent_of_parent,
            entries=entries,
            current_display_path=current_display_path,
            parent_display_path=parent_display_path,
        )

    def _upload_parent(self) -> str:
        """
        EN: Return the folder ID for new files, or an empty string for the root.
        JA: 新しいファイルを置くフォルダの ID を返す。ルートに置く場合は空文字を返す。
        """
        folder_id = str(self.remote_path or self.credentials.get("folder_id") or "").strip()
        if folder_id.lower() in _DRIVE_ROOT_ALIASES:
            return "root" if folder_id else ""
        if not _is_safe_drive_id(folder_id):
            raise ValueError(
                "Google Drive folder_id is not a valid identifier. Re-select the destination folder via the picker."
            )
        return folder_id

    def _metadata(self, name: str) -> dict[str, Any]:
        parent = self._upload_parent()
        return {"name": name, "parents": [parent]} if parent else {"name": name}

    async def upload_file(self, file_path: str, md5: str, sha256: str, *, journal: Journal | None = None) -> UploadResult:
        if not self.credentials.get("access_token"):
            return UploadResult(False, "", False, _NO_ACCESS_TOKEN_MSG, retryable=False)
        size = os.path.getsize(file_path)
        if size >= self.RESUMABLE_THRESHOLD:
            return await super().upload_file(file_path, md5, sha256, journal=journal)
        name = os.path.basename(file_path)
        with open(file_path, "rb") as source:
            content = source.read()
        try:
            data = await self._create_small(name, content, mimetypes.guess_type(name)[0] or "application/octet-stream")
        except (OSError, ValueError, httpx.HTTPError) as exc:
            return UploadResult(False, "", False, str(exc), retryable=not isinstance(exc, (PermissionError, ValueError)))
        file_id = str(data.get("id") or "")
        if int(data.get("size") or 0) != size:
            detail = f"google_drive upload size mismatch (local={size}, remote={data.get('size')})"
            return UploadResult(False, f"gdrive://{file_id}", False, detail, file_id=file_id)
        await self.copy_checksum_manifest(name, md5, sha256)
        return UploadResult(True, f"gdrive://{file_id}", True, "remote-size-check", file_id=file_id)

    async def _create_small(self, name: str, content: bytes, mime: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,size&supportsAllDrives=true",
                headers={"Authorization": f"Bearer {_require_access_token(self.credentials)}"},
                files={
                    "metadata": (None, json.dumps(self._metadata(name)), "application/json"),
                    "file": (name, content, mime),
                },
            )
        raise_for_remote(response, "google_drive upload")
        return response.json()

    async def put_small_file(self, name: str, content: bytes) -> None:
        await self._create_small(name, content, "application/json")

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
        token = _require_access_token(self.credentials)
        mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
        return DriveWriter(token, self._metadata(os.path.basename(name)), mime)

    def _search(self, name: str) -> dict[str, Any]:
        """
        EN: Return the search parameters for files with this name in the configured folder.
        JA: 設定中のフォルダで、この名前のファイルを探すためのパラメータを返す。
        """
        parent = self._normalize_parent(self.remote_path, self.credentials) or "root"
        escaped = name.replace("\\", "\\\\").replace("'", "\\'")
        return {
            "q": f"'{parent}' in parents and name = '{escaped}' and trashed = false",
            "fields": "files(id)",
            "pageSize": 5,
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }

    @staticmethod
    def _found_ids(response: httpx.Response) -> list[str]:
        raise_for_remote(response, "google_drive search")
        return [str(item["id"]) for item in (response.json() or {}).get("files") or [] if item.get("id")]

    def _open_ref(self, ref: RemoteRef) -> tuple[httpx.Client, str]:
        """
        EN: Return an authorized client and the URL of a stored file. The caller closes the client.
        JA: 認証済みのクライアントと、保存済みファイルの URL を返す。クライアントは呼び出し側が閉じる。
        """
        client = transfer_client(headers={"Authorization": f"Bearer {_require_access_token(self.credentials)}"})
        try:
            file_id = ref.file_id.strip().removeprefix("gdrive://")
            if not _is_safe_drive_id(file_id):
                found = self._found_ids(client.get(_DRIVE_FILES_URL, params=self._search(os.path.basename(ref.filename))))
                if not found:
                    raise FileNotFoundError(f"google_drive file not found: {ref.filename}")
                file_id = found[0]
            return client, f"https://www.googleapis.com/drive/v3/files/{_safe_url_segment(file_id)}"
        except BaseException:
            client.close()
            raise

    def open_reader(self, ref: RemoteRef, loop: asyncio.AbstractEventLoop) -> RangeReader:
        client, url = self._open_ref(ref)
        try:
            meta = client.get(url, params={"fields": "size", "supportsAllDrives": "true"})
            raise_for_remote(meta, "google_drive download")
            media = f"{url}?alt=media&supportsAllDrives=true"
            return HttpRangeReader(client, media, int(meta.json()["size"]), what="google_drive download")
        except BaseException:
            client.close()
            raise

    def fetch(self, ref: RemoteRef, sink: ByteSink, loop: asyncio.AbstractEventLoop) -> None:
        client, url = self._open_ref(ref)
        with closing(client):
            media = f"{url}?alt=media&supportsAllDrives=true"
            stream_to_sink(client, "GET", media, sink, what="google_drive download")

    async def free_bytes(self) -> int | None:
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(
                    "https://www.googleapis.com/drive/v3/about",
                    params={"fields": "storageQuota"},
                    headers={"Authorization": f"Bearer {_require_access_token(self.credentials)}"},
                )
            quota = response.json().get("storageQuota") or {}
            return max(0, int(quota["limit"]) - int(quota.get("usage") or 0))
        except (httpx.HTTPError, KeyError, ValueError):
            return None

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Permanently delete a backup file from Google Drive by file ID or folder/filename lookup.
        JA: ファイル ID またはフォルダ内検索によって Google Drive からバックアップファイルを削除する。
        """
        token = self.credentials.get("access_token")
        if not token:
            return False
        raw = (file_id_or_path or "").strip().removeprefix("gdrive://")
        name = os.path.basename(remote_filename or "")
        headers = {"Authorization": f"Bearer {token}"}

        async with httpx.AsyncClient(timeout=30) as client:

            async def _find(filename: str) -> list[str]:
                response = await client.get(_DRIVE_FILES_URL, params=self._search(filename), headers=headers)
                return self._found_ids(response)

            async def _delete(file_id: str) -> bool:
                url = f"{_DRIVE_FILES_URL}/{_safe_url_segment(file_id)}"
                response = await client.delete(url, params={"supportsAllDrives": "true"}, headers=headers)
                return bool(response.is_success)

            targets = [raw] if _is_safe_drive_id(raw) else (await _find(name) if name else [])
            deleted = [target for target in targets if await _delete(target)]
            if deleted and name:
                for extra in await _find(checksum_file_name(name)):
                    await _delete(extra)
            return bool(deleted)


# ---------------------------------------------------------------------------
# OneDrive
# ---------------------------------------------------------------------------
class OneDriveStorageAdapter(BaseStorageAdapter):
    storage_type = "onedrive"
    required_credentials: tuple[str, ...] = ("access_token",)

    TOKEN_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
    AUTH_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
    DEFAULT_SCOPE = "offline_access Files.ReadWrite"
    # EN: An upload session must be told the exact size, so a file of unknown size cannot be written directly.
    # JA: アップロードセッションには正確なサイズが必要なため、サイズが未確定のファイルは直接書き込めない。
    direct_write = False
    range_read = True
    keeps_checksum_file = True
    LARGE_THRESHOLD = 4 * 1024 * 1024

    async def refresh_auth(self) -> dict[str, Any]:
        refresh = self.credentials.get("refresh_token")
        client_id = self.credentials.get("client_id")
        client_secret = self.credentials.get("client_secret")
        if not (refresh and client_id):
            return {}
        data = {
            "client_id": client_id,
            "refresh_token": refresh,
            "grant_type": "refresh_token",
            "scope": self.credentials.get("scope") or self.DEFAULT_SCOPE,
        }
        if client_secret:
            data["client_secret"] = client_secret
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(self.TOKEN_URL, data=data)
        if r.is_success:
            payload = r.json()
            self.credentials["access_token"] = payload.get("access_token", self.credentials.get("access_token"))
            if payload.get("refresh_token"):
                self.credentials["refresh_token"] = payload["refresh_token"]
            if payload.get("expires_in"):
                self.credentials["expires_at"] = int(time.time()) + int(payload["expires_in"])
            return payload
        return {}

    async def test_connection(self) -> ConnectionTestResult:
        token = self.credentials.get("access_token")
        if not token:
            return ConnectionTestResult(False, "missing access_token", 0, "not_configured")
        item_id = self.remote_path or self.credentials.get("folder_id")
        if item_id:
            url = f"https://graph.microsoft.com/v1.0/me/drive/items/{item_id}"
        else:
            url = "https://graph.microsoft.com/v1.0/me/drive/root"
        start = time.monotonic()
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(url, headers={"Authorization": f"Bearer {token}"})
        if r.status_code == 401:
            return ConnectionTestResult(False, "token expired", 0, "expired")
        if not r.is_success:
            return ConnectionTestResult(False, r.text, 0, "error")
        latency = int((time.monotonic() - start) * 1000)
        return ConnectionTestResult(True, "onedrive ok", latency, "authenticated")

    async def list_directory(self, path: str | None = None) -> BrowseResult:
        # access_token 欠落時の KeyError を ValueError に変更
        token = _require_access_token(self.credentials)
        parent = path or self.remote_path or self.credentials.get("folder_id") or ""
        if parent:
            url = f"https://graph.microsoft.com/v1.0/me/drive/items/{parent}/children"
        else:
            url = "https://graph.microsoft.com/v1.0/me/drive/root/children"
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(
                url,
                headers={"Authorization": f"Bearer {token}"},
                params={"$top": 200, "$select": "id,name,size,folder,lastModifiedDateTime,parentReference"},
            )
        # 401 もフレンドリーに
        if r.status_code == 401:
            raise ValueError("OneDrive token expired (401). Please re-login.")
        r.raise_for_status()
        items = r.json().get("value", [])
        entries: list[RemoteEntry] = []
        parent_id: str | None = None
        for item in items:
            entries.append(
                RemoteEntry(
                    name=item["name"],
                    path=item["id"],
                    is_dir="folder" in item,
                    size=int(item.get("size", 0)),
                    display_path=item.get("webUrl", ""),
                )
            )
            parent_ref = item.get("parentReference") or {}
            parent_id = parent_ref.get("id") or parent_id
        entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
        return BrowseResult(current=parent or "root", parent=parent_id, entries=entries)

    def _item_url(self, name: str) -> str:
        """
        EN: Return the address of a file in the configured folder, which is either an item ID or a path.
        JA: 設定中のフォルダにあるファイルのアドレスを返す。フォルダは項目の ID かパスで指定されている。
        """
        folder_id = (self.remote_path if "/" not in self.remote_path else "") or self.credentials.get("folder_id")
        if folder_id:
            return f"https://graph.microsoft.com/v1.0/me/drive/items/{folder_id}:/{name}"
        remote = posixpath.join((self.remote_path or "").strip("/"), name).strip("/")
        return f"https://graph.microsoft.com/v1.0/me/drive/root:/{remote}"

    async def upload_file(self, file_path: str, md5: str, sha256: str, *, journal: Journal | None = None) -> UploadResult:
        if not self.credentials.get("access_token"):
            return UploadResult(False, "", False, _NO_ACCESS_TOKEN_MSG, retryable=False)
        size = os.path.getsize(file_path)
        if size >= self.LARGE_THRESHOLD:
            return await super().upload_file(file_path, md5, sha256, journal=journal)
        name = os.path.basename(file_path)
        with open(file_path, "rb") as source:
            content = source.read()
        try:
            stored = onedrive_stored_file(await self._put_small(name, content), sha256)
        except (OSError, ValueError, httpx.HTTPError) as exc:
            return UploadResult(False, "", False, str(exc), retryable=not isinstance(exc, (PermissionError, ValueError)))
        result = self.result_of(stored, size)
        if result.success:
            await self.copy_checksum_manifest(name, md5, sha256)
        return result

    async def _put_small(self, name: str, content: bytes) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.put(
                f"{self._item_url(name)}:/content",
                headers={"Authorization": f"Bearer {_require_access_token(self.credentials)}"},
                content=content,
            )
        raise_for_remote(response, "onedrive upload")
        return response.json()

    async def put_small_file(self, name: str, content: bytes) -> None:
        await self._put_small(name, content)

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
        if total_size is None:
            raise ValueError("i18n:backup.error_direct_needs_size")
        create_url = f"{self._item_url(os.path.basename(name))}:/createUploadSession"
        return OneDriveWriter(_require_access_token(self.credentials), create_url, total_size)

    def _ref_url(self, ref: RemoteRef) -> str:
        raw = ref.file_id.strip()
        if raw and not raw.startswith("http"):
            if "/" not in raw:
                return f"https://graph.microsoft.com/v1.0/me/drive/items/{raw}"
            return f"https://graph.microsoft.com/v1.0/me/drive/root:/{raw.strip('/')}"
        return self._item_url(os.path.basename(ref.filename))

    def _content(self, ref: RemoteRef) -> tuple[httpx.Client, str, int]:
        """
        EN: Return a client, the pre-authorized download address, and the size. The address needs no token, and the
            token must not be sent to the storage host behind it.
        JA: クライアント、認可済みのダウンロード用アドレス、サイズを返す。このアドレスにトークンは不要で、実体を置く
            ホストへトークンを送ってはならない。
        """
        client = transfer_client()
        try:
            token = _require_access_token(self.credentials)
            response = client.get(self._ref_url(ref), headers={"Authorization": f"Bearer {token}"})
            raise_for_remote(response, "onedrive download")
            item = response.json()
            url = str(item.get("@microsoft.graph.downloadUrl") or item.get("@content.downloadUrl") or "")
            if not url:
                raise FileNotFoundError(f"onedrive file not found: {ref.filename}")
            return client, url, int(item.get("size") or 0)
        except BaseException:
            client.close()
            raise

    def open_reader(self, ref: RemoteRef, loop: asyncio.AbstractEventLoop) -> RangeReader:
        client, url, size = self._content(ref)
        return HttpRangeReader(client, url, size, what="onedrive download")

    def fetch(self, ref: RemoteRef, sink: ByteSink, loop: asyncio.AbstractEventLoop) -> None:
        client, url, _size = self._content(ref)
        with closing(client):
            stream_to_sink(client, "GET", url, sink, what="onedrive download")

    async def free_bytes(self) -> int | None:
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(
                    "https://graph.microsoft.com/v1.0/me/drive",
                    headers={"Authorization": f"Bearer {_require_access_token(self.credentials)}"},
                )
            return int(response.json()["quota"]["remaining"])
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return None

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Delete a backup file from OneDrive by item ID or path.
        JA: アイテム ID またはパス指定を用いて OneDrive からバックアップファイルを削除する。
        """
        token = self.credentials.get("access_token")
        if not token:
            return False
        name = os.path.basename(remote_filename or "")
        if not name and (not file_id_or_path or file_id_or_path.startswith("http")):
            return False
        headers = {"Authorization": f"Bearer {token}"}
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.delete(self._ref_url(RemoteRef(file_id_or_path or "", name)), headers=headers)
                if response.is_success and name:
                    await client.delete(self._item_url(checksum_file_name(name)), headers=headers)
            return bool(response.is_success)
        except Exception:  # noqa: BLE001
            return False


# ---------------------------------------------------------------------------
# Dropbox
# ---------------------------------------------------------------------------
class DropboxStorageAdapter(BaseStorageAdapter):
    storage_type = "dropbox"
    required_credentials: tuple[str, ...] = ("access_token",)

    TOKEN_URL = "https://api.dropboxapi.com/oauth2/token"
    direct_write = True
    range_read = True
    keeps_checksum_file = True
    SESSION_THRESHOLD = 8 * 1024 * 1024

    async def refresh_auth(self) -> dict[str, Any]:
        refresh = self.credentials.get("refresh_token")
        client_id = self.credentials.get("client_id") or self.credentials.get("app_key")
        client_secret = self.credentials.get("client_secret") or self.credentials.get("app_secret")
        if not (refresh and client_id):
            return {}
        data = {"grant_type": "refresh_token", "refresh_token": refresh, "client_id": client_id}
        if client_secret:
            data["client_secret"] = client_secret
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(self.TOKEN_URL, data=data)
        if r.is_success:
            payload = r.json()
            self.credentials["access_token"] = payload.get("access_token", self.credentials.get("access_token"))
            if payload.get("expires_in"):
                self.credentials["expires_at"] = int(time.time()) + int(payload["expires_in"])
            return payload
        return {}

    async def test_connection(self) -> ConnectionTestResult:
        token = self.credentials.get("access_token")
        if not token:
            return ConnectionTestResult(False, "missing access_token", 0, "not_configured")
        start = time.monotonic()
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                "https://api.dropboxapi.com/2/users/get_current_account",
                headers={"Authorization": f"Bearer {token}"},
            )
        if r.status_code == 401:
            return ConnectionTestResult(False, "token expired", 0, "expired")
        if not r.is_success:
            return ConnectionTestResult(False, r.text, 0, "error")
        latency = int((time.monotonic() - start) * 1000)
        return ConnectionTestResult(True, "dropbox ok", latency, "authenticated")

    async def list_directory(self, path: str | None = None) -> BrowseResult:
        # access_token 欠落時の KeyError を ValueError に変更
        token = _require_access_token(self.credentials)
        folder = path if path is not None else (self.credentials.get("folder_path") or self.remote_path or "")
        folder = folder.strip("/")
        dbx_path = "" if not folder else "/" + folder
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                "https://api.dropboxapi.com/2/files/list_folder",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json={"path": dbx_path, "recursive": False},
            )
        if r.status_code == 401:
            raise ValueError("Dropbox token expired (401). Please re-login.")
        r.raise_for_status()
        items = r.json().get("entries", [])
        entries: list[RemoteEntry] = []
        for item in items:
            tag = item.get(".tag", "")
            entries.append(
                RemoteEntry(
                    name=item.get("name", ""),
                    path=(item.get("path_lower") or item.get("path_display") or "").lstrip("/"),
                    is_dir=tag == "folder",
                    size=int(item.get("size", 0)),
                    display_path=item.get("path_display", ""),
                )
            )
        entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
        parent = "/".join(folder.split("/")[:-1]) if folder else None
        return BrowseResult(current=folder, parent=parent, entries=entries)

    def _path(self, name: str) -> str:
        return "/" + posixpath.join((self.remote_path or "").strip("/"), name).strip("/")

    async def upload_file(self, file_path: str, md5: str, sha256: str, *, journal: Journal | None = None) -> UploadResult:
        if not self.credentials.get("access_token"):
            return UploadResult(False, "", False, _NO_ACCESS_TOKEN_MSG, retryable=False)
        size = os.path.getsize(file_path)
        if size >= self.SESSION_THRESHOLD:
            return await super().upload_file(file_path, md5, sha256, journal=journal)
        name = os.path.basename(file_path)
        with open(file_path, "rb") as source:
            content = source.read()
        try:
            data = await self._upload_small(name, content)
        except (OSError, ValueError, httpx.HTTPError) as exc:
            return UploadResult(False, "", False, str(exc), retryable=not isinstance(exc, (PermissionError, ValueError)))
        path = self._path(name)
        file_id = str(data.get("id") or path)
        if int(data.get("size") or 0) != size:
            detail = f"dropbox upload size mismatch (local={size}, remote={data.get('size')})"
            return UploadResult(False, f"dropbox://{path}", False, detail, file_id=file_id)
        await self.copy_checksum_manifest(name, md5, sha256)
        return UploadResult(True, f"dropbox://{path}", True, "remote-size-check", file_id=file_id)

    async def _upload_small(self, name: str, content: bytes) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                "https://content.dropboxapi.com/2/files/upload",
                headers={
                    "Authorization": f"Bearer {_require_access_token(self.credentials)}",
                    "Dropbox-API-Arg": json.dumps({"path": self._path(name), "mode": "overwrite"}),
                    "Content-Type": "application/octet-stream",
                },
                content=content,
            )
        raise_for_remote(response, "dropbox upload")
        return response.json()

    async def put_small_file(self, name: str, content: bytes) -> None:
        await self._upload_small(name, content)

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
        def _new_token() -> str:
            # EN: Writers run in a worker thread without an event loop, so this one-off request may use its own.
            # JA: 書き込みはイベントループのないワーカースレッドで動くため、この 1 回だけ専用のループを使う。
            asyncio.run(self.refresh_auth())
            return str(self.credentials.get("access_token") or "")

        return DropboxWriter(_require_access_token(self.credentials), self._path(os.path.basename(name)), _new_token)

    def _ref_path(self, ref: RemoteRef) -> str:
        raw = ref.file_id.strip().removeprefix("dropbox://")
        if not raw:
            return self._path(os.path.basename(ref.filename))
        return raw if raw.startswith(("/", "id:")) else f"/{raw}"

    def _download_headers(self, path: str) -> dict[str, str]:
        token = _require_access_token(self.credentials)
        return {"Authorization": f"Bearer {token}", "Dropbox-API-Arg": json.dumps({"path": path})}

    def open_reader(self, ref: RemoteRef, loop: asyncio.AbstractEventLoop) -> RangeReader:
        path = self._ref_path(ref)
        client = transfer_client()
        try:
            meta = client.post(
                "https://api.dropboxapi.com/2/files/get_metadata",
                headers={"Authorization": f"Bearer {_require_access_token(self.credentials)}"},
                json={"path": path},
            )
            if meta.status_code == 409:
                raise FileNotFoundError(f"dropbox file not found: {ref.filename}")
            raise_for_remote(meta, "dropbox download")
            return HttpRangeReader(
                client,
                "https://content.dropboxapi.com/2/files/download",
                int(meta.json()["size"]),
                what="dropbox download",
                method="POST",
                headers=self._download_headers(path),
            )
        except BaseException:
            client.close()
            raise

    def fetch(self, ref: RemoteRef, sink: ByteSink, loop: asyncio.AbstractEventLoop) -> None:
        url = "https://content.dropboxapi.com/2/files/download"
        with transfer_client() as client:
            headers = self._download_headers(self._ref_path(ref))
            with client.stream("POST", url, headers=headers) as response:
                if response.status_code == 409:
                    raise FileNotFoundError(f"dropbox file not found: {ref.filename}")
                raise_for_remote(response, "dropbox download")
                for chunk in response.iter_bytes(BLOCK_BYTES):
                    sink(chunk)

    async def free_bytes(self) -> int | None:
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    "https://api.dropboxapi.com/2/users/get_space_usage",
                    headers={"Authorization": f"Bearer {_require_access_token(self.credentials)}"},
                )
            usage = response.json()
            return max(0, int(usage["allocation"]["allocated"]) - int(usage["used"]))
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return None

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Delete an archive file from Dropbox by file ID or remote path.
        JA: ファイル ID またはリモートパスを指定して Dropbox からアーカイブファイルを削除する。
        """
        token = self.credentials.get("access_token")
        if not token:
            return False
        name = os.path.basename(remote_filename or "")
        if not file_id_or_path and not name:
            return False
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                deleted = await self._delete_path(client, token, self._ref_path(RemoteRef(file_id_or_path or "", name)))
                if deleted and name:
                    await self._delete_path(client, token, self._path(checksum_file_name(name)))
            return deleted
        except Exception:  # noqa: BLE001
            return False

    @staticmethod
    async def _delete_path(client: httpx.AsyncClient, token: str, path: str) -> bool:
        response = await client.post(
            "https://api.dropboxapi.com/2/files/delete_v2",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"path": path},
        )
        return bool(response.is_success)


__all__ = [
    "S3StorageAdapter",
    "DriveStorageAdapter",
    "OneDriveStorageAdapter",
    "DropboxStorageAdapter",
]
