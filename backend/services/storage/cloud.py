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
from pathlib import Path
from typing import Any
from urllib.parse import quote as urlquote

import httpx

from services.storage.base import (
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    UploadResult,
)

logger = logging.getLogger(__name__)

# Google Drive ルートの表示名 (UI 侧で上書き可能だが、
# サーバー返しの display_path に含めるべース名)
_DRIVE_ROOT_DISPLAY_NAME = "My Drive"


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


class S3StorageAdapter(BaseStorageAdapter):
    storage_type = "s3"
    required_credentials: tuple[str, ...] = ("access_key_id", "secret_access_key", "bucket")

    MULTIPART_THRESHOLD = 16 * 1024 * 1024  # 16 MB
    MULTIPART_CHUNK = 8 * 1024 * 1024  # 8  MB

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

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        bucket = self.credentials["bucket"]
        prefix = (self.remote_path or "").strip("/")
        key = "/".join(part for part in [prefix, os.path.basename(file_path)] if part)
        size = os.path.getsize(file_path)

        def _run() -> tuple[str, int]:
            from boto3.s3.transfer import TransferConfig

            client = self._client()
            raw_mb = self.credentials.get("multipart_threshold_mb")
            try:
                threshold_bytes = int(raw_mb) * 1024 * 1024 if raw_mb is not None and int(raw_mb) > 0 else self.MULTIPART_THRESHOLD
            except (TypeError, ValueError):
                threshold_bytes = self.MULTIPART_THRESHOLD
            cfg = TransferConfig(
                multipart_threshold=threshold_bytes,
                multipart_chunksize=self.MULTIPART_CHUNK,
                use_threads=True,
            )
            extra_args: dict[str, Any] = {"Metadata": {"md5": md5, "sha256": sha256}}
            storage_class = str(self.credentials.get("storage_class") or "").strip()
            if storage_class:
                extra_args["StorageClass"] = storage_class
            client.upload_file(
                file_path,
                bucket,
                key,
                ExtraArgs=extra_args,
                Config=cfg,
            )
            head = client.head_object(Bucket=bucket, Key=key)
            return f"s3://{bucket}/{key}", int(head["ContentLength"])

        try:
            location, remote_size = await asyncio.to_thread(_run)
        except Exception as exc:  # noqa: BLE001
            return UploadResult(False, "", False, f"s3 upload error: {exc}")
        # post-upload verification を success と直結させる。
        verified = remote_size == size
        if not verified:
            return UploadResult(
                False,
                location,
                False,
                f"s3 upload size mismatch (local={size}, remote={remote_size})",
            )
        return UploadResult(True, location, True, "remote-size-check", file_id=key)

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Delete an uploaded object from S3 or S3-compatible bucket.
        JA: S3 または S3 互換バケットからアップロード済みオブジェクトを削除する。
        """
        bucket = self.credentials.get("bucket")
        if not bucket:
            return False
        raw = (file_id_or_path or "").strip()
        s3_prefix = f"s3://{bucket}/"
        if raw.startswith(s3_prefix):
            key = raw[len(s3_prefix) :]
        elif raw:
            key = raw.lstrip("/")
        elif remote_filename:
            prefix = (self.remote_path or "").strip("/")
            key = "/".join(part for part in [prefix, os.path.basename(remote_filename)] if part)
        else:
            return False
        if not key:
            return False

        def _delete() -> bool:
            try:
                self._client().delete_object(Bucket=bucket, Key=key)
                return True
            except Exception:  # noqa: BLE001
                return False

        return await asyncio.to_thread(_delete)

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        bucket = self.credentials["bucket"]
        prefix = "/".join(
            part
            for part in [(self.remote_path or "").strip("/"), directory.strip("/"), os.path.basename(temp_path)]
            if part
        )
        await asyncio.to_thread(self._client().upload_file, temp_path, bucket, prefix)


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

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        # トークン欠落で UploadResult.success=False を返す
        token = self.credentials.get("access_token")
        if not token:
            logger.warning("google_drive upload skipped: missing access_token")
            return UploadResult(False, "", False, _NO_ACCESS_TOKEN_MSG)
        # EN: Prefer unified remote_path folder ID with legacy fallback to credentials.folder_id.
        # JA: 統一設定の remote_path を優先し、未設定時のみ旧 credentials.folder_id へフォールバックする。
        folder_id = (self.remote_path if self.remote_path else None) or self.credentials.get("folder_id")
        # "root" 別名をそのまま `parents=[...]` に渡すと Drive API が 404 を返すため、
        #       別名の場合は明示的に "root" に正規化しておく。
        if folder_id and str(folder_id).strip().lower() in _DRIVE_ROOT_ALIASES:
            folder_id = "root"
        # 万一 folder_id に unsafe な値 (日本語 display_path など) が残っていた場合は
        #       システムトレースを付けてエラーを明示し、アップロードを中断する。
        if folder_id and folder_id != "root" and not _is_safe_drive_id(str(folder_id)):
            msg = "Google Drive folder_id is not a valid identifier. Re-select the destination folder via the picker."
            logger.warning("%s value=%r", msg, str(folder_id)[:40])
            return UploadResult(False, "", False, msg)
        name = os.path.basename(file_path)
        mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
        metadata: dict[str, Any] = {"name": name}
        if folder_id:
            metadata["parents"] = [folder_id]
        size = os.path.getsize(file_path)

        try:
            if size < self.RESUMABLE_THRESHOLD:
                with open(file_path, "rb") as fh:
                    async with httpx.AsyncClient(timeout=None) as client:
                        r = await client.post(
                            "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,size&supportsAllDrives=true",
                            headers={"Authorization": f"Bearer {token}"},
                            files={
                                "metadata": (None, json.dumps(metadata), "application/json"),
                                "file": (name, fh, mime),
                            },
                        )
            else:
                r = await self._resumable_upload(token, file_path, metadata, mime)
        except Exception as exc:  # noqa: BLE001
            return UploadResult(False, "", False, str(exc))
        data = r.json() if r.content else {}
        # HTTP 成功 + remote size 一致でのみ実保存成功と扱う。
        http_ok = bool(r.is_success)
        verified = http_ok and int(data.get("size", 0)) == size
        if http_ok and verified:
            await self.copy_checksum_manifest(name, md5, sha256)
        if not http_ok:
            return UploadResult(False, "", False, r.text[:500] or f"google_drive http {r.status_code}")
        if not verified:
            return UploadResult(
                False,
                f"gdrive://{data.get('id', '')}",
                False,
                f"google_drive upload size mismatch (expected={size}, remote={data.get('size')})",
            )
        file_id = str(data.get("id") or "")
        return UploadResult(True, f"gdrive://{file_id}", True, "remote-size-check", file_id=file_id)

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Permanently delete a backup file from Google Drive by file ID or folder/filename lookup.
        JA: ファイル ID またはフォルダ内検索によって Google Drive からバックアップファイルを削除する。
        """
        token = self.credentials.get("access_token")
        if not token:
            return False
        raw = (file_id_or_path or "").strip()
        if raw.startswith("gdrive://"):
            raw = raw[len("gdrive://") :]
        headers = {"Authorization": f"Bearer {token}"}
        target_ids: list[str] = []
        async with httpx.AsyncClient(timeout=30) as client:
            if raw and _is_safe_drive_id(raw) and "/" not in raw:
                target_ids.append(raw)
            elif remote_filename:
                parent_id = self._normalize_parent(self.remote_path, self.credentials) or "root"
                fname = os.path.basename(remote_filename)
                escaped_fname = fname.replace("'", "\\'")
                q = f"'{parent_id}' in parents and name = '{escaped_fname}' and trashed = false"
                r = await client.get(
                    "https://www.googleapis.com/drive/v3/files",
                    params={
                        "q": q,
                        "fields": "files(id)",
                        "pageSize": 5,
                        "supportsAllDrives": "true",
                        "includeItemsFromAllDrives": "true",
                    },
                    headers=headers,
                )
                if r.is_success:
                    for item in (r.json() or {}).get("files") or []:
                        if item.get("id"):
                            target_ids.append(str(item["id"]))
            if not target_ids:
                return False
            deleted = False
            for fid in target_ids:
                resp = await client.delete(
                    f"https://www.googleapis.com/drive/v3/files/{_safe_url_segment(fid)}",
                    params={"supportsAllDrives": "true"},
                    headers=headers,
                )
                if resp.is_success:
                    deleted = True
            return deleted

    async def _resumable_upload(
        self, token: str, file_path: str, metadata: dict[str, Any], mime: str
    ) -> httpx.Response:
        async with httpx.AsyncClient(timeout=None) as client:
            init = await client.post(
                "https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&fields=id,name,size&supportsAllDrives=true",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json; charset=UTF-8",
                    "X-Upload-Content-Type": mime,
                },
                content=json.dumps(metadata).encode(),
            )
            init.raise_for_status()
            upload_url = init.headers.get("Location") or init.headers.get("location")
            if not upload_url:
                raise RuntimeError("Google Drive resumable upload URL not returned")
            size = os.path.getsize(file_path)
            with open(file_path, "rb") as fh:
                r = await client.put(
                    upload_url,
                    headers={"Content-Length": str(size), "Content-Type": mime},
                    content=fh.read(),
                )
            return r

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        # トークン欠落時は静かに何もしない (チェックサムマニフェスト保存は best-effort)
        token = self.credentials.get("access_token")
        if not token:
            return
        with open(temp_path, "rb") as fh:
            async with httpx.AsyncClient(timeout=120) as client:
                await client.post(
                    "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&supportsAllDrives=true",
                    headers={"Authorization": f"Bearer {token}"},
                    files={
                        "metadata": (None, json.dumps({"name": os.path.basename(temp_path)}), "application/json"),
                        "file": (os.path.basename(temp_path), fh, "application/json"),
                    },
                )


# ---------------------------------------------------------------------------
# OneDrive
# ---------------------------------------------------------------------------
class OneDriveStorageAdapter(BaseStorageAdapter):
    storage_type = "onedrive"
    required_credentials: tuple[str, ...] = ("access_token",)

    TOKEN_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
    AUTH_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
    DEFAULT_SCOPE = "offline_access Files.ReadWrite"
    LARGE_THRESHOLD = 4 * 1024 * 1024  # 4 MB (createUploadSession)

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

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        # アクセストークン欠落チェック
        token = self.credentials.get("access_token")
        if not token:
            return UploadResult(False, "", False, _NO_ACCESS_TOKEN_MSG)
        size = os.path.getsize(file_path)
        name = os.path.basename(file_path)
        folder_id = (
            self.remote_path if self.remote_path and "/" not in self.remote_path else ""
        ) or self.credentials.get("folder_id")
        try:
            if size < self.LARGE_THRESHOLD:
                if folder_id:
                    url = f"https://graph.microsoft.com/v1.0/me/drive/items/{folder_id}:/{name}:/content"
                else:
                    remote = posixpath.join((self.remote_path or "").strip("/"), name).strip("/")
                    url = f"https://graph.microsoft.com/v1.0/me/drive/root:/{remote}:/content"
                content = Path(file_path).read_bytes()
                async with httpx.AsyncClient(timeout=None) as client:
                    r = await client.put(url, headers={"Authorization": f"Bearer {token}"}, content=content)
            else:
                r = await self._session_upload(token, file_path, folder_id)
        except Exception as exc:  # noqa: BLE001
            return UploadResult(False, "", False, str(exc))
        data = r.json() if r.content else {}
        # OneDrive も実書き込みサイズで成功判定する。
        http_ok = bool(r.is_success)
        verified = http_ok and int(data.get("size", 0)) == size
        if http_ok and verified:
            await self.copy_checksum_manifest(name, md5, sha256)
        if not http_ok:
            return UploadResult(False, "", False, r.text[:500] or f"onedrive http {r.status_code}")
        if not verified:
            return UploadResult(
                False,
                data.get("webUrl", name),
                False,
                f"onedrive upload size mismatch (expected={size}, remote={data.get('size')})",
            )
        file_id = str(data.get("id") or "")
        return UploadResult(True, data.get("webUrl", name), True, "remote-size-check", file_id=file_id)

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Delete a backup file from OneDrive by item ID or path.
        JA: アイテム ID またはパス指定を用いて OneDrive からバックアップファイルを削除する。
        """
        token = self.credentials.get("access_token")
        if not token:
            return False
        raw = (file_id_or_path or "").strip()
        if raw and not raw.startswith("http") and "/" not in raw:
            url = f"https://graph.microsoft.com/v1.0/me/drive/items/{raw}"
        elif raw and not raw.startswith("http") and "/" in raw:
            url = f"https://graph.microsoft.com/v1.0/me/drive/root:/{raw.lstrip('/')}"
        elif remote_filename:
            name = os.path.basename(remote_filename)
            folder_id = (
                self.remote_path if self.remote_path and "/" not in self.remote_path else ""
            ) or self.credentials.get("folder_id")
            if folder_id:
                url = f"https://graph.microsoft.com/v1.0/me/drive/items/{folder_id}:/{name}"
            else:
                remote = posixpath.join((self.remote_path or "").strip("/"), name).strip("/")
                url = f"https://graph.microsoft.com/v1.0/me/drive/root:/{remote}"
        else:
            return False
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.delete(url, headers={"Authorization": f"Bearer {token}"})
            return bool(r.is_success)
        except Exception:  # noqa: BLE001
            return False

    async def _session_upload(self, token: str, file_path: str, folder_id: str | None) -> httpx.Response:
        name = os.path.basename(file_path)
        resolved_folder_id = (
            folder_id
            or (self.remote_path if self.remote_path and "/" not in self.remote_path else "")
            or self.credentials.get("folder_id")
        )
        if resolved_folder_id:
            create_url = (
                f"https://graph.microsoft.com/v1.0/me/drive/items/{resolved_folder_id}:/{name}:/createUploadSession"
            )
        else:
            remote = posixpath.join((self.remote_path or "").strip("/"), name).strip("/")
            create_url = f"https://graph.microsoft.com/v1.0/me/drive/root:/{remote}:/createUploadSession"
        chunk = 5 * 1024 * 1024  # 5 MB
        size = os.path.getsize(file_path)
        async with httpx.AsyncClient(timeout=None) as client:
            init = await client.post(
                create_url,
                headers={"Authorization": f"Bearer {token}"},
                json={"item": {"@microsoft.graph.conflictBehavior": "replace"}},
            )
            init.raise_for_status()
            session_url = init.json()["uploadUrl"]
            with open(file_path, "rb") as fh:
                offset = 0
                r: httpx.Response | None = None
                while offset < size:
                    data = fh.read(chunk)
                    end = offset + len(data) - 1
                    r = await client.put(
                        session_url,
                        headers={"Content-Range": f"bytes {offset}-{end}/{size}", "Content-Length": str(len(data))},
                        content=data,
                    )
                    offset = end + 1
                if r is None:
                    raise RuntimeError("OneDrive session upload produced no response")
                return r

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        # token 欠落時は何もしない (best-effort)
        token = self.credentials.get("access_token")
        if not token:
            return
        remote = posixpath.join(
            (self.remote_path or "").strip("/"), directory.strip("/"), os.path.basename(temp_path)
        ).strip("/")
        url = f"https://graph.microsoft.com/v1.0/me/drive/root:/{remote}:/content"
        async with httpx.AsyncClient(timeout=120) as client:
            await client.put(url, headers={"Authorization": f"Bearer {token}"}, content=Path(temp_path).read_bytes())


# ---------------------------------------------------------------------------
# Dropbox
# ---------------------------------------------------------------------------
class DropboxStorageAdapter(BaseStorageAdapter):
    storage_type = "dropbox"
    required_credentials: tuple[str, ...] = ("access_token",)

    TOKEN_URL = "https://api.dropboxapi.com/oauth2/token"
    SESSION_THRESHOLD = 140 * 1024 * 1024  # Dropbox single-upload limit ~150 MB
    SESSION_CHUNK = 8 * 1024 * 1024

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

    async def upload_file(self, file_path: str, md5: str, sha256: str) -> UploadResult:
        # アクセストークン欠落チェック
        token = self.credentials.get("access_token")
        if not token:
            return UploadResult(False, "", False, _NO_ACCESS_TOKEN_MSG)
        size = os.path.getsize(file_path)
        name = os.path.basename(file_path)
        remote = "/" + posixpath.join((self.remote_path or "").strip("/"), name).strip("/")
        try:
            if size < self.SESSION_THRESHOLD:
                async with httpx.AsyncClient(timeout=None) as client:
                    r = await client.post(
                        "https://content.dropboxapi.com/2/files/upload",
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Dropbox-API-Arg": json.dumps({"path": remote, "mode": "overwrite"}),
                            "Content-Type": "application/octet-stream",
                        },
                        content=Path(file_path).read_bytes(),
                    )
            else:
                r = await self._session_upload(token, file_path, remote)
        except Exception as exc:  # noqa: BLE001
            return UploadResult(False, "", False, str(exc))
        data = r.json() if r.content else {}
        # Dropbox もサイズ一致を実保存成功の条件にする。
        http_ok = bool(r.is_success)
        verified = http_ok and int(data.get("size", 0)) == size
        if http_ok and verified:
            await self.copy_checksum_manifest(name, md5, sha256)
        if not http_ok:
            return UploadResult(False, "", False, r.text[:500] or f"dropbox http {r.status_code}")
        if not verified:
            return UploadResult(
                False,
                f"dropbox://{remote}",
                False,
                f"dropbox upload size mismatch (expected={size}, remote={data.get('size')})",
            )
        file_id = str(data.get("id") or remote)
        return UploadResult(True, f"dropbox://{remote}", True, "remote-size-check", file_id=file_id)

    async def delete_file(self, file_id_or_path: str, remote_filename: str | None = None) -> bool:
        """
        EN: Delete an archive file from Dropbox by file ID or remote path.
        JA: ファイル ID またはリモートパスを指定して Dropbox からアーカイブファイルを削除する。
        """
        token = self.credentials.get("access_token")
        if not token:
            return False
        raw = (file_id_or_path or "").strip()
        if raw.startswith("dropbox://"):
            raw = raw[len("dropbox://") :]
        if raw:
            dbx_path = raw if (raw.startswith("/") or raw.startswith("id:")) else "/" + raw.lstrip("/")
        elif remote_filename:
            remote = "/" + posixpath.join(
                (self.remote_path or "").strip("/"), os.path.basename(remote_filename)
            ).strip("/")
            dbx_path = remote
        else:
            return False
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post(
                    "https://api.dropboxapi.com/2/files/delete_v2",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                    },
                    json={"path": dbx_path},
                )
            return bool(r.is_success)
        except Exception:  # noqa: BLE001
            return False

    async def _session_upload(self, token: str, file_path: str, remote: str) -> httpx.Response:
        async with httpx.AsyncClient(timeout=None) as client:
            start_r = await client.post(
                "https://content.dropboxapi.com/2/files/upload_session/start",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Dropbox-API-Arg": json.dumps({"close": False}),
                    "Content-Type": "application/octet-stream",
                },
                content=b"",
            )
            start_r.raise_for_status()
            session_id = start_r.json()["session_id"]
            offset = 0
            size = os.path.getsize(file_path)
            with open(file_path, "rb") as fh:
                while True:
                    chunk = fh.read(self.SESSION_CHUNK)
                    if not chunk:
                        break
                    if offset + len(chunk) >= size:
                        # finish
                        r = await client.post(
                            "https://content.dropboxapi.com/2/files/upload_session/finish",
                            headers={
                                "Authorization": f"Bearer {token}",
                                "Dropbox-API-Arg": json.dumps(
                                    {
                                        "cursor": {"session_id": session_id, "offset": offset},
                                        "commit": {"path": remote, "mode": "overwrite"},
                                    }
                                ),
                                "Content-Type": "application/octet-stream",
                            },
                            content=chunk,
                        )
                        return r
                    await client.post(
                        "https://content.dropboxapi.com/2/files/upload_session/append_v2",
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Dropbox-API-Arg": json.dumps(
                                {"cursor": {"session_id": session_id, "offset": offset}, "close": False}
                            ),
                            "Content-Type": "application/octet-stream",
                        },
                        content=chunk,
                    )
                    offset += len(chunk)
            raise RuntimeError("Dropbox session upload did not finish")

    async def upload_temp_file(self, temp_path: str, directory: str) -> None:
        # token 欠落時は何もしない (best-effort)
        token = self.credentials.get("access_token")
        if not token:
            return
        remote = "/" + posixpath.join(
            (self.remote_path or "").strip("/"), directory.strip("/"), os.path.basename(temp_path)
        ).strip("/")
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


__all__ = [
    "S3StorageAdapter",
    "DriveStorageAdapter",
    "OneDriveStorageAdapter",
    "DropboxStorageAdapter",
]
