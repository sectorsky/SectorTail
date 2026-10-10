"""Security utilities: JWT, password hashing, RBAC.

require_server_permission(key): サーバー依存 permission key を
「ロール × アクセス可能なサーバー」単位で検査する依存関数。

[今回追加]
  ・permission key ベースの FastAPI 依存関数 require_permission(key) を追加。
    - 未認証 (401) / 権限なし (403) を i18n キー形式のエラーで返す。
    - 「未設定なら拒否」ポリシー: 存在しない permission key を要求しても常に拒否。
    - User.role == "admin" (既存の admin 特権) は全許可 (require_admin と整合)。
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from joserfc import jwt
from joserfc.errors import ClaimError, DecodeError, InvalidPayloadError
from joserfc.jwk import import_key
from joserfc.jwt import JWTClaimsRegistry

from core.config import settings

password_hasher = PasswordHasher()
# [F-103] auto_error=False 化: トークン欠落時に FastAPI 既定の英語
# "Not authenticated" を返さず、i18n キー付き 401 を自前で raise する。
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)
# [F-002] Authorization ヘッダ省略可の経路 (ダウンロードチケットとの二重認証方式)
# 用のオプショナルスキーム。未提示時は 401 を投げず None を返す。
oauth2_scheme_optional = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login",
    auto_error=False,
)


def _get_jwt_key():
    return import_key(settings.SECRET_KEY, key_type="oct")


def decode_access_token(token: str) -> dict[str, Any]:
    token_obj = jwt.decode(token, _get_jwt_key())
    claims = dict(token_obj.claims)
    JWTClaimsRegistry(
        sub={"essential": True},
        exp={"essential": True},
    ).validate(claims)
    return claims


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return password_hasher.verify(hashed, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.JWT_EXPIRE_MINUTES))
    to_encode.update(
        {
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": int(expire.timestamp()),
            # [今回追加] JWT ID。セッションレジストリ (services/session_registry.py) で
            # 発行済みトークンを一意に追跡し、セッション一覧 / 他端末ログアウト /
            # 権限変更時の一括失効を実現する。
            "jti": uuid.uuid4().hex,
        }
    )
    return jwt.encode({"alg": settings.JWT_ALGORITHM}, to_encode, _get_jwt_key())


async def authenticate_token(db, token: str):
    """[F-002] トークン文字列からユーザーを解決する共通本体。

    get_current_user (Authorization: Bearer ヘッダ経路) と、ダウンロード
    チケット等でヘッダ以外からトークンを受け取る経路の双方から利用する。
    """
    from models import User
    from sqlalchemy import select

    # [i18n 化] ハードコードされていた日本語メッセージを i18n キー形式に変更。
    # フロントの extractErrorMessage() が 'i18n:' プレフィックスを検出して翻訳する。
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="i18n:auth.invalid_credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        claims = decode_access_token(token)
        username = claims.get("sub")
        if not username:
            raise credentials_exception from None
    except (DecodeError, ClaimError, InvalidPayloadError):
        raise credentials_exception from None
    # scope 付きトークン (MFA 入力待ち / 再認証トークン) from None は
    # 通常 API では拒否する (用途限定トークンの横流し防止)。
    if claims.get("scope"):
        raise credentials_exception from None
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    # disabled ユーザーはログイン後も既存トークンでアクセスできない。
    if user is None or not user.is_active:
        raise credentials_exception from None
    # [既存] セッション失効判定。disabled 化 / パスワード変更で
    # token_invalid_before が更新されると、それより前に発行された JWT は拒否される。
    from services import session_service

    if session_service.is_token_revoked(claims, user):
        raise credentials_exception from None
    # セッションレジストリ方式の失効判定。
    # jti を持つトークンは user_sessions に有効なレコードがある場合のみ通過
    # (権限変更時の一括失効 / 他端末ログアウト / 個別失効を反映する)。
    from services import session_registry

    jti = claims.get("jti")
    if jti and not await session_registry.is_session_active(db, user, jti):
        raise credentials_exception from None
    return user


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
):
    from database import get_db

    if not token:
        # [F-103] FastAPI (OAuth2PasswordBearer) 既定の 401 detail
        # "Not authenticated" (英語ハードコード) を廃止し、i18n キーで返す。
        # フロントの extractErrorMessage() が表示言語 (ja_JP/en_US) に翻訳する。
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.not_authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    async for db in get_db():
        return await authenticate_token(db, token)


async def require_admin(current_user=Depends(get_current_user)):  # noqa: B008
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="i18n:auth.admin_required")
    return current_user


# ────────────────────────────────────────────────────────────
# [今回追加] permission key ベースの依存関数
# ────────────────────────────────────────────────────────────
def require_permission(key: str) -> Callable:
    """指定 permission key を持つユーザーのみ通過させる FastAPI 依存関数を返す。

    使い方:
        @router.get("/", dependencies=[Depends(require_permission("role.read"))])
        async def list_roles(...): ...

    - User.role == "admin" は無条件通過 (既存の admin 特権を尊重)。
    - permissions テーブルに登録されていない key を要求した場合は必ず拒否
      (fail-safe: 未設定なら拒否)。
    - エラーメッセージは 'i18n:' プレフィックス付き。 params で不足キーを渡すため
      末尾に ?key=xxx を付けてフロントの extractErrorMessage が翻訳できる形にする。
    """

    async def _dep(current_user=Depends(get_current_user)):  # noqa: B008
        # admin 特権の短絡経路
        if getattr(current_user, "role", "user") == "admin":
            return current_user
        # 通常判定
        from database import get_db
        from services import permission_service as perms

        async for db in get_db():
            ok = await perms.user_has_permission(db, current_user, key)
            if not ok:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"i18n:auth.permission_required?key={key}",
                )
            return current_user
        # ここには来ない (async for は必ず 1 回回る)
        raise HTTPException(status_code=500, detail="i18n:common.internal_error")

    return _dep


# ────────────────────────────────────────────────────────────
# サーバー単位の権限 + アクセス可能なサーバー検査を行う依存関数
# ────────────────────────────────────────────────────────────
async def require_reauth(
    current_user=Depends(get_current_user),  # noqa: B008
    x_reauth_token: str | None = Header(default=None, alias="X-Reauth-Token"),
):
    """[今回追加] 高危険操作の再認証を強制する FastAPI 依存関数。

    使い方:
        @router.delete("/{server_id}")
        async def delete_server(...,
            current_user=Depends(require_server_permission("server.delete")),
            _=Depends(require_reauth),
        ):

    - X-Reauth-Token ヘッダに /api/security/reauth (再認証 API) で発行された
      短期トークン (scope="reauth") を要求する。
    - トークン未提示は 403 (i18n:auth.reauth_required)。フロントエンドは
      このエラーを検出して再認証モーダルを開き、取得したトークン付きで
      リクエストを自動リトライする (frontend/src/lib/reauth.ts)。
    - 無効 / 期限切れ / 他人のトークンは 401 (i18n:auth.invalid_reauth_token)。
    """
    from services.mfa_service import REAUTH_SCOPE  # 局所 import (循環回避)

    if not x_reauth_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="i18n:auth.reauth_required",
        )
    try:
        claims = decode_access_token(x_reauth_token)
    except (DecodeError, ClaimError, InvalidPayloadError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_reauth_token",
        ) from None
    if claims.get("scope") != REAUTH_SCOPE or claims.get("sub") != current_user.username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="i18n:auth.invalid_reauth_token",
        )
    return current_user


def require_server_permission(key: str) -> Callable:
    """サーバー依存 permission key を「ロール × サーバー」単位で検査する FastAPI 依存関数を返す。

    使い方 (path パラメータ名は ``server_id`` 固定):
        @router.post("/{server_id}/start")
        async def start_server(server_id: str, ...,
            current_user=Depends(require_server_permission("server.lifecycle.start"))):

    判定順序 [今回改修]:
      1. User.role == "admin" は無条件通過 (既存挙動の維持)。
      2. それ以外は permission_service.user_has_server_permission で一括評価する。
         この関数は「個別 deny 最優先 > 個別 allow (対象サーバー限定 or グローバル)
         > ロール × スコープ」の順に合成するため、
           - ロールで許可しつつ個別 deny でサーバー限定拒否 → 拒否
           - ロールに無い権限を個別 allow でサーバー限定付与 → 許可
         をいずれも正しく反映できる。
      ※ 旧実装は user_has_permission (サーバー限定 grant を評価しない) で
        先に拒否していたため、サーバー限定 allow が効かない不具合があった。
      ※ UI がいくらボタンを表示していても、API 直接実行は必ずここで拒否される。
    """

    async def _dep(server_id: str, current_user=Depends(get_current_user)):  # noqa: B008
        # admin 特権の短絡経路 (require_permission と同じ方針)
        if getattr(current_user, "role", "user") == "admin":
            return current_user
        from database import get_db
        from services import permission_service as perms

        async for db in get_db():
            # [改修①] サーバー依存権限は user_has_server_permission 単独で評価する
            # (個別 deny / allow とロール × スコープを 1 箇所で合成)。
            ok = await perms.user_has_server_permission(db, current_user, key, server_id)
            if not ok:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"i18n:api.servers.forbidden_scope?key={key}",
                )
            return current_user
        raise HTTPException(status_code=500, detail="i18n:common.internal_error")

    return _dep
