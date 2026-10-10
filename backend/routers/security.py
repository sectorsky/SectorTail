"""[今回追加] セキュリティ router — MFA / 再認証 / セッション管理。

  GET  /api/security/mfa/status       自分の MFA 状態
  POST /api/security/mfa/setup        自分の MFA セットアップ開始 (シークレット発行)
  POST /api/security/mfa/confirm      自分の MFA 有効化確定 (TOTP コード検証)
  POST /api/security/mfa/disable      自分の MFA 無効化 (パスワード本人確認)
  POST /api/security/reauth           高危険操作前の再認証 (短期トークン発行)
  GET  /api/security/sessions         自分のアクティブセッション一覧
  DELETE /api/security/sessions/{jti} 指定セッションの失効
  POST /api/security/sessions/revoke-others  現在のセッション以外を一括失効

設計上の注意:
  - 現在セッションの特定: 認証に使われた JWT の jti をトークン文字列から
    直接デコードして得る (Bearer 文字列を oauth2_scheme で受け取る)。
  - 全てのユーザー向けメッセージは i18n キー形式 ("i18n:<key>") で返す。
  - 認証情報 (パスワード / TOTP コード / シークレット) はログに出さない。
    監査ログへの記録は services/audit_service.py 経由で行う。
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from typing import Optional

from core.security import (
    decode_access_token,
    get_current_user,
    oauth2_scheme,
    require_admin,
    verify_password,
)
from database import get_db
from models import User
from schemas import (
    AdminSessionOut,
    MfaConfirmRequest,
    MfaDisableRequest,
    MfaSetupDismissedRequest,
    MfaStatusOut,
    ReauthRequest,
    ReauthResponse,
    SessionOut,
)
from services import audit_service
from services import mfa_service
from services import session_registry
from services import user_service as us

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
    current_user=Depends(get_current_user),
):
    """自分の MFA 状態。required=True は「運用区分が必須かつ未設定」。

    [今回改修] 管理者の初回必須登録は廃止し、ユーザーごとの運用区分
    (mfa_policy: required / optional / disabled) に基づいて判定する。
    """
    policy = getattr(current_user, "mfa_policy", "") or "optional"
    enabled = bool(getattr(current_user, "mfa_enabled", False))
    return MfaStatusOut(
        enabled=enabled,
        required=policy == "required" and not enabled,
        policy=policy,
        # [今回追加] ログイン時の MFA 案内を表示しない選択の現在値
        # (セキュリティ設定画面のチェックボックス表示用)。
        setup_dismissed=bool(getattr(current_user, "mfa_setup_dismissed", False)),
    )


@router.put("/mfa/setup-dismissed")
async def mfa_setup_dismissed(
    payload: MfaSetupDismissedRequest,
    request: Request,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """[今回追加] ログイン時の MFA 設定案内の再表示制御 (本人のみ)。

    ・dismissed=True  : ログイン時の MFA 設定案内を次回から表示しない。
    ・dismissed=False : 「次回から表示しない」を解除し、案内を再度表示する。
    セキュリティ設定画面のチェックボックスから呼び出す。
    変更は監査ログに記録する。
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
    return MfaStatusOut(
        enabled=bool(getattr(user, "mfa_enabled", False)),
        required=(
            (getattr(user, "mfa_policy", "") or "optional") == "required" and not getattr(user, "mfa_enabled", False)
        ),
        policy=getattr(user, "mfa_policy", "") or "optional",
        setup_dismissed=bool(user.mfa_setup_dismissed),
    )


@router.post("/mfa/setup")
async def mfa_setup(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """MFA セットアップ開始。シークレット (平文) と otpauth:// URI を返す。

    シークレットは暗号化して保存するが、mfa/confirm でコード検証が通るまで
    mfa_enabled=False のまま (失敗しても再セットアップ可能)。
    既に有効な場合は 400。

    [今回追加] 運用区分「必須」のユーザーがセルフ操作で未設定状態を
    作り直せないよう、必須ユーザーが未設定の間のセルフ再セットアップは
    ログイン時の強制フロー (/api/auth/mfa/bootstrap) のみに限定する (5.1 / 5.2)。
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
async def mfa_confirm(
    payload: MfaConfirmRequest,
    request: Request,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """MFA 有効化の確定。保存済みシークレットで TOTP コードを検証する。

    [今回追加] 運用区分「必須」のユーザーはログイン時の強制フロー
    (/api/auth/mfa/verify) でのみ有効化できる (セルフ迂回の防止、5.1)。
    """
    user = await _get_user(db, current_user)
    if user.mfa_enabled:
        raise _err(400, "mfa.already_enabled")
    if (getattr(user, "mfa_policy", "") or "optional") == "required":
        raise _err(403, "mfa.policy_required_login_flow_only")
    if not user.mfa_secret:
        raise _err(400, "mfa.setup_required")
    if not mfa_service.verify_totp(user.mfa_secret, payload.code):
        raise _err(400, "mfa.invalid_code")
    user.mfa_enabled = True
    audit_service.record(
        db,
        audit_service.AuditAction.MFA_ENABLE,
        actor=user,
        target=user.username,
        request=request,
    )
    await db.commit()
    return {"message": "i18n:mfa.enabled"}


@router.post("/mfa/disable")
async def mfa_disable(
    payload: MfaDisableRequest,
    request: Request,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """MFA 無効化。現在のパスワードによる本人確認を必須とする。

    [今回追加] 運用区分「必須」のユーザーは自分で MFA を無効化できない (5.2)。
    自分の運用区分が「任意」または「不要」の場合のみ有効化 / 無効化が可能。
    """
    user = await _get_user(db, current_user)
    if not user.mfa_enabled:
        raise _err(400, "mfa.not_enabled")
    if (getattr(user, "mfa_policy", "") or "optional") == "required":
        raise _err(403, "mfa.policy_required_cannot_disable")
    if not verify_password(payload.password, user.hashed_password):
        raise _err(400, "users.error_wrong_current_password")
    user.mfa_enabled = False
    user.mfa_secret = ""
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
async def reauth(
    payload: ReauthRequest,
    request: Request,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """高危険操作前の再認証。パスワード (+ MFA 有効時は TOTP) を検証し、
    短期の再認証トークン (scope=reauth) を発行する。

    発行されたトークンは X-Reauth-Token ヘッダで提示する。
    成功 / 失敗とも監査ログに記録する (認証情報は記録しない)。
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
        # [今回追加] 再認証失敗は高危険イベントとして管理者へ通知
        from services import security_notification_service as secnotify

        await secnotify.notify_high_risk_operation(
            actor=user.username,
            action="auth.reauth.failed",
            target=user.username,
        )
        raise _err(401, "auth.invalid_password")
    if user.mfa_enabled:
        if not payload.totp_code or not mfa_service.verify_totp(user.mfa_secret, payload.totp_code):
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
    token, expires_in = mfa_service.create_reauth_token(user.username)
    audit_service.record(
        db,
        audit_service.AuditAction.REAUTH_SUCCESS,
        actor=user,
        target=user.username,
        request=request,
    )
    await db.commit()
    return ReauthResponse(reauth_token=token, expires_in=expires_in)


# ────────────────────────────────────────────────────────────
# セッション管理 (自分の端末)
# ────────────────────────────────────────────────────────────
def _current_jti(token: str) -> str:
    """認証に使われた JWT から jti を取り出す (失敗時は空文字)。"""
    try:
        return decode_access_token(token).get("jti", "")
    except Exception:  # noqa: BLE001
        return ""


@router.get("/sessions", response_model=list[SessionOut])
async def list_my_sessions(
    token: str = Depends(oauth2_scheme),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """[今回追加] 自分のアクティブセッション一覧 (新しい順)。"""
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
# [今回追加] 管理者向け: 全ユーザーのアクティブセッション管理 (8)
#   ・管理者は全ユーザーのログイン中セッションを一覧表示できる (8.1)。
#   ・表示情報: ユーザー名 / IP / 端末 / ブラウザ / OS / 現在セッションか /
#     ログイン時刻 / 最終アクセス時刻 / 概算の国・地域 (8.2)。
#   ・?user_id= でユーザー単位のフィルタリングが可能 (8.3)。
#   ・任意のアクティブセッションを個別にログアウトできる (8.4)。
#   ・管理者機能として提供するため、対象ユーザーの権限レベルによる
#     制限は設けない (8.5)。
# ────────────────────────────────────────────────────────────
def _session_base(s) -> dict:
    """UserSession レコードをレスポンス用 dict に変換する (新規カラムは後方互換で取得)。"""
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
    user_id: Optional[str] = None,
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_admin),
):
    """[今回追加] 全ユーザーのアクティブセッション一覧 (管理者専用)。

    user_id を指定するとそのユーザーのみにフィルタする (8.3)。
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
    user_id: str,
    jti: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """[今回追加] 管理者による任意ユーザーのセッション個別ログアウト (8.4 / 8.5)。"""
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
    jti: str,
    request: Request,
    token: str = Depends(oauth2_scheme),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """[今回追加] 指定セッションを失効させる (他端末ログアウト)。

    現在のセッション自身を指定した場合は 400 (通常のログアウトを使うこと)。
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
    request: Request,
    token: str = Depends(oauth2_scheme),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """[今回追加] 現在のセッション以外を全て失効させる (他端末一括ログアウト)。"""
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
