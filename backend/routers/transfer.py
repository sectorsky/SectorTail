"""Server-to-Server file transfer router

[今回改修: ファイル管理機能へのサーバー間転送統合]
  旧来の「単一パスを即時同期転送する」POST / のみの構成から、
  ファイルマネージャー統合に必要な以下の API 構成へ拡張した。

  - GET  /eligible-servers : 転送先候補サーバー一覧。
        「server.file.write / server.file.delete / server.file.read」の
        3 権限すべてを保有するサーバーのみ返す (1 つでも欠けるサーバーは除外)。
  - POST /conflicts        : 転送先ディレクトリ内の同名ファイル/ディレクトリ検出。
        競合解決モーダル (削除して上書き / 上書き / 重複ファイルを除外) の
        表示判定に使用する。
  - POST /                 : 転送ジョブを開始する (複数パス対応)。
        処理は BackgroundTasks でバックグラウンド実行し、進捗は通知
        (Notification) に容量ベースで書き込む。呼び出しは即時復帰する。

  権限:
  - 転送元サーバー: server.file.read  (+ サーバースコープ) を要求。
  - 転送先サーバー: server.file.write / delete / read (+ サーバースコープ) を要求。
    競合解決の「削除して上書き」が削除を伴い、一覧表示が read を必要とするため、
    実行時にも 3 権限を検査する。
  UI の表示状態に関わらず API 直接実行は必ずここで拒否される。

  監査ログ:
  - ジョブ開始時に transfer.start、終了時に transfer.completed / transfer.failed /
    transfer.partial を証跡として記録する。
"""
import os
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db, AsyncSessionLocal
from models import MinecraftServer, User
from schemas import (
    FileTransferRequest,
    TransferConflictCheckRequest,
)
from core.security import get_current_user
from services import file_service
from services import transfer_service
from services import permission_service as perms
from services.audit_service import record as audit_record, AuditAction
from services.notification_service import NotificationService

router = APIRouter()

# [今回追加] 転送先候補として要求する権限一式。
# UI 表示条件と実行時検査で同一セットを使い回す。
DEST_REQUIRED_PERMISSIONS = (
    "server.file.write",   # ファイルの作成 / 編集 / アップロード / 移動 / コピー / 圧縮 / 展開
    "server.file.delete",  # ファイルの削除
    "server.file.read",    # ファイルの閲覧 / ダウンロード
)


async def _assert_transfer_permission(
    db: AsyncSession, current_user, server_id: str, key: str,
) -> None:
    """転送元 / 転送先それぞれに対して permission key とサーバースコープを検査する。

    判定規則は core.security.require_server_permission と同一
    (admin 短絡 / 未登録キーは拒否 / スコープ外は拒否)。
    """
    if getattr(current_user, "role", "user") == "admin":
        return
    # サーバー依存権限は user_has_server_permission 単独で評価する
    # (個別 deny / allow / グループ権限 / ロール × スコープを正しい優先順位で 1 箇所合成)。
    if not await perms.user_has_server_permission(db, current_user, key, server_id):
        raise HTTPException(403, detail=f"i18n:api.servers.forbidden_scope?key={key}")


async def _get_server_or_404(
    db: AsyncSession, server_id: str, not_found_key: str,
) -> MinecraftServer:
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail=not_found_key)
    return server


@router.get("/eligible-servers")
async def list_eligible_destination_servers(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """転送先候補サーバー一覧。

    利用者が以下 3 権限すべてを保有するサーバーのみを返す。
      - server.file.write (作成/編集/アップロード/移動/コピー/圧縮/展開)
      - server.file.delete (削除)
      - server.file.read   (閲覧/ダウンロード)
    1 つでも欠けるサーバーは一覧に含めない。
    """
    result = await db.execute(select(MinecraftServer))
    servers = result.scalars().all()

    eligible = []
    is_admin = getattr(current_user, "role", "user") == "admin"
    for server in servers:
        if not is_admin:
            ok = True
            for key in DEST_REQUIRED_PERMISSIONS:
                if not await perms.user_has_server_permission(
                    db, current_user, key, server.id
                ):
                    ok = False
                    break
            if not ok:
                continue
        eligible.append(
            {
                "id": server.id,
                "name": server.name,
                "display_name": server.display_name,
            }
        )
    return {"servers": eligible}


@router.post("/conflicts")
async def check_conflicts(
    payload: TransferConflictCheckRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """転送先ディレクトリ内の同名ファイル/ディレクトリを検出する。"""
    dst_server = await _get_server_or_404(
        db, payload.destination_server_id, "i18n:api.transfer.dest_not_found"
    )
    # 競合検出は転送先の閲覧に相当するため read 権限を要求する。
    await _assert_transfer_permission(
        db, current_user, payload.destination_server_id, "server.file.read"
    )
    conflicts = await transfer_service.detect_conflicts(
        dst_base=dst_server.directory,
        dst_dir=payload.destination_dir,
        names=payload.names,
    )
    return {"conflicts": conflicts}


# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.post("")
@router.post("/")
async def transfer_files(
    payload: FileTransferRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """サーバー間転送ジョブを開始する (バックグラウンド実行)。

    応答は即時返却し、実際の転送処理・進捗通知・監査記録は
    バックグラウンドタスク内で行う。
    """
    if not payload.paths:
        raise HTTPException(400, detail="i18n:api.transfer.no_paths")
    if payload.operation not in transfer_service.VALID_OPERATIONS:
        raise HTTPException(400, detail="i18n:api.transfer.invalid_operation")
    if payload.conflict_strategy not in transfer_service.VALID_CONFLICT_STRATEGIES:
        raise HTTPException(400, detail="i18n:api.transfer.invalid_strategy")

    # 転送元は読み取り権限、転送先は write/delete/read の 3 権限を要求する。
    await _assert_transfer_permission(
        db, current_user, payload.source_server_id, "server.file.read",
    )
    for key in DEST_REQUIRED_PERMISSIONS:
        await _assert_transfer_permission(
            db, current_user, payload.destination_server_id, key,
        )

    src_server = await _get_server_or_404(
        db, payload.source_server_id, "i18n:api.transfer.source_not_found"
    )
    dst_server = await _get_server_or_404(
        db, payload.destination_server_id, "i18n:api.transfer.dest_not_found"
    )

    # 転送元パスの存在確認 (早期エラー。パストラバーサルもここで弾く)。
    for rel in payload.paths:
        try:
            src_abs = file_service.safe_path(src_server.directory, rel)
        except ValueError:
            raise HTTPException(400, detail="i18n:api.transfer.invalid_path")
        if not os.path.lexists(src_abs):
            raise HTTPException(404, detail="i18n:api.transfer.source_path_not_found")
    # 転送先ディレクトリの検証。
    try:
        file_service.safe_path(dst_server.directory, payload.destination_dir)
    except ValueError:
        raise HTTPException(400, detail="i18n:api.transfer.invalid_path")

    # 進捗通知 (通知バー) を作成。タイトルには操作種別・件数・転送先を含める。
    notif = await NotificationService.create(
        db,
        type="transfer",
        # 操作種別 (コピー/移動) はキー自体で分岐し、パラメータに生の英語値を載せない。
        title=(
            f"i18n:transfer.notif_title_{payload.operation}"
            f"?count={len(payload.paths)}"
            f"&server={quote(dst_server.display_name or dst_server.name)}"
        ),
        message="i18n:transfer.notif_starting",
        server_id=payload.source_server_id,
        user_id=current_user.id,
    )

    # 監査ログ: 操作内容 (転送元/転送先/パス/種別/競合解決方法) を証跡として記録。
    audit_record(
        db,
        AuditAction.TRANSFER_START,
        actor=current_user,
        target=f"{src_server.name} -> {dst_server.name}",
        detail={
            "operation": payload.operation,
            "conflict_strategy": payload.conflict_strategy,
            "source_server": src_server.name,
            "destination_server": dst_server.name,
            "source_paths": payload.paths,
            "destination_dir": payload.destination_dir,
            "notification_id": notif.id,
        },
    )
    await db.commit()

    actor_id = current_user.id
    notif_id = notif.id
    src_name = src_server.name
    dst_name = dst_server.name

    async def _run() -> None:
        """バックグラウンド転送本体。独立した DB セッションで実行する。"""
        async with AsyncSessionLocal() as session:
            try:
                result = await transfer_service.execute_transfer_job(
                    session,
                    notification_id=notif_id,
                    src_base=src_server.directory,
                    dst_base=dst_server.directory,
                    paths=payload.paths,
                    dst_dir=payload.destination_dir,
                    operation=payload.operation,
                    conflict_strategy=payload.conflict_strategy,
                )
                # 監査ログ: 実行結果 (成功/一部失敗/失敗 と件数・失敗対象名) を記録。
                actor = await session.get(User, actor_id)
                if result.failed and result.succeeded:
                    action = AuditAction.TRANSFER_PARTIAL
                elif result.failed:
                    action = AuditAction.TRANSFER_FAILED
                else:
                    action = AuditAction.TRANSFER_COMPLETED
                audit_record(
                    session,
                    action,
                    actor=actor,
                    target=f"{src_name} -> {dst_name}",
                    detail={
                        "operation": payload.operation,
                        "conflict_strategy": payload.conflict_strategy,
                        "succeeded": [r.path for r in result.succeeded],
                        "failed": [
                            {"path": r.path, "error": r.error}
                            for r in result.failed
                        ],
                        "total_bytes": result.total_bytes,
                        "transferred_bytes": result.transferred_bytes,
                    },
                )
                await session.commit()
            except Exception as exc:  # noqa: BLE001
                logger.exception("transfer job failed: %s", exc)
                try:
                    await NotificationService.update(
                        session,
                        notif_id,
                        status="failed",
                        message=f"i18n:transfer.notif_failed?error={quote(str(exc)[:200])}",
                    )
                    actor = await session.get(User, actor_id)
                    audit_record(
                        session,
                        AuditAction.TRANSFER_FAILED,
                        actor=actor,
                        target=f"{src_name} -> {dst_name}",
                        detail={"error": str(exc)[:500]},
                    )
                    await session.commit()
                except Exception:  # noqa: BLE001
                    logger.exception("transfer failure handling failed")

    background_tasks.add_task(_run)
    return {
        "message": "i18n:api.transfer.started",
        "notification_id": notif_id,
    }
