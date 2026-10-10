"""Server scope router — サーバー単位アクセス制御の補助 API。

  GET /api/server-scope/my   自分がアクセス可能なサーバー ID 一覧
                             ({"allow_all": true, "allowed": null} = 全サーバー許可)

スコープ本体の設定は既存ルータの REST 規則に倣い以下に配置:
  GET/PUT /api/roles/{role_id}/server-scope   (ロール単位)

[今回改修] ユーザー単位スコープ API (GET/PUT /api/users/{user_id}/server-scope)
は廃止。アクセス可能なサーバーはロール単位のみで管理する。

すべての応答・エラーは i18n 前提 (エラーは i18n キー形式) で、
フロントエンドの extractErrorMessage が ja_JP / en_US に翻訳する。
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user
from database import get_db
from services import permission_service as perms

router = APIRouter()


@router.get("/my")
async def get_my_server_scope(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """ログイン中ユーザーのサーバースコープ評価結果を返す。

    ・allowed が null なら全サーバー許可 (admin / allow_all ロール)。
    ・配列なら許可されたサーバー ID のみ (空配列 = アクセスなし)。

    [今回改修] 評価は付与ロールの「アクセス可能なサーバー」の和集合のみ
    (ユーザー個別スコープは廃止)。

    UI はこの結果を使って「表示すべきサーバー」のクライアント側制御を行うが、
    最終的な強制は必ずバックエンド (require_server_permission / 一覧フィルタ) で行う。
    """
    allowed = await perms.allowed_server_ids(db, current_user)
    return {
        "allow_all": allowed is None,
        "allowed": None if allowed is None else sorted(allowed),
    }
