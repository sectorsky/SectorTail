# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Passkeys / WebAuthn authentication, personal credential management, and admin RP configuration routers.
JA: Passkeys / WebAuthn 認証・個人クレデンシャル管理・管理者 RP 設定ルーター。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import urlsplit

from core.dependencies import AdminUser, CurrentUser, DbSession, ReauthDep
from core.rate_limiter import limiter
from fastapi import APIRouter, HTTPException, Request, Response, status
from models import AppSetting, User, UserPasskey
from schemas import ReauthResponse
from schemas_auth_ext import (
    PasskeyLoginVerifyRequest,
    PasskeyMfaOptionsRequest,
    PasskeyMfaVerifyRequest,
    PasskeyOut,
    PasskeyReauthVerifyRequest,
    PasskeyRegistrationVerifyRequest,
    PasskeyRenameRequest,
    WebAuthnSettingsOut,
    WebAuthnSettingsUpdate,
    format_passkey_out,
)
from services import audit_service, mfa_service, webauthn_service
from services import security_notification_service as secnotify
from services.app_settings_helper import invalidate_app_settings_cache
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from routers import auth as auth_router_mod

auth_router = APIRouter()
security_router = APIRouter()
admin_webauthn_router = APIRouter()


def _http_err(status_code: int, value_error: Exception, fallback_key: str) -> HTTPException:
    msg = str(value_error)
    detail = msg if msg.startswith("i18n:") else f"i18n:{fallback_key}"
    return HTTPException(status_code=status_code, detail=detail)


async def _upsert_setting(db: AsyncSession, key: str, value: str) -> None:
    row = (await db.execute(select(AppSetting).where(AppSetting.key == key))).scalar_one_or_none()
    if row is None:
        db.add(AppSetting(key=key, value=value))
    else:
        row.value = value


# ────────────────────────────────────────────────────────────
# EN: Unauthenticated discoverable login and login MFA endpoints
# JA: 未認証パスキーログインおよびログイン MFA 第 2 要素エンドポイント
# ────────────────────────────────────────────────────────────
@auth_router.post("/login/options")
@limiter.limit("20/minute")
async def passkey_login_options(request: Request, db: DbSession):
    """
    EN: Issue WebAuthn PublicKeyCredentialRequestOptions for passwordless discoverable sign-in.
    JA: パスワードレス認証（Discoverable Credential）用の WebAuthn リクエストオプションを発行する。
    """
    try:
        config = await webauthn_service.get_webauthn_config(db, request)
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.passkeys.insecure_origin") from None
    challenge_id, challenge_b64 = webauthn_service.create_challenge("passkey_login", config=config)
    options = webauthn_service.build_authentication_options(
        allowed_credential_ids=None,
        config=config,
        challenge_b64=challenge_b64,
    )
    return {"challenge_id": challenge_id, "options": options}


@auth_router.post("/login/verify")
@limiter.limit("10/minute")
async def passkey_login_verify(
    *,
    payload: PasskeyLoginVerifyRequest,
    request: Request,
    response: Response,
    db: DbSession,
):
    """
    EN: Verify WebAuthn discoverable assertion and issue a full session when user verification succeeds.
    JA: WebAuthn パスキー署名を検証し、本人確認 (UV) 完了時は 1 段階で正規セッションを発行する。
    """
    try:
        challenge_rec = webauthn_service.consume_challenge(payload.challenge_id, expected_flow="passkey_login")
    except ValueError as exc:
        raise _http_err(status.HTTP_401_UNAUTHORIZED, exc, "api.passkeys.invalid_challenge") from None

    cred_id = payload.credential.id.strip()
    passkey = (await db.execute(select(UserPasskey).where(UserPasskey.credential_id == cred_id))).scalar_one_or_none()
    if passkey is None:
        audit_service.record(
            db,
            audit_service.AuditAction.PASSKEY_LOGIN_FAILED,
            actor=None,
            target=cred_id[:24],
            request=request,
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="i18n:api.passkeys.credential_not_found")

    user = (await db.execute(select(User).where(User.id == passkey.user_id))).scalar_one_or_none()
    try:
        verified = webauthn_service.verify_assertion_response(
            credential_id=cred_id,
            client_data_json_b64=payload.credential.clientDataJSON,
            authenticator_data_b64=payload.credential.authenticatorData,
            signature_b64=payload.credential.signature,
            stored_public_key_cose_b64=passkey.public_key_cose,
            stored_sign_count=int(passkey.sign_count or 0),
            expected_challenge=challenge_rec["challenge"],
            rp_id=challenge_rec["rp_id"],
            allowed_origins=challenge_rec["allowed_origins"],
            require_uv=bool(challenge_rec.get("require_uv", True)),
        )
    except ValueError as exc:
        audit_service.record(
            db,
            audit_service.AuditAction.PASSKEY_LOGIN_FAILED,
            actor=None,
            target=user.username if user else cred_id[:24],
            request=request,
            detail={"reason": str(exc)},
        )
        await db.commit()
        raise _http_err(status.HTTP_401_UNAUTHORIZED, exc, "api.passkeys.invalid_signature") from None

    if user is None or not user.is_active:
        audit_service.record(
            db,
            audit_service.AuditAction.PASSKEY_LOGIN_FAILED,
            actor=None,
            target=user.username if user else cred_id[:24],
            request=request,
            detail={"reason": "inactive_user"},
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.invalid_credentials")

    await auth_router_mod._clear_login_failures_db(db, user.username, auth_router_mod._client_ip(request))
    passkey.sign_count = verified.new_sign_count
    passkey.backup_state = verified.backup_state
    passkey.last_used_at = datetime.now(timezone.utc)
    audit_service.record(
        db,
        audit_service.AuditAction.PASSKEY_LOGIN_SUCCESS,
        actor=user,
        target=passkey.label or passkey.id,
        request=request,
    )
    return await auth_router_mod._issue_session(db, user, request, response)


@auth_router.post("/mfa/options")
@limiter.limit("20/minute")
async def passkey_mfa_options(
    *,
    payload: PasskeyMfaOptionsRequest,
    request: Request,
    db: DbSession,
):
    """
    EN: Issue scoped WebAuthn request options for second-factor MFA verification using an mfa_pending token.
    JA: mfa_pending トークンを検証し、登録済みパスキーを用いた第 2 要素認証オプションを発行する。
    """
    user, _claims = await auth_router_mod._resolve_mfa_pending_user(db, payload.token)
    cred_ids = list(
        (await db.execute(select(UserPasskey.credential_id).where(UserPasskey.user_id == user.id))).scalars().all()
    )
    if not cred_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="i18n:api.passkeys.none_registered")
    try:
        config = await webauthn_service.get_webauthn_config(db, request)
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.passkeys.insecure_origin") from None
    challenge_id, challenge_b64 = webauthn_service.create_challenge(
        "passkey_mfa",
        config=config,
        user_id=user.id,
    )
    options = webauthn_service.build_authentication_options(
        allowed_credential_ids=cred_ids,
        config=config,
        challenge_b64=challenge_b64,
    )
    return {"challenge_id": challenge_id, "options": options}


@auth_router.post("/mfa/verify")
@limiter.limit("10/minute")
async def passkey_mfa_verify(
    *,
    payload: PasskeyMfaVerifyRequest,
    request: Request,
    response: Response,
    db: DbSession,
):
    """
    EN: Verify passkey assertion as the second authentication factor and complete login session issuance.
    JA: 第 2 要素としてのパスキー署名を検証し、ログインセッションを発行する。
    """
    user, claims = await auth_router_mod._resolve_mfa_pending_user(db, payload.token)
    try:
        challenge_rec = webauthn_service.consume_challenge(payload.challenge_id, expected_flow="passkey_mfa")
    except ValueError as exc:
        raise _http_err(status.HTTP_401_UNAUTHORIZED, exc, "api.passkeys.invalid_challenge") from None
    if challenge_rec.get("user_id") != user.id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="i18n:api.passkeys.invalid_challenge")

    cred_id = payload.credential.id.strip()
    passkey = (
        await db.execute(
            select(UserPasskey).where(UserPasskey.credential_id == cred_id, UserPasskey.user_id == user.id)
        )
    ).scalar_one_or_none()
    if passkey is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="i18n:api.passkeys.credential_not_found")

    try:
        verified = webauthn_service.verify_assertion_response(
            credential_id=cred_id,
            client_data_json_b64=payload.credential.clientDataJSON,
            authenticator_data_b64=payload.credential.authenticatorData,
            signature_b64=payload.credential.signature,
            stored_public_key_cose_b64=passkey.public_key_cose,
            stored_sign_count=int(passkey.sign_count or 0),
            expected_challenge=challenge_rec["challenge"],
            rp_id=challenge_rec["rp_id"],
            allowed_origins=challenge_rec["allowed_origins"],
            require_uv=bool(challenge_rec.get("require_uv", True)),
        )
    except ValueError as exc:
        audit_service.record(
            db,
            audit_service.AuditAction.LOGIN_MFA_FAILED,
            actor=None,
            target=user.username,
            request=request,
            detail={"channel": "passkey"},
        )
        await db.commit()
        raise _http_err(status.HTTP_401_UNAUTHORIZED, exc, "api.passkeys.invalid_signature") from None

    await auth_router_mod._clear_login_failures_db(db, user.username, auth_router_mod._client_ip(request))
    passkey.sign_count = verified.new_sign_count
    passkey.backup_state = verified.backup_state
    passkey.last_used_at = datetime.now(timezone.utc)
    auth_router_mod._mark_mfa_pending_consumed(claims)
    audit_service.record(
        db,
        audit_service.AuditAction.PASSKEY_LOGIN_SUCCESS,
        actor=user,
        target=passkey.label or passkey.id,
        request=request,
        detail={"mfa": True},
    )
    return await auth_router_mod._issue_session(db, user, request, response)


# ────────────────────────────────────────────────────────────
# EN: Authenticated personal passkey management & step-up reauth
# JA: 認証済みユーザー個人のパスキー管理およびステップアップ再認証
# ────────────────────────────────────────────────────────────
@security_router.get("", response_model=list[PasskeyOut])
async def list_my_passkeys(current_user: CurrentUser, db: DbSession):
    """
    EN: List all passkeys registered to the currently authenticated user.
    JA: ログイン中ユーザー自身に登録されているすべてのパスキー一覧を返す。
    """
    rows = (
        (
            await db.execute(
                select(UserPasskey)
                .where(UserPasskey.user_id == current_user.id)
                .order_by(UserPasskey.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [format_passkey_out(row) for row in rows]


@security_router.post("/register/options")
@limiter.limit("10/minute")
async def passkey_register_options(request: Request, current_user: CurrentUser, db: DbSession):
    """
    EN: Issue WebAuthn credential creation options for enrolling a new passkey on the current account.
    JA: 現在のアカウントへ新規パスキーを登録するための WebAuthn 作成オプションを発行する。
    """
    if getattr(current_user, "must_change_password", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:auth.password_change_required")
    try:
        config = await webauthn_service.get_webauthn_config(db, request)
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.passkeys.insecure_origin") from None

    existing_ids = list(
        (
            await db.execute(select(UserPasskey.credential_id).where(UserPasskey.user_id == current_user.id))
        )
        .scalars()
        .all()
    )
    challenge_id, challenge_b64 = webauthn_service.create_challenge(
        "passkey_register",
        config=config,
        user_id=current_user.id,
    )
    options = webauthn_service.build_registration_options(
        user_id=current_user.id,
        username=current_user.username,
        display_name=current_user.display_name or current_user.username,
        existing_credential_ids=existing_ids,
        config=config,
        challenge_b64=challenge_b64,
    )
    return {"challenge_id": challenge_id, "options": options}


@security_router.post("/register/verify", response_model=PasskeyOut)
@limiter.limit("10/minute")
async def passkey_register_verify(
    *,
    payload: PasskeyRegistrationVerifyRequest,
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Verify WebAuthn registration attestation and persist the new public-key credential.
    JA: WebAuthn 登録アテステーションを検証し、新しい公開鍵クレデンシャルを保存する。
    """
    if getattr(current_user, "must_change_password", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:auth.password_change_required")
    try:
        challenge_rec = webauthn_service.consume_challenge(payload.challenge_id, expected_flow="passkey_register")
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.passkeys.invalid_challenge") from None
    if challenge_rec.get("user_id") != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:api.passkeys.invalid_challenge")

    try:
        verified = webauthn_service.verify_registration_response(
            credential_id=payload.id,
            client_data_json_b64=payload.clientDataJSON,
            attestation_object_b64=payload.attestationObject,
            transports=payload.transports,
            expected_challenge=challenge_rec["challenge"],
            rp_id=challenge_rec["rp_id"],
            allowed_origins=challenge_rec["allowed_origins"],
            require_uv=bool(challenge_rec.get("require_uv", True)),
        )
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.passkeys.invalid_response") from None

    dup = (
        await db.execute(select(UserPasskey.id).where(UserPasskey.credential_id == verified.credential_id))
    ).scalar_one_or_none()
    if dup is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="i18n:api.passkeys.already_registered")

    label = (payload.label or "").strip()[:128] or "Passkey"
    row = UserPasskey(
        user_id=current_user.id,
        credential_id=verified.credential_id,
        public_key_cose=verified.public_key_cose,
        cose_alg=verified.cose_alg,
        sign_count=verified.sign_count,
        transports=json.dumps(verified.transports),
        aaguid=verified.aaguid,
        backup_eligible=verified.backup_eligible,
        backup_state=verified.backup_state,
        label=label,
    )
    db.add(row)
    audit_service.record(
        db,
        audit_service.AuditAction.PASSKEY_REGISTER,
        actor=current_user,
        target=label,
        request=request,
        detail={"alg": verified.cose_alg, "aaguid": verified.aaguid},
    )
    await db.commit()
    await db.refresh(row)
    return format_passkey_out(row)


@security_router.patch("/{passkey_id}", response_model=PasskeyOut)
async def rename_my_passkey(
    *,
    passkey_id: str,
    payload: PasskeyRenameRequest,
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Update the display label of an owned passkey credential.
    JA: 自身が所有するパスキークレデンシャルの表示ラベルを更新する。
    """
    row = (
        await db.execute(
            select(UserPasskey).where(UserPasskey.id == passkey_id, UserPasskey.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="i18n:api.passkeys.not_found")
    new_label = payload.label.strip()[:128]
    if not new_label:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="i18n:api.passkeys.label_required")
    row.label = new_label
    audit_service.record(
        db,
        audit_service.AuditAction.PASSKEY_RENAME,
        actor=current_user,
        target=passkey_id,
        request=request,
        detail={"label": new_label},
    )
    await db.commit()
    await db.refresh(row)
    return format_passkey_out(row)


@security_router.delete("/{passkey_id}")
async def delete_my_passkey(
    *,
    passkey_id: str,
    request: Request,
    current_user: CurrentUser,
    _reauth: ReauthDep,
    db: DbSession,
):
    """
    EN: Delete a registered passkey after step-up reauthentication, guarding mandatory MFA accounts.
    JA: ステップアップ再認証後に登録済みパスキーを削除する（必須 MFA アカウントの最後の手段は保護）。
    """
    row = (
        await db.execute(
            select(UserPasskey).where(UserPasskey.id == passkey_id, UserPasskey.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="i18n:api.passkeys.not_found")

    policy = getattr(current_user, "mfa_policy", "optional") or "optional"
    if policy == "required" and not bool(getattr(current_user, "mfa_enabled", False)):
        total = int(
            (
                await db.execute(select(func.count(UserPasskey.id)).where(UserPasskey.user_id == current_user.id))
            ).scalar_one()
            or 0
        )
        if total <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="i18n:api.passkeys.cannot_delete_last_mfa",
            )

    label = row.label or row.id
    await db.delete(row)
    audit_service.record(
        db,
        audit_service.AuditAction.PASSKEY_DELETE,
        actor=current_user,
        target=label,
        request=request,
    )
    await db.commit()
    return {"message": "i18n:api.passkeys.deleted"}


@security_router.post("/reauth/options")
@limiter.limit("20/minute")
async def passkey_reauth_options(request: Request, current_user: CurrentUser, db: DbSession):
    """
    EN: Issue WebAuthn assertion options for step-up reauthentication on the current session.
    JA: 高特権操作用のステップアップ再認証（X-Reauth-Token 取得）向け WebAuthn 検証オプションを発行する。
    """
    cred_ids = list(
        (await db.execute(select(UserPasskey.credential_id).where(UserPasskey.user_id == current_user.id)))
        .scalars()
        .all()
    )
    if not cred_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="i18n:api.passkeys.none_registered")
    try:
        config = await webauthn_service.get_webauthn_config(db, request)
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.passkeys.insecure_origin") from None
    challenge_id, challenge_b64 = webauthn_service.create_challenge(
        "passkey_reauth",
        config=config,
        user_id=current_user.id,
    )
    options = webauthn_service.build_authentication_options(
        allowed_credential_ids=cred_ids,
        config=config,
        challenge_b64=challenge_b64,
    )
    return {"challenge_id": challenge_id, "options": options}


@security_router.post("/reauth/verify", response_model=ReauthResponse)
@limiter.limit("10/minute")
async def passkey_reauth_verify(
    *,
    payload: PasskeyReauthVerifyRequest,
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Verify passkey signature and issue a short-lived X-Reauth-Token for privileged operations.
    JA: パスキー署名を検証し、高特権操作に必要な短命 X-Reauth-Token を発行する。
    """
    try:
        challenge_rec = webauthn_service.consume_challenge(payload.challenge_id, expected_flow="passkey_reauth")
    except ValueError as exc:
        raise _http_err(status.HTTP_401_UNAUTHORIZED, exc, "api.passkeys.invalid_challenge") from None
    if challenge_rec.get("user_id") != current_user.id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="i18n:api.passkeys.invalid_challenge")

    cred_id = payload.credential.id.strip()
    passkey = (
        await db.execute(
            select(UserPasskey).where(UserPasskey.credential_id == cred_id, UserPasskey.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if passkey is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="i18n:api.passkeys.credential_not_found")

    try:
        verified = webauthn_service.verify_assertion_response(
            credential_id=cred_id,
            client_data_json_b64=payload.credential.clientDataJSON,
            authenticator_data_b64=payload.credential.authenticatorData,
            signature_b64=payload.credential.signature,
            stored_public_key_cose_b64=passkey.public_key_cose,
            stored_sign_count=int(passkey.sign_count or 0),
            expected_challenge=challenge_rec["challenge"],
            rp_id=challenge_rec["rp_id"],
            allowed_origins=challenge_rec["allowed_origins"],
            require_uv=bool(challenge_rec.get("require_uv", True)),
        )
    except ValueError as exc:
        audit_service.record(
            db,
            audit_service.AuditAction.REAUTH_FAILED,
            actor=current_user,
            target=current_user.username,
            request=request,
            detail={"channel": "passkey"},
        )
        await db.commit()
        await secnotify.notify_high_risk_operation(
            actor=current_user.username,
            action="auth.reauth.failed",
            target=current_user.username,
        )
        raise _http_err(status.HTTP_401_UNAUTHORIZED, exc, "api.passkeys.invalid_signature") from None

    passkey.sign_count = verified.new_sign_count
    passkey.backup_state = verified.backup_state
    passkey.last_used_at = datetime.now(timezone.utc)
    token, expires_in = mfa_service.create_reauth_token(current_user.username)
    audit_service.record(
        db,
        audit_service.AuditAction.REAUTH_SUCCESS,
        actor=current_user,
        target=current_user.username,
        request=request,
        detail={"channel": "passkey"},
    )
    await db.commit()
    return ReauthResponse(reauth_token=token, expires_in=expires_in)


# ────────────────────────────────────────────────────────────
# EN: Administrator WebAuthn Relying Party configuration
# JA: 管理者向け WebAuthn Relying Party 設定エンドポイント
# ────────────────────────────────────────────────────────────
@admin_webauthn_router.get("/settings", response_model=WebAuthnSettingsOut)
async def get_admin_webauthn_settings(request: Request, _admin: AdminUser, db: DbSession):
    """
    EN: Return stored WebAuthn overrides and currently resolved effective Relying Party settings.
    JA: 保存済み WebAuthn 上書き値と現在のリクエストに対する実効 RP 設定を返す。
    """
    keys = (
        webauthn_service.WEBAUTHN_RP_ID_KEY,
        webauthn_service.WEBAUTHN_RP_NAME_KEY,
        webauthn_service.WEBAUTHN_ORIGINS_KEY,
        webauthn_service.WEBAUTHN_REQUIRE_UV_KEY,
    )
    rows = (await db.execute(select(AppSetting).where(AppSetting.key.in_(keys)))).scalars().all()
    db_map = {r.key: (r.value or "") for r in rows}

    effective_rp_id = ""
    effective_rp_name = ""
    effective_origins: list[str] = []
    try:
        cfg = await webauthn_service.get_webauthn_config(db, request)
        effective_rp_id = cfg.rp_id
        effective_rp_name = cfg.rp_name
        effective_origins = list(cfg.allowed_origins)
    except ValueError:
        pass

    raw_uv = (db_map.get(webauthn_service.WEBAUTHN_REQUIRE_UV_KEY) or "true").strip().lower()
    return WebAuthnSettingsOut(
        rp_id=db_map.get(webauthn_service.WEBAUTHN_RP_ID_KEY, ""),
        rp_name=db_map.get(webauthn_service.WEBAUTHN_RP_NAME_KEY, ""),
        origins=db_map.get(webauthn_service.WEBAUTHN_ORIGINS_KEY, ""),
        require_uv=raw_uv not in {"0", "false", "no", "off"},
        effective_rp_id=effective_rp_id,
        effective_rp_name=effective_rp_name,
        effective_origins=effective_origins,
    )


@admin_webauthn_router.put("/settings", response_model=WebAuthnSettingsOut)
async def update_admin_webauthn_settings(
    *,
    payload: WebAuthnSettingsUpdate,
    request: Request,
    current_user: AdminUser,
    _reauth: ReauthDep,
    db: DbSession,
):
    """
    EN: Update global WebAuthn Relying Party configuration after step-up reauthentication.
    JA: ステップアップ再認証後にグローバル WebAuthn Relying Party 設定を更新する。
    """
    rp_id = payload.rp_id.strip().lower()
    rp_name = payload.rp_name.strip()
    origins_list: list[str] = []
    for item in (payload.origins or "").split(","):
        cleaned = item.strip()
        if not cleaned:
            continue
        norm = webauthn_service.normalize_origin(cleaned)
        if not norm or not webauthn_service._is_secure_webauthn_origin(norm):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="i18n:api.passkeys.insecure_origin")
        if rp_id and not webauthn_service._host_matches_rp_id(urlsplit(norm).hostname or "", rp_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="i18n:api.passkeys.insecure_origin")
        origins_list.append(norm)

    await _upsert_setting(db, webauthn_service.WEBAUTHN_RP_ID_KEY, rp_id)
    await _upsert_setting(db, webauthn_service.WEBAUTHN_RP_NAME_KEY, rp_name)
    await _upsert_setting(db, webauthn_service.WEBAUTHN_ORIGINS_KEY, ",".join(origins_list))
    await _upsert_setting(db, webauthn_service.WEBAUTHN_REQUIRE_UV_KEY, "true" if payload.require_uv else "false")

    audit_service.record(
        db,
        audit_service.AuditAction.WEBAUTHN_SETTINGS_UPDATE,
        actor=current_user,
        target="webauthn",
        request=request,
        detail={"rp_id": rp_id or "(auto)", "require_uv": payload.require_uv},
    )
    await db.commit()
    invalidate_app_settings_cache()
    return await get_admin_webauthn_settings(request, current_user, db)
