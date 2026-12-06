# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: User login OIDC/OAuth2 SSO routers for login, callback exchange, personal account linking, and admin config.
JA: ユーザーログイン用 OIDC/OAuth2 SSO のログイン開始・交換・個人紐付け・管理者設定ルーター。
"""

from __future__ import annotations

from datetime import datetime, timezone

from core.crypto import encrypt_str
from core.dependencies import AdminUser, CurrentUser, DbSession, OptionalOauthToken, ReauthDep
from core.rate_limiter import limiter
from core.security import authenticate_token
from fastapi import APIRouter, HTTPException, Request, Response, status
from models import SsoProvider, User, UserPasskey, UserSsoLink
from schemas_auth_ext import (
    SsoAuthorizeRequest,
    SsoAvailableProviderOut,
    SsoDiscoverRequest,
    SsoExchangeRequest,
    SsoLinkOut,
    SsoMyLinksResponse,
    SsoProviderAdminOut,
    SsoProviderCreate,
    SsoProviderPublicOut,
    SsoProviderUpdate,
)
from services import audit_service, mfa_service, sso_service
from sqlalchemy import func, select

from routers import auth as auth_router_mod

auth_router = APIRouter()
security_router = APIRouter()
admin_router = APIRouter()


def _http_err(status_code: int, value_error: Exception, fallback_key: str) -> HTTPException:
    msg = str(value_error)
    detail = msg if msg.startswith("i18n:") else f"i18n:{fallback_key}"
    return HTTPException(status_code=status_code, detail=detail)


def _provider_to_admin_out(row: SsoProvider) -> SsoProviderAdminOut:
    return SsoProviderAdminOut(
        id=row.id,
        slug=row.slug,
        display_name=row.display_name,
        preset=row.preset,
        enabled=bool(row.enabled),
        issuer_url=row.issuer_url or "",
        authorization_endpoint=row.authorization_endpoint or "",
        token_endpoint=row.token_endpoint or "",
        userinfo_endpoint=row.userinfo_endpoint or "",
        jwks_uri=row.jwks_uri or "",
        client_id=row.client_id or "",
        has_client_secret=bool(row.client_secret_encrypted),
        scopes=row.scopes or "",
        pkce_required=bool(row.pkce_required),
        jit_enabled=bool(row.jit_enabled),
        jit_default_role=row.jit_default_role or "viewer",
        jit_require_approval=bool(row.jit_require_approval),
        trust_idp_mfa=bool(row.trust_idp_mfa),
        allow_private_idp_hosts=bool(row.allow_private_idp_hosts),
        display_order=int(row.display_order or 0),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _validate_provider_endpoints(
    *,
    preset: str,
    issuer_url: str,
    authorization_endpoint: str,
    token_endpoint: str,
    userinfo_endpoint: str,
    jwks_uri: str,
    allow_private_hosts: bool,
) -> tuple[str, str, str, str, str]:
    defaults = sso_service.SSO_PRESETS.get(preset) or {}
    eff_issuer = (issuer_url or defaults.get("issuer_url", "")).strip()
    eff_auth = (authorization_endpoint or defaults.get("authorization_endpoint", "")).strip()
    eff_token = (token_endpoint or defaults.get("token_endpoint", "")).strip()
    eff_ui = (userinfo_endpoint or defaults.get("userinfo_endpoint", "")).strip()
    eff_jwks = (jwks_uri or defaults.get("jwks_uri", "")).strip()

    if not eff_auth or not eff_token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="i18n:api.sso.endpoints_required")
    if preset in {"oidc", "google"} and not eff_jwks:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="i18n:api.sso.jwks_required")

    for url in (eff_auth, eff_token):
        try:
            await sso_service.validate_idp_url(url, allow_private_hosts=allow_private_hosts)
        except ValueError as exc:
            raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.sso.invalid_idp_url") from None
    for opt_url in (eff_issuer, eff_ui, eff_jwks):
        if opt_url:
            try:
                await sso_service.validate_idp_url(opt_url, allow_private_hosts=allow_private_hosts)
            except ValueError as exc:
                raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.sso.invalid_idp_url") from None
    return eff_issuer, eff_auth, eff_token, eff_ui, eff_jwks


# ────────────────────────────────────────────────────────────
# EN: Public & authorization flow endpoints (/api/auth/sso)
# JA: 公開プロバイダ一覧・認可開始・コールバック交換 (/api/auth/sso)
# ────────────────────────────────────────────────────────────
@auth_router.get("/providers", response_model=list[SsoProviderPublicOut])
async def list_public_sso_providers(db: DbSession):
    """
    EN: List enabled external SSO login providers without exposing client credentials.
    JA: クライアント秘密情報を露出せずに有効な外部 SSO ログインプロバイダ一覧を返す。
    """
    rows = (
        (
            await db.execute(
                select(SsoProvider)
                .where(SsoProvider.enabled.is_(True))
                .order_by(SsoProvider.display_order.asc(), SsoProvider.slug.asc())
            )
        )
        .scalars()
        .all()
    )
    return [SsoProviderPublicOut(slug=r.slug, display_name=r.display_name, preset=r.preset) for r in rows]


@auth_router.post("/{slug}/authorize")
@limiter.limit("20/minute")
async def authorize_sso(
    *,
    slug: str,
    payload: SsoAuthorizeRequest,
    request: Request,
    token: OptionalOauthToken,
    db: DbSession,
):
    """
    EN: Start OIDC/OAuth2 authorization redirect for sign-in or authenticated account linking.
    JA: サインインまたはログイン済みアカウント連携向けの OIDC/OAuth2 認可 URL を生成する。
    """
    provider = (
        await db.execute(select(SsoProvider).where(SsoProvider.slug == slug, SsoProvider.enabled.is_(True)))
    ).scalar_one_or_none()
    if provider is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="i18n:api.sso.provider_not_found")

    try:
        safe_redirect = sso_service.validate_sso_redirect_uri(payload.redirect_uri, request)
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.sso.invalid_redirect_uri") from None

    user_id: str | None = None
    if payload.mode == "link":
        if not token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.not_authenticated")
        current_user = await authenticate_token(db, token)
        if getattr(current_user, "must_change_password", False):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:auth.password_change_required")
        user_id = current_user.id

    state_record = sso_service.create_auth_state(
        provider_slug=provider.slug,
        mode=payload.mode,
        redirect_uri=safe_redirect,
        user_id=user_id,
        next_path=payload.next_path,
    )
    authorize_url = sso_service.build_authorization_url(provider, state_record)
    return {"authorize_url": authorize_url, "state": state_record["state"]}


@auth_router.post("/exchange")
@limiter.limit("10/minute")
async def exchange_sso_callback(
    *,
    payload: SsoExchangeRequest,
    request: Request,
    response: Response,
    token: OptionalOauthToken,
    db: DbSession,
):
    """
    EN: Exchange callback authorization code + state for either explicit account linking or user login.
    JA: コールバックで受け取った認可コードと state を交換し、明示アカウント連携またはログインを実行する。
    """
    try:
        state_record = sso_service.consume_auth_state(payload.state)
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.sso.invalid_state") from None

    provider = (
        await db.execute(
            select(SsoProvider).where(
                SsoProvider.slug == state_record["provider_slug"],
                SsoProvider.enabled.is_(True),
            )
        )
    ).scalar_one_or_none()
    if provider is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="i18n:api.sso.provider_not_found")

    try:
        identity = await sso_service.exchange_code_for_identity(provider, payload.code, state_record)
    except ValueError as exc:
        audit_service.record(
            db,
            audit_service.AuditAction.SSO_LOGIN_FAILED,
            actor=None,
            target=provider.slug,
            request=request,
            detail={"reason": str(exc)},
        )
        await db.commit()
        raise _http_err(status.HTTP_401_UNAUTHORIZED, exc, "api.sso.token_exchange_failed") from None

    # EN: Link mode binds the verified external subject strictly to the authenticated session user.
    # JA: 連携モードでは、検証済み外部 subject を現在認証済みのユーザーアカウントへ厳格に紐付ける。
    if state_record["mode"] == "link":
        if not token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.not_authenticated")
        current_user = await authenticate_token(db, token)
        if current_user.id != state_record.get("user_id"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:api.sso.invalid_state")
        if getattr(current_user, "must_change_password", False):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:auth.password_change_required")

        conflict = (
            await db.execute(
                select(UserSsoLink).where(
                    UserSsoLink.provider_id == provider.id,
                    UserSsoLink.subject == identity.subject,
                )
            )
        ).scalar_one_or_none()
        if conflict is not None and conflict.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="i18n:api.sso.already_linked_other_user")

        existing = (
            await db.execute(
                select(UserSsoLink).where(
                    UserSsoLink.provider_id == provider.id,
                    UserSsoLink.user_id == current_user.id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            if existing.subject != identity.subject:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="i18n:api.sso.provider_already_linked",
                )
            existing.provider_username = identity.username[:256]
            existing.provider_email = identity.email[:256]
        else:
            db.add(
                UserSsoLink(
                    user_id=current_user.id,
                    provider_id=provider.id,
                    subject=identity.subject[:256],
                    provider_username=identity.username[:256],
                    provider_email=identity.email[:256],
                )
            )
        audit_service.record(
            db,
            audit_service.AuditAction.SSO_LINK,
            actor=current_user,
            target=provider.slug,
            request=request,
            detail={"subject": identity.subject[:64]},
        )
        await db.commit()
        return {
            "mode": "link",
            "linked": True,
            "provider_slug": provider.slug,
            "next_path": "/security",
        }

    # EN: Login mode resolves strictly via UserSsoLink; matching unlinked emails never auto-merge accounts.
    # JA: ログインモードは UserSsoLink のみで照合し、メールアドレス一致による自動アカウント統合は絶対に行わない。
    link = (
        await db.execute(
            select(UserSsoLink).where(
                UserSsoLink.provider_id == provider.id,
                UserSsoLink.subject == identity.subject,
            )
        )
    ).scalar_one_or_none()

    if link is not None:
        user = (await db.execute(select(User).where(User.id == link.user_id))).scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:api.sso.account_not_linked")
        link.provider_username = identity.username[:256]
        link.provider_email = identity.email[:256]
        link.last_login_at = datetime.now(timezone.utc)
        if not user.is_active:
            audit_service.record(
                db,
                audit_service.AuditAction.SSO_LOGIN_FAILED,
                actor=None,
                target=user.username,
                request=request,
                detail={"provider": provider.slug, "reason": "disabled"},
            )
            await db.commit()
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:api.sso.account_disabled")
    else:
        if not provider.jit_enabled:
            audit_service.record(
                db,
                audit_service.AuditAction.SSO_LOGIN_FAILED,
                actor=None,
                target=f"{provider.slug}:{identity.subject[:48]}",
                request=request,
                detail={"reason": "not_linked"},
            )
            await db.commit()
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:api.sso.account_not_linked")

        user = await sso_service.provision_jit_user(db, provider, identity)
        link = UserSsoLink(
            user_id=user.id,
            provider_id=provider.id,
            subject=identity.subject[:256],
            provider_username=identity.username[:256],
            provider_email=identity.email[:256],
            last_login_at=datetime.now(timezone.utc),
        )
        db.add(link)
        audit_service.record(
            db,
            audit_service.AuditAction.SSO_JIT_PROVISION,
            actor=user,
            target=provider.slug,
            request=request,
            detail={"active": bool(user.is_active)},
        )
        if not user.is_active:
            await db.commit()
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:api.sso.pending_approval")

    # EN: Respect local MFA enforcement policy unless administrator explicitly enables IdP MFA trust on this provider.
    # JA: 管理者がこのプロバイダで IdP MFA 信頼を有効化していない限り、ローカル MFA ポリシーを適用する。
    if not provider.trust_idp_mfa:
        passkey_count = int(
            (await db.execute(select(func.count(UserPasskey.id)).where(UserPasskey.user_id == user.id))).scalar_one()
            or 0
        )
        mfa_policy = getattr(user, "mfa_policy", "") or "optional"
        dismissed = bool(getattr(user, "mfa_setup_dismissed", False))
        if user.mfa_enabled or (mfa_policy == "required" and passkey_count > 0):
            await db.commit()
            return {
                "mode": "login",
                "next_path": state_record["next_path"],
                "mfa_required": True,
                "mfa_token": mfa_service.create_mfa_pending_token(user.username),
                "has_totp": bool(user.mfa_enabled),
                "has_passkeys": passkey_count > 0,
            }
        if mfa_policy == "required":
            await db.commit()
            return {
                "mode": "login",
                "next_path": state_record["next_path"],
                "mfa_setup_required": True,
                "mfa_token": mfa_service.create_mfa_pending_token(user.username),
                "mfa_policy": mfa_policy,
                "mfa_setup_dismissed": dismissed,
            }
        if (
            mfa_policy == "optional"
            and passkey_count == 0
            and not dismissed
            and not bool(getattr(user, "must_change_password", False))
        ):
            await db.commit()
            return {
                "mode": "login",
                "next_path": state_record["next_path"],
                "mfa_setup_suggested": True,
                "mfa_token": mfa_service.create_mfa_pending_token(user.username),
                "mfa_policy": mfa_policy,
                "mfa_setup_dismissed": dismissed,
            }

    audit_service.record(
        db,
        audit_service.AuditAction.SSO_LOGIN_SUCCESS,
        actor=user,
        target=provider.slug,
        request=request,
    )
    tok = await auth_router_mod._issue_session(db, user, request, response)
    return {
        "mode": "login",
        "next_path": state_record["next_path"],
        "access_token": tok.access_token,
        "token_type": tok.token_type,
    }


# ────────────────────────────────────────────────────────────
# EN: Personal SSO link management (/api/security/sso)
# JA: 個人アカウントの SSO 連携管理 (/api/security/sso)
# ────────────────────────────────────────────────────────────
@security_router.get("/links", response_model=SsoMyLinksResponse)
async def get_my_sso_links(current_user: CurrentUser, db: DbSession):
    """
    EN: List enabled SSO providers and external identity links bound to the authenticated user.
    JA: ログイン中ユーザーに利用可能な SSO プロバイダおよび現在の連携アカウント一覧を返す。
    """
    providers = (
        (
            await db.execute(
                select(SsoProvider)
                .where(SsoProvider.enabled.is_(True))
                .order_by(SsoProvider.display_order.asc(), SsoProvider.slug.asc())
            )
        )
        .scalars()
        .all()
    )
    links = (
        (
            await db.execute(
                select(UserSsoLink, SsoProvider)
                .join(SsoProvider, UserSsoLink.provider_id == SsoProvider.id)
                .where(UserSsoLink.user_id == current_user.id)
                .order_by(UserSsoLink.linked_at.desc())
            )
        )
        .all()
    )
    link_outs: list[SsoLinkOut] = []
    by_provider_id: dict[str, SsoLinkOut] = {}
    for link_row, prov_row in links:
        item = SsoLinkOut(
            id=link_row.id,
            provider_id=prov_row.id,
            provider_slug=prov_row.slug,
            provider_name=prov_row.display_name,
            preset=prov_row.preset,
            subject=link_row.subject,
            provider_username=link_row.provider_username or "",
            provider_email=link_row.provider_email or "",
            linked_at=link_row.linked_at,
            last_login_at=link_row.last_login_at,
        )
        link_outs.append(item)
        by_provider_id[prov_row.id] = item

    available = [
        SsoAvailableProviderOut(
            slug=p.slug,
            display_name=p.display_name,
            preset=p.preset,
            linked=p.id in by_provider_id,
            link=by_provider_id.get(p.id),
        )
        for p in providers
    ]
    seen_provider_ids = {p.id for p in providers}
    for _link_row, prov_row in links:
        if prov_row.id in seen_provider_ids:
            continue
        seen_provider_ids.add(prov_row.id)
        available.append(
            SsoAvailableProviderOut(
                slug=prov_row.slug,
                display_name=prov_row.display_name,
                preset=prov_row.preset,
                linked=True,
                link=by_provider_id.get(prov_row.id),
            )
        )
    return SsoMyLinksResponse(providers=available, links=link_outs)


@security_router.delete("/links/{link_id}")
async def delete_my_sso_link(
    *,
    link_id: str,
    request: Request,
    current_user: CurrentUser,
    _reauth: ReauthDep,
    db: DbSession,
):
    """
    EN: Remove an external SSO identity binding belonging to the authenticated user after reauth.
    JA: ステップアップ再認証後、本人アカウントから外部 SSO 連携を解除する。
    """
    link_row = (
        await db.execute(
            select(UserSsoLink).where(UserSsoLink.id == link_id, UserSsoLink.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if link_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="i18n:api.sso.link_not_found")
    provider_id = link_row.provider_id
    await db.delete(link_row)
    audit_service.record(
        db,
        audit_service.AuditAction.SSO_UNLINK,
        actor=current_user,
        target=provider_id,
        request=request,
    )
    await db.commit()
    return {"message": "i18n:api.sso.unlinked"}


# ────────────────────────────────────────────────────────────
# EN: Administrator SSO provider CRUD & OIDC discovery (/api/admin/sso)
# JA: 管理者向け SSO プロバイダ CRUD および OIDC ディスカバリー (/api/admin/sso)
# ────────────────────────────────────────────────────────────
@admin_router.post("/discover")
async def discover_oidc_provider(payload: SsoDiscoverRequest, _admin: AdminUser):
    """
    EN: Fetch and validate OIDC .well-known/openid-configuration endpoints for administrator form prefill.
    JA: 管理者設定フォームの自動入力用に OIDC .well-known/openid-configuration を取得・検証する。
    """
    try:
        return await sso_service.discover_oidc_metadata(
            payload.issuer_url,
            allow_private_hosts=payload.allow_private_idp_hosts,
        )
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.sso.discovery_failed") from None


@admin_router.get("/providers", response_model=list[SsoProviderAdminOut])
async def list_admin_sso_providers(_admin: AdminUser, db: DbSession):
    """
    EN: List all configured SSO login providers (exposing secret presence flag without plaintext).
    JA: 登録済みの全 SSO ログインプロバイダ一覧を返す（秘密鍵平文は非露出）。
    """
    rows = (
        (await db.execute(select(SsoProvider).order_by(SsoProvider.display_order.asc(), SsoProvider.slug.asc())))
        .scalars()
        .all()
    )
    return [_provider_to_admin_out(r) for r in rows]


@admin_router.post("/providers", response_model=SsoProviderAdminOut, status_code=status.HTTP_201_CREATED)
async def create_admin_sso_provider(
    *,
    payload: SsoProviderCreate,
    request: Request,
    current_user: AdminUser,
    _reauth: ReauthDep,
    db: DbSession,
):
    """
    EN: Register a new OIDC/OAuth2 user-login SSO provider with encrypted client secret storage.
    JA: 新規 OIDC/OAuth2 ユーザーログインプロバイダを暗号化シークレット付きで登録する。
    """
    try:
        slug = sso_service.validate_slug(payload.slug)
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.sso.invalid_slug") from None

    dup = (await db.execute(select(SsoProvider.id).where(SsoProvider.slug == slug))).scalar_one_or_none()
    if dup is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="i18n:api.sso.slug_exists")

    eff_issuer, eff_auth, eff_token, eff_ui, eff_jwks = await _validate_provider_endpoints(
        preset=payload.preset,
        issuer_url=payload.issuer_url,
        authorization_endpoint=payload.authorization_endpoint,
        token_endpoint=payload.token_endpoint,
        userinfo_endpoint=payload.userinfo_endpoint,
        jwks_uri=payload.jwks_uri,
        allow_private_hosts=payload.allow_private_idp_hosts,
    )
    defaults = sso_service.SSO_PRESETS.get(payload.preset) or {}
    scopes = (payload.scopes or defaults.get("scopes") or "openid profile email").strip()

    row = SsoProvider(
        slug=slug,
        display_name=payload.display_name.strip(),
        preset=payload.preset,
        enabled=payload.enabled,
        issuer_url=eff_issuer,
        authorization_endpoint=eff_auth,
        token_endpoint=eff_token,
        userinfo_endpoint=eff_ui,
        jwks_uri=eff_jwks,
        client_id=payload.client_id.strip(),
        client_secret_encrypted=encrypt_str(payload.client_secret.strip()) if payload.client_secret.strip() else "",
        scopes=scopes,
        pkce_required=payload.pkce_required,
        jit_enabled=payload.jit_enabled,
        jit_default_role=(payload.jit_default_role or "viewer").strip() or "viewer",
        jit_require_approval=payload.jit_require_approval,
        trust_idp_mfa=payload.trust_idp_mfa,
        allow_private_idp_hosts=payload.allow_private_idp_hosts,
        display_order=payload.display_order,
    )
    db.add(row)
    audit_service.record(
        db,
        audit_service.AuditAction.SSO_PROVIDER_CREATE,
        actor=current_user,
        target=slug,
        request=request,
        detail={"preset": payload.preset, "jit_enabled": payload.jit_enabled},
    )
    await db.commit()
    await db.refresh(row)
    return _provider_to_admin_out(row)


@admin_router.put("/providers/{provider_id}", response_model=SsoProviderAdminOut)
async def update_admin_sso_provider(
    *,
    provider_id: str,
    payload: SsoProviderUpdate,
    request: Request,
    current_user: AdminUser,
    _reauth: ReauthDep,
    db: DbSession,
):
    """
    EN: Update an existing SSO login provider while preserving stored encrypted secret when omitted.
    JA: 既存 SSO ログインプロバイダを更新する（シークレット未指定時は既存暗号化値を保持）。
    """
    row = (await db.execute(select(SsoProvider).where(SsoProvider.id == provider_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="i18n:api.sso.provider_not_found")

    preset = payload.preset if payload.preset is not None else row.preset
    allow_priv = (
        payload.allow_private_idp_hosts
        if payload.allow_private_idp_hosts is not None
        else bool(row.allow_private_idp_hosts)
    )
    eff_issuer, eff_auth, eff_token, eff_ui, eff_jwks = await _validate_provider_endpoints(
        preset=preset,
        issuer_url=payload.issuer_url if payload.issuer_url is not None else row.issuer_url,
        authorization_endpoint=(
            payload.authorization_endpoint
            if payload.authorization_endpoint is not None
            else row.authorization_endpoint
        ),
        token_endpoint=payload.token_endpoint if payload.token_endpoint is not None else row.token_endpoint,
        userinfo_endpoint=payload.userinfo_endpoint if payload.userinfo_endpoint is not None else row.userinfo_endpoint,
        jwks_uri=payload.jwks_uri if payload.jwks_uri is not None else row.jwks_uri,
        allow_private_hosts=allow_priv,
    )

    if payload.display_name is not None:
        row.display_name = payload.display_name.strip()
    row.preset = preset
    if payload.enabled is not None:
        row.enabled = payload.enabled
    row.issuer_url = eff_issuer
    row.authorization_endpoint = eff_auth
    row.token_endpoint = eff_token
    row.userinfo_endpoint = eff_ui
    row.jwks_uri = eff_jwks
    if payload.client_id is not None:
        row.client_id = payload.client_id.strip()
    if payload.client_secret is not None and payload.client_secret.strip():
        row.client_secret_encrypted = encrypt_str(payload.client_secret.strip())
    if payload.scopes is not None:
        row.scopes = payload.scopes.strip()
    if payload.pkce_required is not None:
        row.pkce_required = payload.pkce_required
    if payload.jit_enabled is not None:
        row.jit_enabled = payload.jit_enabled
    if payload.jit_default_role is not None:
        row.jit_default_role = payload.jit_default_role.strip() or "viewer"
    if payload.jit_require_approval is not None:
        row.jit_require_approval = payload.jit_require_approval
    if payload.trust_idp_mfa is not None:
        row.trust_idp_mfa = payload.trust_idp_mfa
    row.allow_private_idp_hosts = allow_priv
    if payload.display_order is not None:
        row.display_order = payload.display_order

    audit_service.record(
        db,
        audit_service.AuditAction.SSO_PROVIDER_UPDATE,
        actor=current_user,
        target=row.slug,
        request=request,
        detail={"enabled": bool(row.enabled), "jit_enabled": bool(row.jit_enabled)},
    )
    await db.commit()
    await db.refresh(row)
    return _provider_to_admin_out(row)


@admin_router.delete("/providers/{provider_id}")
async def delete_admin_sso_provider(
    *,
    provider_id: str,
    request: Request,
    current_user: AdminUser,
    _reauth: ReauthDep,
    db: DbSession,
):
    """
    EN: Delete an SSO login provider and its associated user links after step-up reauthentication.
    JA: ステップアップ再認証後に SSO ログインプロバイダおよび紐付け情報を削除する。
    """
    row = (await db.execute(select(SsoProvider).where(SsoProvider.id == provider_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="i18n:api.sso.provider_not_found")
    slug = row.slug
    await db.delete(row)
    audit_service.record(
        db,
        audit_service.AuditAction.SSO_PROVIDER_DELETE,
        actor=current_user,
        target=slug,
        request=request,
    )
    await db.commit()
    return {"message": "i18n:api.sso.provider_deleted"}
