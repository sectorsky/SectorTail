# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Backup storage destination service handling OAuth authorization, credentials, and token refresh.
JA: OAuth 認可、資格情報、およびトークン更新を処理するバックアップ保存先サービス。
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from typing import Any
from urllib.parse import urlencode, urlparse

import httpx
from core.config import settings
from core.crypto import decrypt_str, encrypt_str
from core.logging import get_logger
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from services.storage import SUPPORTED_TYPES

logger = get_logger("tasks.backup")

# 保存先種別ごとのヒューマンリーダブルなメタ情報。
DESTINATION_TYPES: list[dict[str, Any]] = [
    {"type": "local", "label": "Local Disk", "auth_model": "none"},
    {"type": "google_drive", "label": "Google Drive", "auth_model": "oauth"},
    {"type": "s3", "label": "Amazon S3 (S3 互換)", "auth_model": "access_key"},
    {"type": "onedrive", "label": "OneDrive / Microsoft 365", "auth_model": "oauth"},
    {"type": "dropbox", "label": "Dropbox", "auth_model": "oauth"},
    {"type": "ftp", "label": "FTP", "auth_model": "basic"},
    {"type": "ftps", "label": "FTPS", "auth_model": "basic"},
    {"type": "sftp", "label": "SFTP", "auth_model": "ssh"},
    {"type": "smb", "label": "SMB / CIFS", "auth_model": "basic"},
    {"type": "webdav", "label": "WebDAV", "auth_model": "basic"},
]

SUPPORTED_TYPE_SET = set(SUPPORTED_TYPES)

# 実行中の OAuth フローの state 管理および短命トークン金庫 (メモリ上、件数上限制御付き)
_OAUTH_STATES: dict[str, dict[str, Any]] = {}
_OAUTH_TTL = 600  # 10 分
_OAUTH_STATE_MAX = 500

_OAUTH_TOKEN_VAULT: dict[str, dict[str, Any]] = {}
_OAUTH_TOKEN_VAULT_TTL = 900  # 15 分
_OAUTH_TOKEN_VAULT_MAX = 200


def _oauth_hmac_key() -> bytes:
    """
    EN: Derive a domain-separated HMAC key from SECRET_KEY for binding OAuth state parameters.
    JA: OAuth state パラメータ署名バインディング用のドメイン分離済み HMAC 鍵を SECRET_KEY から導出する。
    """
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"sectortail-oauth-state-v1",
        info=b"sectortail:backup-oauth-state-hmac",
    ).derive(settings.SECRET_KEY.encode("utf-8"))


def _sign_oauth_state(
    state: str,
    storage_type: str,
    redirect_uri: str,
    user_id: str | None,
    created_at: float,
) -> str:
    msg = f"{state}|{storage_type}|{redirect_uri}|{user_id or ''}|{int(created_at)}".encode("utf-8")
    return hmac.new(_oauth_hmac_key(), msg, hashlib.sha256).hexdigest()


def _validate_redirect_uri(redirect_uri: str) -> str:
    """
    EN: Enforce http/https scheme, host presence, and no credentials on OAuth redirect URIs.
    JA: OAuth リダイレクト URI に対し http/https スキーム、ホスト指定、資格情報非混入を強制する。
    """
    cleaned = str(redirect_uri or "").strip()
    if not cleaned or any(ch in cleaned for ch in ("\r", "\n", "\x00")):
        raise ValueError("invalid redirect_uri")
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        raise ValueError("invalid redirect_uri")
    if parsed.username or parsed.password:
        raise ValueError("invalid redirect_uri")
    return cleaned


def _purge_states() -> None:
    now = time.time()
    expired = [k for k, v in _OAUTH_STATES.items() if now - v["created_at"] > _OAUTH_TTL]
    for key in expired:
        _OAUTH_STATES.pop(key, None)


def _purge_token_vault() -> None:
    now = time.time()
    expired = [k for k, v in _OAUTH_TOKEN_VAULT.items() if now - v["created_at"] > _OAUTH_TOKEN_VAULT_TTL]
    for key in expired:
        _OAUTH_TOKEN_VAULT.pop(key, None)


def store_oauth_tokens_ref(user_id: str, storage_type: str, tokens: dict[str, Any]) -> str:
    """
    EN: Encrypt and store OAuth tokens in memory behind an opaque reference scoped to user_id.
    JA: ユーザー単位にスコープされた不透明参照トークン配下へ OAuth トークンを暗号化保管する。
    """
    _purge_token_vault()
    while len(_OAUTH_TOKEN_VAULT) >= _OAUTH_TOKEN_VAULT_MAX:
        oldest_key = min(_OAUTH_TOKEN_VAULT, key=lambda k: _OAUTH_TOKEN_VAULT[k]["created_at"])
        _OAUTH_TOKEN_VAULT.pop(oldest_key, None)

    ref = f"oauth_ref_{secrets.token_urlsafe(24)}"
    secret_payload = json.dumps(
        {
            "access_token": tokens.get("access_token") or "",
            "refresh_token": tokens.get("refresh_token") or "",
            "token_type": tokens.get("token_type") or "Bearer",
            "expires_at": tokens.get("expires_at"),
            "scope": tokens.get("scope"),
            "client_id": tokens.get("client_id"),
        }
    )
    _OAUTH_TOKEN_VAULT[ref] = {
        "user_id": str(user_id),
        "storage_type": str(storage_type),
        "created_at": time.time(),
        "cipher": encrypt_str(secret_payload),
    }
    return ref


def _read_oauth_tokens_ref(token_ref: str, user_id: str, *, pop: bool) -> dict[str, Any] | None:
    _purge_token_vault()
    entry = _OAUTH_TOKEN_VAULT.get(token_ref)
    if not entry:
        return None
    if str(entry.get("user_id")) != str(user_id):
        return None
    if pop:
        _OAUTH_TOKEN_VAULT.pop(token_ref, None)
    try:
        raw = decrypt_str(entry["cipher"])
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001
        return None


def peek_oauth_tokens_ref(token_ref: str, user_id: str) -> dict[str, Any] | None:
    """
    EN: Decrypt cached OAuth credentials referenced by token_ref if owned by user_id.
    JA: 指定された参照キーの OAuth 資格情報を所有者検証付きで復号取得する（保持継続）。
    """
    return _read_oauth_tokens_ref(token_ref, user_id, pop=False)


def pop_oauth_tokens_ref(token_ref: str, user_id: str) -> dict[str, Any] | None:
    """
    EN: Consume and decrypt cached OAuth credentials referenced by token_ref if owned by user_id.
    JA: 指定された参照キーの OAuth 資格情報を所有者検証付きで取得・破棄する。
    """
    return _read_oauth_tokens_ref(token_ref, user_id, pop=True)


def build_oauth_start(request: dict[str, Any], *, user_id: str | None = None) -> dict[str, Any]:
    """
    EN: Generate OAuth authorization request URL with cryptographic state parameter.
    JA: 暗号論的な state パラメータを付加して OAuth 認可リクエスト URL を生成する。
    """
    _purge_states()
    storage_type = request.get("type")
    client_id = request.get("client_id")
    redirect_uri = request.get("redirect_uri")
    scope = request.get("scope") or ""
    if not (storage_type and client_id and redirect_uri):
        raise ValueError("type, client_id, redirect_uri are required")
    redirect_uri = _validate_redirect_uri(redirect_uri)
    if storage_type not in {"google_drive", "onedrive", "dropbox"}:
        raise ValueError(f"OAuth not supported for type: {storage_type}")

    while len(_OAUTH_STATES) >= _OAUTH_STATE_MAX:
        oldest_key = min(_OAUTH_STATES, key=lambda k: _OAUTH_STATES[k]["created_at"])
        _OAUTH_STATES.pop(oldest_key, None)

    created_at = time.time()
    state = secrets.token_urlsafe(24)
    _OAUTH_STATES[state] = {
        "type": storage_type,
        "created_at": created_at,
        "redirect_uri": redirect_uri,
        "user_id": user_id,
        "sig": _sign_oauth_state(state, storage_type, redirect_uri, user_id, created_at),
    }
    params: dict[str, str]
    if storage_type == "google_drive":
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            # 修正: マイドライブ全体のフォルダ列挙・作成を可能にするため `drive` を既定に。
            #       必要に応じてクライアントが上書きできる。
            "scope": scope or "https://www.googleapis.com/auth/drive",
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
            "include_granted_scopes": "true",
        }
        return {"auth_url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}", "state": state}
    if storage_type == "onedrive":
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": scope or "offline_access Files.ReadWrite",
            "response_mode": "query",
            "state": state,
        }
        return {
            "auth_url": f"https://login.microsoftonline.com/common/oauth2/v2.0/authorize?{urlencode(params)}",
            "state": state,
        }
    if storage_type == "dropbox":
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "token_access_type": "offline",
            "state": state,
        }
        return {"auth_url": f"https://www.dropbox.com/oauth2/authorize?{urlencode(params)}", "state": state}
    raise ValueError(f"OAuth not implemented: {storage_type}")


async def exchange_oauth_callback(
    request: dict[str, Any],
    db=None,
    *,
    user_id: str | None = None,
) -> dict[str, Any]:
    """
    EN: Exchange authorization code for access and refresh tokens using backend client secret vault.
    JA: バックエンド金庫から client_secret を取得し、認可コードをアクセストークン群へ交換する。
    """
    _purge_states()
    storage_type = request.get("type")
    code = request.get("code")
    state = request.get("state")
    client_id = request.get("client_id")
    redirect_uri = request.get("redirect_uri")
    if not (storage_type and code and client_id and redirect_uri):
        raise ValueError("type, code, client_id, redirect_uri are required")
    redirect_uri = _validate_redirect_uri(redirect_uri)
    # EN: Prefer explicit per-target client_secret when supplied; otherwise resolve from backend vault.
    # JA: ターゲット固有の client_secret が指定された場合はそれを優先し、未指定時はバックエンド金庫から参照する。
    from services import oauth_client_store

    inline_secret = str(request.get("client_secret") or "").strip()
    if inline_secret and inline_secret != "••••••••":
        client_secret = inline_secret
    else:
        client_secret = (await oauth_client_store.get_secret(db, storage_type, client_id)) if db is not None else None
    if not client_secret:
        raise ValueError("i18n:api.oauth.client_secret_not_configured")
    if not state:
        raise ValueError("state is required")
    record = _OAUTH_STATES.pop(state, None)
    if not record:
        raise ValueError("invalid or expired state")
    if record["type"] != storage_type:
        raise ValueError("state/type mismatch")
    if record.get("redirect_uri") != redirect_uri:
        raise ValueError("redirect_uri mismatch")
    bound_user = record.get("user_id")
    if bound_user is not None and bound_user != user_id:
        raise ValueError("state/user mismatch")
    if user_id is not None or "sig" in record:
        expected_sig = _sign_oauth_state(
            state,
            str(storage_type),
            str(redirect_uri),
            bound_user,
            float(record["created_at"]),
        )
        if not hmac.compare_digest(str(record.get("sig") or ""), expected_sig):
            raise ValueError("invalid state signature")

    token_url: str
    data: dict[str, str]
    if storage_type == "google_drive":
        token_url = "https://oauth2.googleapis.com/token"
        data = {
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    elif storage_type == "onedrive":
        token_url = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
        data = {
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    elif storage_type == "dropbox":
        token_url = "https://api.dropboxapi.com/oauth2/token"
        data = {
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    else:
        raise ValueError(f"OAuth not supported for type: {storage_type}")

    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(token_url, data=data)
    if not r.is_success:
        logger.warning("OAuth token exchange failed for %s: status=%s", storage_type, r.status_code)
        raise ValueError("i18n:api.oauth.token_exchange_failed")
    payload = r.json()
    expires_at = int(time.time()) + int(payload.get("expires_in", 3600))
    # 修正: client_secret はレスポンスに入れない (UI が扱い方を誤らないように)。
    #       代わりに UI 側の state で保持している値を引き続き利用してもらう。
    return {
        "access_token": payload.get("access_token"),
        "refresh_token": payload.get("refresh_token"),
        "token_type": payload.get("token_type", "Bearer"),
        "expires_at": expires_at,
        "scope": payload.get("scope"),
        "client_id": client_id,
    }


async def refresh_oauth(
    request: dict[str, Any],
    db=None,
) -> dict[str, Any]:
    """
    EN: Refresh expired OAuth access token using stored refresh token and vault credentials.
    JA: 保存されたリフレッシュトークンと金庫資格情報を用いて期限切れアクセストークンを更新する。
    """
    storage_type = request.get("type")
    refresh_token = request.get("refresh_token")
    client_id = request.get("client_id")
    if not (storage_type and refresh_token and client_id):
        raise ValueError("type, refresh_token, client_id are required")
    # EN: Prefer explicit per-target client_secret when supplied; otherwise resolve from backend vault.
    # JA: ターゲット固有の client_secret が指定された場合はそれを優先し、未指定時はバックエンド金庫から参照する。
    from services import oauth_client_store

    inline_secret = str(request.get("client_secret") or "").strip()
    if inline_secret and inline_secret != "••••••••":
        client_secret = inline_secret
    else:
        client_secret = (await oauth_client_store.get_secret(db, storage_type, client_id)) if db is not None else ""

    token_url: str
    if storage_type == "google_drive":
        token_url = "https://oauth2.googleapis.com/token"
    elif storage_type == "onedrive":
        token_url = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
    elif storage_type == "dropbox":
        token_url = "https://api.dropboxapi.com/oauth2/token"
    else:
        raise ValueError(f"OAuth not supported for type: {storage_type}")
    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(token_url, data=data)
    if not r.is_success:
        logger.warning("OAuth token refresh failed for %s: status=%s", storage_type, r.status_code)
        raise ValueError("i18n:api.oauth.refresh_failed")
    payload = r.json()
    expires_at = int(time.time()) + int(payload.get("expires_in", 3600))
    return {
        "access_token": payload.get("access_token"),
        "refresh_token": payload.get("refresh_token", refresh_token),
        "expires_at": expires_at,
        "scope": payload.get("scope"),
    }


# ---------------------------------------------------------------------------
# Profile-scoped target helpers
# ---------------------------------------------------------------------------
def parse_targets_raw(raw: str | None) -> list[dict[str, Any]]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def find_target(raw: str | None, target_id: str) -> dict[str, Any] | None:
    for item in parse_targets_raw(raw):
        if isinstance(item, dict) and item.get("id") == target_id:
            return item
    return None


def reorder_targets(raw: str | None, ordered_ids: list[str]) -> list[dict[str, Any]]:
    items = parse_targets_raw(raw)
    by_id: dict[str, dict[str, Any]] = {str(item.get("id")): item for item in items if isinstance(item, dict)}
    new_items: list[dict[str, Any]] = []
    priority = 1
    # First, preserve the order given by the client
    for tid in ordered_ids:
        item = by_id.pop(tid, None)
        if item is None:
            continue
        item["priority"] = priority
        new_items.append(item)
        priority += 1
    # Append any leftover (unspecified) items at the end
    for item in by_id.values():
        item["priority"] = priority
        new_items.append(item)
        priority += 1
    return new_items


__all__ = [
    "DESTINATION_TYPES",
    "SUPPORTED_TYPE_SET",
    "build_oauth_start",
    "exchange_oauth_callback",
    "refresh_oauth",
    "store_oauth_tokens_ref",
    "peek_oauth_tokens_ref",
    "pop_oauth_tokens_ref",
    "parse_targets_raw",
    "find_target",
    "reorder_targets",
]
