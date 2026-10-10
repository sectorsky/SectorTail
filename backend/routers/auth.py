"""Auth router

[今回改修: 監査 / MFA / セッション管理]
  - ログイン成功 / 失敗 / ロックアウト / MFA コード失敗を監査ログに記録する
    (services/audit_service.py に集約。認証情報はログへ平文出力しない)。
  - ログイン成功時に発行した JWT の jti をセッションレジストリ
    (services/session_registry.py) に登録し、セッション一覧 / 他端末ログアウト /
    権限変更時の一括失効を可能にする。
  - MFA 有効ユーザー (および mfa 未設定の管理者) はパスワード認証後に
    TOTP 検証 (/api/auth/mfa/verify) を経てからアクセストークンを得る 2 段階方式。
    第 1 段階で発行する mfa_token (scope=mfa_pending) は get_current_user が拒否
    するため、通常 API には使えない (用途限定)。
  - ログイン失敗の連続でアカウントを一時ロック (セキュリティ通知を管理者へ)。

[過去修正]
  - /me に roles / permissions を追加。
  - ログアウト時に監査ログを記録するようにした。
  - エラーメッセージのハードコード日本語/英語を i18n キー形式に変更。
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import (
    create_access_token,
    decode_access_token,
    get_current_user,
    verify_password,
)
from database import get_db
from models import User
from schemas import (
    MfaBootstrapRequest,
    MfaDismissRequest,
    MfaVerifyRequest,
    RoleBrief,
    TokenResponse,
)
from services import audit_service
from services import mfa_service
from services import permission_service as perms
from services import security_notification_service as secnotify
from services import session_registry
from services import user_service as us

# [F-021] 認証系エンドポイントのレート制限 (共有 Limiter)
from core.rate_limiter import limiter

router = APIRouter()

# ログイン失敗ロック: 同一ユーザー名でこの回数連続失敗したら一時ロック
_LOGIN_FAIL_THRESHOLD = 5
# [F-207] 失敗カウンタのメモリ蓄積 (軽微な DoS リスク) 対策:
#   エントリ数上限と TTL を設け、ユーザー名無制限の増殖を防ぐ。
_LOGIN_FAIL_TTL_SECONDS = 1800  # 30 分で失敗履歴を失効
_LOGIN_FAIL_MAX_ENTRIES = 1000  # 追跡するユーザー名の上限
# 失敗カウンタ (メモリ管理。プロセス再起動でリセットされる単純な保護)
# 値は (連続失敗回数, 初回失敗のエポック秒)。
_login_failures: dict[str, tuple[int, float]] = {}


def _prune_login_failures() -> None:
    """[F-207] 期限切れエントリの除去 + エントリ数上限の強制 (最古から削除)。"""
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
    """[F-207] TTL 内の連続失敗回数を返す。"""
    entry = _login_failures.get(username)
    if not entry:
        return 0
    count, ts = entry
    if datetime.now(timezone.utc).timestamp() - ts > _LOGIN_FAIL_TTL_SECONDS:
        _login_failures.pop(username, None)
        return 0
    return count


def _record_login_failure(username: str) -> int:
    """[F-207] 失敗を記録し、最新の連続失敗回数を返す (TTL 内のみカウント)。"""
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
) -> TokenResponse:
    """ログイン完了後の共通処理: JWT 発行 + セッション登録 + 監査記録。"""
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
    return TokenResponse(access_token=token)


def _resolve_mfa_pending_user(token: str) -> str:
    """scope=mfa_pending トークンを検証し username を返す。無効なら 401。"""
    try:
        claims = decode_access_token(token)
    except Exception:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_credentials",
        )
    if claims.get("scope") != mfa_service.MFA_PENDING_SCOPE or not claims.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_credentials",
        )
    return claims["sub"]


@router.post("/login")
@limiter.limit("10/minute")  # [F-021] ブルートフォース攻撃の抑止
async def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """ログイン。MFA 有効ユーザー / 未設定の管理者は第 2 段階 (TOTP) が必要。

    [今回改修]
      - 失敗時は user_id=None で監査ログへ記録 (ユーザー存在の有無を
        応答で区別しない。監査上の target に入力ユーザー名のみ残す)。
      - 認証情報 (パスワード) は一切ログへ出力しない。
    """
    username = form.username
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()

    if user and not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="i18n:auth.account_disabled",
        )

    # [今回追加] 連続失敗による一時ロック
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
            # [今回追加] 連続失敗は高危険イベントとして管理者へ通知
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

    # [今回改修] MFA 判定はユーザーごとの運用区分 (mfa_policy) に従う:
    #   ・MFA 有効ユーザー             → 既存シークレットで TOTP 検証へ (強制)
    #   ・運用区分「必須」かつ未設定    → セットアップ (bootstrap) を強制
    #   ・運用区分「任意」かつ未設定    → セットアップ案内を表示 (スキップ可能)
    #   ・運用区分「不要」              → MFA に関する案内・要求は一切表示しない
    # いずれの場合も第 1 段階として短期 mfa_token のみを返す。
    # (旧仕様「管理者は初回ログイン時に MFA 登録必須」は廃止し任意化)
    if user.mfa_enabled:
        return {
            "mfa_required": True,
            "mfa_token": mfa_service.create_mfa_pending_token(user.username),
        }
    mfa_policy = getattr(user, "mfa_policy", "") or "optional"
    # [今回追加] 「次回から表示しない」を選択したユーザーには MFA 案内を
    # 出さずそのままログイン完了させる (セキュリティ設定から再度表示可能)。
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
    payload: MfaBootstrapRequest,
    db: AsyncSession = Depends(get_db),
):
    """[今回改修] MFA 初回セットアップ開始 (ログイン途中専用 / 全ユーザー対象)。

    mfa_setup_required=True (運用区分「必須」) または mfa_setup_suggested=True
    (運用区分「任意」) のログイン応答に続いて呼び出す。
    旧仕様の「管理者限定」は廃止し、運用区分に応じて全ユーザーが利用できる。
    セットアップ用の TOTP シークレット (平文) と otpauth:// URI を返す。
    シークレットは暗号化して保存し、mfa/verify でコード検証が通るまで
    mfa_enabled=False のまま (次回ログインでも再セットアップ可能)。
    """
    username = _resolve_mfa_pending_user(payload.token)
    user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.invalid_credentials")

    secret = mfa_service.generate_totp_secret()
    user.mfa_secret = mfa_service.encrypt_secret(secret)
    await db.commit()
    return {
        "secret": secret,
        "uri": mfa_service.provisioning_uri(secret, user.username),
    }


@router.post("/mfa/skip", response_model=TokenResponse)
async def mfa_skip(
    payload: MfaBootstrapRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """[今回追加] 運用区分「任意」のユーザーが初回セットアップをスキップしてログインを完了する (4.2)。

    mfa_setup_suggested=True のログイン応答に続いて呼び出す。
    運用区分が「必須」のユーザーはスキップできない (400)。
    スキップ後も、後からパスワード変更画面 (/api/security/mfa/*) で有効化できる (2.3)。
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
    payload: MfaDismissRequest,
    db: AsyncSession = Depends(get_db),
):
    """[今回追加] ログイン時の MFA 設定案内を「次回から表示しない」にする。

    ログイン途中 (scope=mfa_pending トークン) にログイン画面のチェックボックス
    「次回から表示しない」から呼び出す。トークン所有者本人のみ変更できる。
    案内は非表示になるだけで、MFA の設定自体は後からいつでも行える。
    再度表示したい場合はセキュリティ設定画面
    (PUT /api/security/mfa/setup-dismissed) から解除できる。
    """
    username = _resolve_mfa_pending_user(payload.token)
    user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.invalid_credentials")
    user.mfa_setup_dismissed = True
    await db.commit()
    return {"message": "i18n:mfa.setup_dismissed"}


@router.post("/mfa/verify", response_model=TokenResponse)
@limiter.limit("10/minute")  # [F-021] MFA コード総当たりの抑止
async def mfa_verify(
    payload: MfaVerifyRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """[今回追加] ログイン第 2 段階: mfa_token + TOTP コードで本認証を完了する。

    ・MFA 有効ユーザー: 既存シークレットで検証。
    ・セットアップ中の管理者: 検証成功時に mfa_enabled=True で確定し、
      mfa.enable を監査ログに記録する。
    """
    username = _resolve_mfa_pending_user(payload.token)
    user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if user is None or not user.is_active or not user.mfa_secret:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="i18n:auth.invalid_credentials")

    if not mfa_service.verify_totp(user.mfa_secret, payload.code):
        audit_service.record(
            db,
            audit_service.AuditAction.LOGIN_MFA_FAILED,
            actor=None,
            target=username,
            request=request,
        )
        await db.commit()
        # [今回追加] MFA 失敗も高危険イベントとして管理者へ通知
        await secnotify.notify_high_risk_operation(
            actor=username,
            action="auth.login.mfa_failed",
            target=username,
        )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="i18n:mfa.invalid_code")

    if not user.mfa_enabled:
        user.mfa_enabled = True
        audit_service.record(
            db,
            audit_service.AuditAction.MFA_ENABLE,
            actor=user,
            target=user.username,
            request=request,
        )
    return await _issue_session(db, user, request)


@router.get("/me")
async def me(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """現在ログイン中ユーザーの情報。roles / permissions を含む。

    [今回追加] mfa_enabled / mfa_required を同梱する
    (フロントの設定画面での MFA 状態表示用)。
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
    return {
        "id": current_user.id,
        "username": current_user.username,
        "display_name": current_user.display_name,
        "role": current_user.role,
        "is_active": current_user.is_active,
        "status": "active" if current_user.is_active else "disabled",
        "permission_level": current_user.permission_level,
        "language_preference": current_user.language_preference or "",
        # [今回改修] MFA 状態。mfa_required=True は「運用区分が必須かつ未設定」。
        # (管理者の初回必須登録は廃止し、ユーザーごとの mfa_policy に従う)
        "mfa_enabled": bool(getattr(current_user, "mfa_enabled", False)),
        "mfa_required": (
            (getattr(current_user, "mfa_policy", "") or "optional") == "required"
            and not getattr(current_user, "mfa_enabled", False)
        ),
        "mfa_policy": getattr(current_user, "mfa_policy", "") or "optional",
        # [今回追加] ログイン時の MFA 案内を表示しない選択の現在値
        # (セキュリティ設定画面のチェックボックス表示用)。
        "mfa_setup_dismissed": bool(getattr(current_user, "mfa_setup_dismissed", False)),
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
    request: Request,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    audit_service.record(
        db,
        audit_service.AuditAction.LOGOUT,
        actor=current_user,
        target=current_user.username,
        request=request,
    )
    await db.commit()
    # [今回改修] ハードコード英語メッセージを i18n キー化
    return {"message": "i18n:auth.logged_out"}
