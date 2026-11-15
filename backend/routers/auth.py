"""
EN: Authentication router for login, multi-factor authentication (MFA/TOTP), session issuance, and logout.
JA: ログイン、多要素認証 (MFA/TOTP)、セッション発行、およびログアウトを処理する認証ルーター。
"""

from datetime import datetime, timezone
from typing import Optional

from core.dependencies import CurrentUser, DbSession, OptionalOauthToken

# EN: Rate limiting for authentication endpoints using shared Limiter instance.
# JA: 共有Limiterインスタンスを用いた認証エンドポイントのレート制限。
from core.rate_limiter import limiter
from core.security import (
    create_access_token,
    decode_access_token,
    verify_password,
)
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from models import User
from schemas import (
    MfaBootstrapRequest,
    MfaDismissRequest,
    MfaVerifyRequest,
    RoleBrief,
    TokenResponse,
)
from services import audit_service, mfa_service, session_registry
from services import permission_service as perms
from services import security_notification_service as secnotify
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

# ログイン失敗ロック: 同一ユーザー名でこの回数連続失敗したら一時ロック
_LOGIN_FAIL_THRESHOLD = 5
# EN: Memory-bounded tracking of login failures to prevent unbounded map growth (TTL and entry limits).
# JA: 無制限なメモリ肥大化を防ぐためのログイン失敗履歴追跡設定 (TTLおよび最大エントリ数)。
_LOGIN_FAIL_TTL_SECONDS = 1800  # 30 minutes TTL
_LOGIN_FAIL_MAX_ENTRIES = 1000  # Max tracked usernames
# EN: Failure counter mapping: username -> (failure_count, first_failure_timestamp).
# JA: 失敗カウンタマップ: username -> (連続失敗回数, 初回失敗タイムスタンプ)。
_login_failures: dict[str, tuple[int, float]] = {}


def _prune_login_failures() -> None:
    """
    EN: Evict expired login failure entries and enforce maximum entry capacity using oldest-first eviction.
    JA: 期限切れのログイン失敗エントリを除去し、最古エントリから削除して上限件数を強制する。
    """
    now = datetime.now(timezone.utc).timestamp()
    expired = [k for k, (_, ts) in _login_failures.items() if now - ts > _LOGIN_FAIL_TTL_SECONDS]
    for k in expired:
        _login_failures.pop(k, None)
    overflow = len(_login_failures) - _LOGIN_FAIL_MAX_ENTRIES
    if overflow > 0:
        oldest = sorted(_login_failures.items(), key=lambda kv: kv[1][1])[:overflow]
        for k, _ in oldest:
            _login_failures.pop(k, None)


def _login_fail_count(username: str) -> int:
    """
    EN: Return consecutive login failure count within active TTL window for a username.
    JA: 指定ユーザー名の有効TTLウィンドウ内における連続ログイン失敗回数を返す。
    """
    entry = _login_failures.get(username)
    if not entry:
        return 0
    count, ts = entry
    if datetime.now(timezone.utc).timestamp() - ts > _LOGIN_FAIL_TTL_SECONDS:
        _login_failures.pop(username, None)
        return 0
    return count


def _record_login_failure(username: str) -> int:
    """
    EN: Record a failed login attempt and return updated failure count within the TTL window.
    JA: ログイン失敗を記録し、有効TTL内における最新の連続失敗回数を返す。
    """
    _prune_login_failures()
    now = datetime.now(timezone.utc).timestamp()
    entry = _login_failures.get(username)
    if entry and now - entry[1] <= _LOGIN_FAIL_TTL_SECONDS:
        count = entry[0] + 1
        _login_failures[username] = (count, entry[1])
    else:
        count = 1
        _login_failures[username] = (1, now)
    return count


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
    recovery_codes: Optional[list[str]] = None,
) -> TokenResponse:
    """
    EN: Common post-authentication workflow: issue JWT, register session, and write audit log.
    JA: 認証完了後の共通処理: JWT発行、セッション登録、および監査ログ記録。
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
    return TokenResponse(access_token=token, recovery_codes=recovery_codes)


def _resolve_mfa_pending_user(token: str) -> str:
    """
    EN: Validate a scope=mfa_pending token and return username, raising 401 if invalid.
    JA: scope=mfa_pending トークンを検証してユーザー名を返す。無効な場合は401例外を発生させる。
    """
    try:
        claims = decode_access_token(token)
    except Exception:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_credentials",
        ) from None
    if claims.get("scope") != mfa_service.MFA_PENDING_SCOPE or not claims.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_credentials",
        ) from None
    return claims["sub"]


@router.post("/login")
@limiter.limit("10/minute")  # EN: Rate limit to deter brute-force attacks / JA: ブルートフォース攻撃の抑止
async def login(
    *,
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),  # noqa: B008
    db: DbSession,
):
    """
    EN: Authenticate user credentials, dispatch MFA challenges if required, or issue session tokens.
    JA: ユーザー認証情報を検証し、必要に応じてMFAチャレンジを返し、またはアクセストークンを発行する。
    """
    username = form.username
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()

    if user and not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="i18n:auth.account_disabled",
        )

    # EN: Temporary account lock on repeated failures / JA: 連続失敗による一時ロック
    if _login_fail_count(username) >= _LOGIN_FAIL_THRESHOLD:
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

    if not user or not verify_password(form.password, user.hashed_password):
        audit_service.record(
            db,
            audit_service.AuditAction.LOGIN_FAILED,
            actor=None,
            target=username,
            request=request,
        )
        await db.commit()
        if _record_login_failure(username) >= _LOGIN_FAIL_THRESHOLD:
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
    _login_failures.pop(username, None)

    # EN: MFA challenge evaluation follows per-user policy (mfa_policy: required / optional / disabled).
    # JA: MFA判定はユーザー単位の運用ポリシー (mfa_policy: 必須 / 任意 / 不要) に従って評価される。
    if user.mfa_enabled:
        return {
            "mfa_required": True,
            "mfa_token": mfa_service.create_mfa_pending_token(user.username),
        }
    mfa_policy = getattr(user, "mfa_policy", "") or "optional"
    # EN: Complete login directly when optional MFA setup prompt has been dismissed (re-enabling remains available in security settings).
    # JA: MFA設定案内を次回から表示しない設定にしている場合は、そのままログインを完了する (セキュリティ設定から再度設定可能)。
    dismissed = bool(getattr(user, "mfa_setup_dismissed", False))
    if mfa_policy == "required":
        return {
            "mfa_setup_required": True,
            "mfa_token": mfa_service.create_mfa_pending_token(user.username),
            "mfa_policy": mfa_policy,
            "mfa_setup_dismissed": dismissed,
        }
    if mfa_policy == "optional":
        if dismissed:
            return await _issue_session(db, user, request)
        return {
            "mfa_setup_suggested": True,
            "mfa_token": mfa_service.create_mfa_pending_token(user.username),
            "mfa_policy": mfa_policy,
            "mfa_setup_dismissed": dismissed,
        }

    return await _issue_session(db, user, request)


@router.post("/mfa/bootstrap")
async def mfa_bootstrap(
    *,
    payload: MfaBootstrapRequest,
    db: DbSession,
):
    """
    EN: Initiate first-time MFA enrollment during login, generating a new TOTP secret and provisioning URI.
    JA: ログイン途中にMFA初回セットアップを開始し、新規TOTPシークレットとプロビジョニングURIを発行する。
    """
    username = _resolve_mfa_pending_user(payload.token)
    user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.invalid_credentials")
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
async def mfa_skip(
    *,
    payload: MfaBootstrapRequest,
    request: Request,
    db: DbSession,
):
    """
    EN: Allow users with optional MFA policy to skip setup and complete login.
    JA: 運用区分が任意のユーザーがMFA初回セットアップをスキップしてログインを完了する。
    """
    username = _resolve_mfa_pending_user(payload.token)
    user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.invalid_credentials")
    policy = getattr(user, "mfa_policy", "") or "optional"
    if user.mfa_enabled or policy != "optional":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="i18n:mfa.skip_not_allowed")
    return await _issue_session(db, user, request)


@router.post("/mfa/dismiss")
async def mfa_dismiss(
    *,
    payload: MfaDismissRequest,
    db: DbSession,
):
    """
    EN: Mark the login MFA setup prompt as dismissed for the authenticated user.
    JA: 認証中ユーザーに対してログイン時のMFA設定案内を非表示に設定する。
    """
    username = _resolve_mfa_pending_user(payload.token)
    user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.invalid_credentials")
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
    db: DbSession,
):
    """
    EN: Validate second-stage TOTP authentication code and issue final access session token.
    JA: 第2段階のTOTP認証コードを検証し、最終的なアクセストークンを発行する。
    """
    username = _resolve_mfa_pending_user(payload.token)
    user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if user is None or not user.is_active or not user.mfa_secret:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.invalid_credentials")

    used_recovery_remaining: Optional[int] = None
    if not mfa_service.verify_totp(user.mfa_secret, payload.code):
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
                target=username,
                request=request,
            )
            await db.commit()
            # EN: Notify administrators of repeated MFA failures as high-risk event
            # JA: MFA検証失敗を高危険イベントとして管理者へ通知
            await secnotify.notify_high_risk_operation(
                actor=username,
                action="auth.login.mfa_failed",
                target=username,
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
    token_res = await _issue_session(db, user, request, recovery_codes=bootstrap_codes)
    if used_recovery_remaining is not None:
        await secnotify.notify_mfa_recovery_used(user.id, remaining=used_recovery_remaining, channel="web")
    return token_res


@router.get("/me")
async def me(
    *,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Retrieve details, assigned roles, effective permissions, and server scopes for the current user.
    JA: 現在ログイン中のユーザー詳細、付与ロール、実効権限、およびサーバースコープを取得する。
    """
    roles = await perms.user_roles(db, current_user)
    perm_keys = await perms.user_permissions(db, current_user)
    # サーバースコープ評価結果 (None=全サーバー許可)。
    scope_allowed = await perms.allowed_server_ids(db, current_user)
    # サーバー依存権限をフロントでサーバー単位評価するため、
    # 有効な個別権限 (allow / deny / server_id) を同梱する。
    grant_list = await perms.list_active_grants(db, current_user)
    # グループ由来の個別権限も同梱する (ユーザー個別より優先度は低い)。
    group_grant_list = await perms.list_active_group_grants(db, current_user)
    # EN: Detect whether default admin password is still active to advise immediate rotation.
    # JA: 初期管理者パスワードがそのまま使用されているかを判定し、早期変更警告の対象とする。
    default_password_active = False
    if current_user.username == "admin":
        from core.security import verify_password

        default_password_active = verify_password("admin", current_user.hashed_password)

    return {
        "id": current_user.id,
        "username": current_user.username,
        "display_name": current_user.display_name,
        "role": current_user.role,
        "is_active": current_user.is_active,
        "status": "active" if current_user.is_active else "disabled",
        "permission_level": current_user.permission_level,
        "language_preference": current_user.language_preference or "",
        "default_password_active": default_password_active,
        # EN: User MFA status and requirement flag / JA: ユーザーのMFA状態および必須フラグ
        "mfa_enabled": bool(getattr(current_user, "mfa_enabled", False)),
        "mfa_required": (
            (getattr(current_user, "mfa_policy", "") or "optional") == "required"
            and not getattr(current_user, "mfa_enabled", False)
        ),
        "mfa_policy": getattr(current_user, "mfa_policy", "") or "optional",
        # EN: State of login MFA prompt dismissal preference / JA: ログイン時MFA案内の非表示設定の現在値
        "mfa_setup_dismissed": bool(getattr(current_user, "mfa_setup_dismissed", False)),
        "mfa_recovery_codes_remaining": mfa_service.count_remaining_recovery_codes(
            getattr(current_user, "mfa_recovery_codes_json", "[]") or "[]"
        ),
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
    token: OptionalOauthToken,
    current_user: CurrentUser,
    db: DbSession,
):
    """
    EN: Invalidate active user session and record logout event in audit logs.
    JA: 現在のユーザーセッションを無効化し、監査ログにログアウトイベントを記録する。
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
    # EN: Return localized logout success message / JA: 国際化キーによるログアウト成功メッセージを返却
    return {"message": "i18n:auth.logged_out"}
