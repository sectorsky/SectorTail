"""
EN: Minecraft players management router (whitelist, ban, OP, and kick).
JA: Minecraftプレイヤー管理ルーター（ホワイトリスト、BAN、OP、キック管理）。

All endpoints require specific server permissions validated by require_server_permission
combined with server scope validation. Both Java Edition and Bedrock Dedicated Server (BDS)
differences (e.g., allowlist vs whitelist, absence of in-game ban commands in BDS) are handled.
"""

import asyncio
import json
import os
import re
from typing import Annotated

from core.dependencies import DbSession
from core.logging import get_logger
from core.security import require_server_permission
from fastapi import APIRouter, Depends, HTTPException, Query
from models import MinecraftServer, User
from schemas import PlayerDetailOut, PlayerSummaryOut
from services import audit_service, player_files_service, player_history
from services.audit_service import AuditAction
from services.item_asset_service import ItemAssetService
from services.minecraft import MinecraftManager
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = get_logger("app.players")

router = APIRouter()

# EN: Granular player management permission keys mapped to permission_service.
# JA: permission_service に対応するプレイヤー管理の機能権限キー。
PLAYER_READ = "server.player.read"
PLAYER_KICK = "server.player.kick"
PLAYER_BAN = "server.player.ban"
PLAYER_OP = "server.player.op"
PLAYER_WHITELIST = "server.player.whitelist"

# EN: Bedrock Dedicated Server identifier matching allowed server types.
# JA: 許可サーバータイプと一致する Bedrock Dedicated Server の識別子。
_BEDROCK_TYPE = "bedrock"

_PLAYER_NAME_RE = re.compile(r"^[a-zA-Z0-9_ .#@-]{1,32}$")


def _validate_player_name(player: str) -> str:
    """
    EN: Validate Minecraft player username or Bedrock gamertag against injection patterns.
    JA: インジェクション攻撃を防止するためMinecraftユーザー名またはBedrockゲーマータグを検証する。
    """
    cleaned = (player or "").strip()
    if not cleaned or "\n" in cleaned or "\r" in cleaned or not _PLAYER_NAME_RE.match(cleaned):
        raise HTTPException(400, detail="i18n:api.players.invalid_player_name")
    return cleaned


def _validate_reason(reason: str | None) -> str:
    """
    EN: Validate kick/ban reason string, stripping disallowed newline characters.
    JA: キック/BAN理由文字列を検証し、コマンドインジェクションにつながる改行を禁止する。
    """
    if not reason:
        return ""
    cleaned = str(reason).strip()
    if "\n" in cleaned or "\r" in cleaned:
        raise HTTPException(400, detail="i18n:api.players.invalid_reason")
    return cleaned[:100]


def _read_json(path: str) -> list:
    """
    EN: Safely read a JSON list from disk, returning an empty list on failure.
    JA: ディスクから安全にJSONリストを読み出し、失敗時は空リストを返す。
    """
    if os.path.exists(path):
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            return []
    return []


async def _get_server(server_id: str, db: AsyncSession) -> MinecraftServer:
    """
    EN: Fetch Minecraft server entity by ID or raise HTTP 404.
    JA: サーバーIDでサーバー実体を取得し、存在しない場合はHTTP 404を送出する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.files.server_not_found")
    return server


def _is_bedrock(server: MinecraftServer) -> bool:
    """
    EN: Return True if the server is running Bedrock Dedicated Server.
    JA: サーバーが Bedrock Dedicated Server で動作している場合に True を返す。
    """
    return (server.server_type or "").lower() == _BEDROCK_TYPE


def _whitelist_filename(server: MinecraftServer) -> str:
    """
    EN: Return whitelist filename (allowlist.json for Bedrock, whitelist.json for Java).
    JA: ホワイトリストのファイル名を返す（Bedrock は allowlist.json、Java は whitelist.json）。
    """
    return "allowlist.json" if _is_bedrock(server) else "whitelist.json"


async def _get_online_names(server_id: str) -> list[str]:
    """
    EN: Retrieve list of currently online player usernames for a server instance.
    JA: サーバーインスタンスで現在オンラインのプレイヤー名一覧を取得する。
    """
    proc = MinecraftManager.get(server_id)
    if not proc:
        return []
    try:
        names = await proc.get_online_player_names()
        if names is not None:
            return list(names)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to query online player names via command for %s: %s", server_id, exc)

    players: set[str] = set()
    for line in proc.log_buffer:
        if "joined the game" in line:
            parts = line.split()
            for i, p in enumerate(parts):
                if p == "joined" and i > 0:
                    players.add(parts[i - 1])
        elif "left the game" in line:
            parts = line.split()
            for i, p in enumerate(parts):
                if p == "left" and i > 0:
                    players.discard(parts[i - 1])
        elif "Player connected:" in line:
            m = re.search(r"Player connected:\s*([^,]+)", line)
            if m:
                players.add(m.group(1).strip())
        elif "Player Spawned:" in line:
            m = re.search(r"Player Spawned:\s*(.+?)\s+xuid:", line)
            if m:
                players.add(m.group(1).strip())
        elif "Player disconnected:" in line:
            m = re.search(r"Player disconnected:\s*([^,]+)", line)
            if m:
                players.discard(m.group(1).strip())
    return sorted(players)


@router.get("/{server_id}/online")
async def online_players(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
):
    """
    EN: Get online player list, prioritizing live query command and falling back to log parsing.
    JA: オンラインプレイヤー一覧を取得する（ライブ照会コマンド優先、ログ解析へフォールバック）。
    """
    proc = MinecraftManager.get(server_id)
    if not proc:
        return {"players": [], "count": 0, "source": "stopped"}
    try:
        names = await proc.get_online_player_names()
        if names is not None:
            return {"players": names, "count": len(names), "source": "live"}
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to fetch online player list for %s: %s", server_id, exc)

    # EN: Parse join/leave events from process log buffer as fallback.
    # JA: フォールバックとしてプロセスログバッファから参加・退出イベントを解析する。
    players = await _get_online_names(server_id)
    return {"players": players, "count": len(players), "source": "log_buffer"}


@router.get("/{server_id}/history", response_model=list[PlayerSummaryOut])
async def player_history_list(
    *,
    server_id: str,
    lang: str = Query("ja_JP", description="Language locale for player metrics and status"),
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
):
    """
    EN: Get server player history with online status and statistics.
    JA: プレイヤー履歴（オンライン状態・統計情報付き）を取得する。
    """
    server = await _get_server(server_id, db)
    proc = MinecraftManager.get(server_id)
    online_names = await _get_online_names(server_id)
    stype = server.server_type if isinstance(getattr(server, "server_type", None), str) else None
    return player_history.list_server_players(
        server.directory,
        online_names,
        server_id=server_id,
        server_type=stype,
        extra_logs=proc.log_buffer if proc else None,
    )


@router.get("/{server_id}/player/{player_identifier}/detail", response_model=PlayerDetailOut)
async def player_detail(
    *,
    server_id: str,
    player_identifier: str,
    lang: str = Query("ja_JP", description="Language locale for item and enchantment resolution"),
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
):
    """
    EN: Get detailed inventory, ender chest, and metrics for a player with multi-language resolution.
    JA: 多言語名称解決を適用したプレイヤーの所持品・エンダーチェスト・詳細メトリクスを取得する。
    """
    server = await _get_server(server_id, db)
    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running" and not _is_bedrock(server):
        try:
            # EN: Flush latest playerdata to disk by issuing save-all command before reading.
            # JA: 読み取り前に save-all を送信し、最新のプレイヤーデータをディスクへフラッシュする。
            await proc.send_command("save-all")
            await asyncio.sleep(0.3)
        except Exception:  # noqa: BLE001
            pass
    online_names = await _get_online_names(server_id)
    stype = server.server_type if isinstance(getattr(server, "server_type", None), str) else None
    detail = player_history.get_player_detail(
        server.directory,
        player_identifier,
        online_names,
        server_id=server_id,
        server_type=stype,
        extra_logs=proc.log_buffer if proc else None,
    )
    if not detail:
        raise HTTPException(404, detail="i18n:players_api.player_not_found")
    detail_dict = detail.model_dump() if hasattr(detail, "model_dump") else dict(detail)
    localized_data = ItemAssetService.localize_player_detail(detail_dict, server.directory, server_id, lang)
    return PlayerDetailOut.model_validate(localized_data)


@router.get("/{server_id}/whitelist")
async def get_whitelist(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
):
    """
    EN: Retrieve configured whitelist entries from server directory.
    JA: サーバーディレクトリからホワイトリスト設定エントリを取得する。
    """
    server = await _get_server(server_id, db)
    data = _read_json(os.path.join(server.directory, _whitelist_filename(server)))
    return {"whitelist": data}


@router.post("/{server_id}/whitelist/add")
async def whitelist_add(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_WHITELIST))],
):
    """
    EN: Add a player to the whitelist, dispatching live console command or editing files directly.
    JA: ホワイトリストにプレイヤーを追加する（起動中はコンソールコマンド送信、停止中はファイル直接編集）。
    """
    server = await _get_server(server_id, db)
    proc = MinecraftManager.get(server_id)
    player = _validate_player_name(body.get("player", ""))
    is_bedrock = _is_bedrock(server)
    if proc:
        verb = "allowlist add" if is_bedrock else "whitelist add"
        await proc.send_command(f"{verb} {_format_cmd_player(player, is_bedrock)}")
        applied = "live"
    else:
        partial = await player_files_service.add_to_whitelist(server.directory, is_bedrock, player)
        applied = "offline_partial" if partial else "offline"
    audit_service.record(
        db,
        AuditAction.PLAYER_WHITELIST_ADD,
        actor=current_user,
        target=player,
        detail={"applied": applied},
        server_id=server_id,
    )
    await db.commit()
    return {"message": "i18n:players_api.whitelist_updated", "applied": applied}


def _format_cmd_player(player: str, is_bedrock: bool) -> str:
    """
    EN: Quote player gamertag for Bedrock console commands when it contains whitespace.
    JA: Bedrock コンソールコマンドで空白を含むゲーマータグを引用符で囲む。
    """
    if is_bedrock and " " in player:
        return f'"{player}"'
    return player


@router.post("/{server_id}/whitelist/remove")
async def whitelist_remove(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_WHITELIST))],
):
    """
    EN: Remove a player from the whitelist via live command or file modification.
    JA: プレイヤーをホワイトリストから削除する（起動中はコマンド送信、停止中はファイル直接編集）。
    """
    server = await _get_server(server_id, db)
    proc = MinecraftManager.get(server_id)
    player = _validate_player_name(body.get("player", ""))
    is_bedrock = _is_bedrock(server)
    if proc:
        verb = "allowlist remove" if is_bedrock else "whitelist remove"
        await proc.send_command(f"{verb} {_format_cmd_player(player, is_bedrock)}")
        applied = "live"
    else:
        player_files_service.remove_from_whitelist(server.directory, is_bedrock, player)
        applied = "offline"
    audit_service.record(
        db,
        AuditAction.PLAYER_WHITELIST_REMOVE,
        actor=current_user,
        target=player,
        detail={"applied": applied},
        server_id=server_id,
    )
    await db.commit()
    return {"message": "i18n:players_api.whitelist_updated", "applied": applied}


@router.get("/{server_id}/banned")
async def get_banned(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
):
    """
    EN: Retrieve list of banned players from server directory.
    JA: サーバーディレクトリからBANされたプレイヤー一覧を取得する。
    """
    server = await _get_server(server_id, db)
    data = _read_json(os.path.join(server.directory, "banned-players.json"))
    return {"banned": data}


@router.post("/{server_id}/ban")
async def ban_player(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_BAN))],
):
    """
    EN: Ban a player persistently and apply kick/ban command when the server is running.
    JA: プレイヤーの BAN を永続化し、稼働中サーバーに対してはコマンドを送信する。
    """
    server = await _get_server(server_id, db)
    player = _validate_player_name(body.get("player", ""))
    reason = _validate_reason(body.get("reason", ""))
    is_bedrock = _is_bedrock(server)
    proc = MinecraftManager.get(server_id)
    if is_bedrock:
        await player_files_service.add_ban(server.directory, True, player, reason)
        if proc:
            cmd_player = _format_cmd_player(player, True)
            cmd = f"kick {cmd_player} {reason}".strip()
            await proc.send_command(cmd)
            applied = "live"
        else:
            applied = "offline"
    elif proc:
        cmd = f"ban {player} {reason}".strip()
        await proc.send_command(cmd)
        applied = "live"
    else:
        await player_files_service.add_ban(server.directory, False, player, reason)
        applied = "offline"
    audit_service.record(
        db,
        AuditAction.PLAYER_BAN,
        actor=current_user,
        target=player,
        detail={"applied": applied, "reason": reason},
        server_id=server_id,
    )
    await db.commit()
    return {"message": "i18n:players_api.banned", "applied": applied}


@router.post("/{server_id}/unban")
async def unban_player(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_BAN))],
):
    """
    EN: Remove a player ban from persistent storage and dispatch pardon command when running.
    JA: 永続化 BAN リストからプレイヤーを解除し、Java 稼働中は pardon コマンドを送信する。
    """
    server = await _get_server(server_id, db)
    player = _validate_player_name(body.get("player", ""))
    is_bedrock = _is_bedrock(server)
    proc = MinecraftManager.get(server_id)
    if is_bedrock:
        player_files_service.remove_ban(server.directory, True, player)
        applied = "live" if proc else "offline"
    elif proc:
        await proc.send_command(f"pardon {player}")
        applied = "live"
    else:
        player_files_service.remove_ban(server.directory, False, player)
        applied = "offline"
    audit_service.record(
        db,
        AuditAction.PLAYER_UNBAN,
        actor=current_user,
        target=player,
        detail={"applied": applied},
        server_id=server_id,
    )
    await db.commit()
    return {"message": "i18n:players_api.unbanned", "applied": applied}


@router.get("/{server_id}/ops")
async def get_ops(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_READ))],
):
    """
    EN: Retrieve operator entries from ops.json (Java) or permissions.json (Bedrock).
    JA: ops.json（Java）または permissions.json（Bedrock）から OP 権限保持者一覧を取得する。
    """
    server = await _get_server(server_id, db)
    data = player_files_service.list_ops(server.directory, _is_bedrock(server))
    return {"ops": data}


@router.post("/{server_id}/op")
async def op_player(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_OP))],
):
    """
    EN: Grant operator privileges to a player.
    JA: プレイヤーにサーバーオペレーター（OP）権限を付与する。
    """
    server = await _get_server(server_id, db)
    player = _validate_player_name(body.get("player", ""))
    is_bedrock = _is_bedrock(server)
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.send_command(f"op {_format_cmd_player(player, is_bedrock)}")
        applied = "live"
    else:
        ok = await player_files_service.add_op(server.directory, is_bedrock, player)
        if not ok:
            raise HTTPException(400, detail="i18n:players_api.op_failed")
        applied = "offline"
    audit_service.record(
        db,
        AuditAction.PLAYER_OP,
        actor=current_user,
        target=player,
        detail={"applied": applied},
        server_id=server_id,
    )
    await db.commit()
    return {"message": "i18n:players_api.op_given", "applied": applied}


@router.post("/{server_id}/deop")
async def deop_player(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_OP))],
):
    """
    EN: Revoke operator privileges from a player.
    JA: プレイヤーからサーバーオペレーター（OP）権限を剥奪する。
    """
    server = await _get_server(server_id, db)
    player = _validate_player_name(body.get("player", ""))
    is_bedrock = _is_bedrock(server)
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.send_command(f"deop {_format_cmd_player(player, is_bedrock)}")
        applied = "live"
    else:
        ok = player_files_service.remove_op(server.directory, is_bedrock, player)
        if not ok:
            raise HTTPException(400, detail="i18n:players_api.deop_failed")
        applied = "offline"
    audit_service.record(
        db,
        AuditAction.PLAYER_DEOP,
        actor=current_user,
        target=player,
        detail={"applied": applied},
        server_id=server_id,
    )
    await db.commit()
    return {"message": "i18n:players_api.op_removed", "applied": applied}


@router.post("/{server_id}/kick")
async def kick_player(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission(PLAYER_KICK))],
):
    """
    EN: Kick a player from an active server. Skipped if the server is stopped.
    JA: 起動中サーバーからプレイヤーをキックする（停止中は不要なためスキップ）。
    """
    # EN: Kicking is an in-memory transient action without persistence; return skipped if stopped.
    # JA: キックは揮発性のセッション切断操作であり永続化対象外のため、停止中はスキップを返す。
    proc = MinecraftManager.get(server_id)
    if proc:
        player = _validate_player_name(body.get("player", ""))
        reason = _validate_reason(body.get("reason", ""))
        cmd = f"kick {player} {reason}".strip()
        await proc.send_command(cmd)
        audit_service.record(
            db,
            AuditAction.PLAYER_KICK,
            actor=current_user,
            target=player,
            detail={"applied": "live", "reason": reason},
            server_id=server_id,
        )
        await db.commit()
        return {"message": "i18n:players_api.kicked", "applied": "live"}
    return {"message": "i18n:players_api.kicked", "applied": "skipped"}
