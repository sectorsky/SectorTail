# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pydantic v2 request and response schemas for Passkeys (WebAuthn) and OAuth/OIDC SSO authentication.
JA: Passkeys (WebAuthn) および OAuth/OIDC SSO 認証向け Pydantic v2 リクエスト・レスポンススキーマ定義。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class PasskeyAssertionPayload(BaseModel):
    """
    EN: Serialized browser WebAuthn PublicKeyCredential response fields for authentication or reauth.
    JA: 認証または再認証時にブラウザ WebAuthn API から送信されるクレデンシャル応答フィールド。
    """

    id: str = Field(..., min_length=1, max_length=512)
    rawId: str = Field(default="", max_length=512)
    clientDataJSON: str = Field(..., min_length=1, max_length=8192)
    authenticatorData: str = Field(..., min_length=1, max_length=8192)
    signature: str = Field(..., min_length=1, max_length=2048)
    userHandle: Optional[str] = Field(default=None, max_length=512)


class PasskeyRegistrationVerifyRequest(BaseModel):
    """
    EN: Payload completing WebAuthn credential registration after navigator.credentials.create().
    JA: navigator.credentials.create() 完了後にパスキー登録を確定するためのリクエストペイロード。
    """

    challenge_id: str = Field(..., min_length=1, max_length=128)
    label: str = Field(default="", max_length=128)
    id: str = Field(..., min_length=1, max_length=512)
    clientDataJSON: str = Field(..., min_length=1, max_length=8192)
    attestationObject: str = Field(..., min_length=1, max_length=16384)
    transports: list[str] = Field(default_factory=list)


class PasskeyRenameRequest(BaseModel):
    """
    EN: Request payload for updating a registered passkey's human-readable label.
    JA: 登録済みパスキーの表示用ラベルを更新するリクエストペイロード。
    """

    label: str = Field(..., min_length=1, max_length=128)


class PasskeyLoginVerifyRequest(BaseModel):
    """
    EN: Request payload completing passwordless discoverable passkey login.
    JA: パスワードレスのパスキーログインを確定するリクエストペイロード。
    """

    challenge_id: str = Field(..., min_length=1, max_length=128)
    credential: PasskeyAssertionPayload


class PasskeyMfaOptionsRequest(BaseModel):
    """
    EN: Request payload initiating passkey verification as second-factor authentication during login.
    JA: ログイン時の第 2 要素認証としてパスキー検証を開始するリクエストペイロード。
    """

    token: str = Field(..., min_length=1, max_length=2048)


class PasskeyMfaVerifyRequest(BaseModel):
    """
    EN: Request payload completing second-factor passkey verification using pending MFA token.
    JA: ペンディング MFA トークンとパスキー署名を用いて第 2 要素認証を完了するリクエストペイロード。
    """

    token: str = Field(..., min_length=1, max_length=2048)
    challenge_id: str = Field(..., min_length=1, max_length=128)
    credential: PasskeyAssertionPayload


class PasskeyReauthVerifyRequest(BaseModel):
    """
    EN: Request payload obtaining a high-privilege X-Reauth-Token via passkey assertion.
    JA: パスキー検証を通じて高特権操作用の X-Reauth-Token を取得するリクエストペイロード。
    """

    challenge_id: str = Field(..., min_length=1, max_length=128)
    credential: PasskeyAssertionPayload


class PasskeyOut(BaseModel):
    """
    EN: Serialized passkey metadata exposed to its owner (public metadata only).
    JA: 所有者本人へ返却されるパスキーメタデータ（公開情報のみ）。
    """

    model_config = ConfigDict(from_attributes=True)
    id: str
    label: str
    cose_alg: int
    aaguid: str
    backup_eligible: bool
    backup_state: bool
    transports: list[str] = Field(default_factory=list)
    created_at: datetime
    last_used_at: Optional[datetime] = None


class WebAuthnSettingsOut(BaseModel):
    """
    EN: Effective WebAuthn Relying Party configuration exposed to administrators.
    JA: 管理者画面へ返却される WebAuthn Relying Party 設定。
    """

    rp_id: str = ""
    rp_name: str = ""
    origins: str = ""
    require_uv: bool = True
    effective_rp_id: str = ""
    effective_rp_name: str = ""
    effective_origins: list[str] = Field(default_factory=list)


class WebAuthnSettingsUpdate(BaseModel):
    """
    EN: Request payload for updating database WebAuthn Relying Party settings.
    JA: データベース上の WebAuthn Relying Party 設定を更新するリクエストペイロード。
    """

    rp_id: str = Field(default="", max_length=253)
    rp_name: str = Field(default="", max_length=128)
    origins: str = Field(default="", max_length=1024)
    require_uv: bool = True


class SsoProviderPublicOut(BaseModel):
    """
    EN: Public metadata for enabled SSO login providers shown on the sign-in screen.
    JA: ログイン画面に表示する有効化済み SSO プロバイダの公開メタデータ。
    """

    slug: str
    display_name: str
    preset: str


class SsoProviderAdminOut(BaseModel):
    """
    EN: Administrative SSO provider configuration view masking client_secret into has_client_secret.
    JA: client_secret 平文を露出せず登録有無のみを返す管理者向け SSO プロバイダ設定レスポンス。
    """

    model_config = ConfigDict(from_attributes=True)
    id: str
    slug: str
    display_name: str
    preset: str
    enabled: bool
    issuer_url: str
    authorization_endpoint: str
    token_endpoint: str
    userinfo_endpoint: str
    jwks_uri: str
    client_id: str
    has_client_secret: bool = False
    scopes: str
    pkce_required: bool
    jit_enabled: bool
    jit_default_role: str
    jit_require_approval: bool
    trust_idp_mfa: bool
    allow_private_idp_hosts: bool
    display_order: int
    created_at: datetime
    updated_at: datetime


class SsoProviderCreate(BaseModel):
    """
    EN: Request payload for registering a new user-login SSO provider.
    JA: 新規ユーザーログイン用 SSO プロバイダを登録するリクエストペイロード。
    """

    slug: str = Field(..., min_length=2, max_length=64)
    display_name: str = Field(..., min_length=1, max_length=128)
    preset: Literal["oidc", "google", "github", "discord"] = "oidc"
    enabled: bool = True
    issuer_url: str = Field(default="", max_length=512)
    authorization_endpoint: str = Field(default="", max_length=512)
    token_endpoint: str = Field(default="", max_length=512)
    userinfo_endpoint: str = Field(default="", max_length=512)
    jwks_uri: str = Field(default="", max_length=512)
    client_id: str = Field(..., min_length=1, max_length=512)
    client_secret: str = Field(default="", max_length=1024)
    scopes: str = Field(default="", max_length=512)
    pkce_required: bool = True
    jit_enabled: bool = False
    jit_default_role: str = Field(default="viewer", max_length=64)
    jit_require_approval: bool = False
    trust_idp_mfa: bool = False
    allow_private_idp_hosts: bool = False
    display_order: int = Field(default=0, ge=0, le=9999)


class SsoProviderUpdate(BaseModel):
    """
    EN: Request payload for updating an existing user-login SSO provider.
    JA: 既存ユーザーログイン用 SSO プロバイダを更新するリクエストペイロード。
    """

    display_name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    preset: Optional[Literal["oidc", "google", "github", "discord"]] = None
    enabled: Optional[bool] = None
    issuer_url: Optional[str] = Field(default=None, max_length=512)
    authorization_endpoint: Optional[str] = Field(default=None, max_length=512)
    token_endpoint: Optional[str] = Field(default=None, max_length=512)
    userinfo_endpoint: Optional[str] = Field(default=None, max_length=512)
    jwks_uri: Optional[str] = Field(default=None, max_length=512)
    client_id: Optional[str] = Field(default=None, min_length=1, max_length=512)
    client_secret: Optional[str] = Field(default=None, max_length=1024)
    scopes: Optional[str] = Field(default=None, max_length=512)
    pkce_required: Optional[bool] = None
    jit_enabled: Optional[bool] = None
    jit_default_role: Optional[str] = Field(default=None, max_length=64)
    jit_require_approval: Optional[bool] = None
    trust_idp_mfa: Optional[bool] = None
    allow_private_idp_hosts: Optional[bool] = None
    display_order: Optional[int] = Field(default=None, ge=0, le=9999)


class SsoDiscoverRequest(BaseModel):
    """
    EN: Request payload probing an OIDC issuer URL for .well-known/openid-configuration endpoints.
    JA: OIDC Issuer URL から .well-known/openid-configuration を自動検出するリクエストペイロード。
    """

    issuer_url: str = Field(..., min_length=8, max_length=512)
    allow_private_idp_hosts: bool = False


class SsoAuthorizeRequest(BaseModel):
    """
    EN: Request payload initiating OAuth/OIDC authorization redirect URL generation.
    JA: OAuth/OIDC 認可リダイレクト URL の生成を開始するリクエストペイロード。
    """

    redirect_uri: str = Field(..., min_length=8, max_length=1024)
    mode: Literal["login", "link"] = "login"
    next_path: str = Field(default="/dashboard", max_length=512)


class SsoExchangeRequest(BaseModel):
    """
    EN: Request payload exchanging an authorization callback code and state for login or account linking.
    JA: コールバックから受け取った code と state を交換してログインまたはアカウント連携を完了するリクエストペイロード。
    """

    code: str = Field(..., min_length=1, max_length=4096)
    state: str = Field(..., min_length=1, max_length=512)


class SsoLinkOut(BaseModel):
    """
    EN: Linked external SSO identity entry returned for the authenticated user.
    JA: ログイン中ユーザーに紐付け済みの外部 SSO アカウント情報レスポンス。
    """

    id: str
    provider_id: str
    provider_slug: str
    provider_name: str
    preset: str
    subject: str
    provider_username: str
    provider_email: str
    linked_at: datetime
    last_login_at: Optional[datetime] = None


class SsoAvailableProviderOut(BaseModel):
    """
    EN: Summary of an enabled SSO provider paired with link status on the personal security page.
    JA: 個人セキュリティ設定画面で連携状態と合わせて表示する有効 SSO プロバイダ要約。
    """

    slug: str
    display_name: str
    preset: str
    linked: bool
    link: Optional[SsoLinkOut] = None


class SsoMyLinksResponse(BaseModel):
    """
    EN: Personal SSO linking overview combining available providers and active links.
    JA: 利用可能な SSO プロバイダと現在の紐付け状態を統合したレスポンス。
    """

    providers: list[SsoAvailableProviderOut]
    links: list[SsoLinkOut]


def parse_json_str_list(raw: str) -> list[str]:
    import json

    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(x) for x in parsed if isinstance(x, str)]
    except Exception:  # noqa: BLE001
        pass
    return []


def format_passkey_out(row: Any) -> PasskeyOut:
    """
    EN: Convert a UserPasskey ORM entity into a sanitized PasskeyOut schema instance.
    JA: UserPasskey ORM エンティティを公開安全な PasskeyOut スキーマへ変換する。
    """
    return PasskeyOut(
        id=row.id,
        label=row.label or "",
        cose_alg=int(row.cose_alg),
        aaguid=row.aaguid or "",
        backup_eligible=bool(row.backup_eligible),
        backup_state=bool(row.backup_state),
        transports=parse_json_str_list(getattr(row, "transports", "[]")),
        created_at=row.created_at,
        last_used_at=row.last_used_at,
    )
