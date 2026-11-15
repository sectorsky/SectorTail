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


RECOVERY_CODE_COUNT = 10
# EN: Unambiguous uppercase alphanumeric characters excluding 0, O, 1, and I.
# JA: 視認性確保のため 0 / O / 1 / I を除外したリカバリコード用文字集合。
_RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def normalize_recovery_code(code: str) -> str:
    """
    EN: Normalize a user-supplied MFA recovery code by removing separators and uppercasing.
    JA: 入力された MFA リカバリコードからハイフンや空白を除去して大文字へ正規化する。
    """
    cleaned = "".join(ch for ch in (code or "").strip().upper() if ch.isalnum())
    return cleaned


def generate_recovery_codes(count: int = RECOVERY_CODE_COUNT) -> list[str]:
    """
    EN: Generate one-time MFA recovery codes formatted as XXXX-XXXX using cryptographically secure randomness.
    JA: 暗号論的に安全な乱数を用いて XXXX-XXXX 形式の使い捨て MFA リカバリコード群を生成する。
    """
    import secrets as _secrets

    codes: list[str] = []
    for _ in range(count):
        part1 = "".join(_secrets.choice(_RECOVERY_ALPHABET) for _ in range(4))
        part2 = "".join(_secrets.choice(_RECOVERY_ALPHABET) for _ in range(4))
        codes.append(f"{part1}-{part2}")
    return codes


def hash_recovery_codes(codes: list[str]) -> str:
    """
    EN: Hash each normalized MFA recovery code with Argon2id and return serialized JSON storage string.
    JA: 正規化した各 MFA リカバリコードを Argon2id でハッシュ化し、保存用 JSON 文字列を返す。
    """
    import json as _json

    from core.security import hash_password as _hash_password

    hashes = [_hash_password(normalize_recovery_code(c)) for c in codes if normalize_recovery_code(c)]
    return _json.dumps(hashes)


def count_remaining_recovery_codes(recovery_codes_json: str) -> int:
    """
    EN: Count remaining unused MFA recovery code hashes stored on a user record.
    JA: ユーザーに保存されている未使用の MFA リカバリコード残数を返す。
    """
    import json as _json

    if not recovery_codes_json:
        return 0
    try:
        items = _json.loads(recovery_codes_json)
    except Exception:  # noqa: BLE001
        return 0
    return len(items) if isinstance(items, list) else 0


def verify_and_consume_recovery_code(recovery_codes_json: str, raw_code: str) -> tuple[bool, str]:
    """
    EN: Verify a recovery code against stored Argon2 hashes and remove the consumed entry on match.
    JA: 保存済み Argon2 ハッシュ群に対してリカバリコードを照合し、一致時は該当エントリを消費・除外する。
    """
    import json as _json

    from core.security import verify_password as _verify_password

    normalized = normalize_recovery_code(raw_code)
    if len(normalized) != 8 or not recovery_codes_json:
        return False, recovery_codes_json or "[]"
    try:
        items = _json.loads(recovery_codes_json)
    except Exception:  # noqa: BLE001
        return False, recovery_codes_json or "[]"
    if not isinstance(items, list) or not items:
        return False, "[]"

    matched_idx = -1
    for idx, stored_hash in enumerate(items):
        if not isinstance(stored_hash, str) or not stored_hash:
            continue
        try:
            if _verify_password(normalized, stored_hash):
                matched_idx = idx
                break
        except Exception:  # noqa: BLE001
            continue

    if matched_idx < 0:
        return False, _json.dumps(items)
    remaining = [h for i, h in enumerate(items) if i != matched_idx]
    return True, _json.dumps(remaining)
