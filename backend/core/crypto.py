"""
小さな対称暗号ユーティリティ。

バックアップ保存先の認証情報（トークン・パスワード・秘密鍵）を
平文で DB に保存しないための共通ヘルパー。

鍵の導出は SECRET_KEY を SHA-256 → base64 で Fernet キーに整形する。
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
    key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest())
    return Fernet(key)


def encrypt_str(plain: str) -> str:
    if not plain:
        return ""
    return _fernet().encrypt(plain.encode("utf-8")).decode("ascii")


def decrypt_str(token: str) -> str:
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken:
        logger.warning("Failed to decrypt token (invalid or legacy plain value)")
        return token


def encrypt_dict(data: dict[str, Any]) -> str:
    if not data:
        return ""
    return encrypt_str(json.dumps(data, ensure_ascii=False))


def decrypt_dict(token: str) -> dict[str, Any]:
    if not token:
        return {}
    raw = decrypt_str(token)
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        # 復号結果が JSON でない場合（レガシー値など）は空辞書扱い
        return {}


__all__ = ["encrypt_str", "decrypt_str", "encrypt_dict", "decrypt_dict"]
