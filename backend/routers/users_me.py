"""[今回拡張] Users router — 実運用向けユーザー管理基盤。

既存機能 (一覧 / 作成 / 更新 / 削除 / 言語設定) を壊さずに拡張する:
  - 一覧: 検索 (q) / フィルタ (role, status) / 並び替え (sort_by, sort_dir)
  - permission_level (1..100、小さいほど強い) の正式導入
  - status (active / disabled) 管理と disabled ユーザーのセッション失効
  - パスワード変更 (管理者による他者 / 自分自身) と強度検証
  - 最後の admin 保護 / 上位権限者の編集禁止 / 危険な自己操作の禁止

権限判定は services/user_service.py、セッション失効は
services/session_service.py に集約。API 直接実行でも同じ制約が必ず効く。

[今回修正 ① 言語変更エラーの真因]
  core.security.get_current_user は依存関数の内部で独自に get_db() を回し、
  `return` した時点でそのセッションが閉じられる。したがって各ハンドラに
  渡る current_user は「既に閉じられた別セッションに属する detached
  オブジェクト」であり、ハンドラ側の db セッションで commit()/refresh()
  しても変更は DB に永続化されず、db.refresh(current_user) は
  sqlalchemy.exc.InvalidRequestError (not persistent within this Session)
  を投げて HTTP 500 となっていた。フロントはその 500 を受けて
  「エラーが発生しました」(common.error) を表示し、言語も変更されない
  という症状 (改修①) を起こしていた。パスワード変更も同じ欠陥を抱えていた。
  対策: 書き込みを伴うハンドラでは必ずハンドラ側の db セッションで
  自分自身を再取得 (_get_self) してから更新する。
"""
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user, hash_password, verify_password
from database import get_db
from models import AuditLog, User
from schemas import PasswordChangeSelf, RoleBrief, UserOut
from services import permission_service as perms
from services import session_service as sessions
from services import user_service as us

router = APIRouter()

_SORTABLE = {
    "username": User.username,
    "display_name": User.display_name,
    "role": User.role,
    "is_active": User.is_active,
    "permission_level": User.permission_level,
    "created_at": User.created_at,
    "updated_at": User.updated_at,
    "last_login": User.last_login,
}


def _err(status_code: int, i18n_key: str) -> HTTPException:
    """i18n キー形式のエラー (フロントの extractErrorMessage が翻訳する)。"""
    return HTTPException(status_code, detail=f"i18n:{i18n_key}")


async def _get_user_or_404(db: AsyncSession, user_id: str) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise _err(404, "users.error_not_found")
    return user


def _audit(db: AsyncSession, actor: User, action: str, target: str, request: Optional[Request]):
    ip = request.client.host if request and request.client else ""
    db.add(AuditLog(user_id=actor.id, action=action, target=target, ip_address=ip))



me_router = APIRouter()


async def _get_self(db: AsyncSession, user_id: str) -> User:
    """[今回修正 ①] ハンドラ側の db セッションで自分自身を再取得する。

    get_current_user 由来の User は既に閉じられた別セッションの detached
    オブジェクトであり、そのままでは commit()/refresh() できない (改修①)。
    書き込みを伴うハンドラは必ずこの関数でセッションに紐付いた
    インスタンスを取得してから更新する。
    """
    result = await db.execute(select(User).where(User.id == user_id))
    me = result.scalar_one_or_none()
    if not me:
        raise _err(404, "users.error_not_found")
    return me


@me_router.patch("/me/language", response_model=UserOut)
async def update_my_language(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """ログイン中のユーザー自身の言語設定を更新する (既存機能・維持)。

    言語コード検証は routers/i18n.py の canonical 形式
    ([a-z]{2,3}_[A-Z]{2,4}) と同一。data/lang/<code>.json が実在しない
    言語の登録は 404 (users.error_language_not_found) で拒否する。
    エラーは i18n キー形式で返し、ハードコードしたメッセージは使わない。

    [今回修正 ①] 旧実装は detached な current_user を直接更新して
    db.commit()/db.refresh() していたため、DB に保存されず HTTP 500 と
    なっていた (改修①「言語が変わらずエラーが発生しました」)。
    本実装では _get_self で db セッション上の自分自身を再取得してから
    更新・コミットするため、確実に永続化される。
    応答は roles / permissions を含む UserOut 互換 dict とし、
    /auth/me (refreshUser) と同じ形状を返す。
    """
    lang = body.get("language_preference", "")
    if lang and not re.match(r'^[a-z]{2,3}_[A-Z]{2,4}$', lang):
        # [i18n] ハードコード英語を i18n キー形式へ
        raise _err(400, "users.error_invalid_language")
    # [①] 実在しない辞書ファイルの登録を拒否 (存在確認のみ OS 非依存の Path 使用)
    if lang:
        from pathlib import Path
        lang_dir = Path(__file__).resolve().parents[2] / "data" / "lang"
        if not (lang_dir / f"{lang}.json").is_file():
            raise _err(404, "users.error_language_not_found")
    # [①] db セッションに紐付いた自分自身を再取得してから更新する。
    me = await _get_self(db, current_user.id)
    me.language_preference = lang
    await db.commit()
    await db.refresh(me)
    # /auth/me と同様に roles / permissions を同梱した UserOut を返す。
    roles = await perms.user_roles(db, me)
    permissions = await perms.user_permissions(db, me)
    return {
        "id": me.id,
        "username": me.username,
        "display_name": me.display_name,
        "role": me.role,
        "is_active": me.is_active,
        "language_preference": me.language_preference or "",
        "permission_level": me.permission_level,
        "created_at": me.created_at,
        "updated_at": me.updated_at,
        "last_login": me.last_login,
        "roles": [RoleBrief.model_validate(r).model_dump() for r in roles],
        "permissions": sorted(permissions),
    }


@me_router.get("/me/permission-grants")
async def list_my_permission_grants(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """[今回追加] 自分自身の個別権限一覧 (期限切れを含む)。"""
    return await perms.list_user_grants(db, current_user)


@me_router.get("/me/effective-permissions")
async def get_my_effective_permissions(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """[今回追加] 自分自身の実効権限一覧 (ロール由来 + 個別由来の合成)。"""
    entries = await perms.user_effective_permissions(db, current_user)
    return {"permissions": entries}


@me_router.post("/me/password")
async def change_my_password(
    payload: PasswordChangeSelf,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """[今回追加] 自分自身のパスワード変更。変更後は全セッションを失効させる。

    [今回修正 ①] 旧実装は言語変更と同じく detached な current_user を
    直接更新して db.commit() していたため、パスワード変更も DB に
    永続化されない同型の欠陥を抱えていた。_get_self で db セッション上の
    自分自身を再取得してから検証・更新・監査記録・コミットを行う。
    """
    me = await _get_self(db, current_user.id)
    if not verify_password(payload.current_password, me.hashed_password):
        raise _err(400, "users.error_wrong_current_password")
    if (key := us.validate_password_strength(payload.new_password)):
        raise _err(400, key)
    me.hashed_password = hash_password(payload.new_password)
    await sessions.invalidate_user_sessions(db, me)
    _audit(db, me, "user.password_change", me.username, request)
    await db.commit()
    return {"message": "ok"}


@me_router.get("/me/data-export")
async def export_my_data(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """[第6回追加: 指示3 / F-42] 自分のデータのエクスポート (自己サービス)。

    アカウント情報・ロール・個別権限を JSON で返す。パスワードハッシュや
    MFA シークレット等の認証情報は一切含めない。プレイヤー名等の識別情報は
    既定では永続化していないため (privacy_service の方針)、ここには含まれない。
    """
    me = await _get_self(db, current_user.id)
    roles = await perms.user_roles(db, me)
    grants = await perms.list_user_grants(db, me)
    _audit(db, me, "user.data_export", me.username, request)
    await db.commit()
    return {
        "user": {
            "id": me.id,
            "username": me.username,
            "display_name": me.display_name,
            "role": me.role,
            "is_active": me.is_active,
            "permission_level": me.permission_level,
            "language_preference": me.language_preference,
            "created_at": me.created_at.isoformat() if me.created_at else None,
            "last_login": me.last_login.isoformat() if me.last_login else None,
        },
        "roles": [{"id": r.id, "name": r.name} for r in roles],
        "permission_grants": [
            {
                "permission_key": g["permission_key"],
                "effect": g["effect"],
                "server_id": g["server_id"],
                "expires_at": g["expires_at"].isoformat() if g["expires_at"] else None,
                "reason": g["reason"],
            }
            for g in grants
        ],
    }


