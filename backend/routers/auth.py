# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Authentication router for login, multi-factor authentication (MFA/TOTP), session issuance, and logout.
JA: ログイン、多要素認証 (MFA/TOTP)、セッション発行、およびログアウトを処理する認証ルーター。
"""

import time
from datetime import datetime, timezone
from typing import Optional

from core.csrf import ACCESS_COOKIE_NAME, clear_auth_cookies, ensure_csrf_cookie, set_auth_cookies
from core.dependencies import CurrentUser, DbSession, OptionalOauthToken

# EN: Rate limiting for authentication endpoints using shared Limiter instance.
# JA: 共有Limiterインスタンスを用いた認証エンドポイントのレート制限。
from core.rate_limiter import limiter
from core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from database import remove_admin_recovery_password_file
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from models import User, UserPasskey
from schemas import (
    MfaBootstrapRequest,
    MfaDismissRequest,
    MfaVerifyRequest,
    RoleBrief,
    TokenResponse,
)
from services import audit_service, mfa_service, session_registry, session_service
from services import permission_service as perms
from services import security_notification_service as secnotify
from services.login_lockout_service import (
    LOGIN_FAIL_THRESHOLD as _LOGIN_FAIL_THRESHOLD,
)
from services.login_lockout_service import (
    clear_login_failures_db as _clear_login_failures_db,
)
from services.login_lockout_service import (
    is_login_locked as _is_login_locked,
)
from services.login_lockout_service import (
    record_login_failure_db as _record_login_failure_db,
)
from services.ui_preferences_service import load_ui_preferences
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

# EN: Precomputed Argon2id dummy hash ensuring constant-time verification for nonexistent/disabled accounts.
# JA: 存在しない/無効アカウントに対しても一定時間のパスワード照合を実行するためのダミー Argon2id ハッシュ。
_DUMMY_PASSWORD_HASH = hash_password("sectortail-dummy-timing-guard-v1")

# EN: Bounded in-memory cache of consumed mfa_pending token JTIs preventing replay until token expiry.
# JA: mfa_pending トークンの再使用（リプレイ）を失効時刻まで防止する上限付き消費済み JTI キャッシュ。
_CONSUMED_MFA_PENDING: dict[str, float] = {}
_CONSUMED_MFA_MAX_ENTRIES = 5000


def _prune_consumed_mfa_pending(now_ts: float | None = None) -> None:
    """
    EN: Evict expired consumed MFA pending JTIs and cap cache cardinality.
    JA: 有効期限切れの消費済み MFA ペンディング JTI を削除しキャッシュ件数を上限内に保つ。
    """
    ts = now_ts if now_ts is not None else time.time()
    expired = [k for k, exp in _CONSUMED_MFA_PENDING.items() if exp <= ts]
    for k in expired:
        _CONSUMED_MFA_PENDING.pop(k, None)
    overflow = len(_CONSUMED_MFA_PENDING) - _CONSUMED_MFA_MAX_ENTRIES
    if overflow > 0:
        for k in sorted(_CONSUMED_MFA_PENDING, key=lambda item: _CONSUMED_MFA_PENDING[item])[:overflow]:
            _CONSUMED_MFA_PENDING.pop(k, None)


def _mark_mfa_pending_consumed(claims: dict) -> None:
    """
    EN: Record a consumed mfa_pending JTI until its JWT expiration timestamp.
    JA: 使用済みとなった mfa_pending トークンの JTI を有効期限まで記録する。
    """
    jti = str(claims.get("jti") or "")
    if not jti:
        return
    now_ts = time.time()
    _prune_consumed_mfa_pending(now_ts)
    exp = float(claims.get("exp") or (now_ts + 300))
    _CONSUMED_MFA_PENDING[jti] = exp


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def _user_agent(request: Request) -> str:
    try:
        return request.headers.get("user-agent", "")[:256]
    except Exception:  # noqa: BLE001
        return ""


async def _issue_session(
    db: AsyncSession,
    user: User,
    request: Request,
    response: Response,
    recovery_codes: Optional[list[str]] = None,
) -> TokenResponse:
    """
    EN: Common post-authentication workflow: issue JWT, set HttpOnly cookies, register session, and audit.
    JA: 認証完了後の共通処理: JWT 発行、HttpOnly/CSRF Cookie 設定、セッション登録、および監査ログ記録。
    """
    token = create_access_token({"sub": user.username})
    try:
        claims = decode_access_token(token)
        jti = claims.get("jti", "")
    except Exception:  # noqa: BLE001
        jti = ""
    if jti:
        await session_registry.register_session(
            db,
            user,
            jti,
            ip_address=_client_ip(request),
            user_agent=_user_agent(request),
        )
    await db.execute(update(User).where(User.id == user.id).values(last_login=datetime.now(timezone.utc)))
    audit_service.record(
        db,
        audit_service.AuditAction.LOGIN_SUCCESS,
        actor=user,
        target=user.username,
        request=request,
    )
    await db.commit()
    set_auth_cookies(response, request, token)
    return TokenResponse(access_token=token, recovery_codes=recovery_codes)


async def _resolve_mfa_pending_user(db: AsyncSession, token: str) -> tuple[User, dict]:
    """
    EN: Validate a scope=mfa_pending token, check session revocation and JTI replay, and load the active user.
    JA: scope=mfa_pending トークンを検証し、失効状態・JTI 再利用・有効ユーザーを確認して (User, claims) を返す。
    """
    try:
        claims = decode_access_token(token)
    except Exception:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_credentials",
        ) from None
    username = claims.get("sub")
    if claims.get("scope") != mfa_service.MFA_PENDING_SCOPE or not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_credentials",
        ) from None

    _prune_consumed_mfa_pending()
    jti = str(claims.get("jti") or "")
    if jti and jti in _CONSUMED_MFA_PENDING:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_credentials",
        ) from None

    user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if user is None or not user.is_active or session_service.is_token_revoked(claims, user):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_credentials",
        ) from None
    rec_exp = getattr(user, "recovery_password_expires_at", None)
    if rec_exp is not None:
        exp_utc = rec_exp.replace(tzinfo=timezone.utc) if rec_exp.tzinfo is None else rec_exp.astimezone(timezone.utc)
        if exp_utc <= datetime.now(timezone.utc):
            remove_admin_recovery_password_file()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="i18n:auth.recovery_password_expired",
            ) from None
    return user, claims


@router.post("/login")
@limiter.limit("10/minute")  # EN: Rate limit to deter brute-force attacks / JA: ブルートフォース攻撃の抑止
async def login(
    *,
    request: Request,
    response: Response,
    form: OAuth2PasswordRequestForm = Depends(),  # noqa: B008
    db: DbSession,
):
    """
    EN: Authenticate user credentials, dispatch MFA challenges if required, or issue session tokens.
    JA: ユーザー認証情報を検証し、必要に応じてMFAチャレンジを返し、またはアクセストークンを発行する。
    """
    username = form.username
    client_ip = _client_ip(request)

    # EN: Per-(username, ip) DB lockout check runs before credential verification.
    # JA: パスワード照合前に (username, ip_address) 単位の永続ロック状態を確認する。
    if await _is_login_locked(db, username, client_ip):
        audit_service.record(
            db,
            "auth.login.locked",
            actor=None,
            target=username,
            request=request,
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="i18n:auth.login_locked",
        )

    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()

    # EN: Always execute Argon2 verification and return uniform 401 so missing/disabled accounts are indistinguishable.
    # JA: 不在・無効アカウントの推測を防ぐため常に Argon2 照合を実行し一律 401 を返却する。
    target_hash = user.hashed_password if user is not None else _DUMMY_PASSWORD_HASH
    password_ok = verify_password(form.password, target_hash)

    if user is None or not password_ok or not user.is_active:
        audit_service.record(
            db,
            audit_service.AuditAction.LOGIN_FAILED,
            actor=None,
            target=username,
            request=request,
        )
        fail_count = await _record_login_failure_db(db, username, client_ip)
        if fail_count >= _LOGIN_FAIL_THRESHOLD:
            # EN: Notify administrators of repeated failures as high-risk security event
            # JA: 連続失敗を高危険セキュリティイベントとして管理者へ通知
            await secnotify.notify_high_risk_operation(
                actor=username,
                action="auth.login.failed",
                target=username,
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_login",
        )
    await _clear_login_failures_db(db, username, client_ip)

    rec_exp = getattr(user, "recovery_password_expires_at", None)
    if rec_exp is not None:
        exp_utc = rec_exp.replace(tzinfo=timezone.utc) if rec_exp.tzinfo is None else rec_exp.astimezone(timezone.utc)
        if exp_utc <= datetime.now(timezone.utc):
            remove_admin_recovery_password_file()
            audit_service.record(
                db,
                audit_service.AuditAction.AUTH_RECOVERY_PASSWORD_EXPIRED,
                actor=None,
                target=user.username,
                request=request,
            )
            await db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="i18n:auth.recovery_password_expired",
            )

    # EN: MFA challenge evaluation follows per-user policy and enrolled passkeys.
    # JA: ユーザーごとの MFA 運用区分および登録済みパスキー有無に従って認証段階を評価する。
    passkey_count = int(
        (await db.execute(select(func.count(UserPasskey.id)).where(UserPasskey.user_id == user.id))).scalar_one()
        or 0
    )
    if user.mfa_enabled:
        await db.commit()
        return {
            "mfa_required": True,
            "mfa_token": mfa_service.create_mfa_pending_token(user.username),
            "has_totp": True,
            "has_passkeys": passkey_count > 0,
        }
    mfa_policy = getattr(user, "mfa_policy", "") or "optional"
    # EN: Complete login directly when optional MFA setup prompt has been dismissed (re-enabling remains available in security settings).
    # JA: MFA設定案内を次回から表示しない設定にしている場合は、そのままログインを完了する (セキュリティ設定から再度設定可能)。
    dismissed = bool(getattr(user, "mfa_setup_dismissed", False))
    if mfa_policy == "required":
        if passkey_count > 0:
            await db.commit()
            return {
                "mfa_required": True,
                "mfa_token": mfa_service.create_mfa_pending_token(user.username),
                "has_totp": False,
                "has_passkeys": True,
            }
        await db.commit()
        return {
            "mfa_setup_required": True,
            "mfa_token": mfa_service.create_mfa_pending_token(user.username),
            "mfa_policy": mfa_policy,
            "mfa_setup_dismissed": dismissed,
        }
    if mfa_policy == "optional" and passkey_count == 0:
        # EN: Defer optional MFA enrollment prompt when mandatory password rotation is pending so the user reaches /security first.
        # JA: パスワード強制変更待ちのユーザーは初回パスワード変更（/security）を優先するため、任意のMFA案内をスキップしてセッションを発行する。
        if dismissed or bool(getattr(user, "must_change_password", False)):
            return await _issue_session(db, user, request, response)
        await db.commit()
        return {
            "mfa_setup_suggested": True,
            "mfa_token": mfa_service.create_mfa_pending_token(user.username),
            "mfa_policy": mfa_policy,
            "mfa_setup_dismissed": dismissed,
        }

    return await _issue_session(db, user, request, response)


@router.post("/mfa/bootstrap")
@limiter.limit("10/minute")
async def mfa_bootstrap(
    *,
    payload: MfaBootstrapRequest,
    request: Request,
    db: DbSession,
):
    """
    EN: Initiate first-time MFA enrollment during login, generating a new TOTP secret and provisioning URI.
    JA: ログイン途中にMFA初回セットアップを開始し、新規TOTPシークレットとプロビジョニングURIを発行する。
    """
    user, _claims = await _resolve_mfa_pending_user(db, payload.token)
    if getattr(user, "mfa_enabled", False):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="i18n:mfa.already_enabled")

    secret = mfa_service.generate_totp_secret()
    user.mfa_secret = mfa_service.encrypt_secret(secret)
    await db.commit()
    return {
        "secret": secret,
        "uri": mfa_service.provisioning_uri(secret, user.username),
    }


@router.post("/mfa/skip", response_model=TokenResponse)
@limiter.limit("10/minute")
async def mfa_skip(
    *,
    payload: MfaBootstrapRequest,
    request: Request,
    response: Response,
    db: DbSession,
):
    """
    EN: Allow users with optional MFA policy to skip setup and complete login.
    JA: 運用区分が任意のユーザーがMFA初回セットアップをスキップしてログインを完了する。
    """
    user, claims = await _resolve_mfa_pending_user(db, payload.token)
    policy = getattr(user, "mfa_policy", "") or "optional"
    if user.mfa_enabled or policy != "optional":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="i18n:mfa.skip_not_allowed")
    # EN: Clear any unconfirmed TOTP secret provisioned during login bootstrap when enrollment is skipped.
    # JA: MFA 設定をスキップする際、ブートストラップ時に仮生成された未確定の TOTP シークレットをクリアする。
    if not user.mfa_enabled:
        user.mfa_secret = ""
    _mark_mfa_pending_consumed(claims)
    return await _issue_session(db, user, request, response)


@router.post("/mfa/dismiss")
@limiter.limit("10/minute")
async def mfa_dismiss(
    *,
    payload: MfaDismissRequest,
    request: Request,
    db: DbSession,
):
    """
    EN: Mark the login MFA setup prompt as dismissed for the authenticated user.
    JA: 認証中ユーザーに対してログイン時のMFA設定案内を非表示に設定する。
    """
    user, _claims = await _resolve_mfa_pending_user(db, payload.token)
    policy = getattr(user, "mfa_policy", "") or "optional"
    if getattr(user, "mfa_enabled", False) or policy != "optional":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="i18n:mfa.skip_not_allowed")
    user.mfa_setup_dismissed = True
    await db.commit()
    return {"message": "i18n:mfa.setup_dismissed"}


@router.post("/mfa/verify", response_model=TokenResponse)
@limiter.limit("10/minute")  # EN: Rate limit to deter brute-force TOTP attempts / JA: MFAコード総当たりの抑止
async def mfa_verify(
    *,
    payload: MfaVerifyRequest,
    request: Request,
    response: Response,
    db: DbSession,
):
    """
    EN: Validate second-stage TOTP authentication code and issue final access session token.
    JA: 第2段階のTOTP認証コードを検証し、最終的なアクセストークンを発行する。
    """
    user, claims = await _resolve_mfa_pending_user(db, payload.token)
    if not user.mfa_secret:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.invalid_credentials")

    used_recovery_remaining: Optional[int] = None
    ok_totp, matched_step = mfa_service.verify_totp_with_step(
        user.mfa_secret,
        payload.code,
        getattr(user, "mfa_last_used_step", None),
    )
    if ok_totp:
        if matched_step is not None:
            user.mfa_last_used_step = matched_step
    else:
        # EN: When MFA is already active, fall back to verifying and consuming a one-time recovery code.
        # JA: MFA が既に有効なユーザーに対しては使い捨てリカバリコードによる代替検証と消費を試行する。
        consumed = False
        new_json = getattr(user, "mfa_recovery_codes_json", "[]") or "[]"
        if user.mfa_enabled:
            consumed, new_json = mfa_service.verify_and_consume_recovery_code(new_json, payload.code)
        if not consumed:
            audit_service.record(
                db,
                audit_service.AuditAction.LOGIN_MFA_FAILED,
                actor=None,
                target=user.username,
                request=request,
            )
            await db.commit()
            # EN: Notify administrators of repeated MFA failures as high-risk event
            # JA: MFA検証失敗を高危険イベントとして管理者へ通知
            await secnotify.notify_high_risk_operation(
                actor=user.username,
                action="auth.login.mfa_failed",
                target=user.username,
            )
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="i18n:mfa.invalid_code")
        user.mfa_recovery_codes_json = new_json
        used_recovery_remaining = mfa_service.count_remaining_recovery_codes(new_json)
        audit_service.record(
            db,
            audit_service.AuditAction.MFA_RECOVERY_USED,
            actor=user,
            target=user.username,
            request=request,
            detail={"remaining": used_recovery_remaining, "channel": "web"},
        )

    bootstrap_codes: Optional[list[str]] = None
    if not user.mfa_enabled:
        user.mfa_enabled = True
        bootstrap_codes = mfa_service.generate_recovery_codes()
        user.mfa_recovery_codes_json = mfa_service.hash_recovery_codes(bootstrap_codes)
        audit_service.record(
            db,
            audit_service.AuditAction.MFA_ENABLE,
            actor=user,
            target=user.username,
            request=request,
        )
    _mark_mfa_pending_consumed(claims)
    token_res = await _issue_session(db, user, request, response, recovery_codes=bootstrap_codes)
    if used_recovery_remaining is not None:
        await secnotify.notify_mfa_recovery_used(user.id, remaining=used_recovery_remaining, channel="web")
    return token_res


@router.get("/me")
async def me(
    *,
    request: Request,
    response: Response,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Retrieve details, assigned roles, effective permissions, and server scopes for the current user.
    JA: 現在ログイン中のユーザー詳細、付与ロール、実効権限、およびサーバースコープを取得する。
    """
    if ACCESS_COOKIE_NAME in request.cookies:
        ensure_csrf_cookie(response, request)
    roles = await perms.user_roles(db, current_user)
    perm_keys = await perms.user_permissions(db, current_user)
    # サーバースコープ評価結果 (None=全サーバー許可)。
    scope_allowed = await perms.allowed_server_ids(db, current_user)
    # サーバー依存権限をフロントでサーバー単位評価するため、
    # 有効な個別権限 (allow / deny / server_id) を同梱する。
    grant_list = await perms.list_active_grants(db, current_user)
    # グループ由来の個別権限も同梱する (ユーザー個別より優先度は低い)。
    group_grant_list = await perms.list_active_group_grants(db, current_user)
    # EN: Detect mandatory password rotation flag or legacy default admin credentials.
    # JA: パスワード強制変更フラグまたは従来の既定パスワード残存を判定する。
    must_change_password = bool(getattr(current_user, "must_change_password", False))
    default_password_active = must_change_password
    if not default_password_active and current_user.username == "admin":
        default_password_active = verify_password("admin", current_user.hashed_password)

    passkey_count = int(
        (await db.execute(select(func.count(UserPasskey.id)).where(UserPasskey.user_id == current_user.id))).scalar_one()
        or 0
    )

    return {
        "id": current_user.id,
        "username": current_user.username,
        "display_name": current_user.display_name,
        "role": current_user.role,
        "is_active": current_user.is_active,
        "status": "active" if current_user.is_active else "disabled",
        "permission_level": current_user.permission_level,
        "language_preference": current_user.language_preference or "",
        "ui_preferences": load_ui_preferences(current_user.ui_preferences_json).model_dump(mode="json"),
        "must_change_password": must_change_password,
        "default_password_active": default_password_active,
        # EN: User MFA status, passkey count, and requirement flag / JA: ユーザーのMFA状態・パスキー件数および必須フラグ
        "mfa_enabled": bool(getattr(current_user, "mfa_enabled", False)),
        "mfa_required": (
            (getattr(current_user, "mfa_policy", "") or "optional") == "required"
            and not getattr(current_user, "mfa_enabled", False)
            and passkey_count == 0
        ),
        "mfa_policy": getattr(current_user, "mfa_policy", "") or "optional",
        # EN: State of login MFA prompt dismissal preference / JA: ログイン時MFA案内の非表示設定の現在値
        "mfa_setup_dismissed": bool(getattr(current_user, "mfa_setup_dismissed", False)),
        "mfa_recovery_codes_remaining": mfa_service.count_remaining_recovery_codes(
            getattr(current_user, "mfa_recovery_codes_json", "[]") or "[]"
        ),
        "passkey_count": passkey_count,
        # 割り当てられているロールと合算した permission key の配列。
        # フロントの useAuth() から参照して UI 表示制御に使う。
        "roles": [RoleBrief.model_validate(r).model_dump() for r in roles],
        "permissions": sorted(perm_keys),
        # 有効な個別権限 (allow / deny / server_id)。フロントの
        # hasServerPermission() がサーバー単位で優先順位を評価するために使用する。
        "permission_grants": [
            {
                "permission_key": g["permission_key"],
                "effect": g["effect"],
                "server_id": g["server_id"],
            }
            for g in grant_list
        ],
        # グループ由来の個別権限 (deny はユーザー個別 allow より弱い)
        "group_permission_grants": [
            {
                "group_id": g["group_id"],
                "permission_key": g["permission_key"],
                "effect": g["effect"],
                "server_id": g["server_id"],
            }
            for g in group_grant_list
        ],
        # サーバースコープ評価結果 (null=全サーバー許可)。
        # フロントの UI 表示制御 (表示するサーバーの絞り込み) に使用する。
        # 最終的な強制は必ずバックエンド側で行う。
        "server_scope_allowed": (None if scope_allowed is None else sorted(scope_allowed)),
    }


@router.post("/logout")
async def logout(
    *,
    request: Request,
    response: Response,
    token: OptionalOauthToken,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Invalidate active user session, clear auth cookies, and record logout event in audit logs.
    JA: 現在のユーザーセッションを無効化し、認証 Cookie を削除して監査ログに記録する。
    """
    if token:
        try:
            claims = decode_access_token(token)
            jti = claims.get("jti", "")
            if jti:
                await session_registry.revoke_session(db, current_user, jti)
        except Exception as exc:  # noqa: BLE001
            # EN: Session revocation during logout is best-effort if token lacks usable jti.
            # JA: jti 抽出に失敗した場合でもログアウト監査記録と応答返却は継続する。
            _ = exc
    audit_service.record(
        db,
        audit_service.AuditAction.LOGOUT,
        actor=current_user,
        target=current_user.username,
        request=request,
    )
    await db.commit()
    clear_auth_cookies(response, request)
    # EN: Return localized logout success message / JA: 国際化キーによるログアウト成功メッセージを返却
    return {"message": "i18n:auth.logged_out"}
