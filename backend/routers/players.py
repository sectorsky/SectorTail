"""Players router - whitelist / ban / op / kick management

[今回改修: サーバー機能単位の詳細権限制御]
  - 参照系 (online / whitelist / banned) -> server.player.read
  - キック                               -> server.player.kick
  - BAN / BAN 解除                       -> server.player.ban
  - OP 付与 / 剥奪                       -> server.player.op
  - ホワイトリスト追加 / 削除            -> server.player.whitelist

いずれのエンドポイントも require_server_permission により
「permission key + サーバースコープ」の双方が検査されるため、
UI の表示状態に関わらず API 直接実行は必ず拒否される。
ハードコードされていた日本語メッセージは i18n キー形式に変更した。

[AUDIT-06 修正] Bedrock (統合版) のコマンド非互換を解消:
  旧実装はエディションを区別せず Java 版専用コマンド
  (whitelist add / ban / op 等) をそのまま標準入力へ送っていた。
  Bedrock Dedicated Server (BDS) ではコマンド体系が異なり、
  実行してもエラーになるか無視されていた。
  本修正では server.server_type == "bedrock" を判定し、以下のように分岐する:
    - ホワイトリスト: ``whitelist`` → ``allowlist`` (add / remove とも)
      ※ BDS 本体が allowlist.json を読むため、参照 API の読むファイルも
        bedrock の場合は allowlist.json に切り替える。
    - BAN / BAN 解除: 標準 BDS にはインゲームの ban コマンドが存在しないため、
      コマンド送信は行わず 400 エラー (i18n キー) を返す。
      (外部ツール / permissions.json 編集が必要なため)
    - OP / DEOP / KICK: BDS にも存在するためそのまま送信する。
"""

import json
import os
from typing import Annotated

from core.dependencies import DbSession
from core.security import require_server_permission
from fastapi import APIRouter, Depends, HTTPException
from models import MinecraftServer, User
from services import player_files_service
from services.minecraft import MinecraftManager
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

# [今回追加] 機能権限 key (permission_service.INITIAL_PERMISSIONS と 1:1 対応)
PLAYER_READ = "server.player.read"
PLAYER_KICK = "server.player.kick"
PLAYER_BAN = "server.player.ban"
PLAYER_OP = "server.player.op"
PLAYER_WHITELIST = "server.player.whitelist"

# Bedrock (統合版) の server_type 識別子 (routers/servers.py の ALLOWED_SERVER_TYPES と一致)
_BEDROCK_TYPE = "bedrock"


def _read_json(path: str) -> list:
    if os.path.exists(path):
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            return []
    return []


async def _get_server(server_id: str, db: AsyncSession) -> MinecraftServer:
    """サーバーを取得 (無ければ 404)。エディション判定に使う。"""
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")
    return server


def _is_bedrock(server: MinecraftServer) -> bool:
    return (server.server_type or "").lower() == _BEDROCK_TYPE


def _whitelist_filename(server: MinecraftServer) -> str:
    """ホワイトリスト JSON のファイル名。Bedrock は allowlist.json。"""
    return "allowlist.json" if _is_bedrock(server) else "whitelist.json"


@router.get("/{server_id}/online")
async def online_players(
    *, server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
):
    """ライブ list コマンドを優先し、失敗時はログへフォールバックする。"""
    proc = MinecraftManager.get(server_id)
    if not proc:
        return {"players": [], "count": 0, "source": "stopped"}
    names = await proc.get_online_player_names()
    if names is not None:
        return {"players": names, "count": len(names), "source": "live"}
    # ログから参加・離脱をパース（簡易実装）
    players = set()
    for line in proc.log_buffer:
        if "joined the game" in line:
            parts = line.split()
            for i, p in enumerate(parts):
                if p == "joined":
                    players.add(parts[i - 1])
        elif "left the game" in line:
            parts = line.split()
            for i, p in enumerate(parts):
                if p == "left":
                    players.discard(parts[i - 1])
    return {"players": sorted(players), "count": len(players), "source": "log_buffer"}


@router.get("/{server_id}/whitelist")
async def get_whitelist(
    *, server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
):
    server = await _get_server(server_id, db)
    # [AUDIT-06] Bedrock は allowlist.json を読む
    data = _read_json(os.path.join(server.directory, _whitelist_filename(server)))
    return {"whitelist": data}


@router.post("/{server_id}/whitelist/add")
async def whitelist_add(
    *, server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_WHITELIST))],
):
    server = await _get_server(server_id, db)
    proc = MinecraftManager.get(server_id)
    player = body.get("player", "").strip()
    if not player:
        raise HTTPException(400, detail="i18n:players_api.player_required")
    if proc:
        verb = "allowlist add" if _is_bedrock(server) else "whitelist add"
        await proc.send_command(f"{verb} {player}")
        applied = "live"
    else:
        partial = await player_files_service.add_to_whitelist(server.directory, _is_bedrock(server), player)
        applied = "offline_partial" if partial else "offline"
    return {"message": "i18n:players_api.whitelist_updated", "applied": applied}


@router.post("/{server_id}/whitelist/remove")
async def whitelist_remove(
    *, server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_WHITELIST))],
):
    server = await _get_server(server_id, db)
    proc = MinecraftManager.get(server_id)
    player = body.get("player", "").strip()
    if proc:
        verb = "allowlist remove" if _is_bedrock(server) else "whitelist remove"
        await proc.send_command(f"{verb} {player}")
        applied = "live"
    else:
        await player_files_service.remove_from_whitelist(server.directory, _is_bedrock(server), player)
        applied = "offline"
    return {"message": "i18n:players_api.whitelist_updated", "applied": applied}


@router.get("/{server_id}/banned")
async def get_banned(
    *, server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
):
    server = await _get_server(server_id, db)
    data = _read_json(os.path.join(server.directory, "banned-players.json"))
    return {"banned": data}


@router.post("/{server_id}/ban")
async def ban_player(
    *, server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_BAN))],
):
    server = await _get_server(server_id, db)
    # [AUDIT-06] 標準 BDS にはインゲームの ban コマンドが存在しないため、
    # 送信しても無視される。ここで明示的に拒否する (i18n キーで通知)。
    if _is_bedrock(server):
        raise HTTPException(400, detail="i18n:players_api.ban_not_supported_bedrock")
    player = body.get("player", "").strip()
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.send_command(f"ban {player} {body.get('reason', '')}")
        applied = "live"
    else:
        await player_files_service.add_ban(server.directory, False, player, body.get("reason", ""))
        applied = "offline"
    return {"message": "i18n:players_api.banned", "applied": applied}


@router.post("/{server_id}/unban")
async def unban_player(
    *, server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_BAN))],
):
    server = await _get_server(server_id, db)
    # [AUDIT-06] Bedrock では pardon も存在しないため拒否
    if _is_bedrock(server):
        raise HTTPException(400, detail="i18n:players_api.ban_not_supported_bedrock")
    player = body.get("player", "").strip()
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.send_command(f"pardon {player}")
        applied = "live"
    else:
        player_files_service.remove_ban(server.directory, False, player)
        applied = "offline"
    return {"message": "i18n:players_api.unbanned", "applied": applied}


@router.post("/{server_id}/op")
async def op_player(
    *, server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_OP))],
):
    server = await _get_server(server_id, db)
    player = body.get("player", "").strip()
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.send_command(f"op {player}")
        applied = "live"
    else:
        player_files_service.add_op(server.directory, _is_bedrock(server), player)
        applied = "offline"
    return {"message": "i18n:players_api.op_given", "applied": applied}


@router.post("/{server_id}/deop")
async def deop_player(
    *, server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_OP))],
):
    server = await _get_server(server_id, db)
    player = body.get("player", "").strip()
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.send_command(f"deop {player}")
        applied = "live"
    else:
        player_files_service.remove_op(server.directory, _is_bedrock(server), player)
        applied = "offline"
    return {"message": "i18n:players_api.op_removed", "applied": applied}


@router.post("/{server_id}/kick")
async def kick_player(
    *, server_id: str,
    body: dict,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_KICK))],
):
    # [F-004] KICK はオフライン時に意味を持たない (永続化対象ではない) ため、
    # 停止中は applied="skipped" を返し、UI 側で「実行不要」を明示する。
    proc = MinecraftManager.get(server_id)
    if proc:
        reason = body.get("reason", "")
        await proc.send_command(f"kick {body.get('player', '')} {reason}")
        return {"message": "i18n:players_api.kicked", "applied": "live"}
    return {"message": "i18n:players_api.kicked", "applied": "skipped"}
