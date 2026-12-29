# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Storage destination management service handling encryption, redaction, and target normalization.
JA: 暗号化、機密値マスク、および保存先正規化を処理するストレージ保存先管理サービス。
"""

from __future__ import annotations

import asyncio
import fnmatch
import hashlib
import json
import logging
import time
import uuid
from collections.abc import Callable
from typing import Any, Dict, List

from core.crypto import decrypt_dict, encrypt_dict

from services.backup_state import BackupCancelled
from services.storage import (
    ADAPTERS,
    SUPPORTED_TYPES,
    BrowseResult,
    ConnectionTestResult,
    UploadResult,
    resolve_adapter,
)
from services.storage.base import RemoteRef
from services.storage.streams import RemoteWriter

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers: credential cryptography (opt-in, backwards compatible)
# ---------------------------------------------------------------------------
_ENCRYPTED_PREFIX = "enc:v1:"


def _maybe_encrypt_credentials(raw: Any) -> str:
    """
    EN: Serialize and encrypt storage credential dictionary for secure database storage.
    JA: DB 保存用にストレージ認証情報辞書をシリアライズし、暗号化文字列へ変換する。
    """
    if not raw:
        return ""
    if isinstance(raw, str):
        # 既に暗号化済みならそのまま
        if raw.startswith(_ENCRYPTED_PREFIX):
            return raw
        # 平文 JSON とみなして dict 化してから暗号化
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return raw
    elif isinstance(raw, dict):
        data = raw
    else:
        return ""
    if not data:
        return ""
    return _ENCRYPTED_PREFIX + encrypt_dict(data)


def _decrypt_credentials(stored: Any) -> dict[str, Any]:
    """
    EN: Decrypt stored credentials string from database into credential dictionary.
    JA: データベースに格納された暗号化認証情報文字列を辞書へ復号する。
    """
    if not stored:
        return {}
    if isinstance(stored, dict):
        return stored
    if isinstance(stored, str):
        if stored.startswith(_ENCRYPTED_PREFIX):
            token = stored[len(_ENCRYPTED_PREFIX) :]
            return decrypt_dict(token)
        try:
            return json.loads(stored)
        except (json.JSONDecodeError, TypeError):
            return {}
    return {}


def _redact_credentials(creds: dict[str, Any]) -> dict[str, Any]:
    """
    EN: Mask sensitive credential fields (passwords, tokens, secrets) for safe UI presentation.
    JA: UI 表示用に機密フィールド（パスワード、トークン、秘密鍵等）を安全にマスクする。
    """
    masked: dict[str, Any] = {}
    secret_keys = {
        "password",
        "passphrase",
        "secret_access_key",
        "access_token",
        "refresh_token",
        "client_secret",
        "private_key",
        "host_key",
        "app_secret",
        "app_password",
        "token",
    }
    for key, value in creds.items():
        if key in secret_keys and value:
            masked[key] = "•" * 8
        else:
            masked[key] = value
    return masked


# ---------------------------------------------------------------------------
# Main service
# ---------------------------------------------------------------------------
class StorageService:
    # ------------------------------------------------------------------
    # Normalisation
    # ------------------------------------------------------------------
    @staticmethod
    def normalize_targets(raw_targets: str | list[dict[str, Any]] | None) -> List[dict[str, Any]]:
        """
        EN: Normalize storage target list, assign UUIDs, and sort by ascending priority order.
        JA: 保存先リストを正規化し、UUID を補完して priority 昇順にソートする。
        """
        if not raw_targets:
            return []
        if isinstance(raw_targets, str):
            try:
                targets = json.loads(raw_targets)
            except json.JSONDecodeError:
                return []
        else:
            targets = raw_targets
        if not isinstance(targets, list):
            return []

        normalized: list[dict[str, Any]] = []
        for index, target in enumerate(targets):
            if not isinstance(target, dict):
                continue
            storage_type = str(target.get("storage_type") or target.get("type") or "s3")
            if storage_type not in SUPPORTED_TYPES:
                # 未知の保存先種別は読み込み時にスキップせず保持はするが、実行時に弾かれる
                logger.warning("Unknown storage type in profile: %s", storage_type)
            stored_credentials = target.get("credentials_json") or target.get("credentials") or ""
            credentials = _decrypt_credentials(stored_credentials)
            resolved_remote = target.get("remote_path", "") or target.get("root_path_or_id", "")
            if not resolved_remote and storage_type in {"google_drive", "onedrive"}:
                legacy_folder = str((credentials or {}).get("folder_id") or "").strip()
                if legacy_folder:
                    resolved_remote = legacy_folder
            normalized.append(
                {
                    "id": target.get("id") or f"target-{uuid.uuid4().hex[:8]}",
                    "name": target.get("name") or storage_type,
                    "storage_type": storage_type,
                    "remote_path": resolved_remote,
                    "root_path_or_id": target.get("root_path_or_id") or resolved_remote,
                    # 修正: Google Drive など ID ベース保存先の
                    #       「人間が読めるパス」 (例: "My Drive / backups / server1")
                    #       を round-trip させる。
                    "root_display_path": target.get("root_display_path", "") or "",
                    "priority": int(target.get("priority", index + 1)),
                    "is_enabled": bool(target.get("is_enabled", True)),
                    "auth_state": target.get("auth_state", "configured"),
                    "last_test_at": target.get("last_test_at"),
                    "last_test_status": target.get("last_test_status", "unknown"),
                    "last_test_message": target.get("last_test_message", ""),
                    "credentials": credentials,
                    "credentials_json": stored_credentials if isinstance(stored_credentials, str) else "",
                }
            )
        return sorted(normalized, key=lambda item: (int(item["priority"]), str(item["name"])))

    @staticmethod
    def to_storage_json(targets: List[dict[str, Any]]) -> str:
        """
        EN: Format and encrypt storage targets list into persistent JSON for backup profile schema.
        JA: バックアッププロファイル保存用に暗号化を施して保存先リストを JSON 文字列へ変換する。
        """
        storable: list[dict[str, Any]] = []
        for target in targets:
            credentials = target.get("credentials")
            if credentials is None:
                credentials = target.get("credentials_json")
            storable.append(
                {
                    "id": target.get("id"),
                    "name": target.get("name"),
                    "storage_type": target.get("storage_type"),
                    "remote_path": target.get("remote_path", ""),
                    "root_path_or_id": target.get("root_path_or_id") or target.get("remote_path", ""),
                    # 修正: Google Drive など ID ベース保存先の表示パスを永続化。
                    "root_display_path": target.get("root_display_path", "") or "",
                    "priority": int(target.get("priority", 1)),
                    "is_enabled": bool(target.get("is_enabled", True)),
                    "auth_state": target.get("auth_state", "configured"),
                    "last_test_at": target.get("last_test_at"),
                    "last_test_status": target.get("last_test_status", "unknown"),
                    "last_test_message": target.get("last_test_message", ""),
                    "credentials_json": _maybe_encrypt_credentials(credentials),
                }
            )
        return json.dumps(storable, ensure_ascii=False)

    @staticmethod
    def public_view(target: dict[str, Any]) -> dict[str, Any]:
        """
        EN: Return sanitized storage target list with masked credentials for UI display.
        JA: UI 表示用に機密値をマスクした安全な保存先設定リストを返す。
        """
        creds = target.get("credentials") or _decrypt_credentials(target.get("credentials_json"))
        view = {k: v for k, v in target.items() if k not in {"credentials", "credentials_json"}}
        view["credentials"] = _redact_credentials(creds or {})
        return view

    # ------------------------------------------------------------------
    # Search helpers
    # ------------------------------------------------------------------
    @staticmethod
    def search_entries(entries: list[Any], query: str) -> list[Any]:
        if not query:
            return entries
        q = query.strip().lower()
        if not q:
            return entries
        # Wildcard / prefix match ("abc*" or plain substring)
        results: list[Any] = []
        pattern = q if any(ch in q for ch in "*?[") else f"*{q}*"
        for entry in entries:
            name = (entry.name if hasattr(entry, "name") else entry.get("name", "")) or ""
            if fnmatch.fnmatch(name.lower(), pattern):
                results.append(entry)
        return results

    # ------------------------------------------------------------------
    # Connection / browse / upload / delete (single destination)
    # ------------------------------------------------------------------
    @staticmethod
    async def ensure_oauth_credentials(
        target: dict[str, Any],
        db: Any = None,
        *,
        refresh_if_expired: bool = False,
    ) -> dict[str, Any]:
        """
        EN: Populate OAuth client_secret from oauth_client_store and optionally refresh expired tokens.
        JA: oauth_client_store から OAuth client_secret を補完し、必要に応じて期限切れトークンを更新する。
        """
        storage_type = target.get("storage_type")
        if storage_type not in {"google_drive", "onedrive", "dropbox"}:
            return target
        creds = dict(target.get("credentials") or _decrypt_credentials(target.get("credentials_json")) or {})
        client_id = str(creds.get("client_id") or creds.get("app_key") or "").strip()
        if client_id and not creds.get("client_secret"):
            try:
                from services import oauth_client_store

                secret: str | None = None
                if db is not None:
                    secret = await oauth_client_store.get_secret(db, storage_type, client_id)
                else:
                    from database import AsyncSessionLocal

                    async with AsyncSessionLocal() as session:
                        secret = await oauth_client_store.get_secret(session, storage_type, client_id)
                if secret:
                    creds["client_secret"] = secret
            except Exception as exc:  # noqa: BLE001
                logger.debug("oauth_client_store lookup skipped for %s: %s", storage_type, exc)
        target["credentials"] = creds

        if refresh_if_expired and creds.get("refresh_token") and client_id:
            has_token = bool(creds.get("access_token"))
            near_expiry = False
            try:
                exp = int(creds.get("expires_at") or 0)
                if exp and (exp - int(time.time()) < 60):
                    near_expiry = True
            except (TypeError, ValueError):
                near_expiry = False
            if not has_token or near_expiry:
                try:
                    adapter = resolve_adapter(storage_type, target)
                    payload = await adapter.refresh_auth() or {}
                    if payload.get("access_token"):
                        creds["access_token"] = payload["access_token"]
                        if payload.get("expires_in"):
                            creds["expires_at"] = int(time.time()) + int(payload["expires_in"])
                        elif payload.get("expires_at"):
                            creds["expires_at"] = int(payload["expires_at"])
                        if payload.get("refresh_token"):
                            creds["refresh_token"] = payload["refresh_token"]
                        target["credentials"] = creds
                        target["_token_refreshed"] = True
                except Exception as exc:  # noqa: BLE001
                    logger.warning("oauth refresh failed for %s: %s", storage_type, exc)
        return target

    @staticmethod
    async def test_connection(target: dict[str, Any], db: Any = None) -> ConnectionTestResult:
        storage_type = target.get("storage_type")
        if storage_type not in ADAPTERS:
            return ConnectionTestResult(False, f"unsupported storage type: {storage_type}", 0, "error")
        await StorageService.ensure_oauth_credentials(target, db=db, refresh_if_expired=True)
        adapter = resolve_adapter(storage_type, target)
        try:
            return await adapter.test_connection()
        except Exception as exc:  # noqa: BLE001
            logger.exception("test_connection failed")
            return ConnectionTestResult(False, str(exc), 0, "error")

    @staticmethod
    async def browse(
        target: dict[str, Any],
        path: str | None = None,
        search: str | None = None,
        db: Any = None,
    ) -> dict[str, Any]:
        storage_type = target.get("storage_type")
        if storage_type not in ADAPTERS:
            raise ValueError(f"unsupported storage type: {storage_type}")
        await StorageService.ensure_oauth_credentials(target, db=db, refresh_if_expired=True)
        adapter = resolve_adapter(storage_type, target)
        result: BrowseResult = await adapter.list_directory(path)
        payload = result.to_dict()
        if search:
            payload["entries"] = [
                e.to_dict() if hasattr(e, "to_dict") else e
                for e in StorageService.search_entries(result.entries, search)
            ]
        return payload

    @staticmethod
    async def single_upload(
        file_path: str,
        target: dict[str, Any],
        checksums: Dict[str, str],
        db: Any = None,
        *,
        on_progress: Callable[[int], None] | None = None,
        journal: Any = None,
    ) -> dict[str, Any]:
        """
        EN: Send a file to one destination. journal is a LeftoverJournal that remembers an unfinished upload.
        JA: ファイルを 1 つの保存先へ送る。journal には、書きかけの送信を記録する LeftoverJournal を渡す。
        """
        storage_type = target.get("storage_type", "")
        adapter_cls = ADAPTERS.get(storage_type)
        if not adapter_cls:
            return StorageService._result_dict(target, UploadResult(False, "", False, "unsupported-storage-type"))
        await StorageService.ensure_oauth_credentials(target, db=db, refresh_if_expired=True)
        adapter = adapter_cls(target)
        adapter.on_progress = on_progress
        try:
            result = await adapter.upload_file(
                file_path,
                checksums.get("md5", ""),
                checksums.get("sha256", ""),
                journal=journal.record if journal is not None else None,
            )
            return StorageService._result_dict(target, result)
        except BackupCancelled:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("Storage upload failed for %s: %s", target.get("name"), str(exc))
            return StorageService._result_dict(target, UploadResult(False, "", False, str(exc)))
        finally:
            if journal is not None:
                await asyncio.shield(journal.settle(adapter))

    @staticmethod
    async def relay(
        source: dict[str, Any],
        ref: RemoteRef,
        size: int,
        target: dict[str, Any],
        checksums: Dict[str, str],
        db: Any = None,
        *,
        on_progress: Callable[[int], None] | None = None,
        journal: Any = None,
    ) -> dict[str, Any]:
        """
        EN: Copy an archive from one destination to another through memory. The content is checked on the way, so a
            damaged source is never passed on.
        JA: アーカイブを、メモリだけを経由して保存先から別の保存先へ写す。途中で内容を照合し、壊れた元データを広げない。
        """
        for used in (source, target):
            await StorageService.ensure_oauth_credentials(used, db=db, refresh_if_expired=True)
        origin = resolve_adapter(str(source.get("storage_type") or ""), source)
        adapter = resolve_adapter(str(target.get("storage_type") or ""), target)
        loop = asyncio.get_running_loop()

        def _produce(writer: RemoteWriter) -> None:
            digest = hashlib.sha256()

            def _pass_on(chunk: bytes) -> None:
                digest.update(chunk)
                writer.write(chunk)
                if on_progress is not None:
                    on_progress(writer.size)

            origin.fetch(ref, _pass_on, loop)
            if digest.hexdigest() != checksums["sha256"]:
                raise OSError("i18n:backup.error_relay_mismatch")

        try:
            stored = await adapter.store(
                ref.filename,
                _produce,
                journal=journal.record if journal is not None else None,
                total_size=size,
                size_hint=size,
                checksums=lambda: checksums,
            )
            return StorageService._result_dict(target, adapter.result_of(stored, size))
        except OSError as exc:
            failure = UploadResult(False, "", False, str(exc), retryable=not isinstance(exc, PermissionError))
            return StorageService._result_dict(target, failure)
        finally:
            if journal is not None:
                await asyncio.shield(journal.settle(adapter))

    @staticmethod
    async def delete_remote_file(
        target: dict[str, Any],
        file_id_or_path: str = "",
        remote_filename: str | None = None,
        db: Any = None,
    ) -> bool:
        """
        EN: Delete a remote backup archive from the given destination target.
        JA: 指定された外部保存先ターゲットからリモート上のバックアップアーカイブを削除する。
        """
        storage_type = target.get("storage_type", "")
        adapter_cls = ADAPTERS.get(storage_type)
        if not adapter_cls:
            return False
        try:
            await StorageService.ensure_oauth_credentials(target, db=db, refresh_if_expired=True)
            adapter = adapter_cls(target)
            return await adapter.delete_file(file_id_or_path, remote_filename=remote_filename)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Remote delete failed for %s: %s", target.get("name"), exc)
            return False

    @staticmethod
    def failure_result(target: dict[str, Any], detail: str) -> dict[str, Any]:
        """
        EN: Build the result entry for a target that was refused before any transfer started.
        JA: 転送開始前に拒否された保存先の結果エントリを生成する。
        """
        return StorageService._result_dict(target, UploadResult(False, "", False, detail))

    @staticmethod
    def _result_dict(target: dict[str, Any], result: UploadResult) -> dict[str, Any]:
        return {
            "id": target.get("id"),
            "name": target.get("name"),
            "storage_type": target.get("storage_type"),
            "success": result.success,
            "location": result.location,
            "verified": result.verified,
            "detail": result.detail,
            "file_id": getattr(result, "file_id", ""),
            "retryable": result.retryable,
        }


__all__ = ["StorageService"]
