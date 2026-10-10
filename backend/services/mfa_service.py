"""[今回追加] MFA (TOTP) / 再認証サービス。

- TOTP (RFC 6238) による多要素認証。pyotp (pure Python) を使うため
  Windows / Ubuntu / Termux で同一に動作する。
- TOTP シークレットは core/crypto.py の Fernet で暗号化して DB に保存する
  (平文保存しない)。
- 再認証トークンは scope="reauth" の短期 JWT。通常のアクセストークンと
  区別するため get_current_user 側で scope 付きトークンは拒否される。

平文のシークレットがメモリ外 (DB / ログ) に出るのはセットアップ時の
API レスポンスのみ (ユーザーが認証アプリへ登録するために必要)。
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
    """新規 TOTP シークレット (Base32) を生成する。"""
    return pyotp.random_base32()


def encrypt_secret(secret: str) -> str:
    """TOTP シークレットを DB 保存用に暗号化する。"""
    return encrypt_str(secret)


def provisioning_uri(plain_secret: str, username: str) -> str:
    """認証アプリ (Google Authenticator 等) 登録用の otpauth:// URI を返す。"""
    return pyotp.TOTP(plain_secret).provisioning_uri(
        name=username,
        issuer_name=settings.MFA_ISSUER_NAME,
    )


def verify_totp(encrypted_secret: str, code: str) -> bool:
    """保存済み (暗号化) シークレットに対して TOTP コードを検証する。

    ・前後空白 / スペースを除去してから検証する。
    ・時計ずれ吸収のため valid_window=1 (前後 30 秒) を許容する。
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
    """[今回追加] MFA コード入力待ち用の短期トークンを発行する。

    ログイン第 1 段階 (パスワード成功) 後に発行し、TOTP 検証 API
    (/api/auth/mfa/verify) でのみ使用できる (scope=mfa_pending)。
    get_current_user は scope 付きトークンを拒否するため、
    このトークンでは通常 API を呼べない。
    """
    from core.security import create_access_token  # 局所 import (循環回避)

    return create_access_token(
        {"sub": username, "scope": MFA_PENDING_SCOPE},
        expires_delta=timedelta(minutes=settings.MFA_PENDING_TOKEN_TTL_MINUTES),
    )


def create_reauth_token(username: str) -> tuple[str, int]:
    """[今回追加] 高危険操作の再認証トークンを発行する。

    戻り値: (トークン文字列, 有効秒数)。
    高危険操作 API は X-Reauth-Token ヘッダでこのトークンを要求する。
    """
    from core.security import create_access_token  # 局所 import (循環回避)

    ttl = settings.REAUTH_TOKEN_TTL_MINUTES
    token = create_access_token(
        {"sub": username, "scope": REAUTH_SCOPE},
        expires_delta=timedelta(minutes=ttl),
    )
    return token, ttl * 60
