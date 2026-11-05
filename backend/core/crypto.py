"""
EN: Symmetric encryption helpers for securely storing credentials and secrets in the database.
JA: 認証情報やシークレットをDB内に安全に保管するための共通対称暗号ヘルパー。
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from core.config import settings

logger = logging.getLogger(__name__)


def _fernet() -> Fernet:
    """
    EN: Derive a Fernet symmetric key from the application SECRET_KEY via SHA-256.
    JA: アプリケーションのSECRET_KEYからSHA-256ダイジェストを経てFernet対称鍵を導出する。
    """
    key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest())
    return Fernet(key)


def encrypt_str(plain: str) -> str:
    """
    EN: Encrypt a plaintext string into a URL-safe Fernet ciphertext token.
    JA: 平文文字列をURLセーフなFernet暗号化トークンに暗号化する。
    """
    if not plain:
        return ""
    return _fernet().encrypt(plain.encode("utf-8")).decode("ascii")


def decrypt_str(token: str) -> str:
    """
    EN: Decrypt a Fernet token back into plaintext, falling back to original value if invalid.
    JA: Fernetトークンを平文に復号する。トークンが無効な場合はフォールバックとして元の値を返す。
    """
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken:
        logger.warning("Failed to decrypt token (invalid or legacy plain value)")
        return token


def encrypt_dict(data: dict[str, Any]) -> str:
    """
    EN: Serialize a dictionary to JSON and encrypt it into a Fernet ciphertext token.
    JA: 辞書データをJSON文字列へシリアライズした上でFernet暗号化トークンに暗号化する。
    """
    if not data:
        return ""
    return encrypt_str(json.dumps(data, ensure_ascii=False))


def decrypt_dict(token: str) -> dict[str, Any]:
    """
    EN: Decrypt a Fernet token and parse the decrypted payload as a JSON dictionary.
    JA: Fernetトークンを復号し、復号されたペイロードをJSON辞書としてパースする。
    """
    if not token:
        return {}
    raw = decrypt_str(token)
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        # EN: Return empty dictionary if decrypted content is not valid JSON.
        # JA: 復号結果が有効なJSONでない場合は空辞書を返却する。
        return {}


__all__ = ["encrypt_str", "decrypt_str", "encrypt_dict", "decrypt_dict"]
