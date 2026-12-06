# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Security router for multi-factor authentication (MFA/TOTP), step-up reauthentication, and session management.
JA: 多要素認証 (MFA/TOTP)、ステップアップ再認証、およびセッション管理を処理するセキュリティルーター。
"""

from typing import Optional

from core.dependencies import AdminUser, CurrentUser, DbSession, OauthToken, ReauthDep
from core.rate_limiter import limiter
from core.security import (
    decode_access_token,
    require_admin,
    verify_password,
)
from fastapi import APIRouter, Depends, HTTPException, Request
from models import User, UserPasskey
from schemas import (
    AdminSessionOut,
    MfaConfirmRequest,
    MfaDisableRequest,
    MfaRecoveryCodesRegenerateRequest,
    MfaSetupDismissedRequest,
    MfaStatusOut,
    ReauthRequest,
    ReauthResponse,
    SessionOut,
)
from services import audit_service, mfa_service, session_registry
from services import security_notification_service as secnotify
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


def _err(status_code: int, i18n_key: str) -> HTTPException:
    return HTTPException(status_code, detail=f"i18n:{i18n_key}")


async def _get_user(db: AsyncSession, current_user) -> User:
    user = (await db.execute(select(User).where(User.id == current_user.id))).scalar_one_or_none()
    if user is None:
        raise _err(404, "users.error_not_found")
    return user


# ────────────────────────────────────────────────────────────
# MFA (自分自身の設定)
# ────────────────────────────────────────────────────────────
@router.get("/mfa/status", response_model=MfaStatusOut)
async def mfa_status(
    *,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Retrieve current user's MFA enrollment status and applied policy mode.
    JA: 現在ログイン中ユーザーのMFA設定状態および適用ポリシー区分を取得する。
    """
    policy = getattr(current_user, "mfa_policy", "") or "optional"
    enabled = bool(getattr(current_user, "mfa_enabled", False))
    passkey_count = int(
        (await db.execute(select(func.count(UserPasskey.id)).where(UserPasskey.user_id == current_user.id))).scalar_one()
        or 0
    )
    return MfaStatusOut(
        enabled=enabled,
        required=policy == "required" and not enabled and passkey_count == 0,
        policy=policy,
        # EN: Track user opt-out state for login MFA setup prompt reminders.
        # JA: ログイン時 MFA セットアップ案内スキップ選択の現在値（設定画面チェックボックス用）。
        setup_dismissed=bool(getattr(current_user, "mfa_setup_dismissed", False)),
        recovery_codes_remaining=mfa_service.count_remaining_recovery_codes(
            getattr(current_user, "mfa_recovery_codes_json", "[]") or "[]"
        ),
        passkey_count=passkey_count,
    )


@router.put("/mfa/setup-dismissed")
async def mfa_setup_dismissed(
    *,
    payload: MfaSetupDismissedRequest,
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Configure login MFA setup prompt dismissal preference for the authenticated user.
    JA: ログイン中ユーザーに対するMFA設定案内の非表示設定を切り替える。
    """
    user = await _get_user(db, current_user)
    old = bool(getattr(user, "mfa_setup_dismissed", False))
    if old != payload.dismissed:
        user.mfa_setup_dismissed = payload.dismissed
        audit_service.record(
            db,
            "mfa.setup_dismissed.change",
            actor=user,
            target=user.username,
            request=request,
            detail={"from": old, "to": payload.dismissed},
        )
        await db.commit()
    passkey_count = int(
        (await db.execute(select(func.count(UserPasskey.id)).where(UserPasskey.user_id == user.id))).scalar_one() or 0
    )
    return MfaStatusOut(
        enabled=bool(getattr(user, "mfa_enabled", False)),
        required=(
            (getattr(user, "mfa_policy", "") or "optional") == "required"
            and not getattr(user, "mfa_enabled", False)
            and passkey_count == 0
        ),
        policy=getattr(user, "mfa_policy", "") or "optional",
        setup_dismissed=bool(user.mfa_setup_dismissed),
        recovery_codes_remaining=mfa_service.count_remaining_recovery_codes(
            getattr(user, "mfa_recovery_codes_json", "[]") or "[]"
        ),
        passkey_count=passkey_count,
    )


@router.post("/mfa/setup")
@limiter.limit("10/minute")
async def mfa_setup(
    *,
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Initiate MFA enrollment by generating a new TOTP secret and provisioning URI.
    JA: 新規TOTPシークレットおよびプロビジョニングURIを発行してMFAセットアップを開始する。
    """
    user = await _get_user(db, current_user)
    if user.mfa_enabled:
        raise _err(400, "mfa.already_enabled")
    if (getattr(user, "mfa_policy", "") or "optional") == "required":
        raise _err(403, "mfa.policy_required_login_flow_only")
    secret = mfa_service.generate_totp_secret()
    user.mfa_secret = mfa_service.encrypt_secret(secret)
    await db.commit()
    return {
        "secret": secret,
        "uri": mfa_service.provisioning_uri(secret, user.username),
    }


@router.post("/mfa/confirm")
@limiter.limit("10/minute")
async def mfa_confirm(
    *,
    payload: MfaConfirmRequest,
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Confirm MFA enrollment by validating a candidate TOTP code against the generated secret.
    JA: 発行済みシークレットに対するTOTPコードを検証してMFA有効化を確定する。
    """
    user = await _get_user(db, current_user)
    if user.mfa_enabled:
        raise _err(400, "mfa.already_enabled")
    if (getattr(user, "mfa_policy", "") or "optional") == "required":
        raise _err(403, "mfa.policy_required_login_flow_only")
    if not user.mfa_secret:
        raise _err(400, "mfa.setup_required")
    ok_totp, matched_step = mfa_service.verify_totp_with_step(
        user.mfa_secret,
        payload.code,
        getattr(user, "mfa_last_used_step", None),
    )
    if not ok_totp:
        raise _err(400, "mfa.invalid_code")
    user.mfa_enabled = True
    if matched_step is not None:
        user.mfa_last_used_step = matched_step
    recovery_codes = mfa_service.generate_recovery_codes()
    user.mfa_recovery_codes_json = mfa_service.hash_recovery_codes(recovery_codes)
    audit_service.record(
        db,
        audit_service.AuditAction.MFA_ENABLE,
        actor=user,
        target=user.username,
        request=request,
    )
    await db.commit()
    return {"message": "i18n:mfa.enabled", "recovery_codes": recovery_codes}


@router.get("/mfa/recovery-codes/status")
async def mfa_recovery_codes_status(
    *,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Return remaining one-time MFA recovery code count without revealing code contents.
    JA: コード本体を返さずに未使用の使い捨て MFA リカバリコード残数を取得する。
    """
    user = await _get_user(db, current_user)
    return {
        "enabled": bool(getattr(user, "mfa_enabled", False)),
        "remaining": mfa_service.count_remaining_recovery_codes(
            getattr(user, "mfa_recovery_codes_json", "[]") or "[]"
        ),
    }


@router.post("/mfa/recovery-codes/regenerate")
@limiter.limit("10/minute")
async def mfa_recovery_codes_regenerate(
    *,
    payload: MfaRecoveryCodesRegenerateRequest,
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Regenerate 10 one-time MFA recovery codes after verifying password and second-factor TOTP or recovery code.
    JA: パスワードおよび第2要素（TOTP またはリカバリコード）の検証を経て 10 個の使い捨て MFA リカバリコードを再発行する。
    """
    user = await _get_user(db, current_user)
    if not user.mfa_enabled:
        raise _err(400, "mfa.not_enabled")
    if not verify_password(payload.password, user.hashed_password):
        raise _err(401, "auth.invalid_password")
    regen_code = (payload.totp_code or "").strip()
    if not regen_code:
        raise _err(401, "mfa.invalid_code")
    ok_totp, matched_step = mfa_service.verify_totp_with_step(
        user.mfa_secret,
        regen_code,
        getattr(user, "mfa_last_used_step", None),
    )
    if ok_totp:
        if matched_step is not None:
            user.mfa_last_used_step = matched_step
    else:
        rec_ok, _ = mfa_service.verify_and_consume_recovery_code(user.mfa_recovery_codes_json, regen_code)
        if not rec_ok:
            raise _err(401, "mfa.invalid_code")

    codes = mfa_service.generate_recovery_codes()
    user.mfa_recovery_codes_json = mfa_service.hash_recovery_codes(codes)
    audit_service.record(
        db,
        audit_service.AuditAction.MFA_RECOVERY_REGENERATE,
        actor=user,
        target=user.username,
        request=request,
        detail={"count": len(codes)},
    )
    await db.commit()
    return {"recovery_codes": codes, "remaining": len(codes)}


@router.post("/mfa/disable")
@limiter.limit("10/minute")
async def mfa_disable(
    *,
    payload: MfaDisableRequest,
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Disable MFA for the current user requiring password and second-factor (TOTP or recovery code) verification.
    JA: 現在のパスワードおよび第2要素（TOTP またはリカバリコード）による本人確認を経て MFA 設定を無効化する。
    """
    user = await _get_user(db, current_user)
    if not user.mfa_enabled:
        raise _err(400, "mfa.not_enabled")
    if (getattr(user, "mfa_policy", "") or "optional") == "required":
        raise _err(403, "mfa.policy_required_cannot_disable")
    if not verify_password(payload.password, user.hashed_password):
        raise _err(400, "users.error_wrong_current_password")
    disable_code = (payload.totp_code or "").strip()
    if not disable_code:
        raise _err(401, "mfa.invalid_code")
    ok_totp, _matched_step = mfa_service.verify_totp_with_step(
        user.mfa_secret,
        disable_code,
        getattr(user, "mfa_last_used_step", None),
    )
    if not ok_totp:
        rec_ok, _ = mfa_service.verify_and_consume_recovery_code(user.mfa_recovery_codes_json, disable_code)
        if not rec_ok:
            raise _err(401, "mfa.invalid_code")
    user.mfa_enabled = False
    user.mfa_secret = ""
    user.mfa_recovery_codes_json = "[]"
    user.mfa_last_used_step = None
    audit_service.record(
        db,
        audit_service.AuditAction.MFA_DISABLE,
        actor=user,
        target=user.username,
        request=request,
    )
    await db.commit()
    return {"message": "i18n:mfa.disabled"}


# ────────────────────────────────────────────────────────────
# 再認証 (高危険操作の前段)
# ────────────────────────────────────────────────────────────
@router.post("/reauth", response_model=ReauthResponse)
@limiter.limit("10/minute")
async def reauth(
    *,
    payload: ReauthRequest,
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Perform step-up reauthentication with password and TOTP, issuing a short-lived token.
    JA: パスワードおよびTOTPによるステップアップ再認証を行い、短命再認証トークンを発行する。
    """
    user = await _get_user(db, current_user)
    if not verify_password(payload.password, user.hashed_password):
        audit_service.record(
            db,
            audit_service.AuditAction.REAUTH_FAILED,
            actor=user,
            target=user.username,
            request=request,
        )
        await db.commit()
        # EN: Report failed re-authentication attempts as high-risk security notifications to administrators.
        # JA: 再認証失敗を高危険イベントとして管理者へセキュリティ通知する。
        await secnotify.notify_high_risk_operation(
            actor=user.username,
            action="auth.reauth.failed",
            target=user.username,
        )
        raise _err(401, "auth.invalid_password")
    used_recovery_remaining: Optional[int] = None
    if user.mfa_enabled:
        if not payload.totp_code:
            audit_service.record(
                db,
                audit_service.AuditAction.REAUTH_FAILED,
                actor=user,
                target=user.username,
                request=request,
                detail={"reason": "mfa"},
            )
            await db.commit()
            raise _err(401, "mfa.invalid_code")
        ok_totp, matched_step = mfa_service.verify_totp_with_step(
            user.mfa_secret,
            payload.totp_code,
            getattr(user, "mfa_last_used_step", None),
        )
        if ok_totp:
            if matched_step is not None:
                user.mfa_last_used_step = matched_step
        else:
            consumed, new_json = mfa_service.verify_and_consume_recovery_code(
                getattr(user, "mfa_recovery_codes_json", "[]") or "[]",
                payload.totp_code,
            )
            if not consumed:
                audit_service.record(
                    db,
                    audit_service.AuditAction.REAUTH_FAILED,
                    actor=user,
                    target=user.username,
                    request=request,
                    detail={"reason": "mfa"},
                )
                await db.commit()
                raise _err(401, "mfa.invalid_code")
            user.mfa_recovery_codes_json = new_json
            used_recovery_remaining = mfa_service.count_remaining_recovery_codes(new_json)
            audit_service.record(
                db,
                audit_service.AuditAction.MFA_RECOVERY_USED,
                actor=user,
                target=user.username,
                request=request,
                detail={"remaining": used_recovery_remaining, "channel": "reauth"},
            )
    token, expires_in = mfa_service.create_reauth_token(user.username)
    audit_service.record(
        db,
        audit_service.AuditAction.REAUTH_SUCCESS,
        actor=user,
        target=user.username,
        request=request,
    )
    await db.commit()
    if used_recovery_remaining is not None:
        await secnotify.notify_mfa_recovery_used(user.id, remaining=used_recovery_remaining, channel="reauth")
    return ReauthResponse(reauth_token=token, expires_in=expires_in)


# ────────────────────────────────────────────────────────────
# セッション管理 (自分の端末)
# ────────────────────────────────────────────────────────────
def _current_jti(token: str) -> str:
    """
    EN: Extract jti identifier from the authenticated access token string.
    JA: 認証に使用されたJWTアクセストークン文字列からjti識別子を抽出する。
    """
    try:
        return decode_access_token(token).get("jti", "")
    except Exception:  # noqa: BLE001
        return ""


@router.get("/sessions", response_model=list[SessionOut])
async def list_my_sessions(
    *,
    token: OauthToken,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: List all active user sessions belonging to the authenticated user.
    JA: ログイン中ユーザー自身のアクティブセッション一覧を取得する。
    """
    current_jti = _current_jti(token)
    sessions = await session_registry.list_active_sessions(db, current_user)
    return [
        SessionOut(
            **_session_base(s),
            current=(s.jti == current_jti),
        )
        for s in sessions
    ]


# ────────────────────────────────────────────────────────────
# EN: Administrator endpoints for monitoring and revoking active sessions across all users.
# JA: 全ユーザーのアクティブセッション一覧参照・強制失効を提供する管理者向け API 群。
# ────────────────────────────────────────────────────────────
def _session_base(s) -> dict:
    """
    EN: Convert a UserSession ORM record into a response dictionary.
    JA: UserSession ORMレコードをレスポンス用辞書データへ変換する。
    """
    return {
        "jti": s.jti,
        "ip_address": s.ip_address or "",
        "user_agent": s.user_agent or "",
        "device_info": getattr(s, "device_info", "") or "",
        "os_info": getattr(s, "os_info", "") or "",
        "browser_info": getattr(s, "browser_info", "") or "",
        "geo_region": getattr(s, "geo_region", "") or "",
        "created_at": s.created_at,
        "last_seen_at": s.last_seen_at,
        "expires_at": s.expires_at,
    }


@router.get("/sessions/all", response_model=list[AdminSessionOut])
async def list_all_sessions(
    *,
    user_id: Optional[str] = None,
    token: OauthToken,
    db: DbSession,
    _admin=Depends(require_admin),  # noqa: B008
):
    """
    EN: List all active sessions across all users with user metadata (admin only).
    JA: 全ユーザーのアクティブセッション一覧をユーザー情報付きで取得する (管理者専用)。
    """
    current_jti = _current_jti(token)
    rows = await session_registry.list_all_active_sessions(db, user_id)
    return [
        AdminSessionOut(
            **_session_base(s),
            user_id=s.user_id,
            username=uname,
            display_name=dname,
            current=(s.jti == current_jti),
        )
        for s, uname, dname in rows
    ]


@router.delete("/sessions/all/{user_id}/{jti}")
async def admin_revoke_user_session(
    *,
    user_id: str,
    jti: str,
    request: Request,
    token: OauthToken,
    db: DbSession,
    current_user: AdminUser,
):
    """
    EN: Administratively revoke any active session by its jti identifier, blocking self-revocation of active token.
    JA: 管理者が指定アクティブセッションを jti 識別子で失効させる（現在使用中の自身のトークン自体は失効不可）。
    """
    if user_id == getattr(current_user, "id", None) and jti == _current_jti(token):
        raise _err(400, "sessions.cannot_revoke_current")
    ok = await session_registry.admin_revoke_session(db, user_id, jti)
    if not ok:
        raise _err(404, "sessions.error_not_found")
    audit_service.record(
        db,
        audit_service.AuditAction.SESSION_ADMIN_REVOKE,
        actor=current_user,
        target=user_id,
        detail={"jti": jti[:8] + "…"},
        request=request,
    )
    await db.commit()
    return {"message": "i18n:sessions.revoked"}


@router.delete("/sessions/{jti}")
async def revoke_my_session(
    *,
    jti: str,
    request: Request,
    token: OauthToken,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Revoke a specific user session belonging to the authenticated user.
    JA: ログイン中ユーザー自身の特定セッションを失効させる (他端末ログアウト)。
    """
    if jti == _current_jti(token):
        raise _err(400, "sessions.cannot_revoke_current")
    ok = await session_registry.revoke_session(db, current_user, jti)
    if not ok:
        raise _err(404, "sessions.error_not_found")
    audit_service.record(
        db,
        audit_service.AuditAction.SESSION_REVOKE,
        actor=current_user,
        target=current_user.username,
        detail={"jti": jti[:8] + "…"},
        request=request,
    )
    await db.commit()
    return {"message": "i18n:sessions.revoked"}


@router.post("/sessions/revoke-others")
async def revoke_other_sessions(
    *,
    request: Request,
    token: OauthToken,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Revoke all other active sessions for the current user except the active one.
    JA: 現在アクセス中のセッションを除くすべての他端末アクティブセッションを一括失効させる。
    """
    count = await session_registry.revoke_other_sessions(db, current_user, _current_jti(token))
    audit_service.record(
        db,
        audit_service.AuditAction.SESSION_REVOKE_OTHERS,
        actor=current_user,
        target=current_user.username,
        detail={"revoked": count},
        request=request,
    )
    await db.commit()
    return {"message": "i18n:sessions.revoked_others", "revoked": count}


@router.post("/sessions/revoke-all")
async def admin_revoke_all_active_sessions(
    *,
    request: Request,
    token: OauthToken,
    current_user: AdminUser,
    _reauth: ReauthDep,
    db: DbSession,
):
    """
    EN: Administratively revoke all active sessions across all users except the caller's active token.
    JA: ステップアップ再認証を伴い、実行者自身の現在セッションを除く全ユーザーの全アクティブセッションを一括失効させる。
    """
    current_jti = _current_jti(token)
    count = await session_registry.admin_revoke_all_sessions(db, except_jti=current_jti)
    audit_service.record(
        db,
        audit_service.AuditAction.SESSION_INVALIDATE_ALL,
        actor=current_user,
        target="all_sessions",
        detail={"revoked": count},
        request=request,
    )
    await db.commit()
    return {"message": "i18n:sessions.revoked_all", "revoked": count}
