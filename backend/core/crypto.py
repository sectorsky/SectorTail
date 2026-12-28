# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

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

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from core.config import settings

logger = logging.getLogger(__name__)

_FERNET_HKDF_SALT = b"sectortail-fernet-v1"
_FERNET_HKDF_INFO = b"sectortail:fernet-field-encryption"


def _fernet() -> MultiFernet:
    """
    EN: Derive a domain-separated HKDF primary Fernet key with legacy SHA-256 decryption fallback.
    JA: HKDF でドメイン分離した主 Fernet 鍵と後方互換用の従来 SHA-256 復号鍵を組み合わせた MultiFernet を構築する。
    """
    secret_bytes = settings.SECRET_KEY.encode("utf-8")
    hkdf_raw = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_FERNET_HKDF_SALT,
        info=_FERNET_HKDF_INFO,
    ).derive(secret_bytes)
    primary = Fernet(base64.urlsafe_b64encode(hkdf_raw))
    legacy = Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret_bytes).digest()))
    return MultiFernet([primary, legacy])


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


class DecryptionError(ValueError):
    """
    EN: A stored value cannot be decrypted with the current SECRET_KEY.
    JA: 保存済みの値を現在の SECRET_KEY で復号できないことを表す。
    """


def decrypt_strict(token: str) -> str:
    """
    EN: Decrypt a Fernet token, raising DecryptionError instead of returning the ciphertext on failure.
    JA: Fernetトークンを復号する。失敗した場合は暗号文を返さず、DecryptionError を送出する。
    """
    try:
        return _fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError):
        raise DecryptionError("Stored value cannot be decrypted") from None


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


__all__ = ["DecryptionError", "decrypt_dict", "decrypt_str", "decrypt_strict", "encrypt_dict", "encrypt_str"]
