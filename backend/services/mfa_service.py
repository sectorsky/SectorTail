"""
EN: Multi-Factor Authentication (TOTP) and privileged action reauthentication token service.
JA: 多要素認証（TOTP）および特権操作再認証トークンを管理する MFA サービス。
"""

from __future__ import annotations

import logging
from datetime import timedelta

import pyotp
from core.config import settings
from core.crypto import decrypt_str, encrypt_str

logger = logging.getLogger(__name__)

MFA_PENDING_SCOPE = "mfa_pending"
REAUTH_SCOPE = "reauth"


def generate_totp_secret() -> str:
    """
    EN: Generate a cryptographically secure random TOTP secret in Base32 format.
    JA: 暗号論的に安全な Base32 形式の新規 TOTP シークレットを生成する。
    """
    return pyotp.random_base32()


def encrypt_secret(secret: str) -> str:
    """
    EN: Encrypt plain TOTP secret using application crypto key for secure database storage.
    JA: データベースへの安全な保存のため、アプリケーション暗号鍵で TOTP シークレットを暗号化する。
    """
    return encrypt_str(secret)


def provisioning_uri(plain_secret: str, username: str) -> str:
    """認証アプリ (Google Authenticator 等) 登録用の otpauth:// URI を返す。"""
    return pyotp.TOTP(plain_secret).provisioning_uri(
        name=username,
        issuer_name=settings.MFA_ISSUER_NAME,
    )


def verify_totp(encrypted_secret: str, code: str) -> bool:
    """
    EN: Verify user submitted 6-digit TOTP code against encrypted secret with drift window.
    JA: ドリフト許容幅を持たせて、暗号化済みシークレットに対して入力された6桁コードを検証する。
    """
    if not encrypted_secret or not code:
        return False
    plain = decrypt_str(encrypted_secret)
    if not plain:
        return False
    normalized = str(code).replace(" ", "").strip()
    if not normalized.isdigit():
        return False
    try:
        return bool(pyotp.TOTP(plain).verify(normalized, valid_window=1))
    except Exception as exc:  # noqa: BLE001
        logger.warning("TOTP verification failed: %s", exc)
        return False


def create_mfa_pending_token(username: str) -> str:
    """
    EN: Issue short-lived pending JWT token for completing second-factor authentication.
    JA: 第2要素認証（MFAコード入力）完了用の短期ペンディング JWT トークンを発行する。
    """
    from core.security import create_access_token  # 局所 import (循環回避)

    return create_access_token(
        {"sub": username, "scope": MFA_PENDING_SCOPE},
        expires_delta=timedelta(minutes=settings.MFA_PENDING_TOKEN_TTL_MINUTES),
    )


def create_reauth_token(username: str) -> tuple[str, int]:
    """
    EN: Issue high-privilege reauthentication token required for sensitive operations.
    JA: 高危険操作の実行に必要な再認証トークン（短時間有効）を発行する。
    """
    from core.security import create_access_token  # 局所 import (循環回避)

    ttl = settings.REAUTH_TOKEN_TTL_MINUTES
    token = create_access_token(
        {"sub": username, "scope": REAUTH_SCOPE},
        expires_delta=timedelta(minutes=ttl),
    )
    return token, ttl * 60
