# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft server management router.
JA: Minecraftサーバー管理ルーター。

Provides REST endpoints for server creation, lifecycle management (start/stop/restart/kill),
configuration updates (server.properties synchronization, RCON, Java runtime mapping),
download previews across supported server types (Vanilla, Paper, Forge, Fabric, Bedrock, etc.),
and server process monitoring.
"""

import asyncio
import glob
import os
import platform
import re
import tempfile

# EN: Used to record server last started timestamp.
# JA: サーバー最終起動日時の記録用。
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any, Dict, List, Optional

import httpx
import psutil
from core.config import settings

# EN: Encryption for RCON passwords (plain text DB storage prohibited).
# JA: RCON パスワードの暗号化（平文 DB 保存禁止）。
from core.crypto import encrypt_str
from core.dependencies import CurrentUser, DbSession, ReauthDep

# EN: URL escape utility for i18n parameters.
# JA: i18n パラメタの URL エスケープユーティリティ。
from core.i18n_helper import _i18n_param
from core.logging import get_logger

# EN: Permission checks combining global and server-scoped rights.
# JA: グローバル権限およびサーバースコープ検査を組み合わせた権限検証。
from core.security import (
    require_any_permission,
    require_permission,
    require_server_permission,
)
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile

# EN: FileResponse and StreamingResponse imports for serving server icons and log archive downloads.
# JA: 認証付きブラウザ要求に対する server-icon.png およびログアーカイブ配信用のレスポンスクラス。
from fastapi.responses import FileResponse, StreamingResponse
from models import MinecraftServer, ServerTag, User
from pydantic import BaseModel
from schemas import (
    DimensionResetRequest,
    DownloadPreviewOut,
    DownloadPreviewRequest,
    LaunchPreviewOut,
    LaunchPreviewRequest,
    ServerCloneRequest,
    ServerCreate,
    ServerDiscordCustomizationConfig,
    ServerOut,
    ServerPropertiesResponse,
    ServerPropertiesUpdate,
    ServerReorderRequest,
    ServerResourceLimitsUpdate,
    ServerTypeMetadataOut,
    ServerTypesCatalogOut,
    ServerUpdate,
    ServerUpgradeRequest,
    ServerWorldInfoOut,
    WorldResetBackupOut,
    WorldRestoreResetRequest,
)

# EN: Record server lifecycle events for audit and event correlation.
# JA: 監査およびイベント相関のためのサーバーライフサイクルイベントを記録する。
from services import alert_events as alertevt

# EN: Used for evaluating server-level scope in list filtering.
# JA: 一覧フィルタリングにおけるサーバースコープ評価に使用。
from services import crash_guard_service, file_upload_service, lifecycle_guard, server_removal
from services import permission_service as perms

# EN: Administrative notifications for critical operations (server deletion / force kill).
# JA: 高危険操作（サーバー削除 / 強制停止）の管理者通知。
from services import security_notification_service as secnotify
from services import server_lifecycle_service as _lifecycle_svc

# EN: Server lifecycle events notification shown in the notification center
# (start / stop / restart / force kill / delete / create).
# JA: 通知センターへ表示するサーバーライフサイクルイベント通知
# (起動 / 停止 / 再起動 / 強制停止 / 削除 / 新規構築)。
from services import server_notification_service as srvnotify
from services.audit_service import AuditAction
from services.crash_analysis_service import analyze_log_file
from services.java_manager import (
    ensure_java,
    resolve_java_path_for_version,
)

# EN: Command generator shared between actual launch and preview.
# JA: 実起動コマンドと設定画面プレビューで共有する起動ファイル実在判定ヘルパー。
from services.launch_command import (
    _bedrock_default_exe,
    build_launch_preview,
)
from services.launch_command import (
    launch_file_exists as _launch_file_exists,
)
from services.minecraft import MinecraftManager
from services.minecraft_control import (
    _NON_EULA_TYPES,
    build_process_for_server,
    find_active_port_conflict,
    find_conflicting_port_number,
)
from services.neoforge_version import (
    derive_mc_version as _neoforge_derive_mc_version,
)
from services.neoforge_version import (
    mc_version_sort_key as _neoforge_mc_sort_key,
)
from services.path_safety import safe_join
from services.server_download import (
    ALLOWED_SERVER_TYPES,
    SERVER_CATEGORIES,
    SERVER_CATEGORY_MAP,
    SERVER_TYPE_LABELS,
    SERVER_TYPES_BY_CATEGORY,
    InvalidDownloadRequestError,
    VersionNotFoundError,
    _download_jar_for_server,
    default_jar_filename_for_type,
    extract_filename_from_resolved_url,
    fetch_bedrock_connect_versions,
    fetch_bedrock_release_info,
    fetch_bungeecord_versions,
    fetch_folia_builds,
    fetch_folia_versions,
    fetch_geyser_builds,
    fetch_geyser_versions,
    fetch_mc_xbox_broadcast_versions,
    fetch_paper_builds,
    fetch_paper_versions,
    fetch_purpur_builds,
    fetch_purpur_versions,
    fetch_velocity_builds,
    fetch_velocity_versions,
    fetch_viaproxy_versions,
    fetch_waterdogpe_versions,
    fetch_youer_builds,
    fetch_youer_versions,
    get_server_category,
    normalize_bedrock_version,
    resolve_download_url,
)
from services.server_download_jobs import (
    cancel_server_download_job,
    cleanup_stale_part_files,
    is_server_download_running,
    spawn_server_download_job,
    supersede_failed_server_notifications,
)
from services.server_group_service import announce_disabled, group_labels, leave_group, reload_automations
from services.server_logs_service import (
    DEFAULT_TAIL_LINES,
    MAX_READ_LINES,
    list_server_logs,
    prepare_server_log_download,
    read_server_log,
    validate_and_resolve_log_path,
)
from services.server_order_service import (
    next_server_sort_order,
    reorder_servers,
    server_order_clauses,
)
from services.server_properties import (
    # EN: Helper for Java §-encoded MOTD and Bedrock server-name.
    encode_java_motd_for_properties,
    normalize_bedrock_server_name,
    read_server_properties_max_players,
    sync_properties_to_db,
)

# EN: Centralized logic for server.properties synchronization.
#   sync_server_properties   : DB -> server.properties (作成/更新の双方に対応)
#   sync_properties_to_db    : server.properties -> DB (手動編集の取り込み)
from services.server_properties import (
    sync_server_properties as _sync_server_properties_impl,
)
from services.task_manager import TaskManager
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.background import BackgroundTask

router = APIRouter()
logger = get_logger(__name__)

# ──────────────────────────────────────────────
# 定数
# ──────────────────────────────────────────────
# ALLOWED_SERVER_TYPES (全 11 種類) とカテゴリ定義は services.server_download を単一ソースとする。

# EN: Fabric loader/installer metadata used during installation only.
# JVM 引数 (起動コマンド) に混入させない。 jvm_args に埋め込まれた旧データを除去するために使う。
_FABRIC_META_PREFIXES = ("fabric_loader=", "fabric_installer=")


def _clean_fabric_meta_from_jvm_args(jvm_args: Optional[str]) -> str:
    """
    EN: Remove fabric_loader= and fabric_installer= metadata tokens from JVM args string.
    JA: jvm_args から fabric_loader= / fabric_installer= トークンを除去した文字列を返す。
    """
    if not jvm_args:
        return ""
    tokens = [t for t in str(jvm_args).split() if not any(t.startswith(p) for p in _FABRIC_META_PREFIXES)]
    return " ".join(tokens)


# ──────────────────────────────────────────────
# ユーティリティ
# ──────────────────────────────────────────────


def _next_port_for_type(stype: str, used: list[int]) -> int:
    """
    EN: Return next available port starting from the edition-specific default port.
    JA: エディション固有の既定ポートを起点として次の空きポート番号を返す。
    """
    stype_lower = (stype or "").lower()
    if stype_lower in ("bedrock", "geyser_standalone", "bedrock_connect", "waterdogpe"):
        base_port = 19132
    elif stype_lower in ("velocity", "bungeecord"):
        base_port = 25577
    elif stype_lower == "viaproxy":
        base_port = 25568
    else:
        base_port = 25565

    port = base_port
    while port in used:
        port += 1
    return port


def _next_java_port(used: list[int]) -> int:
    """
    EN: Return next available port for Java servers starting from 25565.
    JA: Java版サーバー用の次の空きポート番号を返す（25565起点）。
    """
    return _next_port_for_type("vanilla", used)


def _next_bedrock_port(used: list[int]) -> int:
    """
    EN: Return next available port for Bedrock servers starting from 19132.
    JA: Bedrock版サーバー用の次の空きポート番号を返す（19132起点）。
    """
    return _next_port_for_type("bedrock", used)


async def _log_audit(db, user, action, target, detail="", ip="", server_id=None):
    """
    EN: Record server lifecycle and configuration operations through the centralized audit service.
    JA: サーバーのライフサイクルおよび設定変更操作を一元監査サービス経由で記録する。
    """
    from services import audit_service

    audit_service.record(
        db,
        action,
        actor=user,
        target=target,
        detail=detail,
        ip_address=ip or "",
        server_id=server_id,
    )


def _check_jar_ready(server: MinecraftServer) -> bool:
    if not server.directory:
        return False
    if server.server_type == "bedrock":
        # EN: Bedrock official binaries do not run under Termux environment.
        # jar_ready を False に倒して UI 側で開始不可とする。
        from core.platform_utils import is_termux

        if is_termux():
            return False
        # EN: Unified existence check using explicit launch file or OS default executable name.
        # JA: 明示設定または OS 既定の実行ファイル名を用いて起動ファイルの存在を検証する。
        return _launch_file_exists(
            server.directory,
            "bedrock",
            (getattr(server, "launch_file", "") or "").strip(),
            _bedrock_default_exe(),
        )
    if server.server_type in ("forge", "neoforge"):
        # EN: Forge/NeoForge support argfile or run scripts.
        # run.sh / run.bat 経由で起動するため、起動ファイル (jar) そのものは不要。
        # この 2 タイプでは「argfile または run スクリプトが存在するか」で起動可否を判定し、
        # 起動ファイル名の実在チェックは行わない (argfile 内のライブラリパスが実体)。
        arg_name = "win_args.txt" if platform.system().lower() == "windows" else "unix_args.txt"
        if server.server_type == "forge":
            sub = ("libraries", "net", "minecraftforge", "forge")
        else:
            sub = ("libraries", "net", "neoforged", "neoforge")
        if glob.glob(os.path.join(server.directory, *sub, "*", arg_name)):
            return True
        run_script = "run.bat" if platform.system().lower() == "windows" else "run.sh"
        return os.path.isfile(os.path.join(server.directory, run_script))

    # EN: Prioritize configured launch_file when checking existence.
    # EN: Unified existence check using launch_file_exists.
    return _launch_file_exists(
        server.directory,
        server.server_type,
        (getattr(server, "launch_file", "") or "").strip(),
        server.jar_file,
    )


def _dir_exists(server: MinecraftServer) -> bool:
    return bool(server.directory) and os.path.isdir(server.directory)


def _get_bedrock_version(server_dir: str) -> Optional[str]:
    vf = os.path.join(server_dir, ".bedrock_version")
    if os.path.isfile(vf):
        try:
            with open(vf, encoding="utf-8") as f:
                return f.read().strip()
        except Exception:  # noqa: BLE001
            pass
    return None


def _parse_server_discord_config(raw_json: str) -> Dict[str, Any]:
    from services.discord_service import parse_server_discord_config

    return parse_server_discord_config(raw_json).model_dump()


async def _load_linked_bot_credentials(
    db: AsyncSession,
    servers: List[MinecraftServer],
) -> Dict[str, Any]:
    from models import DiscordCredentialSet

    cred_ids = [
        str(cid)
        for s in servers
        if (cid := getattr(s, "discord_bot_credential_id", None))
    ]
    if not cred_ids:
        return {}
    res = await db.execute(select(DiscordCredentialSet).where(DiscordCredentialSet.id.in_(cred_ids)))
    return {str(c.id): c for c in res.scalars().all()}


def _known_player_count(server_id: str) -> Optional[int]:
    """
    EN: Player count already collected by the metrics loop. The list is polled often, so servers are not asked again.
    JA: メトリクス収集が取得済みの参加人数。一覧は頻繁に読み込まれるため、サーバーへ改めて問い合わせない。
    """
    from services.metrics_service import get_cached_player_snapshot, get_latest_metrics

    count = (get_cached_player_snapshot(server_id) or {}).get("count")
    if count is None:
        count = get_latest_metrics(server_id).get("player_count")
    return None if count is None else int(count)


def _server_to_dict(server: MinecraftServer, *, bot_cred: Optional[Any] = None) -> Dict[str, Any]:
    ghost = not _dir_exists(server)
    bv = None
    if server.server_type == "bedrock":
        bv = _get_bedrock_version(server.directory) if server.directory else None
        if not bv:
            bv = normalize_bedrock_version(server.mc_version) or None
    cred_id = str(getattr(server, "discord_bot_credential_id", "") or "").strip() or None
    direct_tok_set = bool(getattr(server, "discord_bot_token", "") or "")
    cred_valid_obj = (
        bot_cred
        if (
            cred_id
            and bot_cred is not None
            and str(getattr(bot_cred, "id", "")) == cred_id
            and getattr(bot_cred, "kind", "") == "bot"
        )
        else None
    )
    if cred_id:
        tok_source = "credential"
        tok_set = bool(
            cred_valid_obj is not None
            and getattr(cred_valid_obj, "is_enabled", False)
            and getattr(cred_valid_obj, "secret_value", "")
        )
    elif direct_tok_set:
        tok_source = "direct"
        tok_set = True
    else:
        tok_source = "none"
        tok_set = False
    return {
        "id": server.id,
        "name": server.name,
        "display_name": server.display_name,
        "server_type": server.server_type,
        "category": get_server_category(server.server_type) or "official",
        "mc_version": server.mc_version,
        "java_version": server.java_version,
        "port": server.port,
        # EN: Secondary port (server-portv6 for Bedrock, query.port for Java).
        # JA: サブポート (Bedrock=server-portv6 / Java=query.port)。未設定 (None) 時は自動割当を示す。
        "port_secondary": server.port_secondary,
        "metrics_retention_days": getattr(server, "metrics_retention_days", None),
        "memory_max_mb": getattr(server, "memory_max_mb", None),
        "cpu_quota_percent": getattr(server, "cpu_quota_percent", None),
        "max_memory": server.max_memory,
        "min_memory": server.min_memory,
        # EN: Return clean JVM arguments stripped of Fabric metadata for settings display.
        "jvm_args": _clean_fabric_meta_from_jvm_args(server.jvm_args),
        # EN: Return Fabric loader/installer versions in dedicated fields.
        "fabric_loader_version": getattr(server, "fabric_loader_version", "") or "",
        "fabric_installer_version": getattr(server, "fabric_installer_version", "") or "",
        "jar_file": server.jar_file,
        # EN: Launch file name (JAR file for Java, executable for Bedrock).
        # 旧データ (NULL/空) は jar_file にフォールバックして返す。
        "launch_file": (getattr(server, "launch_file", "") or "").strip() or server.jar_file,
        "status": "lost" if ghost else server.status,
        "auto_restart": server.auto_restart,
        "auto_start_on_boot": bool(getattr(server, "auto_start_on_boot", False)),
        "auto_restart_on_crash": bool(getattr(server, "auto_restart_on_crash", False) or server.auto_restart),
        "max_crash_restarts": int(getattr(server, "max_crash_restarts", 3) or 3),
        "crash_restart_delay_sec": int(getattr(server, "crash_restart_delay_sec", 10) or 10),
        "crash_guard_state": server.crash_guard_state or crash_guard_service.STATE_CLOSED,
        "eula_accepted": server.eula_accepted,
        "jar_ready": False if ghost else _check_jar_ready(server),
        "ghost": ghost,
        "motd": server.motd,
        "discord_channel_id": server.discord_channel_id,
        "discord_webhook_url": getattr(server, "discord_webhook_url", "") or "",
        "discord_auto_start_mode": getattr(server, "discord_auto_start_mode", "backend_boot") or "backend_boot",
        "discord_chat_relay_enabled": bool(getattr(server, "discord_chat_relay_enabled", True)),
        "discord_allowed_role_ids": getattr(server, "discord_allowed_role_ids", "") or "",
        "discord_bot_token_set": tok_set,
        "discord_bot_token_source": tok_source,
        "discord_bot_credential_id": cred_id,
        "discord_bot_credential_name": getattr(cred_valid_obj, "name", None) if cred_valid_obj is not None else None,
        "discord_bot_credential_scope": getattr(cred_valid_obj, "scope", None) if cred_valid_obj is not None else None,
        "discord_bot_credential_enabled": (
            bool(getattr(cred_valid_obj, "is_enabled", False)) if cred_valid_obj is not None else (False if cred_id else None)
        ),
        "discord_bot_credential_default_channel_id": (
            (getattr(cred_valid_obj, "default_channel_id", "") or "").strip() if cred_valid_obj is not None else ""
        ),
        "discord_config": _parse_server_discord_config(getattr(server, "discord_config_json", "") or ""),
        "dynmap_url": server.dynmap_url,
        "created_at": server.created_at,
        "bedrock_version": bv,
        # EN: Server last started timestamp (None if never started).
        "last_started_at": server.last_started_at,
        # EN: RCON configuration; returns configured flag without leaking password.
        "rcon_enabled": bool(getattr(server, "rcon_enabled", False)),
        "rcon_port": getattr(server, "rcon_port", None),
        "rcon_password_set": bool(getattr(server, "rcon_password", "") or ""),
        "maintenance_mode": bool(getattr(server, "maintenance_mode", False)),
        # EN: Flag indicating whether a custom server-icon.png exists in the server directory.
        # JA: サーバーディレクトリにカスタム server-icon.png が存在するかどうかを示すフラグ。
        "has_custom_icon": bool(
            not ghost and server.directory and os.path.isfile(os.path.join(server.directory, "server-icon.png"))
        ),
        "sort_order": int(getattr(server, "sort_order", 0) or 0),
        "group_id": getattr(server, "group_id", None),
        "group_position": int(getattr(server, "group_position", 0) or 0),
    }


# EN: Bedrock launch_file and jar_file normalization.
# Bedrock には jar_file 概念が存在しないため空文字とし、起動ファイルは
# OS 既定 (bedrock_server[.exe]) へ正規化する。ユーザーが明示指定した
# カスタム名 (自己差し替えバイナリ名) は尊重する。
def _normalize_bedrock_launch(launch_file: str) -> str:
    lf = (launch_file or "").strip()
    if not lf or lf == "server.jar":
        return _bedrock_default_exe()
    return lf


# ──────────────────────────────────────────────
# server.properties 同期
# ──────────────────────────────────────────────
# EN: Synchronizer implementation centralized in services/server_properties.py.
# ここには互換性を保つ薄いラッパーのみを残す。
# Bedrock 版の server-portv6、Java 版の server-port/query.port、MOTD の同期に対応する。


def _sync_server_properties(
    server_dir: str,
    port: int,
    *,
    server_type: str = "",
    motd: Optional[str] = None,
    port_secondary: Optional[int] = None,
    create: bool = False,
) -> None:
    """
    EN: Adapter wrapper synchronizing server.properties using raw directory and port parameters.
    JA: ディレクトリとポート番号の直接指定で server.properties を同期するアダプターラッパー。
    """

    class _ServerShim:
        """
        EN: Lightweight shim exposing attributes required by server_properties synchronizer.
        JA: server_properties 同期処理が必要とする属性のみを持つ軽量シムオブジェクト。
        """

        # EN: Include mc_version for Java MOTD escaping rules on version <= 1.19.
        __slots__ = ("directory", "port", "server_type", "motd", "name", "port_secondary", "mc_version")

        def __init__(
            self, directory: str, port: int, server_type: str, motd: Optional[str], port_secondary: Optional[int]
        ):
            self.directory = directory
            self.port = port
            self.server_type = server_type
            self.motd = motd
            self.port_secondary = port_secondary
            # シム経路では MC バージョン不明 → 空文字 (安全側=エスケープで保存)
            self.mc_version = ""
            self.name = os.path.basename(directory.rstrip(os.sep)) or directory

    _sync_server_properties_impl(
        _ServerShim(server_dir, int(port), server_type, motd, port_secondary),
        create=create,
    )


def _sync_server_properties_for(server: MinecraftServer, *, create: bool = True) -> None:
    """
    EN: Synchronize server.properties from a MinecraftServer database record.
    JA: MinecraftServer レコード全体の属性を用いて server.properties を同期する。
    """
    if not server.directory:
        return
    _sync_server_properties_impl(server, create=create)


@router.get("/mc-versions")
async def get_mc_versions(*, current_user: CurrentUser):
    """
    EN: Fetch Minecraft versions manifest from Mojang official API.
    JA: Mojang 公式 API から Minecraft バージョン一覧（リリース・スナップショット）を取得する。
    """
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            resp = await client.get("https://launchermeta.mojang.com/mc/game/version_manifest_v2.json")
            resp.raise_for_status()
            data = resp.json()
        latest = data.get("latest", {})
        versions = [
            {
                "id": v["id"],
                "type": v.get("type", "release"),
                "url": v.get("url", ""),
            }
            for v in data.get("versions", [])
        ]
        return {
            "latest_release": latest.get("release", ""),
            "latest_snapshot": latest.get("snapshot", ""),
            "versions": versions,  # 全量（バージョン数に上限なし）
        }
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Failed to fetch Mojang versions: {e}")
        # フォールバック: API 呼び出し失敗時も UI を動作させるため最低限を返す
        fallback = [
            "1.21.11",
            "1.21.10",
            "1.21.8",
            "1.21.7",
            "1.21.4",
            "1.21.3",
            "1.21.1",
            "1.21",
            "1.20.6",
            "1.20.4",
            "1.20.2",
            "1.20.1",
            "1.20",
            "1.19.4",
            "1.19.2",
            "1.18.2",
            "1.17.1",
            "1.16.5",
            "1.15.2",
            "1.14.4",
            "1.13.2",
            "1.12.2",
            "1.11.2",
            "1.10.2",
            "1.9.4",
            "1.8.9",
            "1.7.10",
        ]
        return {
            "latest_release": fallback[0],
            "latest_snapshot": "",
            "versions": [{"id": v, "type": "release", "url": ""} for v in fallback],
        }


@router.get("/paper-versions")
async def get_paper_versions(*, current_user: CurrentUser):
    """
    EN: Fetch supported Minecraft versions for PaperMC from PaperMC API.
    JA: PaperMC API から対応する Minecraft バージョン一覧を取得する。
    """
    try:
        versions = await fetch_paper_versions()
        stable = [
            v for v in versions if not any(x in v.lower() for x in ["-rc", "-pre", "-snapshot", "-alpha", "-beta"])
        ]
        return {
            "versions": versions,
            "stable_versions": stable if stable else versions,
            "latest": stable[0] if stable else (versions[0] if versions else ""),
        }
    except Exception as e:  # noqa: BLE001
        logger.warning("Paper versions API error: %s", e)
        raise HTTPException(502, detail=f"PaperMC API error: {e}") from None


@router.get("/paper-builds")
async def get_paper_builds(*, mc_version: str, current_user: CurrentUser):
    """
    EN: Fetch available PaperMC builds for a specific Minecraft version.
    JA: 指定された Minecraft バージョンの PaperMC ビルド一覧を取得する。
    """
    target_ver = (mc_version or "").strip()
    try:
        return await fetch_paper_builds(target_ver)
    except Exception as e:  # noqa: BLE001
        logger.warning("Paper builds API error for %s: %s", target_ver, e)
        raise HTTPException(502, detail=f"PaperMC API error: {e}") from None


@router.get("/forge-versions")
async def get_forge_versions(
    *,
    mc_version: str,
    current_user: CurrentUser,
):
    """
    EN: Fetch Forge builds for a Minecraft version from Forge Maven metadata.
    JA: Forge Maven メタデータから指定 Minecraft バージョンの Forge ビルド一覧を取得する。
    """
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            resp = await client.get("https://maven.minecraftforge.net/net/minecraftforge/forge/maven-metadata.xml")
            resp.raise_for_status()
            xml_text = resp.text

        import xml.etree.ElementTree as ET

        root = ET.fromstring(xml_text)
        # versioning/versions/version
        versioning = root.find("versioning")
        if versioning is None:
            raise ValueError("No <versioning> in maven-metadata.xml")
        versions_el = versioning.find("versions")
        all_versions = [v.text for v in versions_el.findall("version") if v.text]

        # フォーマット: "{mc_version}-{build}" 例: "1.21-51.0.33"
        def _ver_key(full: str) -> tuple:
            parts = full.split("-", 1)
            if len(parts) < 2:
                return (0, 0, 0, 0)
            build = parts[1]
            try:
                return tuple(int(x) for x in build.split("."))
            except Exception:  # noqa: BLE001
                return (0, 0, 0, 0)

        # mc_version に合致するもの抽出（完全一致 + 前方一致）
        matched = [v for v in all_versions if v == f"{mc_version}-" or v.startswith(f"{mc_version}-")]
        matched.sort(key=_ver_key, reverse=True)

        if not matched:
            return {"versions": [], "latest": None, "recommended": None}

        latest = matched[0]

        # build 番号部分のみ返す (例: "1.21-51.0.33" → "51.0.33")
        def _build_only(full: str) -> str:
            parts = full.split("-", 1)
            return parts[1] if len(parts) == 2 else full

        return {
            "versions": [_build_only(v) for v in matched],
            "latest": _build_only(latest),
            "recommended": _build_only(matched[-1]) if len(matched) > 1 else _build_only(latest),
        }
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, detail=f"Forge metadata fetch error: {e}") from None


# ──────────────────────────────────────────────
# NeoForge バージョン一覧取得
# ──────────────────────────────────────────────
# NeoForge は NeoForged Maven 上で配布されている。
# maven-metadata.xml に <version> ノードがフラットに並んでおり、
# 各 version は "<MC_MINOR>.<NF_BUILD>(-prerelease)?" のような形式となる。
# 例:
#   21.1.95         → MC 1.21.1 系
#   21.4.123-beta   → MC 1.21.4 系 (prerelease)
#   20.4.237        → MC 1.20.4 系
#
# UI のドリルダウンは「MC バージョン → NeoForge バージョン」とするため、
# version から MC バージョンを導出した上で MC 単位にグルーピングして返す。
@router.get("/neoforge-versions")
async def get_neoforge_versions(
    *,
    current_user: CurrentUser,
):
    """
    EN: Fetch NeoForge releases from NeoForged Maven, grouped by Minecraft version.
    JA: NeoForged Maven から NeoForge バージョン一覧を取得し、Minecraft バージョンごとに分類して返す。
    """
    META_URL = "https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml"
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            resp = await client.get(META_URL)
            resp.raise_for_status()
            xml_text = resp.text
    except httpx.HTTPError as e:
        logger.warning(f"NeoForge metadata HTTP error: {e}")
        raise HTTPException(502, detail=f"NeoForge metadata fetch error: {e}") from None
    except Exception as e:  # noqa: BLE001
        logger.warning(f"NeoForge metadata fetch failed: {e}")
        raise HTTPException(502, detail=f"NeoForge metadata fetch error: {e}") from None

    try:
        import xml.etree.ElementTree as ET

        root = ET.fromstring(xml_text)
        versioning = root.find("versioning")
        if versioning is None:
            raise ValueError("No <versioning> in NeoForge maven-metadata.xml")
        versions_el = versioning.find("versions")
        if versions_el is None:
            raise ValueError("No <versions> in NeoForge maven-metadata.xml")
        raw_versions = [v.text for v in versions_el.findall("version") if v.text]
    except Exception as e:  # noqa: BLE001
        logger.warning(f"NeoForge metadata parse error: {e}")
        raise HTTPException(502, detail=f"NeoForge metadata parse error: {e}") from None

    # NeoForge version → Minecraft version 変換は新旧系列で規則が分かれる。
    # 詳細は services/neoforge_version.py を参照。
    #   旧系列 (NF major < 26): 21.1.95       -> 1.21.1
    #   新系列 (NF major >= 26, calver): 26.1.0.5-beta -> 26.1 / 26.1.2.71 -> 26.1.2
    _derive_mc_version = _neoforge_derive_mc_version

    def _is_stable(v: str) -> bool:
        # ハイフン以降に alpha / beta / rc / pre / snapshot 等が入っていれば prerelease 扱い。
        if "-" not in v:
            return True
        return False

    def _ver_sort_key(v: str) -> tuple:
        # "21.4.123-beta" を (21,4,123, 0) のようにソート、beta は同 build より古い扱い。
        main, _, _suffix = v.partition("-")
        nums = []
        for p in main.split("."):
            try:
                nums.append(int(p))
            except ValueError:
                nums.append(0)
        # prerelease を main より小さく扱う (安定版を上位に)
        return tuple(nums) + (1 if not _suffix else 0,)

    items = []
    for v in raw_versions:
        mc_ver = _derive_mc_version(v)
        if not mc_ver:
            continue
        items.append(
            {
                "version": v,
                "mc_version": mc_ver,
                "stable": _is_stable(v),
            }
        )
    items.sort(key=lambda it: _ver_sort_key(it["version"]), reverse=True)

    # MC ごとにグルーピング
    by_mc: Dict[str, list] = {}
    for it in items:
        by_mc.setdefault(it["mc_version"], []).append(
            {
                "version": it["version"],
                "stable": it["stable"],
            }
        )

    # 旧系列 ("1.21.1") と新系列 ("26.1", "26.1.2") を同じ尺度で並べるソートキー。
    # services/neoforge_version.mc_version_sort_key は "1." prefix を落として
    # 数値タプル化するため、新系列 (>=26) が旧系列より大きくなる = 降順で先頭に来る。
    mc_versions = sorted(by_mc.keys(), key=_neoforge_mc_sort_key, reverse=True)
    latest_stable = next((it["version"] for it in items if it["stable"]), None)

    return {
        "versions": items,
        "mc_versions": mc_versions,
        "by_mc_version": by_mc,
        "latest_stable": latest_stable,
    }


@router.get("/fabric-versions")
async def get_fabric_versions(
    *,
    mc_version: str,
    current_user: CurrentUser,
):
    """
    EN: Fetch Fabric loader and installer version lists for a Minecraft version.
    JA: Fabric 公式メタ API から指定 Minecraft バージョンのローダー・インストーラー一覧を取得する。
    """
    from services.server_download import InvalidDownloadRequestError, _validate_version_token

    try:
        safe_mc_version = _validate_version_token(mc_version, "mc_version")
    except InvalidDownloadRequestError as exc:
        raise HTTPException(400, detail=str(exc)) from None

    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            loaders_resp = await client.get(
                f"https://meta.fabricmc.net/v2/versions/loader/{safe_mc_version}",
            )
            loaders_resp.raise_for_status()
            raw_loaders = loaders_resp.json()

            installer_resp = await client.get(
                "https://meta.fabricmc.net/v2/versions/installer",
            )
            installer_resp.raise_for_status()
            raw_installers = installer_resp.json()

        loaders = [
            {
                "version": entry["loader"]["version"],
                "stable": entry["loader"].get("stable", True),
            }
            for entry in raw_loaders
            if "loader" in entry
        ]
        installers = [
            {
                "version": i["version"],
                "stable": i.get("stable", True),
            }
            for i in raw_installers
        ]
        return {"loaders": loaders, "installers": installers}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, detail=f"Fabric API error: {e}") from None


# ──────────────────────────────────────────────
# サーバー種別カタログ / 新規サーバーアプリ バージョン一覧 / 統一ダウンロード URL プレビュー
# ──────────────────────────────────────────────
@router.get("/server-types", response_model=ServerTypesCatalogOut)
async def get_server_types_catalog(*, current_user: CurrentUser):
    """
    EN: Return supported server types catalog with categories and display labels.
    JA: サポートされる全サーバー種別のカタログとカテゴリ定義および表示ラベルを返す。
    """
    types_list = [
        ServerTypeMetadataOut(
            server_type=stype,
            category=cat,
            label=SERVER_TYPE_LABELS.get(stype, stype),
        )
        for cat in SERVER_CATEGORIES
        for stype in SERVER_TYPES_BY_CATEGORY.get(cat, ())
    ]
    return ServerTypesCatalogOut(
        categories=list(SERVER_CATEGORIES),
        by_category={cat: list(SERVER_TYPES_BY_CATEGORY.get(cat, ())) for cat in SERVER_CATEGORIES},
        category_map=dict(SERVER_CATEGORY_MAP),
        types=types_list,
    )


@router.get("/purpur-versions")
async def get_purpur_versions(*, current_user: CurrentUser):
    """
    EN: Fetch supported Minecraft versions for Purpur server software.
    JA: Purpur の対応 Minecraft バージョン一覧を新しい順で取得する。
    """
    try:
        versions = await fetch_purpur_versions()
        return {
            "versions": versions,
            "latest": versions[0] if versions else "",
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Purpur versions API error: %s", exc)
        raise HTTPException(502, detail=f"Purpur API error: {exc}") from None


@router.get("/purpur-builds")
async def get_purpur_builds(
    *,
    mc_version: Optional[str] = None,
    version: Optional[str] = None,
    current_user: CurrentUser,
):
    """
    EN: Fetch Purpur build numbers and latest release for a Minecraft version.
    JA: 指定された Minecraft バージョンの Purpur ビルド番号一覧と最新ビルドを取得する。
    """
    target_ver = (version or mc_version or "").strip()
    try:
        return await fetch_purpur_builds(target_ver)
    except InvalidDownloadRequestError as exc:
        raise HTTPException(400, detail=str(exc)) from None
    except VersionNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Purpur builds API error for %s: %s", target_ver, exc)
        raise HTTPException(502, detail=f"Purpur API error: {exc}") from None


@router.get("/folia-versions")
async def get_folia_versions(*, current_user: CurrentUser):
    """
    EN: Fetch supported Minecraft versions for Folia multi-threaded server.
    JA: Folia サーバーが対応する Minecraft バージョン一覧を新しい順で取得する。
    """
    try:
        versions = await fetch_folia_versions()
        stable = [
            v for v in versions if not any(x in v.lower() for x in ["-rc", "-pre", "-snapshot", "-alpha", "-beta"])
        ]
        return {
            "versions": versions,
            "stable_versions": stable if stable else versions,
            "latest": stable[0] if stable else (versions[0] if versions else ""),
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Folia versions API error: %s", exc)
        raise HTTPException(502, detail=f"Folia API error: {exc}") from None


@router.get("/folia-builds")
async def get_folia_builds(
    *,
    mc_version: Optional[str] = None,
    version: Optional[str] = None,
    current_user: CurrentUser,
):
    """
    EN: Fetch Folia builds for a specific Minecraft version.
    JA: 指定された Minecraft バージョンの Folia ビルド一覧を取得する。
    """
    target_ver = (version or mc_version or "").strip()
    if not target_ver:
        return {"builds": [], "latest": None}
    try:
        return await fetch_folia_builds(target_ver)
    except InvalidDownloadRequestError as exc:
        raise HTTPException(400, detail=str(exc)) from None
    except VersionNotFoundError:
        return {"builds": [], "latest": None}
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Folia builds API error for %s: %s", target_ver, exc)
        raise HTTPException(502, detail=f"Folia API error: {exc}") from None


@router.get("/velocity-versions")
async def get_velocity_versions(*, current_user: CurrentUser):
    """
    EN: Fetch supported release versions for Velocity proxy.
    JA: Velocity プロキシのバージョン一覧を新しい順で取得する。
    """
    try:
        versions = await fetch_velocity_versions()
        stable = [
            v for v in versions if not any(x in v.lower() for x in ["-rc", "-pre", "-snapshot", "-alpha", "-beta"])
        ]
        return {
            "versions": versions,
            "stable_versions": stable if stable else versions,
            "latest": stable[0] if stable else (versions[0] if versions else ""),
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Velocity versions API error: %s", exc)
        raise HTTPException(502, detail=f"Velocity API error: {exc}") from None


@router.get("/velocity-builds")
async def get_velocity_builds(
    *,
    version: Optional[str] = None,
    mc_version: Optional[str] = None,
    current_user: CurrentUser,
):
    """
    EN: Fetch available builds for a given Velocity release.
    JA: 指定された Velocity バージョンのビルド一覧を取得する。
    """
    target_ver = (version or mc_version or "").strip()
    if not target_ver:
        return {"builds": [], "latest": None}
    try:
        return await fetch_velocity_builds(target_ver)
    except InvalidDownloadRequestError as exc:
        raise HTTPException(400, detail=str(exc)) from None
    except VersionNotFoundError:
        return {"builds": [], "latest": None}
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Velocity builds API error for %s: %s", target_ver, exc)
        raise HTTPException(502, detail=f"Velocity API error: {exc}") from None


@router.get("/bungeecord-versions")
async def get_bungeecord_versions(*, current_user: CurrentUser):
    """
    EN: Fetch successful build numbers for BungeeCord from SpigotMC Jenkins.
    JA: SpigotMC 公式 Jenkins API から BungeeCord のビルド番号一覧を取得する。
    """
    versions = await fetch_bungeecord_versions()
    latest_numeric = versions[1] if len(versions) > 1 else (versions[0] if versions else "latest")
    return {
        "versions": versions,
        "latest": latest_numeric,
    }


@router.get("/youer-versions")
async def get_youer_versions(*, current_user: CurrentUser):
    """
    EN: Fetch supported Minecraft versions for Youer hybrid server.
    JA: MohistMC 公式 API から Youer ハイブリッドサーバーの対応バージョン一覧を取得する。
    """
    try:
        versions = await fetch_youer_versions()
        return {
            "versions": versions,
            "latest": versions[0] if versions else "",
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Youer versions API error: %s", exc)
        raise HTTPException(502, detail=f"Youer API error: {exc}") from None


@router.get("/youer-builds")
async def get_youer_builds(
    *,
    mc_version: Optional[str] = None,
    version: Optional[str] = None,
    current_user: CurrentUser,
):
    """
    EN: Fetch Youer build list for a given Minecraft version.
    JA: 指定された Minecraft バージョンの Youer ビルド一覧を取得する。
    """
    target_ver = (version or mc_version or "").strip()
    if not target_ver:
        return {"builds": [], "latest": None}
    try:
        builds = await fetch_youer_builds(target_ver)
        return {"builds": builds, "latest": builds[0] if builds else None}
    except InvalidDownloadRequestError as exc:
        raise HTTPException(400, detail=str(exc)) from None
    except VersionNotFoundError:
        return {"builds": [], "latest": None}
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Youer builds API error for %s: %s", target_ver, exc)
        raise HTTPException(502, detail=f"Youer API error: {exc}") from None


@router.get("/bedrock-version")
async def get_bedrock_latest_version(
    *,
    channel: str = Query("stable"),
    current_user: CurrentUser,
):
    """
    EN: Fetch latest Bedrock Dedicated Server version and canonical download URL for stable or preview channel.
    JA: 指定チャンネル（stable / preview）の最新 Bedrock Dedicated Server バージョンと正規ダウンロード URL を取得する。
    """
    eff_channel = "preview" if (channel or "").strip().lower() == "preview" else "stable"
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            stable_info = await fetch_bedrock_release_info(client, channel="stable")
            preview_info = await fetch_bedrock_release_info(client, channel="preview")
        primary = preview_info if eff_channel == "preview" else stable_info
        if not primary:
            raise HTTPException(502, detail="i18n:api.servers.bedrock_manual_url_failed")
        return {
            "version": primary["version"],
            "download_url": primary["download_url"],
            "channel": primary["channel"],
            "source": primary["source"],
            "stable": stable_info,
            "preview": preview_info,
        }
    except HTTPException:
        raise
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Bedrock version lookup failed: %s", str(exc))
        raise HTTPException(502, detail=f"Bedrock version lookup failed: {exc}") from None


@router.get("/geyser-versions")
@router.get("/geyser-standalone-versions")
async def get_geyser_versions(*, current_user: CurrentUser):
    """
    EN: Fetch supported release versions for Geyser standalone proxy.
    JA: Geyser スタンドアロンプロキシの利用可能バージョン一覧を取得する。
    """
    try:
        versions = await fetch_geyser_versions()
        return {
            "versions": versions,
            "latest": versions[0] if versions else "",
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Geyser versions API error: %s", exc)
        return {"versions": ["latest"], "latest": "latest"}


@router.get("/geyser-builds")
@router.get("/geyser-standalone-builds")
async def get_geyser_builds(
    *,
    version: Optional[str] = None,
    mc_version: Optional[str] = None,
    current_user: CurrentUser,
):
    """
    EN: Fetch available builds for a given Geyser release version.
    JA: 指定された Geyser バージョンの利用可能ビルド一覧を取得する。
    """
    target_ver = (version or mc_version or "").strip()
    try:
        data = await fetch_geyser_builds(target_ver)
        return data
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Geyser builds API error for %s: %s", target_ver, exc)
        return {"builds": [], "latest": None}


@router.get("/bedrock-connect-versions")
async def get_bedrock_connect_versions(*, current_user: CurrentUser):
    """
    EN: Fetch release versions for BedrockConnect proxy from GitHub Releases.
    JA: GitHub Releases から BedrockConnect プロキシのリリース一覧を取得する。
    """
    try:
        versions = await fetch_bedrock_connect_versions()
        return {
            "versions": versions,
            "latest": versions[0] if versions else "",
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("BedrockConnect versions API error: %s", exc)
        return {"versions": ["latest"], "latest": "latest"}


@router.get("/mc-xbox-broadcast-versions")
async def get_mc_xbox_broadcast_versions(*, current_user: CurrentUser):
    """
    EN: Fetch release versions for MCXboxBroadcast standalone bot from GitHub Releases.
    JA: GitHub Releases から MCXboxBroadcast スタンドアロン Bot のリリース一覧を取得する。
    """
    try:
        versions = await fetch_mc_xbox_broadcast_versions()
        return {
            "versions": versions,
            "latest": versions[0] if versions else "",
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("MCXboxBroadcast versions API error: %s", exc)
        return {"versions": ["latest"], "latest": "latest"}


@router.get("/waterdogpe-versions")
async def get_waterdogpe_versions(*, current_user: CurrentUser):
    """
    EN: Fetch release versions for WaterdogPE proxy from GitHub Releases.
    JA: GitHub Releases から WaterdogPE プロキシのリリース一覧を取得する。
    """
    try:
        versions = await fetch_waterdogpe_versions()
        return {
            "versions": versions,
            "latest": versions[0] if versions else "",
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("WaterdogPE versions API error: %s", exc)
        return {"versions": ["latest"], "latest": "latest"}


@router.get("/viaproxy-versions")
async def get_viaproxy_versions(*, current_user: CurrentUser):
    """
    EN: Fetch release versions for ViaProxy multi-version proxy from GitHub Releases.
    JA: GitHub Releases から ViaProxy マルチバージョンプロキシのリリース一覧を取得する。
    """
    try:
        versions = await fetch_viaproxy_versions()
        return {
            "versions": versions,
            "latest": versions[0] if versions else "",
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("ViaProxy versions API error: %s", exc)
        return {"versions": ["latest"], "latest": "latest"}


async def _handle_download_preview(
    *,
    server_type: str,
    version: Optional[str] = None,
    mc_version: Optional[str] = None,
    build: Optional[str] = None,
    paper_build: Optional[int] = None,
    forge_version: Optional[str] = None,
    neoforge_version: Optional[str] = None,
    loader_version: Optional[str] = None,
    installer_version: Optional[str] = None,
    fabric_loader_version: Optional[str] = None,
    fabric_installer_version: Optional[str] = None,
    bedrock_manual_url: Optional[str] = None,
    bedrock_channel: Optional[str] = None,
) -> DownloadPreviewOut:
    """
    EN: Internal helper resolving final download URL and filename across all server types.
    JA: 全サーバー種別共通で最終ダウンロードURLおよびファイル名を解決する内部ヘルパー。
    """
    stype = (server_type or "").strip().lower()
    eff_version = (version or mc_version or "").strip()
    eff_build: Optional[str] = None
    if build is not None and str(build).strip() != "":
        eff_build = str(build).strip()
    elif paper_build is not None:
        eff_build = str(paper_build)
    eff_loader = (loader_version or fabric_loader_version or "").strip() or None
    eff_installer = (installer_version or fabric_installer_version or "").strip() or None

    try:
        dl_url = await resolve_download_url(
            stype,
            eff_version,
            build=eff_build,
            forge_version=forge_version,
            neoforge_version=neoforge_version,
            loader_version=eff_loader,
            installer_version=eff_installer,
            bedrock_manual_url=bedrock_manual_url,
            bedrock_channel=bedrock_channel,
        )
    except InvalidDownloadRequestError as exc:
        raise HTTPException(400, detail=str(exc)) from None
    except VersionNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except (httpx.HTTPError, OSError, RuntimeError, ValueError) as exc:
        logger.warning("Download preview resolution failed for %s (%s): %s", stype, eff_version, str(exc))
        raise HTTPException(502, detail=f"Download URL resolution failed: {exc}") from None

    category = get_server_category(stype) or "official"
    resolved_ver = eff_version
    if stype == "bedrock":
        _bm = re.search(r"bedrock-server-([\d.]+)\.zip", dl_url)
        if _bm:
            resolved_ver = _bm.group(1)
    if not resolved_ver:
        resolved_ver = (
            "latest"
            if stype
            in (
                "bungeecord",
                "bedrock",
                "velocity",
                "vanilla",
                "waterdogpe",
                "geyser_standalone",
                "bedrock_connect",
                "mc_xbox_broadcast",
                "viaproxy",
            )
            else ""
        )
    filename = extract_filename_from_resolved_url(stype, dl_url, resolved_ver)
    return DownloadPreviewOut(
        server_type=stype,
        category=category,
        version=resolved_ver,
        download_url=dl_url,
        filename=filename,
    )


@router.get("/download-preview", response_model=DownloadPreviewOut)
async def get_download_preview(
    *,
    server_type: str,
    version: Optional[str] = None,
    mc_version: Optional[str] = None,
    build: Optional[str] = None,
    paper_build: Optional[int] = None,
    forge_version: Optional[str] = None,
    neoforge_version: Optional[str] = None,
    loader_version: Optional[str] = None,
    installer_version: Optional[str] = None,
    fabric_loader_version: Optional[str] = None,
    fabric_installer_version: Optional[str] = None,
    bedrock_manual_url: Optional[str] = None,
    bedrock_channel: Optional[str] = None,
    current_user: CurrentUser,
):
    """
    EN: Resolve server download URL preview via HTTP GET query parameters.
    JA: GET クエリパラメータからサーバーバイナリのダウンロードプレビューを解決する。
    """
    return await _handle_download_preview(
        server_type=server_type,
        version=version,
        mc_version=mc_version,
        build=build,
        paper_build=paper_build,
        forge_version=forge_version,
        neoforge_version=neoforge_version,
        loader_version=loader_version,
        installer_version=installer_version,
        fabric_loader_version=fabric_loader_version,
        fabric_installer_version=fabric_installer_version,
        bedrock_manual_url=bedrock_manual_url,
        bedrock_channel=bedrock_channel,
    )


@router.post("/download-preview", response_model=DownloadPreviewOut)
async def post_download_preview(
    *,
    payload: DownloadPreviewRequest,
    current_user: CurrentUser,
):
    """
    EN: Resolve server download URL preview via HTTP POST request body.
    JA: POST リクエストボディからサーバーバイナリのダウンロードプレビューを解決する。
    """
    return await _handle_download_preview(
        server_type=payload.server_type,
        version=payload.version,
        mc_version=payload.mc_version,
        build=payload.build,
        paper_build=payload.paper_build,
        forge_version=payload.forge_version,
        neoforge_version=payload.neoforge_version,
        loader_version=payload.loader_version,
        installer_version=payload.installer_version,
        fabric_loader_version=payload.fabric_loader_version,
        fabric_installer_version=payload.fabric_installer_version,
        bedrock_manual_url=payload.bedrock_manual_url,
        bedrock_channel=payload.bedrock_channel,
    )


@router.get("/system/info")
async def system_info(
    # EN: Require dashboard, server creation, or settings read permission; admin bypasses.
    # JA: ダッシュボード閲覧・サーバー作成・設定閲覧権限のいずれかを要求する（管理者はバイパス）。
    current_user: Annotated[
        User,
        Depends(
            require_any_permission(
                "menu.dashboard.read",
                "server.create",
                "server.settings.read",
                "server.update",
            )
        ),
    ],
):
    # EN: Termux environment disk root support.
    # JA: Termux環境における適切なディスクルートの参照。
    import platform

    from core.platform_utils import (
        cpu_percent_safe,
        detect_cpu_quota_enforcement_mode,
        is_termux,
        psutil_disk_root,
        termux_disk_usage,
        termux_memory_info,
    )

    cpu_quota_mode = detect_cpu_quota_enforcement_mode()

    # EN: Termux environment non-root fallback; safely read self stat and clamp metrics via cpu_percent_safe.
    # JA: Termux環境の非rootフォールバック。自プロセス情報とcpu_percent_safeを用いて安全にメトリクスを収集する。
    if is_termux():
        mem_t = termux_memory_info()
        disk_t = termux_disk_usage()
        return {
            "os": "termux",
            "is_termux": True,
            "cpu_percent": cpu_percent_safe(interval=0.1),
            "cpu_quota_mode": cpu_quota_mode,
            "memory_total_mb": mem_t["total_mb"],
            "memory_used_mb": mem_t["used_mb"],
            "memory_percent": mem_t["percent"],
            "disk_total_gb": disk_t["total_gb"],
            "disk_used_gb": disk_t["used_gb"],
            "disk_percent": disk_t["percent"],
        }

    disk = psutil.disk_usage(psutil_disk_root())
    mem = psutil.virtual_memory()
    return {
        "os": platform.system().lower(),
        "is_termux": False,
        "cpu_percent": cpu_percent_safe(interval=0.1),
        "cpu_quota_mode": cpu_quota_mode,
        "memory_total_mb": mem.total / 1024 / 1024,
        "memory_used_mb": mem.used / 1024 / 1024,
        "memory_percent": mem.percent,
        "disk_total_gb": disk.total / 1024 / 1024 / 1024,
        "disk_used_gb": disk.used / 1024 / 1024 / 1024,
        "disk_percent": disk.percent,
    }


# ──────────────────────────────────────────────
# CRUD
# ──────────────────────────────────────────────


# EN: Match routes with or without trailing slash to prevent HTTP 307 redirects.
# JA: 末尾スラッシュの有無に関わらず一致させ、HTTP 307リダイレクトを防止する。
@router.get("", response_model=List[ServerOut])
@router.get("/", response_model=List[ServerOut])
async def list_servers(
    *,
    db: DbSession,
    current_user: CurrentUser,
):
    # EN: Filter server list according to user's server scope.
    # スコープ外のサーバーはレスポンス自体に含めない
    # (フロントの非表示制御と二重防御。API 直接実行でも見えない)。
    _allowed = await perms.allowed_server_ids(db, current_user)
    result = await db.execute(select(MinecraftServer).order_by(*server_order_clauses()))
    servers = [s for s in result.scalars().all() if perms.server_scope_allows(_allowed, s.id)]
    server_ids = [s.id for s in servers]
    tags_by_server: Dict[str, List[str]] = {}
    if server_ids:
        tag_rows = await db.execute(
            select(ServerTag.server_id, ServerTag.name)
            .where(ServerTag.server_id.in_(server_ids))
            .order_by(ServerTag.created_at.asc())
        )
        for srv_id, t_name in tag_rows.all():
            if t_name:
                tags_by_server.setdefault(srv_id, []).append(t_name)
    creds_by_id = await _load_linked_bot_credentials(db, servers)
    group_names = await group_labels(db, servers)
    out = []
    props_dirty = False
    for s in servers:
        if not _dir_exists(s):
            proc = MinecraftManager.get(s.id)
            if proc and proc.status == "running":
                await proc.force_kill()
                MinecraftManager.remove(s.id)
            s.status = "lost"
        else:
            # EN: Synchronize manual edits from server.properties back into database.
            # ファイルエディタ等で server-port / motd が手動変更されていた場合に
            # 一覧表示 (サーバー管理画面) へも最新値を反映させる。
            try:
                port_changed, motd_changed = sync_properties_to_db(s)
                props_dirty = props_dirty or port_changed or motd_changed
            except Exception as e:  # noqa: BLE001
                logger.warning(f"properties->db sync failed for {s.id}: {e}")

            proc = MinecraftManager.get(s.id)
            if proc:
                # EN: Verify process liveness to detect and clear ghost process states.
                # JA: プロセスの生存確認を行い、ゴーストプロセスの状態を検知・リセットする。
                proc.get_resource_usage()
                s.status = proc.status
        s_cid = str(getattr(s, "discord_bot_credential_id", "") or "").strip()
        d = _server_to_dict(s, bot_cred=creds_by_id.get(s_cid) if s_cid else None)
        d["tags"] = tags_by_server.get(s.id, [])
        d["group_name"] = group_names.get(s.group_id or "", "")
        if s.status == "running" and await perms.user_has_server_permission(
            db, current_user, "server.lifecycle.read", s.id
        ):
            d["online_players"] = _known_player_count(s.id)
        out.append(ServerOut(**d))
    if props_dirty:
        try:
            await db.commit()
        except Exception as e:  # noqa: BLE001
            logger.warning(f"properties->db sync commit failed: {e}")
    return out


@router.put("/reorder", response_model=List[ServerOut])
async def reorder_server_cards(
    payload: ServerReorderRequest,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    EN: Persist an updated display ordering for servers permitted for the current user.
    JA: 現在のユーザーに編集権限があるサーバー群の新しい表示順を永続化する。
    """
    await reorder_servers(db, current_user, payload.server_ids, request=request)
    return await list_servers(db=db, current_user=current_user)


def _validate_safe_jvm_args(jvm_args: str | None) -> None:
    """
    EN: Validate JVM arguments rejecting dangerous native/exec flags, metadata prefixes, and @argfile references.
    JA: 危険なネイティブ/コマンド実行フラグ、内部メタデータプレフィックス、および @argfile 指定を検証・拒否する。
    """
    if not jvm_args:
        return
    import shlex

    from services.launch_command import _META_PREFIXES, FORBIDDEN_JVM_ARG_PREFIXES

    try:
        tokens = shlex.split(jvm_args)
    except ValueError:
        tokens = jvm_args.split()
    for tok in tokens:
        cleaned = tok.strip()
        low = cleaned.lower()
        if (
            cleaned.startswith("@")
            or any(low.startswith(p) for p in FORBIDDEN_JVM_ARG_PREFIXES)
            or any(low.startswith(p) for p in _META_PREFIXES)
        ):
            raise HTTPException(400, detail="i18n:api.servers.forbidden_jvm_arg")


# EN: Match routes with or without trailing slash to prevent HTTP 307 redirects.
# JA: 末尾スラッシュの有無に関わらず一致させ、HTTP 307リダイレクトを防止する。
@router.post("", response_model=ServerOut)
@router.post("/", response_model=ServerOut)
async def create_server(
    *,
    payload: ServerCreate,
    request: Request,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("server.create"))],
):
    # バリデーション
    # EN: Return error details using i18n keys.
    # (フロントの extractErrorMessage が `i18n:<key>?params` を翻訳する)。
    stype = payload.server_type.lower()
    if stype not in ALLOWED_SERVER_TYPES:
        raise HTTPException(400, detail=f"i18n:api.servers.invalid_server_type?type={payload.server_type}")
    _validate_safe_jvm_args(payload.jvm_args)

    # EN: Reject Bedrock creation on Termux where x86_64 glibc binaries cannot run.
    # 作成自体を拒否して利用者に理由を明示する。
    if stype == "bedrock":
        from core.platform_utils import is_termux

        if is_termux():
            raise HTTPException(
                400,
                detail="i18n:api.servers.bedrock_not_supported_termux",
            )

    result = await db.execute(select(MinecraftServer.port))
    used_ports = [row[0] for row in result.all()]

    is_bedrock = stype == "bedrock"
    if payload.port:
        port = payload.port
        # EN: Validate port range (1-65535). Allow sharing the same port across stopped servers to support server preparation and exclusive switching.
        # JA: ポート範囲（1〜65535）を検証する。サーバーの事前構築や排他切り替え運用を支えるため、停止中サーバー間での同一ポート設定を許容する。
        if not (1 <= port <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port}")
    else:
        port = _next_port_for_type(stype, used_ports)

    # EN: Validate secondary port (Bedrock server-portv6 / Java query.port); omit to auto-derive default.
    # JA: セカンダリポート (Bedrock server-portv6 / Java query.port) を検証する (未指定時は標準設定で同期)。
    port_secondary = payload.port_secondary
    if port_secondary is not None and not (1 <= port_secondary <= 65535):
        raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port_secondary}")

    from services.path_safety import UnsafePathError, is_staging_name, resolve_within

    clean_name = (payload.name or "").strip()
    if (
        not clean_name
        or clean_name in (".", "..")
        or "/" in clean_name
        or "\\" in clean_name
        or "\x00" in clean_name
        or ".." in clean_name
        or is_staging_name(clean_name)
    ):
        raise HTTPException(400, detail="i18n:api.servers.invalid_server_name")
    try:
        server_dir = str(resolve_within(os.path.abspath(settings.SERVERS_DIR), clean_name))
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:api.servers.invalid_server_name") from None
    os.makedirs(server_dir, exist_ok=True)

    mc_ver = (payload.mc_version or "").strip()
    if stype == "bungeecord" and not mc_ver:
        mc_ver = str(payload.build).strip() if payload.build is not None and str(payload.build).strip() else "latest"

    custom_java_ver: str | None = None
    if not is_bedrock:
        jv_candidate = (payload.java_version or "").strip()
        if jv_candidate:
            import re

            if not re.match(r"^[A-Za-z0-9._-]{1,32}$", jv_candidate):
                raise HTTPException(400, detail="i18n:api.servers.invalid_java_version")
            custom_java_ver = jv_candidate

    # Forge の jar_file 名に forge バージョンを埋め込む
    jar_file = payload.jar_file
    if stype == "forge" and hasattr(payload, "forge_version") and payload.forge_version:
        jar_file = f"forge-{mc_ver}-{payload.forge_version}-installer.jar"

    # NeoForge: installer jar 名は "neoforge-<neoforge_version>-installer.jar" とする。
    # これは NeoForged Maven 上のファイル名規則と一致させるため。
    if stype == "neoforge" and getattr(payload, "neoforge_version", None):
        jar_file = f"neoforge-{payload.neoforge_version}-installer.jar"

    # Paper / Purpur / Folia / Velocity / BungeeCord / Youer の既定 JAR ファイル名を解決する。
    if stype == "paper":
        explicit_paper_build = payload.paper_build if payload.paper_build is not None else payload.build
        if (
            (not jar_file or jar_file == "server.jar")
            and explicit_paper_build is not None
            and str(explicit_paper_build).strip()
        ):
            jar_file = default_jar_filename_for_type("paper", mc_ver, explicit_paper_build)
    elif stype == "purpur":
        explicit_purpur_build = payload.purpur_build or payload.build
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("purpur", mc_ver, explicit_purpur_build)
    elif stype == "folia":
        explicit_folia_build = payload.folia_build if payload.folia_build is not None else payload.build
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("folia", mc_ver, explicit_folia_build)
    elif stype == "velocity":
        explicit_velocity_build = payload.velocity_build if payload.velocity_build is not None else payload.build
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("velocity", mc_ver, explicit_velocity_build)
    elif stype == "bungeecord":
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("bungeecord", mc_ver, payload.build)
    elif stype == "youer":
        explicit_youer_build = payload.youer_build or payload.build
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("youer", mc_ver, explicit_youer_build)
    elif stype == "geyser_standalone":
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("geyser_standalone", mc_ver, payload.build)
    elif stype == "bedrock_connect":
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("bedrock_connect", mc_ver, payload.build)
    elif stype == "mc_xbox_broadcast":
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("mc_xbox_broadcast", mc_ver, payload.build)
    elif stype == "waterdogpe":
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("waterdogpe", mc_ver, payload.build)
    elif stype == "viaproxy":
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("viaproxy", mc_ver, payload.build)

    # EN: Persist Fabric loader/installer in dedicated columns instead of embedding metadata in `jvm_args`; `extra_jvm` applies only to Bedrock.
    # JA: Fabric ローダー / インストーラーのメタ情報は `jvm_args` へ混入させず専用カラムへ保存する (`extra_jvm` は Bedrock 専用)。
    extra_jvm = ""
    fabric_loader_ver = ""
    fabric_installer_ver = ""
    if stype == "fabric":
        fabric_loader_ver = getattr(payload, "fabric_loader_version", None) or ""
        fabric_installer_ver = getattr(payload, "fabric_installer_version", None) or ""
        if not jar_file or jar_file == "server.jar":
            jar_file = "fabric-server.jar"
    elif stype == "bedrock":
        # EN: Enforce empty jar_file and sanitize mc_version for Bedrock servers.
        # JA: Bedrock サーバーでは jar_file を空にし、mc_version から非 4 セグメント文字列を除外する。
        jar_file = ""
        mc_ver = normalize_bedrock_version(mc_ver)
        # 手動 URL が指定されている場合は SSRF 検査後に jvm_args に埋め込む
        manual_url = (getattr(payload, "bedrock_manual_url", None) or "").strip()
        if manual_url:
            if any(ch.isspace() for ch in manual_url):
                raise HTTPException(400, detail="i18n:api.servers.invalid_download_url")
            from services.server_download import InvalidDownloadRequestError, _validate_safe_download_url

            try:
                manual_url = _validate_safe_download_url(manual_url)
            except InvalidDownloadRequestError:
                raise HTTPException(400, detail="i18n:api.servers.invalid_download_url") from None
            extra_jvm = f"bedrock_manual_url={manual_url}"
        else:
            req_channel = (getattr(payload, "bedrock_channel", None) or "").strip().lower()
            if req_channel == "preview":
                extra_jvm = "bedrock_channel=preview"

    # EN: Enforce basename-only JAR and launch filenames during creation to block path traversal.
    # JA: 作成時にもパストラバーサルを防止するため JAR および起動ファイル名を単一ファイル名へ制限する。
    launch_file_raw = (getattr(payload, "launch_file", "") or "").strip()
    for _lf_candidate in (jar_file, launch_file_raw):
        if _lf_candidate and (
            _lf_candidate != os.path.basename(_lf_candidate.replace("\\", "/"))
            or _lf_candidate in (".", "..")
            or "\x00" in _lf_candidate
        ):
            raise HTTPException(400, detail="i18n:api.servers.invalid_launch_file")

    # EN: Validate dynmap_url scheme on creation to prevent stored XSS.
    # JA: ストアド XSS を防ぐため、作成時にも dynmap_url に http/https スキームのみを許容する。
    dynmap_url_clean = (getattr(payload, "dynmap_url", "") or "").strip()
    if dynmap_url_clean:
        from urllib.parse import urlparse

        _parsed_dynmap = urlparse(dynmap_url_clean)
        if _parsed_dynmap.scheme not in ("http", "https") or not _parsed_dynmap.netloc:
            raise HTTPException(400, detail="i18n:api.servers.dynmap_url_invalid")

    # EN: Force RCON disabled on Bedrock and default to disabled when unspecified elsewhere.
    # JA: Bedrock は RCON 非対応のため強制無効とし、他種別は未指定時に無効とする。
    rcon_enabled = False if is_bedrock else (False if payload.rcon_enabled is None else bool(payload.rcon_enabled))
    rcon_port = None if is_bedrock else payload.rcon_port
    # EN: Validate RCON port range and check conflicts against server ports.
    if rcon_port is not None:
        if not (1 <= rcon_port <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={rcon_port}")
        if rcon_port == port or (port_secondary is not None and rcon_port == port_secondary):
            raise HTTPException(400, detail=f"i18n:api.servers.rcon_port_in_use?port={rcon_port}")

    # Bedrock では JVM メモリ指定を無視し "" で保存する。
    max_memory_v, min_memory_v = _import_memory_values(stype, payload.max_memory, payload.min_memory)

    discord_webhook_url_clean = (getattr(payload, "discord_webhook_url", "") or "").strip()
    if discord_webhook_url_clean:
        from services import webhook_guard

        wh_ok, _wh_reason = await webhook_guard.validate_webhook_url(discord_webhook_url_clean, resolve_dns=False)
        if not wh_ok:
            raise HTTPException(400, detail="i18n:api.settings.invalid_webhook_url")

    from services.discord_credentials import normalize_bot_token, validate_bot_credential_for_server

    raw_bot_cred_id = (getattr(payload, "discord_bot_credential_id", None) or "").strip()
    linked_bot_cred = None
    if raw_bot_cred_id:
        try:
            linked_bot_cred = await validate_bot_credential_for_server(db, raw_bot_cred_id, None)
        except ValueError as exc:
            err_key = str(exc)
            if err_key == "credential_scope_mismatch":
                raise HTTPException(403, detail="credential_scope_mismatch") from None
            raise HTTPException(400, detail=f"i18n:api.discord.{err_key}") from None
        encrypted_bot_token = ""
        resolved_bot_cred_id: Optional[str] = linked_bot_cred.id
    else:
        raw_bot_token = normalize_bot_token(getattr(payload, "discord_bot_token", "") or "")
        encrypted_bot_token = encrypt_str(raw_bot_token) if raw_bot_token else ""
        resolved_bot_cred_id = None

    server = MinecraftServer(
        name=payload.name,
        display_name=payload.display_name or payload.name,
        server_type=stype,
        mc_version=mc_ver,
        java_version=custom_java_ver,
        port=port,
        port_secondary=port_secondary,
        max_memory=max_memory_v,
        min_memory=min_memory_v,
        # jvm_args には Fabric メタ情報を混ぜない。Bedrock の手動 URL のみ併合する。
        jvm_args=" ".join(filter(None, [_clean_fabric_meta_from_jvm_args(payload.jvm_args), extra_jvm])),
        # Fabric メタ情報を専用カラムへ保存する。
        fabric_loader_version=fabric_loader_ver,
        fabric_installer_version=fabric_installer_ver,
        jar_file=jar_file,
        # 起動ファイル名。未指定 (空) 時は jar_file を初期値とする。
        # Bedrock は jar_file="" のため、OS 既定の bedrock_server[.exe] へ正規化。
        launch_file=(
            _normalize_bedrock_launch(getattr(payload, "launch_file", ""))
            if stype == "bedrock"
            else (getattr(payload, "launch_file", "") or "").strip() or jar_file
        ),
        # 作成時に渡された motd は UI 内部表現 (Java=§記法+実改行) の
        # 可能性があるため、ここで保存形式へエンコードして DB を統一する。
        # Bedrock の場合は server-name (単一行) として正規化する。
        motd=(
            normalize_bedrock_server_name(payload.motd)
            if stype == "bedrock"
            else encode_java_motd_for_properties(payload.motd, mc_ver)
        ),
        auto_restart=payload.auto_restart_on_crash or payload.auto_restart,
        auto_start_on_boot=payload.auto_start_on_boot,
        auto_restart_on_crash=payload.auto_restart_on_crash or payload.auto_restart,
        max_crash_restarts=payload.max_crash_restarts,
        crash_restart_delay_sec=payload.crash_restart_delay_sec,
        memory_max_mb=payload.memory_max_mb,
        cpu_quota_percent=payload.cpu_quota_percent,
        metrics_retention_days=payload.metrics_retention_days,
        maintenance_mode=bool(getattr(payload, "maintenance_mode", False)),
        dynmap_url=dynmap_url_clean,
        discord_channel_id=(getattr(payload, "discord_channel_id", "") or "").strip(),
        discord_bot_token=encrypted_bot_token,
        discord_bot_credential_id=resolved_bot_cred_id,
        discord_webhook_url=discord_webhook_url_clean,
        discord_auto_start_mode=(getattr(payload, "discord_auto_start_mode", "backend_boot") or "backend_boot").strip(),
        discord_chat_relay_enabled=bool(getattr(payload, "discord_chat_relay_enabled", True)),
        discord_allowed_role_ids=(getattr(payload, "discord_allowed_role_ids", "") or "").strip(),
        discord_config_json=(
            payload.discord_config.model_dump_json()
            if getattr(payload, "discord_config", None) is not None
            else ""
        ),
        upnp_enabled=bool(getattr(payload, "upnp_enabled", False)),
        directory=server_dir,
        status="stopped",
        # RCON 設定。パスワードは sync_server_properties 側で
        # 自動生成→暗号化→DB 保存される (ここでは空のまま)。
        rcon_enabled=rcon_enabled,
        rcon_port=rcon_port,
        eula_accepted=(stype in _NON_EULA_TYPES) or bool(getattr(payload, "eula_accepted", False)),
        sort_order=await next_server_sort_order(db),
    )
    try:
        db.add(server)
        await _log_audit(
            db,
            current_user,
            "server_create",
            payload.name,
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        await db.refresh(server)
    except Exception:
        # EN: Clean up newly created empty directory on database failure to prevent orphan directories.
        # JA: DB コミット失敗時に作成直後の空ディレクトリを削除し、孤立フォルダの残留を防ぐ。
        if os.path.isdir(server_dir) and not os.listdir(server_dir):
            try:
                os.rmdir(server_dir)
            except OSError:
                pass
        raise

    # EN: Materialize server.properties upon creation so configured port and MOTD match UI immediately
    #     instead of awaiting first boot defaults. Skipped for proxy/auxiliary types without server.properties.
    # JA: 初回起動前から UI 上の表示とポート・MOTD 設定を一致させるため、作成時点で server.properties を生成する。
    #     server.properties を使用しないプロキシ・補助サーバー種別では create=False とする。
    # RCON 有効時はパスワードが自動生成され server.rcon_password へ
    # 暗号化保存されるため、同期後に再 commit して永続化する。
    is_proxy_or_aux = stype in (
        "velocity",
        "bungeecord",
        "waterdogpe",
        "geyser_standalone",
        "bedrock_connect",
        "mc_xbox_broadcast",
        "viaproxy",
    )
    _sync_server_properties_for(server, create=(not is_proxy_or_aux))
    if getattr(payload, "eula_accepted", False) and stype not in _NON_EULA_TYPES and stype != "bedrock":
        try:
            eula_path = os.path.join(server.directory, "eula.txt")
            with open(eula_path, "w", encoding="utf-8") as fh:
                fh.write("# Generated by SectorTail\n")
                fh.write("# https://aka.ms/MinecraftEULA\n")
                fh.write("eula=true\n")
        except OSError as exc:
            logger.warning("Failed to write eula.txt for %s: %s", server.id, exc)
    if payload.level_seed and not is_proxy_or_aux:
        from services.server_properties import save_categorized_properties

        try:
            save_categorized_properties(server, {"level-seed": payload.level_seed})
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Failed to set initial level-seed for {server.id}: {exc}")
    if server.server_type != "bedrock" and getattr(server, "rcon_password", ""):
        try:
            await db.commit()
            await db.refresh(server)
        except Exception as e:  # noqa: BLE001
            logger.warning(f"RCON password persist failed for {server.id}: {e}")

    # タスクを即時登録してフロントエンドが即座にポーリングできるようにする
    # detail のハードコード英語 ("Starting...") を i18n キー形式へ変更。
    initial_task = TaskManager.create(
        label=server.display_name or server.name,
        task_type="download",
        server_id=str(server.id),
        detail="i18n:servers.server_setup_preparing",
    )
    del background_tasks
    spawn_server_download_job(
        lambda: _download_jar_for_server(server, initial_task.id),
        server_id=str(server.id),
        task_id=initial_task.id,
    )

    # EN: Publish server creation event to notification center.
    # JA: サーバーの新規構築イベントを通知センターへ配信する。
    await srvnotify.notify_server_event(
        srvnotify.EVENT_SERVER_CREATE,
        server_id=str(server.id),
        server_name=server.display_name or server.name,
        actor=current_user.username,
    )

    d = _server_to_dict(server, bot_cred=linked_bot_cred)
    d["task_id"] = initial_task.id  # フロントへタスクIDを返す
    return ServerOut(**d)


@router.get("/{server_id}", response_model=ServerOut)
async def get_server(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.read"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    if not _dir_exists(server):
        server.status = "lost"
    else:
        # EN: Synchronize manual edits from server.properties back into database.
        # 管理画面のファイルエディタ等で server-port / motd が手動変更されていた
        # 場合に、その値を管理画面 (本 API のレスポンス) へ反映させる。
        # 稼働中サーバーに対してはポートの DB 取り込みをスキップする。
        # 稼働中のポート変更は Minecraft が再起動まで反映しないため、ファイル側の
        # 値を DB に取り込むと表示と実態が再乖離する (ZIP 展開による既定値上書き
        # からの逆流汚染もここで防ぐ)。
        _proc_running = False
        _proc = MinecraftManager.get(server_id)
        if _proc and getattr(_proc, "status", "") == "running":
            _proc_running = True
        try:
            if _proc_running:
                # 稼働中は MOTD / RCON のみ取り込み、ポートは DB の値を正とする
                port_changed, motd_changed = sync_properties_to_db(server)
                # sync_properties_to_db 内部で port が更新された場合は元に戻す
                # (呼び出し側でポート取り込みをスキップする設計のため、
                #  稼働中は順方向同期で管理する)
                if port_changed:
                    _sync_server_properties_for(server, create=False)
                    port_changed = False
                if motd_changed:
                    await db.commit()
                    await db.refresh(server)
            else:
                port_changed, motd_changed = sync_properties_to_db(server)
                if port_changed or motd_changed:
                    await db.commit()
                    await db.refresh(server)
        except Exception as e:  # noqa: BLE001
            logger.warning(f"properties->db sync failed for {server_id}: {e}")

        proc = MinecraftManager.get(server_id)
        if proc:
            # EN: Verify process liveness to detect and clear ghost process states.
            # JA: プロセスの生存確認を行い、ゴーストプロセスの状態を検知・リセットする。
            proc.get_resource_usage()
            server.status = proc.status
    creds_by_id = await _load_linked_bot_credentials(db, [server])
    s_cid = str(getattr(server, "discord_bot_credential_id", "") or "").strip()
    d = _server_to_dict(server, bot_cred=creds_by_id.get(s_cid) if s_cid else None)
    tag_res = await db.execute(
        select(ServerTag.name).where(ServerTag.server_id == server_id).order_by(ServerTag.created_at.asc())
    )
    d["tags"] = [row[0] for row in tag_res.all() if row[0]]
    return ServerOut(**d)


# EN: Server icon distribution and management endpoints.
# JA: サーバーアイコン配信および管理用エンドポイント。
#
# EN: Serves custom server-icon.png if present, falling back to 404 for frontend default SVGs.
# JA: 各サーバー直下に server-icon.png が存在する場合に配信し、未設定時は 404 を返しデフォルトSVGへフォールバックさせる。
#   - 認証は他のサーバー API と同じく get_current_user (Bearer トークン) を要求する。
#     ブラウザの <img> からは Authorization ヘッダーを付けられないため、フロントエンドは
#     fetch(Authorization 付き) → blob URL 方式で読み込む (lib/serverIcon.ts 参照)。
#
def _process_and_validate_icon(data: bytes) -> bytes:
    """
    EN: Validate and resize server icon bytes to 64x64 RGBA PNG with Pillow or pure-Python fallback.
    JA: Pillow または標準モジュールのフォールバックを用いてアイコン画像を 64x64 RGBA PNG に検証・リサイズする。
    """
    max_size = 1024 * 1024  # 1MB
    if len(data) > max_size:
        raise HTTPException(400, detail="i18n:api.servers.icon_too_large")
    if not data:
        raise HTTPException(400, detail="i18n:api.servers.icon_invalid_size")

    # Pillow が利用可能な環境では 64x64 RGBA PNG へ自動変換
    try:
        import io

        from PIL import Image

        try:
            with Image.open(io.BytesIO(data)) as img:
                img = img.convert("RGBA")
                if img.size != (64, 64):
                    img = img.resize((64, 64), Image.Resampling.LANCZOS)
                out = io.BytesIO()
                img.save(out, format="PNG")
                return out.getvalue()
        except Exception:  # noqa: BLE001
            raise HTTPException(400, detail="i18n:api.servers.icon_invalid_size") from None
    except ImportError:
        # Pillow 未導入環境（Termux 等）: 標準モジュールで 64x64 PNG を厳格検証
        import struct

        if len(data) < 24 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(400, detail="i18n:api.servers.icon_invalid_type") from None

        chunk_type = data[12:16]
        if chunk_type != b"IHDR":
            raise HTTPException(400, detail="i18n:api.servers.icon_invalid_type") from None

        width, height = struct.unpack(">II", data[16:24])
        if width != 64 or height != 64:
            raise HTTPException(400, detail="i18n:api.servers.icon_invalid_size") from None

        return data


# キャッシュ:
#   - server-icon.png はユーザーがサーバー内ファイルとして差し替え得るため、
#     変更が即座に反映されるよう no-cache を付与する。
@router.get("/{server_id}/icon")
async def get_server_icon(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.read"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        # i18n キー形式 (フロントの extractErrorMessage が翻訳) に統一する。
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    icon_path = safe_join(server.directory, "server-icon.png")
    if not icon_path.is_file():
        raise HTTPException(404, detail="i18n:api.servers.server_icon_not_found")
    return FileResponse(
        str(icon_path),
        media_type="image/png",
        headers={"Cache-Control": "no-cache"},
    )


@router.put("/{server_id}/icon")
@router.post("/{server_id}/icon")
async def upload_server_icon(
    *,
    server_id: str,
    file: Annotated[UploadFile, File()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    data = await file.read(1024 * 1024 + 1)
    if len(data) > 1024 * 1024:
        raise HTTPException(400, detail="i18n:api.servers.icon_too_large")
    png_bytes = _process_and_validate_icon(data)

    target_path = safe_join(server.directory, "server-icon.png")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(png_bytes)
    return {"message": "i18n:api.servers.icon_updated"}


@router.delete("/{server_id}/icon")
async def delete_server_icon(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    p = safe_join(server.directory, "server-icon.png")
    if p.exists():
        p.unlink()
    return {"message": "i18n:api.servers.icon_deleted"}


@router.post("/{server_id}/clone", response_model=ServerOut)
async def clone_server_endpoint(
    *,
    server_id: str,
    payload: ServerCloneRequest,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("server.create"))],
    _scope_check: Annotated[User, Depends(require_server_permission("server.read"))],
):
    """
    EN: Clone an existing Minecraft server instance duplicating files and configurations.
    JA: 既存の Minecraft サーバーインスタンスの設定とファイルを複製してクローンを作成する。
    """
    from services.server_clone_service import clone_server

    cloned = await clone_server(
        db=db,
        source_server_id=server_id,
        new_name=payload.new_name,
        port_mode=payload.port_mode,
        manual_port=payload.manual_port,
        copy_tags=payload.copy_tags,
        overwrite_existing_by_name=payload.overwrite_existing_by_name,
        current_user=current_user,
    )
    return ServerOut(**_server_to_dict(cloned))


@router.get("/{server_id}/properties", response_model=ServerPropertiesResponse)
async def get_server_properties_endpoint(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.read"))],
):
    """
    EN: Retrieve categorized server properties and schema metadata based on edition.
    JA: サーバーエディションに応じた分類済み設定項目とスキーマメタデータを取得する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    from services.server_properties import read_categorized_properties

    return ServerPropertiesResponse(**read_categorized_properties(server))


@router.put("/{server_id}/properties", response_model=ServerPropertiesResponse)
async def update_server_properties_endpoint(
    *,
    server_id: str,
    payload: ServerPropertiesUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    """
    EN: Update server.properties key-value pairs, preserving formatting and comments.
    JA: 書式およびコメントを保持しながら server.properties のキー・値ペアを安全に更新する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    from services.server_properties import save_categorized_properties

    try:
        updates_data = payload.updates if payload.updates else payload.properties
        updated = save_categorized_properties(
            server,
            updates_data,
            deleted_keys=payload.deleted_keys,
        )
        await _log_audit(
            db,
            current_user,
            "server_properties_update",
            server.name,
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        await db.refresh(server)
        return ServerPropertiesResponse(**updated)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, detail=str(exc)) from exc


@asynccontextmanager
async def _exclusive_world_access(server_id: str):
    """
    EN: Hold the backup and world locks so that no launch, backup, or other reset overlaps a manual operation.
    JA: 手動操作中に起動・バックアップ・別のリセットが重ならないよう、バックアップとワールドのロックを保持する。
    """
    from services.backup_state import get_lock, hold_lock
    from services.world_reset.service import world_lock

    if get_lock(server_id).locked() or world_lock(server_id).locked():
        raise HTTPException(409, detail="i18n:api.world_reset.start.world_busy")
    async with hold_lock(server_id), world_lock(server_id):
        yield


@router.get("/{server_id}/world", response_model=ServerWorldInfoOut)
async def get_server_world_endpoint(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.read"))],
):
    """
    EN: Retrieve world configuration, seed, and dimensions information for the server.
    JA: サーバーのワールド構成、シード値、および各ディメンション情報を取得する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    from services.world_manager import get_world_info

    try:
        return ServerWorldInfoOut(**await asyncio.to_thread(get_world_info, server))
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/{server_id}/world/reset-dimension")
async def reset_world_dimension_endpoint(
    *,
    server_id: str,
    payload: DimensionResetRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    """
    EN: Reset specified world dimension (overworld, nether, or the_end) with safety backup.
    JA: 安全用バックアップを作成の上、対象ディメンション（オーバーワールド/ネザー/エンド）を初期化する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    from services.world_manager import reset_dimension

    try:
        async with _exclusive_world_access(server.id):
            res = await asyncio.to_thread(reset_dimension, server, payload.dimension_id)
        await _log_audit(
            db,
            current_user,
            "server_dimension_reset",
            f"{server.name}:{payload.dimension_id}",
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        return res
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/{server_id}/world/import", response_model=ServerWorldInfoOut)
async def import_world_endpoint(
    *,
    server_id: str,
    file: Annotated[UploadFile, File(...)],
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    """
    EN: Upload and unpack a world zip archive to replace existing world after safety backup.
    JA: 安全バックアップ後にアップロードされたワールド ZIP アーカイブを展開・差し替える。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    max_bytes = int(settings.IMPORT_MAX_EXTRACT_BYTES)
    tmp_fd, tmp_path = tempfile.mkstemp(prefix="sectortail-world-import-", suffix=".zip")
    os.close(tmp_fd)
    total_size = 0
    try:
        with open(tmp_path, "wb") as out_f:
            while True:
                chunk = await file.read(65536)
                if not chunk:
                    break
                total_size += len(chunk)
                if total_size > max_bytes:
                    raise HTTPException(413, detail="i18n:api.files.file_too_large")
                out_f.write(chunk)
        if total_size == 0:
            raise HTTPException(400, detail="i18n:api.servers.empty_file")

        from services.world_manager import import_world_archive

        async with _exclusive_world_access(server.id):
            updated = await asyncio.to_thread(import_world_archive, server, tmp_path)
        await _log_audit(
            db,
            current_user,
            "server_world_import",
            server.name,
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        return ServerWorldInfoOut(**updated)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    finally:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


@router.get("/{server_id}/world/export")
async def export_world_endpoint(
    *,
    server_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.read"))],
):
    """
    EN: Package server world directories (excluding session.lock) into a downloadable ZIP archive.
    JA: サーバーのワールドディレクトリ（session.lock を除く）をダウンロード用 ZIP アーカイブとして出力する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    from services.world_manager import export_world_zip

    try:
        zip_path, download_name = export_world_zip(server)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc

    await _log_audit(
        db,
        current_user,
        AuditAction.WORLD_EXPORT,
        server.name,
        detail=download_name,
        ip=request.client.host if request.client else "",
        server_id=server.id,
    )
    await db.commit()
    return FileResponse(
        path=zip_path,
        media_type="application/zip",
        filename=download_name,
        background=BackgroundTask(os.unlink, zip_path),
    )


@router.get("/{server_id}/world/reset-backups", response_model=List[WorldResetBackupOut])
async def list_world_reset_backups_endpoint(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.read"))],
):
    """
    EN: List stored pre-reset dimension backup ZIP archives available for restoration.
    JA: 復元可能なディメンション初期化前退避バックアップ ZIP 一覧を取得する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    from services.world_manager import list_dimension_backups

    try:
        return list_dimension_backups(server.id)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/{server_id}/world/reset-backups/restore")
async def restore_world_reset_backup_endpoint(
    *,
    server_id: str,
    payload: WorldRestoreResetRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    """
    EN: Restore a stored dimension reset backup ZIP back into the server world directory.
    JA: 保存されたディメンション退避バックアップ ZIP を対象サーバーのワールドへ復元する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    from services.world_manager import restore_dimension_backup

    try:
        async with _exclusive_world_access(server.id):
            res = await asyncio.to_thread(restore_dimension_backup, server, payload.filename)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc

    await _log_audit(
        db,
        current_user,
        AuditAction.WORLD_RESTORE_RESET_BACKUP,
        f"{server.name}:{payload.filename}",
        ip=request.client.host if request.client else "",
        server_id=server.id,
    )
    await db.commit()
    return res


@router.post("/{server_id}/upgrade")
async def upgrade_server_endpoint(
    *,
    server_id: str,
    payload: ServerUpgradeRequest,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    """
    EN: Perform in-place Minecraft version or server core upgrade with JAR backup.
    JA: 旧 JAR を退避バックアップの上で、既存データを保持したままバージョンまたはコアを更新する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    from services.server_upgrade import upgrade_server_version

    try:
        res = await upgrade_server_version(
            server=server,
            target_version=payload.target_version,
            target_type=payload.target_type,
            target_build=payload.target_build,
            loader_version=payload.loader_version,
            installer_version=payload.installer_version,
            forge_version=payload.forge_version,
            neoforge_version=payload.neoforge_version,
            bedrock_manual_url=payload.bedrock_manual_url,
            bedrock_channel=payload.bedrock_channel,
        )
        await _log_audit(
            db,
            current_user,
            "server_version_upgrade",
            f"{server.name} -> {res.get('new_version') or payload.target_version or 'latest'}",
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        await db.refresh(server)
        return res
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.put("/{server_id}/resource-limits", response_model=ServerOut)
async def update_resource_limits_endpoint(
    *,
    server_id: str,
    payload: ServerResourceLimitsUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    """
    EN: Update hard physical memory (RSS) and CPU quota limits for server process.
    JA: サーバープロセスのハード物理メモリ (RSS) および CPU クォータ上限値を更新する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    server.memory_max_mb = payload.memory_max_mb
    server.cpu_quota_percent = payload.cpu_quota_percent
    await _log_audit(
        db,
        current_user,
        "server_resource_limits_update",
        f"{server.name} (mem={server.memory_max_mb}MB, cpu={server.cpu_quota_percent}%)",
        ip=request.client.host if request.client else "",
        server_id=server.id,
    )
    await db.commit()
    await db.refresh(server)
    creds_by_id = await _load_linked_bot_credentials(db, [server])
    s_cid = str(getattr(server, "discord_bot_credential_id", "") or "").strip()
    return ServerOut(**_server_to_dict(server, bot_cred=creds_by_id.get(s_cid) if s_cid else None))


@router.patch("/{server_id}", response_model=ServerOut)
async def update_server(
    *,
    server_id: str,
    payload: ServerUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.update"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    old_port = server.port
    # サブポート (Bedrock=server-portv6 / Java=query.port) の変更検知用。
    old_port_secondary = server.port_secondary
    old_motd = server.motd
    update_data = payload.model_dump(exclude_none=True)

    # クラッシュ時自動再起動フラグの後方互換同期
    if "auto_restart_on_crash" in update_data and update_data["auto_restart_on_crash"] is not None:
        update_data["auto_restart"] = bool(update_data["auto_restart_on_crash"])
    elif "auto_restart" in update_data and update_data["auto_restart"] is not None:
        update_data["auto_restart_on_crash"] = bool(update_data["auto_restart"])

    # EN: Validate port range (1-65535). Allow sharing the same port across stopped servers to support server preparation and exclusive switching.
    # JA: ポート範囲（1〜65535）を検証する。サーバーの事前構築や排他切り替え運用を支えるため、停止中サーバー間での同一ポート設定を許容する。
    if "port" in update_data and update_data["port"] is not None:
        new_port = int(update_data["port"])
        if not (1 <= new_port <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={new_port}")

    # サブポートの範囲バリデーション
    if "port_secondary" in update_data and update_data["port_secondary"] is not None:
        new_secondary = int(update_data["port_secondary"])
        if not (1 <= new_secondary <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={new_secondary}")
    elif "port_secondary" in payload.model_fields_set and payload.port_secondary is None:
        # EN: Clear secondary port to None when explicitly nulled so server.properties returns to automatic binding.
        # JA: port_secondary が明示的に None 指定された場合は DB をクリアし、server.properties を自動割当へ戻す。
        update_data["port_secondary"] = None

    # EN: Allow resetting metrics_retention_days back to None (inherit system default) via partial PATCH.
    # JA: 部分更新時に metrics_retention_days を明示的に None 指定してシステム既定継承へ戻せるようにする。
    if "metrics_retention_days" in payload.model_fields_set and payload.metrics_retention_days is None:
        update_data["metrics_retention_days"] = None

    # EN: Allow clearing hard resource limit overrides back to None (unlimited) via partial PATCH.
    # JA: 部分更新時にリソース制限の上書き値を明示的に None 指定して無制限設定へ戻せるようにする。
    for limit_field in ("memory_max_mb", "cpu_quota_percent"):
        if limit_field in payload.model_fields_set and getattr(payload, limit_field) is None:
            update_data[limit_field] = None

    # Bedrock の server-name バリデーション / 正規化。
    # サーバー種別の変更と同時に motd が送られるケースを考慮し、
    # 更新後の種別で判定する。Microsoft Learn 仕様: セミコロンを含まない任意文字列。
    if "server_type" in update_data and update_data["server_type"] is not None:
        normalized_stype = str(update_data["server_type"]).strip().lower()
        if normalized_stype not in ALLOWED_SERVER_TYPES:
            raise HTTPException(
                400,
                detail=f"i18n:api.servers.invalid_server_type?type={update_data['server_type']}",
            )
        update_data["server_type"] = normalized_stype
    new_server_type = (update_data.get("server_type") or server.server_type or "").lower()
    if "motd" in update_data and update_data["motd"] is not None:
        if new_server_type == "bedrock":
            if ";" in str(update_data["motd"]):
                raise HTTPException(400, detail="i18n:api.servers.invalid_server_name")
            # 単一行文字列へ正規化 (前後空白除去 / 改行→スペース)
            update_data["motd"] = normalize_bedrock_server_name(str(update_data["motd"]))
        else:
            # Java 版: 実改行や実体 § が直接送られてきた場合でも
            # 保存形式 (\u00A7 / \n / 必要に応じ \uXXXX) へ正規化して DB を統一する。
            # フロントから既に保存形式で届く場合はこの変換は冪等 (再エンコードされない)。
            raw_motd = str(update_data["motd"])
            if "\u00a7" in raw_motd or "\n" in raw_motd or "\r" in raw_motd:
                update_data["motd"] = encode_java_motd_for_properties(raw_motd, server.mc_version or "")

    # jvm_args に埋め込まれた Fabric メタ情報を除去して保存する
    # (旧データの後始末と、設定画面からの再保存時の二重登録防止)。
    if "jvm_args" in update_data and update_data["jvm_args"] is not None:
        _validate_safe_jvm_args(str(update_data["jvm_args"]))
        update_data["jvm_args"] = _clean_fabric_meta_from_jvm_args(str(update_data["jvm_args"]))

    # EN: Validate persisted Discord webhook URL against SSRF rules and encrypt newly provided bot tokens before DB write.
    # JA: DB 保存前に Discord Webhook URL の SSRF 安全性検証および新規 Bot トークンの暗号化を実行する。
    if "discord_webhook_url" in update_data and update_data["discord_webhook_url"] is not None:
        wh_url = str(update_data["discord_webhook_url"]).strip()
        if wh_url:
            from services import webhook_guard

            wh_ok, _wh_reason = await webhook_guard.validate_webhook_url(wh_url, resolve_dns=False)
            if not wh_ok:
                raise HTTPException(400, detail="i18n:api.settings.invalid_webhook_url")
        update_data["discord_webhook_url"] = wh_url

    from services.discord_credentials import (
        normalize_bot_token,
        resolve_server_bot_auth,
        validate_bot_credential_for_server,
    )

    prev_bot_auth = await resolve_server_bot_auth(db, server)
    clear_direct_tok = bool(update_data.pop("clear_discord_bot_token", False))
    switched_to_cred = False
    if "discord_bot_credential_id" in payload.model_fields_set:
        raw_cid = str(update_data.get("discord_bot_credential_id") or "").strip()
        if raw_cid:
            try:
                validated_cred = await validate_bot_credential_for_server(db, raw_cid, server.id)
            except ValueError as exc:
                err_key = str(exc)
                if err_key == "credential_scope_mismatch":
                    raise HTTPException(403, detail="credential_scope_mismatch") from None
                raise HTTPException(400, detail=f"i18n:api.discord.{err_key}") from None
            update_data["discord_bot_credential_id"] = validated_cred.id
            # EN: Clear any legacy direct token when switching to a managed credential set reference.
            # JA: 資格情報セット参照へ切り替えた際は古い個別暗号化トークンの残存を防ぐため消去する。
            update_data["discord_bot_token"] = ""
            switched_to_cred = True
        else:
            update_data["discord_bot_credential_id"] = None

    if not switched_to_cred:
        if "discord_bot_token" in update_data and update_data["discord_bot_token"] is not None:
            if update_data.get("discord_bot_credential_id"):
                update_data.pop("discord_bot_token", None)
            else:
                tok = normalize_bot_token(str(update_data["discord_bot_token"]))
                update_data["discord_bot_token"] = encrypt_str(tok) if tok else ""
        elif clear_direct_tok and not update_data.get("discord_bot_credential_id"):
            update_data["discord_bot_token"] = ""

    if "discord_channel_id" in update_data and update_data["discord_channel_id"] is not None:
        update_data["discord_channel_id"] = str(update_data["discord_channel_id"]).strip()

    if "discord_allowed_role_ids" in update_data and update_data["discord_allowed_role_ids"] is not None:
        update_data["discord_allowed_role_ids"] = str(update_data["discord_allowed_role_ids"]).strip()

    if "discord_config" in update_data:
        raw_dc_cfg = update_data.pop("discord_config")
        if raw_dc_cfg is not None:
            validated_dc = ServerDiscordCustomizationConfig.model_validate(raw_dc_cfg)
            update_data["discord_config_json"] = validated_dc.model_dump_json()

    # EN: Validate dynmap_url ensuring only http/https URLs are permitted to prevent stored XSS.
    # JA: ストアド XSS を防止するため、dynmap_url に http/https スキームのみを許容する。
    if "dynmap_url" in update_data and update_data["dynmap_url"]:
        d_url = str(update_data["dynmap_url"]).strip()
        from urllib.parse import urlparse

        parsed = urlparse(d_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise HTTPException(400, detail="i18n:api.servers.dynmap_url_invalid")
        update_data["dynmap_url"] = d_url

    # 起動ファイル名 (launch_file) / jar_file の安全性チェック。
    # サーバーディレクトリ内のファイル名のみ許可し、パス区切り (/, \\) や
    # トラバーサル (..) を含む値は拒否する (Windows / Ubuntu / Termux 共通)。
    for _lf_key in ("launch_file", "jar_file"):
        if _lf_key in update_data and update_data[_lf_key] is not None:
            _lf_val = str(update_data[_lf_key]).strip()
            if _lf_val and (
                _lf_val != os.path.basename(_lf_val.replace("\\", "/")) or _lf_val in (".", "..") or "\x00" in _lf_val
            ):
                raise HTTPException(400, detail="i18n:api.servers.invalid_launch_file")
            update_data[_lf_key] = _lf_val

    # Bedrock では jar_file を空文字に強制し、launch_file を
    # OS 既定 (bedrock_server[.exe]) へ正規化する。ユーザー指定のカスタム名は尊重。
    if new_server_type == "bedrock":
        update_data["jar_file"] = ""
        update_data["launch_file"] = _normalize_bedrock_launch(
            str(update_data.get("launch_file") or getattr(server, "launch_file", "") or "")
        )

    # EN: Validate RCON port range and check conflicts against server ports; allow resetting to default (None).
    # JA: RCON ポートの範囲およびサーバーポートとの競合を検証し、明示的な None 指定による既定値リセットも許可する。
    if "rcon_port" in update_data and update_data["rcon_port"] is not None:
        _new_rcon_port = int(update_data["rcon_port"])
        if not (1 <= _new_rcon_port <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={_new_rcon_port}")
        _eff_port = int(update_data.get("port", server.port))
        _eff_secondary = (
            update_data["port_secondary"] if "port_secondary" in payload.model_fields_set else server.port_secondary
        )
        if _new_rcon_port == _eff_port or (_eff_secondary is not None and _new_rcon_port == int(_eff_secondary)):
            raise HTTPException(400, detail=f"i18n:api.servers.rcon_port_in_use?port={_new_rcon_port}")
    elif "rcon_port" in payload.model_fields_set and payload.rcon_port is None:
        update_data["rcon_port"] = None

    # EN: Per-server Java runtime major version configuration.
    # Bedrock サーバーは Java 不要のため常に None に正規化。
    # Java サーバーで明示指定された場合はバリデーションし、空文字または None は None (デフォルト/自動解決) とする。
    if "java_version" in payload.model_fields_set:
        if new_server_type == "bedrock":
            update_data["java_version"] = None
        else:
            jv_val = (payload.java_version or "").strip()
            if jv_val:
                import re

                if not re.match(r"^[A-Za-z0-9._-]{1,32}$", jv_val):
                    raise HTTPException(400, detail="i18n:api.servers.invalid_java_version")
                update_data["java_version"] = jv_val
            else:
                update_data["java_version"] = None

    for field, value in update_data.items():
        setattr(server, field, value)

    # EN: Immediately reflect port or MOTD changes into server.properties.
    # ファイルがまだ無い場合でも作成する (作成時同期と同じくズレを残さないため)。
    # EN: Secondary port modification triggers server.properties synchronization.
    # EN: RCON configuration change triggers server.properties synchronization.
    _rcon_changed = "rcon_enabled" in update_data or "rcon_port" in update_data
    if (
        (
            server.port != old_port
            or server.motd != old_motd
            or server.port_secondary != old_port_secondary
            or _rcon_changed
        )
        and server.directory
        and os.path.isdir(server.directory)
    ):
        _sync_server_properties_for(server, create=(new_server_type not in ("velocity", "bungeecord")))
        # EN: Persist auto-generated RCON password to database.
        if getattr(server, "rcon_password", "") and "rcon_password" not in update_data:
            try:
                await db.commit()
            except Exception as e:  # noqa: BLE001
                logger.warning(f"RCON password persist failed for {server_id}: {e}")

    # 設定変更イベント (グラフマーカー) の自動記録。
    # Minecraft 版 / サーバー種別 / JVM 引数 / メモリ割当の変更を監査可能な
    # イベントとして残す (作成者 = 操作ユーザー、作成元 = auto)。
    # イベント記録の失敗は本体処理に影響しない (emit_event 内で例外捕捉)。
    _CONFIG_EVENT_MAP = {
        "mc_version": "config.mc_version",
        "server_type": "config.mc_version",
        "jvm_args": "config.jvm_args",
        "max_memory": "config.jvm_args",
        "min_memory": "config.jvm_args",
    }
    _settings_changed: list = []
    for _ck in update_data:
        _ce = _CONFIG_EVENT_MAP.get(_ck)
        if _ce is not None:
            await alertevt.emit_event(
                _ce,
                server_id=server.id,
                label=_ck,
                detail={"field": _ck},
                created_by=current_user.username,
                source="auto",
            )
        elif _ck not in ("motd",):
            _settings_changed.append(_ck)
    if _settings_changed:
        await alertevt.emit_event(
            "config.settings",
            server_id=server.id,
            label=",".join(sorted(set(_settings_changed)))[:256],
            detail={"fields": sorted(set(_settings_changed))},
            created_by=current_user.username,
            source="auto",
        )

    await _log_audit(
        db,
        current_user,
        "server_update",
        server.name,
        ip=request.client.host if request.client else "",
        server_id=server.id,
    )
    await db.commit()
    await db.refresh(server)
    try:
        from services.discord_service import get_discord_service, parse_server_discord_config

        discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
        new_bot_auth = await resolve_server_bot_auth(db, server)
        discord_svc.update_runtime_config(
            server.id,
            channel_id=new_bot_auth["channel_id"],
            chat_relay_enabled=bool(getattr(server, "discord_chat_relay_enabled", True)),
            allowed_role_ids=getattr(server, "discord_allowed_role_ids", "") or "",
            discord_config=parse_server_discord_config(getattr(server, "discord_config_json", "") or ""),
        )
        bot_status = discord_svc.get_bot_status(server.id, server_row=server)
        is_active = bot_status.get("status") in ("running", "starting") or bool(bot_status.get("running"))
        if is_active and new_bot_auth["token"] != prev_bot_auth["token"]:
            if new_bot_auth["token"]:
                await discord_svc.start_bot(
                    server.id,
                    new_bot_auth["token"],
                    new_bot_auth["channel_id"],
                    chat_relay_enabled=bool(getattr(server, "discord_chat_relay_enabled", True)),
                    allowed_role_ids=getattr(server, "discord_allowed_role_ids", "") or "",
                    token_is_plain=True,
                )
            else:
                await discord_svc.stop_bot(server.id)
    except Exception:  # noqa: BLE001
        pass
    creds_by_id = await _load_linked_bot_credentials(db, [server])
    s_cid = str(getattr(server, "discord_bot_credential_id", "") or "").strip()
    d = _server_to_dict(server, bot_cred=creds_by_id.get(s_cid) if s_cid else None)
    tag_res = await db.execute(
        select(ServerTag.name).where(ServerTag.server_id == server_id).order_by(ServerTag.created_at.asc())
    )
    d["tags"] = [row[0] for row in tag_res.all() if row[0]]
    return ServerOut(**d)


@router.post("/{server_id}/launch-preview", response_model=LaunchPreviewOut)
async def launch_preview(
    *,
    server_id: str,
    payload: LaunchPreviewRequest,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.read"))],
):
    """
    EN: Generate command line preview for server startup without launching the process.
    JA: プロセスを起動せずに、サーバー起動コマンドラインの表示用プレビューを生成する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    stype = (payload.server_type or server.server_type or "").lower()
    # EN: Resolve empty launch_file falling back to DB jar_file.
    # フォールバックしていたため、Bedrock で空欄 (＝OS 既定の実行ファイル名で
    # 起動する意図) の場合でも、実際には使われない jar_file (例: server.jar) を
    # プレビュー表示してしまっていた。実起動と同じ解決規則
    # (Bedrock 空欄 → bedrock_server[.exe] / Java 空欄 → jar_file → server.jar) を
    # 適用するため、フォールバックは build_launch_preview 内部に委譲する。
    launch_file = (payload.launch_file or "").strip()
    min_mem = (payload.min_memory or "").strip() or server.min_memory
    max_mem = (payload.max_memory or "").strip() or server.max_memory
    jvm_args = payload.jvm_args if payload.jvm_args is not None else server.jvm_args

    # EN: Pass jar_file and server_dir for Forge/NeoForge launch scripts.
    # run.sh 起動分岐もプレビューへ反映させる (表示 = 実起動の一致を保証)。
    eff_java_path = (payload.java_path or "").strip()
    if (not eff_java_path or eff_java_path == "java") and stype != "bedrock":
        eff_jv = payload.java_version if "java_version" in payload.model_fields_set else server.java_version
        eff_jv = (eff_jv or "").strip() or None
        if eff_jv:
            resolved_jv_path = resolve_java_path_for_version(eff_jv)
            if resolved_jv_path:
                eff_java_path = resolved_jv_path
        if not eff_java_path or eff_java_path == "java":
            try:
                eff_java_path = await ensure_java(server.mc_version, server_type=stype)
            except Exception:  # noqa: BLE001
                eff_java_path = "java"
    elif not eff_java_path:
        eff_java_path = "java"

    preview = build_launch_preview(
        server_type=stype,
        launch_file=launch_file,
        min_mem=min_mem,
        max_mem=max_mem,
        jvm_args=jvm_args or "",
        jar_file=(payload.jar_file or "").strip() or server.jar_file or "",
        java_path=eff_java_path,
        server_dir=server.directory or "",
    )
    # EN: Note existence of launch file in preview metadata.
    # フロント側で「存在しない起動ファイル名」を警告表示するために使用する。
    notes = dict(preview.get("notes") or {})
    notes["launch_file_exists"] = _launch_file_exists(
        server.directory or "",
        stype,
        launch_file,
        (payload.jar_file or "").strip() or server.jar_file or "",
    )
    preview["notes"] = notes
    return LaunchPreviewOut(**preview)


@router.delete("/{server_id}")
async def delete_server(
    *,
    server_id: str,
    request: Request,
    delete_files: bool = False,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.delete"))],
    # EN: Require re-authentication for server deletion.
    # 未提示の場合は 403 + i18n:auth.reauth_required を返し、フロントエンドが
    # 再認証モーダルを開いて自動リトライする (frontend/src/lib/reauth.ts)。
    _reauth: ReauthDep,
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    if lifecycle_guard.group_hold(server_id) is not None:
        raise HTTPException(409, detail="i18n:api.server_groups.member_busy")

    if is_server_download_running(server_id) or TaskManager.has_active_task_for_server(
        server_id, task_types=("download", "install")
    ):
        await cancel_server_download_job(db, server_id, wait_timeout=5.0)
    TaskManager.purge_server_tasks(server_id)
    await file_upload_service.cancel_for_server(db, server_id, current_user)

    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        await proc.stop()
    if proc:
        await proc.force_kill()
    MinecraftManager.remove(server_id)
    await asyncio.sleep(0.5)

    server_dir = server.directory
    server_name = server.name
    # EN: Explicitly clean up all dependent records in topological order so SQLite foreign_keys=ON never rejects deletion.
    # JA: SQLite foreign_keys=ON 環境を含め外部キー制約エラーを起こさないよう、依存関係の子から親へ順に明示整理する。
    from models import (
        AlertIncident,
        AlertIncidentEntry,
        AlertRule,
        AuditLog,
        AutomationConfirmation,
        AutomationExecutionLog,
        AutomationProfile,
        Backup,
        BackupProfile,
        DiscordCredentialSet,
        DiscordMessageTemplate,
        GroupPermissionGrant,
        ImportSession,
        MetricRollup,
        Notification,
        NotificationRead,
        PlayerSessionHash,
        RetainedBackupConnection,
        RoleServerScope,
        ScheduledTask,
        ServerCrashRecord,
        ServerMetric,
        ServerMetricEvent,
        ServerPortMapping,
        TunnelEndpoint,
        UserPermissionGrant,
        WorldResetJob,
    )
    from services import port_mapping_manager, tunnel_manager
    from sqlalchemy import delete as _sql_delete
    from sqlalchemy import or_ as _sql_or
    from sqlalchemy import update as _sql_update

    disabled_automations = await leave_group(db, server)
    await tunnel_manager.stop_tunnels_for_server(server_id, db=db)
    await port_mapping_manager.release_server_mappings(server_id, db=db)
    await db.execute(_sql_delete(ServerPortMapping).where(ServerPortMapping.server_id == server_id))
    await db.execute(_sql_delete(TunnelEndpoint).where(TunnelEndpoint.server_id == server_id))

    await db.execute(_sql_delete(MetricRollup).where(MetricRollup.server_id == server_id))
    await db.execute(_sql_delete(ServerMetricEvent).where(ServerMetricEvent.server_id == server_id))
    await db.execute(_sql_delete(ServerCrashRecord).where(ServerCrashRecord.server_id == server_id))
    await db.execute(_sql_delete(WorldResetJob).where(WorldResetJob.server_id == server_id))
    await db.execute(_sql_delete(ServerMetric).where(ServerMetric.server_id == server_id))
    await db.execute(_sql_delete(PlayerSessionHash).where(PlayerSessionHash.server_id == server_id))

    rule_ids_subq = select(AlertRule.id).where(AlertRule.server_id == server_id)
    inc_ids_subq = select(AlertIncident.id).where(
        _sql_or(AlertIncident.server_id == server_id, AlertIncident.rule_id.in_(rule_ids_subq))
    )
    await db.execute(_sql_delete(AlertIncidentEntry).where(AlertIncidentEntry.incident_id.in_(inc_ids_subq)))
    await db.execute(_sql_delete(AlertIncident).where(AlertIncident.id.in_(inc_ids_subq)))
    await db.execute(_sql_delete(AlertRule).where(AlertRule.server_id == server_id))

    prof_ids_subq = select(AutomationProfile.id).where(AutomationProfile.server_id == server_id)
    await db.execute(
        _sql_delete(AutomationConfirmation).where(
            _sql_or(AutomationConfirmation.server_id == server_id, AutomationConfirmation.profile_id.in_(prof_ids_subq))
        )
    )
    await db.execute(
        _sql_update(AutomationExecutionLog).where(AutomationExecutionLog.server_id == server_id).values(server_id=None)
    )
    await db.execute(
        _sql_update(AutomationExecutionLog)
        .where(AutomationExecutionLog.profile_id.in_(prof_ids_subq))
        .values(profile_id=None)
    )
    await db.execute(_sql_delete(AutomationProfile).where(AutomationProfile.server_id == server_id))
    await db.execute(_sql_delete(ScheduledTask).where(ScheduledTask.server_id == server_id))

    bk_prof_ids_subq = select(BackupProfile.id).where(BackupProfile.server_id == server_id)
    await db.execute(_sql_update(Backup).where(Backup.profile_id.in_(bk_prof_ids_subq)).values(profile_id=None))
    await db.execute(_sql_delete(Backup).where(Backup.server_id == server_id))
    await db.execute(_sql_delete(BackupProfile).where(BackupProfile.server_id == server_id))
    await db.execute(_sql_delete(RetainedBackupConnection).where(RetainedBackupConnection.server_id == server_id))

    notif_ids_subq = select(Notification.id).where(Notification.server_id == server_id)
    await db.execute(_sql_delete(NotificationRead).where(NotificationRead.notification_id.in_(notif_ids_subq)))
    await db.execute(_sql_delete(Notification).where(Notification.server_id == server_id))

    await db.execute(_sql_delete(RoleServerScope).where(RoleServerScope.server_id == server_id))
    await db.execute(_sql_delete(UserPermissionGrant).where(UserPermissionGrant.server_id == server_id))
    await db.execute(_sql_delete(GroupPermissionGrant).where(GroupPermissionGrant.server_id == server_id))
    await db.execute(_sql_delete(ServerTag).where(ServerTag.server_id == server_id))
    await db.execute(
        _sql_update(MinecraftServer).where(MinecraftServer.id == server_id).values(discord_bot_credential_id=None)
    )
    await db.execute(_sql_delete(DiscordMessageTemplate).where(DiscordMessageTemplate.server_id == server_id))
    await db.execute(_sql_delete(DiscordCredentialSet).where(DiscordCredentialSet.server_id == server_id))

    await db.execute(_sql_update(ImportSession).where(ImportSession.server_id == server_id).values(server_id=None))
    await db.execute(_sql_update(AuditLog).where(AuditLog.server_id == server_id).values(server_id=None))

    # EN: Omit server_id FK on the deletion audit row itself because the server row is removed in this transaction.
    # JA: 同一トランザクション内で削除されるサーバーへの外部キー参照を避けるため server_id=None で監査記録する。
    await _log_audit(
        db,
        current_user,
        "server_delete",
        server_name,
        detail=f"server_id={server_id} delete_files={delete_files}",
        ip=request.client.host if request.client else "",
        server_id=None,
    )

    # EN: Purge in-memory active player snapshots for the deleted server.
    # JA: 削除対象サーバーのインメモリプレイヤー名スナップショットを初期化する。
    from services import player_presence

    player_presence.reset(server_id)
    await db.delete(server)
    await db.commit()
    # EN: The server is gone from here on, so a failing follow-up step must not make the request look failed.
    # JA: ここから先ではサーバーは削除済みのため、後続の処理に失敗しても、リクエストを失敗として返してはならない。
    try:
        await announce_disabled(db, disabled_automations)
        await reload_automations()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Automations could not be refreshed after deleting server %s: %s", server_id, str(exc))
    try:
        from services.event_bus import event_bus

        event_bus.publish_sync(
            "dashboard_alerts",
            "triage.updated",
            server_id=server_id,
            payload={"reason": "server_deleted", "server_id": server_id},
        )
        event_bus.publish_sync(
            "notifications",
            "notification.deleted",
            server_id=server_id,
            payload={"server_id": server_id},
        )
    except Exception:  # noqa: BLE001
        pass
    # EN: High-risk actions logged directly to audit trail without noisy alert events.
    await secnotify.notify_high_risk_operation(
        actor=current_user.username,
        action="server_delete",
        target=server_name,
    )
    # EN: Emit notification for server deletion.
    await srvnotify.notify_server_event(
        srvnotify.EVENT_SERVER_DELETE,
        server_name=server_name,
        actor=current_user.username,
    )

    removing = delete_files and await server_removal.begin(server_dir, server_id, server_name, current_user.id)
    if removing:
        return {"message": "i18n:api.servers.deleted_removing_files", "removing_files": True}
    return {"message": "i18n:api.servers.deleted"}


# ──────────────────────────────────────────────
# JAR ダウンロード（手動トリガー）
# ──────────────────────────────────────────────


@router.post("/{server_id}/download-jar")
async def download_jar(
    *,
    server_id: str,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: CurrentUser,
):
    del background_tasks
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    has_access = current_user.role == "admin" or await perms.user_has_server_permission(
        db, current_user, "server.update", server_id
    )
    if not has_access and await perms.user_has_permission(db, current_user, "server.create"):
        allowed = await perms.allowed_server_ids(db, current_user)
        has_access = perms.server_scope_allows(allowed, server_id)
    if not has_access:
        raise HTTPException(403, detail="i18n:auth.forbidden")

    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        raise HTTPException(400, detail="i18n:api.servers.cannot_update_running")
    if is_server_download_running(server_id) or TaskManager.has_active_task_for_server(
        server_id, task_types=("download", "install")
    ):
        raise HTTPException(409, detail="i18n:api.servers.download_already_running")

    # EN: Eagerly read attributes before request session closes and clean stale .part files / old failed notices.
    # JA: バックグラウンド実行前にサーバー属性を確定読込し、残存 .part 一時ファイルと過去の失敗通知を整理する。
    _ = (
        server.id,
        server.name,
        server.display_name,
        server.directory,
        server.mc_version,
        server.server_type,
        server.jar_file,
        server.launch_file,
        server.fabric_loader_version,
        server.fabric_installer_version,
        server.java_version,
    )
    cleanup_stale_part_files(server.directory or "")
    await supersede_failed_server_notifications(db, str(server.id), actor_user_id=current_user.id)

    task = TaskManager.create(
        label=server.display_name or server.name,
        task_type="download",
        server_id=str(server.id),
        detail="i18n:servers.server_setup_preparing",
    )
    spawn_server_download_job(
        lambda: _download_jar_for_server(server, task.id),
        server_id=str(server.id),
        task_id=task.id,
    )
    return {"message": "i18n:api.servers.download_started", "task_id": task.id}


class CancelServerDownloadRequest(BaseModel):
    """
    EN: Request payload for cancelling an active or orphaned server download job.
    JA: 実行中または孤立したサーバーダウンロードジョブをキャンセルするためのリクエストスキーマ。
    """

    notification_id: Optional[str] = None


@router.post("/{server_id}/download/cancel")
async def cancel_server_download(
    *,
    server_id: str,
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
    body: Optional[CancelServerDownloadRequest] = None,
):
    """
    EN: Cancel an active server download/installer job or reconcile stuck running setup notifications immediately.
    JA: 実行中のサーバーダウンロード／インストーラ処理を中断し、孤立した実行中通知も即座にキャンセル済みへ修復する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    has_access = current_user.role == "admin" or await perms.user_has_server_permission(
        db, current_user, "server.update", server_id
    )
    if not has_access and await perms.user_has_permission(db, current_user, "server.create"):
        allowed = await perms.allowed_server_ids(db, current_user)
        has_access = perms.server_scope_allows(allowed, server_id)
    if not has_access:
        raise HTTPException(403, detail="i18n:auth.forbidden")

    res = await cancel_server_download_job(
        db,
        server_id,
        notification_id=(body.notification_id if body else None),
    )
    await _log_audit(
        db,
        current_user,
        AuditAction.SERVER_DOWNLOAD_CANCEL,
        server.name,
        detail=f"active={res['cancelled_active_job']} reconciled={res['reconciled_notifications']}",
        ip=request.client.host if request.client else "",
        server_id=server_id,
    )
    return {"message": "i18n:api.servers.download_cancelled", **res}


# ──────────────────────────────────────────────
# EN: Lifecycle control endpoints (start, stop, restart, force kill).
# JA: 起動 / 停止 / 再起動 / 強制終了エンドポイント。
# ──────────────────────────────────────────────

_BUSY_DETAILS = {
    lifecycle_guard.GROUP: "i18n:api.server_groups.member_busy",
    lifecycle_guard.STARTING: "i18n:api.servers.not_running_starting",
}


def _claim_lifecycle_slot(server_id: str, operation: str) -> lifecycle_guard.LifecycleSlot:
    """
    EN: Take the server for one manual operation, or answer 409 when another operation has it.
    JA: 手動の操作のためにサーバーを確保する。別の操作が使用中の場合は 409 を返す。
    """
    try:
        return lifecycle_guard.claim(server_id, operation)
    except lifecycle_guard.LifecycleBusyError as busy:
        raise HTTPException(
            409, detail=_BUSY_DETAILS.get(busy.operation, "i18n:api.servers.not_running_stopping")
        ) from None


def _assert_server_startable(server: MinecraftServer) -> None:
    """
    EN: Validate directory presence, EULA acceptance, and launch target readiness prior to launch.
    JA: 起動および再起動に先立ち、ディレクトリ・EULA同意・起動ファイルの準備状態を検証する。
    """
    if not _dir_exists(server):
        raise HTTPException(400, detail="i18n:api.servers.dir_missing")
    if not server.eula_accepted and (server.server_type or "").lower() not in _NON_EULA_TYPES:
        raise HTTPException(400, detail="i18n:api.servers.eula_required")
    if not _check_jar_ready(server):
        _lf = (getattr(server, "launch_file", "") or "").strip()
        if server.server_type not in ("forge", "neoforge") and not _launch_file_exists(
            server.directory or "", server.server_type or "", _lf, server.jar_file or ""
        ):
            from urllib.parse import quote as _q

            raise HTTPException(
                400,
                detail=f"i18n:api.servers.launch_file_not_found?file={_q(_lf or server.jar_file)}",
            )
        raise HTTPException(400, detail="i18n:api.servers.jar_missing")


async def _assert_no_managed_port_conflict(db: AsyncSession, server: MinecraftServer) -> None:
    """
    EN: Reject startup or restart when another active managed server overlaps on any listening port.
    JA: 待受ポートが重複する別の管理対象サーバーが稼働中または起動中の場合に 409 Conflict を送出する。
    """
    conflict_srv = await find_active_port_conflict(db, server)
    if conflict_srv is not None:
        conflict_label = (conflict_srv.display_name or conflict_srv.name or "").strip() or conflict_srv.name
        conflict_port = find_conflicting_port_number(server, conflict_srv)
        raise HTTPException(
            409,
            detail=f"i18n:api.servers.port_active_conflict?port={conflict_port}&server={_i18n_param(conflict_label)}",
        )


def _assert_process_not_busy_for_start(proc: Optional[Any], *, allow_running: bool) -> None:
    """
    EN: Guard lifecycle endpoints against conflicting active process state transitions.
    JA: 既存のプロセス状態（起動中・停止中・稼働中）との競合を検知して適切な HTTP エラーを送出する。
    """
    if not proc:
        return
    status = getattr(proc, "status", "")
    if status == "starting":
        raise HTTPException(409, detail="i18n:api.servers.not_running_starting")
    if status == "stopping":
        raise HTTPException(409, detail="i18n:api.servers.not_running_stopping")
    if not allow_running and status == "running":
        raise HTTPException(400, detail="i18n:api.servers.already_running")


async def _launch_prepared_process(server: MinecraftServer, db: AsyncSession) -> None:
    """
    EN: Synchronize server.properties, construct a fresh process instance from DB, and spawn it.
    JA: server.properties を同期したうえで DB の最新設定からプロセスを構築し起動を実行する。
    """
    await MinecraftManager.wait_crash_recorded(server.id)
    MinecraftManager.cancel_pending_restart(server.id)
    if server.directory:
        _sync_server_properties_for(
            server,
            create=((server.server_type or "").lower() not in _NON_EULA_TYPES),
        )

    proc = await build_process_for_server(server)
    MinecraftManager.set(server.id, proc)
    was_open = await crash_guard_service.begin_manual_start(db, server)
    success = await proc.start()
    if not success:
        await crash_guard_service.cancel_manual_start(db, server, was_open)
        if server.status != "stopped":
            server.status = "stopped"
            await db.commit()
        if proc.last_start_error:
            raise HTTPException(409, detail=f"i18n:api.world_reset.start.{proc.last_start_error}")
        _reason = "spawn_failed" if getattr(proc, "status", "") == "crashed" else ""
        if _reason:
            raise HTTPException(500, detail="i18n:api.servers.start_failed_spawn?reason=spawn_failed")
        raise HTTPException(500, detail="i18n:api.servers.start_failed")


# EN: Strong references keep background launches from being garbage collected before they finish.
# JA: 裏で続行する起動処理が、完了前にガベージコレクションされることを防ぐための参照。
_BACKGROUND_LAUNCHES: set[asyncio.Task[Any]] = set()


async def _launch_in_background(slot: lifecycle_guard.LifecycleSlot, username: str, ip: str) -> None:
    """
    EN: Finish a launch that may outlast the HTTP request, because of a reserved world reset or a port that is not free
        yet, then release the lifecycle slot.
    JA: 予約済みワールドリセットや、まだ空いていないポートのために HTTP リクエストより長くかかる起動を最後まで行い、
        操作スロットを解放する。
    """
    import database as db_module
    from services.minecraft_control import perform_server_restart, perform_server_start

    server_id, op = slot.server_id, slot.operation
    try:
        with lifecycle_guard.holding(slot):
            async with db_module.AsyncSessionLocal() as db:
                run = perform_server_restart if op == "restarting" else perform_server_start
                result = await run(db, server_id)
                server = await db.get(MinecraftServer, server_id)
                if not result.ok or server is None:
                    logger.warning("Background launch of server %s failed: %s", server_id, result.message)
                    # EN: Reset failures are already reported with their cause, and whoever stopped the server by force
                    #     knows why it is down. Other failures would go unnoticed.
                    # JA: リセットの失敗は原因つきで通知済みで、強制停止した人は停止の理由を知っている。
                    #     それ以外の失敗は気づかれないため、知らせる。
                    if (
                        server is not None
                        and result.message != "force_stopped"
                        and not result.message.startswith("world_reset_start_")
                    ):
                        await _lifecycle_svc.report_launch_failure(server, result.detail.get("port"))
                    return
                action, notice, event = (
                    ("server_restart", srvnotify.EVENT_SERVER_RESTART, alertevt.EVT_SERVER_RESTART)
                    if op == "restarting"
                    else ("server_start", srvnotify.EVENT_SERVER_START, alertevt.EVT_SERVER_START)
                )
                user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
                await _log_audit(db, user, action, server.name, ip=ip, server_id=server.id)
                await db.commit()
                await srvnotify.notify_server_event(notice, server_id=server.id, server_name=server.display_name or server.name, actor=username)
                await alertevt.emit_event(event, server_id=server.id, label=server.name)
    except Exception as exc:  # noqa: BLE001
        logger.error("Background launch of server %s failed: %s", server_id, str(exc))


async def _defer_launch(
    db: AsyncSession,
    slot: lifecycle_guard.LifecycleSlot,
    current_user: User,
    request: Request,
    *,
    port_is_closing: bool = False,
) -> Optional[dict[str, Any]]:
    """
    EN: Continue in the background when the launch must reset the world or wait for a port first; the task then owns the
        slot.
    JA: 起動前にワールドのリセットやポートの待機が必要な場合は裏で続行する。以後、操作スロットはそのタスクが保持する。
    """
    from services.world_reset.service import has_reservation

    message = ""
    if await has_reservation(db, slot.server_id):
        message = "i18n:api.world_reset.resetting_before_start"
    elif port_is_closing:
        message = "i18n:api.servers.waiting_for_port"
    if not message:
        return None
    ip = request.client.host if request.client else ""
    task = asyncio.create_task(_launch_in_background(slot, current_user.username, ip))
    _BACKGROUND_LAUNCHES.add(task)
    task.add_done_callback(_BACKGROUND_LAUNCHES.discard)
    return {"message": message, "background": True}


@router.post("/{server_id}/start")
async def start_server(
    *,
    server_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.lifecycle.start"))],
):
    """
    EN: Validate runtime readiness and port availability, then start the target server process.
    JA: 起動前条件とポート空き状態を検証し、対象サーバープロセスを起動する。
    """
    slot = _claim_lifecycle_slot(server_id, lifecycle_guard.STARTING)
    deferred: Optional[dict[str, Any]] = None
    try:
        result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
        server = result.scalar_one_or_none()
        if not server:
            raise HTTPException(404, detail="i18n:api.servers.not_found")

        _assert_process_not_busy_for_start(MinecraftManager.get(server_id), allow_running=False)
        _assert_server_startable(server)

        await _assert_no_managed_port_conflict(db, server)

        busy_port, closing = await _lifecycle_svc.find_blocking_port(_lifecycle_svc.get_server_listening_ports(server))
        if busy_port is not None and not closing:
            raise HTTPException(409, detail=f"i18n:api.servers.port_in_use?port={busy_port}")

        deferred = await _defer_launch(db, slot, current_user, request, port_is_closing=closing)
        if deferred is not None:
            return deferred
        await _launch_prepared_process(server, db)

        server.status = "running"
        # EN: Persist last started timestamp because in-memory process state does not survive restarts.
        # JA: プロセスの started_at はバックエンド再起動で消失するため DB へ永続化する。
        server.last_started_at = datetime.now(timezone.utc)
        await _log_audit(
            db,
            current_user,
            "server_start",
            server.name,
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        # EN: Emit startup notification and metric correlation alert event.
        # JA: サーバー起動通知およびメトリクス相関イベントを発行する。
        await srvnotify.notify_server_event(
            srvnotify.EVENT_SERVER_START,
            server_id=str(server.id),
            server_name=server.display_name or server.name,
            actor=current_user.username,
        )
        await alertevt.emit_event(
            alertevt.EVT_SERVER_START,
            server_id=str(server.id),
            label=server.name,
        )
        if getattr(server, "upnp_enabled", False):
            from services import port_mapping_manager

            port_mapping_manager.schedule_server_mappings(str(server.id))
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "server_status",
                "server.status_changed",
                server_id=str(server.id),
                payload={"status": server.status, "name": server.name},
            )
        except Exception:  # noqa: BLE001
            pass
        try:
            from services.discord_service import get_discord_service

            discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
            await discord_svc.on_mc_server_started(str(server.id))
            asyncio.create_task(
                discord_svc.notify_server_event(
                    str(server.id),
                    event="start",
                    server_name=(server.display_name or server.name),
                )
            )
        except Exception:  # noqa: BLE001
            pass
        return {"message": "i18n:api.servers.started"}
    finally:
        if deferred is None:
            lifecycle_guard.release(slot)


@router.post("/{server_id}/stop")
async def stop_server(
    *,
    server_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.lifecycle.stop"))],
):
    proc = MinecraftManager.get(server_id)
    # EN: Return 409 Conflict if attempting to stop while server is still starting; force-kill remains available.
    # JA: 起動処理中の停止要求は 409 Conflict で明示拒否し、強制終了操作は緊急手段として許可する。
    if proc and proc.status == "starting":
        raise HTTPException(409, detail="i18n:api.servers.not_running_starting")
    if not proc or proc.status != "running":
        raise HTTPException(400, detail="i18n:api.servers.not_running")
    with lifecycle_guard.holding(_claim_lifecycle_slot(server_id, lifecycle_guard.STOPPING)):
        await proc.stop()
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server:
        server.status = "stopped"
        await _log_audit(
            db,
            current_user,
            "server_stop",
            server.name,
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        # EN: Emit notification for server shutdown.
        await srvnotify.notify_server_event(
            srvnotify.EVENT_SERVER_STOP,
            server_id=str(server.id),
            server_name=server.display_name or server.name,
            actor=current_user.username,
        )
        # 停止イベントを記録。
        await alertevt.emit_event(
            alertevt.EVT_SERVER_STOP,
            server_id=str(server.id),
            label=server.name,
        )
        from services import port_mapping_manager

        port_mapping_manager.schedule_release_server_mappings(str(server.id))
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "server_status",
                "server.status_changed",
                server_id=str(server.id),
                payload={"status": "stopped", "name": server.name},
            )
        except Exception:  # noqa: BLE001
            pass
        try:
            from services.discord_service import get_discord_service

            discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
            await discord_svc.notify_server_event(
                str(server.id),
                event="stop",
                server_name=(server.display_name or server.name),
            )
            await discord_svc.on_mc_server_stopped(str(server.id))
        except Exception:  # noqa: BLE001
            pass
    return {"message": "i18n:api.servers.stopped"}


@router.post("/{server_id}/restart")
async def restart_server(
    *,
    server_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.lifecycle.restart"))],
):
    """
    EN: Gracefully stop an active server process, await port release, verify host availability, and relaunch with current DB config.
    JA: 稼働中プロセスを停止してポート解放を待機・再検証したうえで、DB の最新設定を用いてサーバーを再起動する。
    """
    slot = _claim_lifecycle_slot(server_id, lifecycle_guard.RESTARTING)
    deferred: Optional[dict[str, Any]] = None
    try:
        result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
        server = result.scalar_one_or_none()
        if not server:
            raise HTTPException(404, detail="i18n:api.servers.not_found")

        _assert_server_startable(server)

        await MinecraftManager.wait_crash_recorded(server_id)
        old_proc = MinecraftManager.get(server_id)
        _assert_process_not_busy_for_start(old_proc, allow_running=True)

        # EN: Reject before stopping this server if another managed server already holds an overlapping port.
        # JA: 他の管理対象サーバーとポートが競合する場合は、自サーバーを停止させる前に 409 Conflict で拒否する。
        await _assert_no_managed_port_conflict(db, server)

        deferred = await _defer_launch(db, slot, current_user, request)
        if deferred is not None:
            return deferred

        # EN: Stop and remove any existing process first so OS sockets are freed before checking host port availability.
        # JA: 自サーバー自身がポートを保持しているため、OS ポート検査の前に既存プロセスを停止・破棄する。
        had_existing_proc = old_proc is not None
        if old_proc:
            try:
                if old_proc.status == "running":
                    await old_proc.stop()
                else:
                    await old_proc.force_kill()
            except Exception:  # noqa: BLE001
                pass
            MinecraftManager.remove(server_id)

        if slot.cancelled:
            server.status = "stopped"
            await db.commit()
            raise HTTPException(409, detail="i18n:api.servers.not_running")

        ports = _lifecycle_svc.get_server_listening_ports(server)
        # EN: Connections that are still being closed can take a minute, which is too long for this request.
        # JA: 閉じている途中の接続は 1 分ほど残ることがあり、このリクエストの中では待てない。
        closing = False
        busy_port = await _lifecycle_svc.wait_for_ports_released(
            ports, timeout=5.0 if had_existing_proc else 0.0, closing_timeout=0.0
        )
        if busy_port is not None:
            busy_port, closing = await _lifecycle_svc.find_blocking_port(ports)
        if busy_port is not None:
            if had_existing_proc or server.status != "stopped":
                server.status = "stopped"
                await db.commit()
            if closing:
                deferred = await _defer_launch(db, slot, current_user, request, port_is_closing=True)
                return deferred
            raise HTTPException(
                409,
                detail=f"i18n:api.servers.port_in_use?port={busy_port}",
            )

        await _launch_prepared_process(server, db)

        server.status = "running"
        # EN: Update last started timestamp upon successful restart.
        # JA: 再起動成功時は最終起動日時を最新化する。
        server.last_started_at = datetime.now(timezone.utc)
        await _log_audit(
            db,
            current_user,
            "server_restart",
            server.name,
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        # EN: Emit restart notification and metric correlation alert event.
        # JA: サーバー再起動通知およびメトリクス相関イベントを発行する。
        await srvnotify.notify_server_event(
            srvnotify.EVENT_SERVER_RESTART,
            server_id=str(server.id),
            server_name=server.display_name or server.name,
            actor=current_user.username,
        )
        await alertevt.emit_event(
            alertevt.EVT_SERVER_RESTART,
            server_id=str(server.id),
            label=server.name,
        )
        if getattr(server, "upnp_enabled", False):
            from services import port_mapping_manager

            port_mapping_manager.schedule_server_mappings(str(server.id))
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "server_status",
                "server.status_changed",
                server_id=str(server.id),
                payload={"status": server.status, "name": server.name},
            )
        except Exception:  # noqa: BLE001
            pass
        try:
            from services.discord_service import get_discord_service

            discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
            await discord_svc.on_mc_server_started(str(server.id))
            asyncio.create_task(
                discord_svc.notify_server_event(
                    str(server.id),
                    event="restart",
                    server_name=(server.display_name or server.name),
                )
            )
        except Exception:  # noqa: BLE001
            pass
        return {"message": "i18n:api.servers.restarted"}
    finally:
        if deferred is None:
            lifecycle_guard.release(slot)


@router.post("/{server_id}/rcon/regenerate")
async def regenerate_rcon_password(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
    # EN: Re-authentication dependency for security-sensitive password regeneration.
    # JA: パスワード再生成の高危険操作に対する再認証依存。
    _reauth: ReauthDep,
):
    """
    EN: Regenerate RCON password, persist encrypted to DB, and synchronize to server.properties.
    JA: RCON パスワードを再生成し、DB へ暗号化保存して server.properties に同期する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    if (server.server_type or "").lower() == "bedrock":
        raise HTTPException(400, detail="i18n:api.servers.rcon_not_supported_bedrock")

    import secrets as _secrets

    new_password = _secrets.token_urlsafe(24)
    try:
        server.rcon_password = encrypt_str(new_password)
    except Exception as e:  # noqa: BLE001
        logger.error(f"RCON password encryption failed for {server_id}: {e}")
        raise HTTPException(500, detail="i18n:api.servers.rcon_regenerate_failed") from None

    # server.properties へ即時同期 (再起動まで Minecraft 側は旧値のまま)
    if server.directory and os.path.isdir(server.directory):
        _sync_server_properties_for(server, create=False)

    await _log_audit(db, current_user, "server_rcon_regenerate", server.name, ip="", server_id=server.id)
    await db.commit()
    return {"message": "i18n:api.servers.rcon_regenerated"}


@router.post("/{server_id}/force-kill")
async def force_kill_server(
    *,
    server_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.lifecycle.force_stop"))],
    # EN: Require re-authentication for force termination.
    _reauth: ReauthDep,
):
    lifecycle_guard.cancel(server_id)
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.force_kill()
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server:
        server.status = "stopped"
        await _log_audit(
            db,
            current_user,
            "server_force_kill",
            server.name,
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        # EN: High-risk actions logged directly to audit trail without noisy alert events.
        await secnotify.notify_high_risk_operation(
            actor=current_user.username,
            action="server_force_kill",
            target=server.name,
        )
        # EN: Emit notification for force termination.
        await srvnotify.notify_server_event(
            srvnotify.EVENT_SERVER_FORCE_KILL,
            server_id=str(server.id),
            server_name=server.display_name or server.name,
            actor=current_user.username,
        )
        # 強制停止は停止イベントとして記録。
        await alertevt.emit_event(
            alertevt.EVT_SERVER_STOP,
            server_id=str(server.id),
            label=server.name,
            detail={"reason": "force_kill"},
        )
        from services import port_mapping_manager

        port_mapping_manager.schedule_release_server_mappings(str(server.id))
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "server_status",
                "server.status_changed",
                server_id=str(server.id),
                payload={"status": "stopped", "name": server.name, "reason": "force_kill"},
            )
        except Exception:  # noqa: BLE001
            pass
        try:
            from services.discord_service import get_discord_service

            discord_svc = getattr(request.app.state, "discord", None) or get_discord_service()
            await discord_svc.notify_server_event(
                str(server.id),
                event="force_kill",
                server_name=(server.display_name or server.name),
            )
            await discord_svc.on_mc_server_stopped(str(server.id))
        except Exception:  # noqa: BLE001
            pass
    return {"message": "i18n:api.servers.force_killed"}


# ──────────────────────────────────────────────
# EULA
# ──────────────────────────────────────────────


@router.post("/{server_id}/eula")
async def accept_eula(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.update"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404)
    os.makedirs(server.directory, exist_ok=True)
    eula_path = os.path.join(server.directory, "eula.txt")
    with open(eula_path, "w", encoding="utf-8") as f:
        f.write("# Generated by SectorTail\n")
        f.write("# https://aka.ms/MinecraftEULA\n")
        f.write("eula=true\n")
    server.eula_accepted = True
    await db.commit()
    return {"message": "i18n:api.servers.eula_accepted"}


# ──────────────────────────────────────────────
# ステータス / ブロードキャスト
# ──────────────────────────────────────────────


@router.get("/{server_id}/status")
async def server_status(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.lifecycle.read"))],
):
    """
    EN: Return real-time runtime metrics (CPU, memory, uptime, player counts, last started timestamp) and whether
        a backup is in progress.
    JA: リアルタイムのサーバー稼働状態（CPU、メモリ、稼働時間、プレイヤー数、最終起動日時）と、バックアップ中か
        どうかを返す。
    """
    from services.backup_state import is_server_backup_running

    # DB から最終起動日時を取得 (プロセスの有無に関わらず返すため先に読む)。
    last_started_at = None
    try:
        result = await db.execute(select(MinecraftServer.last_started_at).where(MinecraftServer.id == server_id))
        last_started_at = result.scalar_one_or_none()
    except Exception:  # noqa: BLE001
        # DB 読み取り失敗時もステータス取得自体は継続する (None として返す)。
        pass
    if last_started_at is not None:
        if last_started_at.tzinfo is None:
            # naive datetime (SQLite 由来) は UTC と見なす。
            last_started_at = last_started_at.replace(tzinfo=timezone.utc)
        else:
            last_started_at = last_started_at.astimezone(timezone.utc)

    # EN: Read max-players configuration from server.properties.
    # 停止中でもファイルは読めるため、プロセスの有無に関わらず返す。
    max_players = None
    # EN: The running process does not know its port, so the stored one is used to ask for the number of players.
    # JA: 稼働中のプロセスはポート番号を持たないため、参加人数の問い合わせには DB に保存した値を使う。
    port = 0
    try:
        result = await db.execute(
            select(MinecraftServer.directory, MinecraftServer.port).where(MinecraftServer.id == server_id)
        )
        server_dir, stored_port = result.one_or_none() or (None, None)
        port = int(stored_port or 0)
        if server_dir:
            max_players = read_server_properties_max_players(server_dir)
    except Exception:  # noqa: BLE001
        # 読み取り失敗時もステータス取得自体は継続する (None として返す)。
        pass

    proc = MinecraftManager.get(server_id)
    if not proc:
        return {
            "status": "stopped",
            "cpu": 0,
            "memory_mb": 0,
            "uptime_seconds": 0,
            "last_started_at": last_started_at.isoformat() if last_started_at else None,
            "online_players": None,
            "max_players": max_players,
            "backup_running": is_server_backup_running(server_id),
        }
    usage = proc.get_resource_usage()
    uptime = 0
    if proc.started_at:
        uptime = int((datetime.now(timezone.utc) - proc.started_at).total_seconds())
    # EN: Read online player count from shared telemetry cache or lightweight SLP/RakNet ping (zero console `list`).
    # JA: コンソール肥大化を避けるため、共有キャッシュまたは軽量 SLP/RakNet Ping・ログ追跡から人数を取得する。
    online_players = None
    if proc.status == "running":
        from services.automation_engine.state_tracker import AutomationStateTracker
        from services.metrics_service import get_cached_player_snapshot, get_latest_metrics
        from services.server_capabilities import get_server_capabilities
        from services.server_protocol_ping import probe_server_protocol

        caps = get_server_capabilities(getattr(proc, "server_type", "vanilla"))
        if caps.supports_player_tracking:
            snap = get_cached_player_snapshot(server_id)
            if snap is not None and snap.get("count") is not None:
                online_players = int(snap["count"])
                if max_players is None and snap.get("max_players") is not None:
                    max_players = int(snap["max_players"])
            else:
                latest_cnt = get_latest_metrics(server_id).get("player_count")
                if latest_cnt is not None:
                    online_players = int(latest_cnt)
                else:
                    ping_res = await probe_server_protocol(
                        getattr(proc, "server_type", "vanilla"),
                        port,
                        timeout=1.0,
                    )
                    if ping_res is not None:
                        online_players = ping_res.online
                        if max_players is None and ping_res.max_players is not None:
                            max_players = ping_res.max_players
                    elif caps.supports_console_list:
                        online_players = len(AutomationStateTracker.instance().get_tracked_online_players(server_id))
    return {
        "status": proc.status,
        "uptime_seconds": uptime,
        "last_started_at": last_started_at.isoformat() if last_started_at else None,
        "online_players": online_players,
        "max_players": max_players,
        "backup_running": is_server_backup_running(server_id),
        **usage,
    }


@router.post("/{server_id}/broadcast")
async def broadcast(
    server_id: str,
    body: dict,
    # EN: Protect console say command broadcasts using dedicated server.console.write permission.
    # JA: コンソール say コマンドによるブロードキャストを専用の server.console.write 権限で保護する。
    current_user: Annotated[User, Depends(require_server_permission("server.console.write"))],
):
    proc = MinecraftManager.get(server_id)
    if not proc:
        raise HTTPException(404, detail="i18n:api.servers.process_not_found")
    msg = str(body.get("message", "")).replace("\r", " ").replace("\n", " ").strip()
    await proc.send_command(f"say {msg}")
    return {"message": "i18n:api.servers.broadcast_sent"}


# ──────────────────────────────────────────────
# EN: Server historical log archives and crash report endpoints.
# JA: サーバー過去ログアーカイブおよびクラッシュレポート確認 API。
# ──────────────────────────────────────────────


@router.get("/{server_id}/logs/files")
async def get_server_log_files(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.console.read"))],
):
    """
    EN: List available active logs, rotated log archives (.log.gz), crash reports, and memory console output for a server.
    JA: サーバーの最新稼働ログ、過去ログアーカイブ（.log.gz）、クラッシュレポート、およびオンメモリコンソール出力の一覧を取得する。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server is None:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    return await asyncio.to_thread(list_server_logs, server)


@router.get("/{server_id}/logs/content")
async def get_server_log_content(
    *,
    server_id: str,
    log_id: Annotated[str, Query(min_length=1, max_length=255)],
    tail_lines: Annotated[Optional[int], Query(ge=1, le=MAX_READ_LINES)] = DEFAULT_TAIL_LINES,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.console.read"))],
):
    """
    EN: Read, safely decompress, auto-decode, and structure lines from a specified server log or crash report.
    JA: 指定されたサーバーログまたはクラッシュレポートを読み込み、安全な展開・文字コード自動判別・行レベル構造化を行って返す。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server is None:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    return await asyncio.to_thread(read_server_log, server, log_id, tail_lines=tail_lines)


@router.get("/{server_id}/logs/download")
async def download_server_log_file(
    *,
    server_id: str,
    log_id: Annotated[str, Query(min_length=1, max_length=255)],
    decompress: Annotated[bool, Query()] = True,
    mask_ip: Annotated[bool, Query()] = False,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.console.read"))],
):
    """
    EN: Stream a server log or crash report as a downloadable attachment, optionally decompressing .gz archives and redacting IP addresses.
    JA: サーバーログまたはクラッシュレポートをダウンロード用ファイルとして配信する（オプションで .gz 展開および IP アドレスのマスクに対応）。
    """
    from urllib.parse import quote as _url_quote

    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server is None:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    stream, filename, media_type = await asyncio.to_thread(
        prepare_server_log_download,
        server,
        log_id,
        decompress=decompress,
        mask_ip=mask_ip,
    )
    encoded_filename = _url_quote(filename)
    return StreamingResponse(
        stream,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename=\"{filename}\"; filename*=UTF-8''{encoded_filename}",
            "Cache-Control": "no-store",
        },
    )


@router.get("/{server_id}/logs/analysis")
async def get_server_log_analysis(
    *,
    server_id: str,
    log_id: Annotated[str, Query(min_length=1, max_length=255)],
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.console.read"))],
):
    """
    EN: Analyze one crash report or log file and return its probable cause and suspected mods or plugins.
    JA: 1 件のクラッシュレポートまたはログを解析し、推定原因と関与が疑われる Mod / プラグインを返す。
    """
    server = await db.get(MinecraftServer, server_id)
    if server is None:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    path = await asyncio.to_thread(validate_and_resolve_log_path, server, log_id)
    analysis = await asyncio.to_thread(analyze_log_file, server, path, log_id)
    return analysis.to_dict()


@router.get("/{server_id}/crashes")
async def get_server_crashes(
    *,
    server_id: str,
    limit: Annotated[int, Query(ge=1, le=crash_guard_service.CRASH_HISTORY_LIMIT)] = 10,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.console.read"))],
):
    """
    EN: Return the recorded crashes of a server, newest first, together with its crash guard state.
    JA: サーバーのクラッシュ履歴を新しい順に、クラッシュガードの状態とあわせて返す。
    """
    server = await db.get(MinecraftServer, server_id)
    if server is None:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    return await crash_guard_service.get_overview(db, server, limit)


@router.post("/{server_id}/crash-guard/reset")
async def reset_server_crash_guard(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.lifecycle.start"))],
):
    """
    EN: Allow unattended starts again without launching the server.
    JA: サーバーを起動せずに、無人起動の遮断を解除する。
    """
    server = await db.get(MinecraftServer, server_id)
    if server is None:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    await crash_guard_service.reset(db, server, current_user)
    return {"message": "i18n:api.servers.crash_guard_reset"}


# ──────────────────────────────────────────────
# インポート機能
# ──────────────────────────────────────────────
# EN: Server import and orphan directory registration helpers.
# JA: サーバーインポートおよび孤児ディレクトリの再登録ヘルパー。

# EN: In-memory cache for Mojang version whitelist (1-hour TTL).
_MC_VERSION_WHITELIST_CACHE: Dict[str, Any] = {"expires": 0.0, "versions": set()}


async def _load_mc_version_whitelist() -> set:
    """
    EN: Fetch and cache official Minecraft version whitelist from Mojang manifest.
    JA: Mojang マニフェストから公式 Minecraft バージョンのホワイトリストを取得・キャッシュする。
    """
    now = datetime.now(timezone.utc).timestamp()
    cached = _MC_VERSION_WHITELIST_CACHE.get("versions") or set()
    if cached and now < float(_MC_VERSION_WHITELIST_CACHE.get("expires") or 0.0):
        return cached
    fallback = {
        "1.21.11",
        "1.21.10",
        "1.21.9",
        "1.21.8",
        "1.21.7",
        "1.21.6",
        "1.21.5",
        "1.21.4",
        "1.21.3",
        "1.21.2",
        "1.21.1",
        "1.21",
        "1.20.6",
        "1.20.5",
        "1.20.4",
        "1.20.3",
        "1.20.2",
        "1.20.1",
        "1.20",
        "1.19.4",
        "1.19.3",
        "1.19.2",
        "1.19.1",
        "1.19",
        "1.18.2",
        "1.18.1",
        "1.18",
        "1.17.1",
        "1.17",
        "1.16.5",
        "1.16.4",
        "1.15.2",
        "1.14.4",
        "1.13.2",
        "1.12.2",
        "1.11.2",
        "1.10.2",
        "1.9.4",
        "1.8.8",
    }
    versions: set = set()
    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
            resp = await client.get("https://launchermeta.mojang.com/mc/game/version_manifest_v2.json")
            resp.raise_for_status()
            data = resp.json()
        versions = {str(v.get("id", "")) for v in data.get("versions", []) if v.get("id")}
    except Exception as exc:  # noqa: BLE001
        logger.warning("MC version whitelist fetch failed: %s", exc)
    if not versions:
        versions = set(fallback)
    _MC_VERSION_WHITELIST_CACHE["versions"] = versions
    _MC_VERSION_WHITELIST_CACHE["expires"] = now + 3600
    return versions


async def _validate_mc_version(mc_version: Optional[str], stype: str) -> str:
    """
    EN: Validate Minecraft version string according to target server software type.
    JA: サーバー種別に応じて Minecraft バージョン文字列を検証する。
    """
    if stype == "bedrock":
        return (mc_version or "").strip() or "latest"
    if stype == "bungeecord":
        v_bc = (mc_version or "").strip().lstrip("#") or "latest"
        if v_bc != "latest" and not v_bc.isdigit():
            raise HTTPException(400, detail="i18n:api.servers.mc_version_required_or_invalid")
        return v_bc
    if stype == "velocity":
        v_vel = (mc_version or "").strip()
        if not v_vel or not re.match(r"^[A-Za-z0-9._+-]{1,128}$", v_vel) or ".." in v_vel:
            raise HTTPException(400, detail="i18n:api.servers.mc_version_required_or_invalid")
        return v_vel
    v = (mc_version or "").strip()
    if not v:
        raise HTTPException(400, detail="i18n:api.servers.mc_version_required_or_invalid")
    whitelist = await _load_mc_version_whitelist()
    if v not in whitelist:
        raise HTTPException(400, detail="i18n:api.servers.mc_version_required_or_invalid")
    return v


def _import_memory_values(stype: str, max_memory: Optional[str], min_memory: Optional[str]):
    """
    EN: Normalize JVM memory bounds for imported servers (empty strings for Bedrock).
    JA: インポートサーバー用の JVM メモリ上限・下限を正規化する（Bedrock では空文字）。
    """
    if stype == "bedrock":
        return "", ""
    return (max_memory or "2G"), (min_memory or "1G")


def _parse_server_properties(path: Path) -> Dict[str, str]:
    """
    EN: Safely parse server.properties into a dictionary, handling decoding errors gracefully.
    JA: デコードエラーを安全に処理しながら server.properties をキー・値の辞書としてパースする。
    """
    props: Dict[str, str] = {}
    try:
        raw = path.read_bytes().decode("utf-8", errors="replace")
    except (PermissionError, OSError):
        return props
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        props[k.strip()] = v.strip()
    return props


def _detect_orphan_meta(entry_path: Path):
    """
    EN: Detect server type and Minecraft version from unmanaged server directory files.
    JA: 未管理サーバーディレクトリ内の配置ファイルからサーバー種別およびバージョンを推定する。
    """
    detected_type = "vanilla"
    detected_version: Optional[str] = None
    try:
        with os.scandir(entry_path) as it:
            names = {e.name for e in it}
    except (PermissionError, OSError):
        return detected_type, detected_version
    if "bedrock_server" in names or "bedrock_server.exe" in names:
        detected_type = "bedrock"
    props = _parse_server_properties(entry_path / "server.properties")
    if detected_type != "bedrock":
        if props.get("enable-bedrock", "").lower() == "true":
            detected_type = "bedrock"
    detected_version = props.get("version") or props.get("level-name") or None
    return detected_type, detected_version


# EN: Marker files used to detect candidate unmanaged server directories.
_ORPHAN_MARKERS = (
    "server.properties",
    "server.jar",
    "bedrock_server",
    "bedrock_server.exe",
    "world",
    "worlds",
)


# ──────────────────────────────────────────────
# EN: Legacy import endpoints returning HTTP 410 Gone; superseded by /api/v1/import/*.
# JA: HTTP 410 Gone を返す旧インポートエンドポイント（/api/v1/import/* へ移行済み）。
# ──────────────────────────────────────────────

_LEGACY_IMPORT_REMOVED_DETAIL = {
    "code": "IMPORT_LEGACY_REMOVED",
    "i18n_key": "api.import.legacy_removed",
    "params": {},
}


def _raise_import_legacy_removed() -> None:
    """
    EN: Raise HTTP 410 Gone indicating the removed pre-session import endpoint is unavailable.
    JA: レガシーインポートエンドポイントが利用不可であることを示す HTTP 410 Gone 例外を送出する。
    """
    raise HTTPException(status_code=410, detail=dict(_LEGACY_IMPORT_REMOVED_DETAIL))


@router.post("/import/zip")
async def import_from_zip_legacy_removed() -> None:
    """
    EN: Removed legacy ZIP import endpoint returning HTTP 410 Gone.
    JA: 利用不可のレガシー ZIP インポート API（HTTP 410 Gone を返却）。
    """
    _raise_import_legacy_removed()


@router.post("/import/folder/start")
async def import_folder_start_legacy_removed() -> None:
    """
    EN: Removed legacy folder import start endpoint returning HTTP 410 Gone.
    JA: 利用不可のレガシーフォルダインポート開始 API（HTTP 410 Gone を返却）。
    """
    _raise_import_legacy_removed()


@router.post("/import/folder/upload")
async def import_folder_upload_legacy_removed() -> None:
    """
    EN: Removed legacy folder import upload endpoint returning HTTP 410 Gone.
    JA: 利用不可のレガシーフォルダインポートアップロード API（HTTP 410 Gone を返却）。
    """
    _raise_import_legacy_removed()


@router.post("/import/folder/finalize")
async def import_folder_finalize_legacy_removed() -> None:
    """
    EN: Removed legacy folder import finalize endpoint returning HTTP 410 Gone.
    JA: 利用不可のレガシーフォルダインポート確定 API（HTTP 410 Gone を返却）。
    """
    _raise_import_legacy_removed()


@router.post("/import/directory")
async def import_from_directory_legacy_removed() -> None:
    """
    EN: Removed legacy directory import endpoint returning HTTP 410 Gone.
    JA: 利用不可のレガシーディレクトリ登録 API（HTTP 410 Gone を返却）。
    """
    _raise_import_legacy_removed()


@router.post("/import/orphan")
async def import_from_orphan_legacy_removed() -> None:
    """
    EN: Removed legacy orphan import endpoint returning HTTP 410 Gone.
    JA: 利用不可のレガシー Orphan 登録 API（HTTP 410 Gone を返却）。
    """
    _raise_import_legacy_removed()


@router.get("/import/orphans")
async def list_import_orphans_legacy_removed() -> None:
    """
    EN: Removed legacy orphan list endpoint returning HTTP 410 Gone.
    JA: 利用不可のレガシー Orphan 一覧 API（HTTP 410 Gone を返却）。
    """
    _raise_import_legacy_removed()


async def _register_existing_server_dir(
    db: AsyncSession,
    request: Request,
    current_user,
    *,
    directory: Path,
    name: str,
    display_name: str = "",
    stype: str = "vanilla",
    mc_version: str = "",
    port: Optional[int] = None,
    port_secondary: Optional[int] = None,
    max_memory: Optional[str] = None,
    min_memory: Optional[str] = None,
    audit_action: str = "server_import",
) -> MinecraftServer:
    """
    EN: Register an existing filesystem directory into managed MinecraftServer entity.
    JA: 既存のファイルシステムディレクトリを管理対象の MinecraftServer レコードとして登録する。
    """
    name = (name or "").strip()
    stype = (stype or "vanilla").lower()
    is_bedrock = stype == "bedrock"
    # EN: Validate mc_version against whitelist or format requirements.
    mc_version = await _validate_mc_version(mc_version, stype)

    dup = await db.execute(select(MinecraftServer).where(MinecraftServer.name == name))
    if dup.scalar_one_or_none():
        raise HTTPException(400, detail=f"i18n:api.servers.name_in_use?name={_i18n_param(name)}")

    result = await db.execute(select(MinecraftServer.port))
    used_ports = [row[0] for row in result.all()]
    if port is not None:
        try:
            port = int(port)
        except (TypeError, ValueError):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port}") from None
        if not (1 <= port <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port}")
    assigned_port = port or _next_port_for_type(stype, used_ports)
    if port_secondary is not None:
        try:
            port_secondary = int(port_secondary)
        except (TypeError, ValueError):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port_secondary}") from None
        if not (1 <= port_secondary <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port_secondary}")

    # JAR 自動検出。Bedrock には jar_file 概念が存在しないため空文字のまま。
    jar_file = ""
    if not is_bedrock:
        try:
            with os.scandir(directory) as it:
                for entry in it:
                    if entry.name.endswith(".jar") and "installer" not in entry.name.lower():
                        jar_file = entry.name
                        break
        except PermissionError:
            # EN: Translate filesystem permission errors into 403 with localized keys.
            raise HTTPException(403, detail="i18n:api.servers.dir_permission_denied") from None
        jar_file = jar_file or "server.jar"

    # EULA 状態確認 (bytes.decode errors="replace" で壊れた文字コードでも落ちない)。
    eula_accepted = False
    eula_path = directory / "eula.txt"
    if eula_path.is_file():
        try:
            eula_accepted = "eula=true" in eula_path.read_bytes().decode("utf-8", errors="replace").lower()
        except (PermissionError, OSError):
            pass

    # EN: Enforce empty memory settings for Bedrock servers.
    max_memory_v, min_memory_v = _import_memory_values(stype, max_memory, min_memory)

    server = MinecraftServer(
        name=name,
        display_name=(display_name or "").strip() or name,
        server_type=stype,
        mc_version=mc_version,
        java_version=None,
        port=assigned_port,
        port_secondary=port_secondary,
        max_memory=max_memory_v,
        min_memory=min_memory_v,
        jvm_args="",
        jar_file=jar_file,
        # Bedrock は jar_file="" のため OS 既定の bedrock_server[.exe] へ正規化。
        launch_file=(_normalize_bedrock_launch("") if is_bedrock else jar_file),
        motd=(
            normalize_bedrock_server_name("A Minecraft Server powered by SectorTail")
            if is_bedrock
            else encode_java_motd_for_properties("A Minecraft Server powered by SectorTail", mc_version)
        ),
        auto_restart=False,
        directory=str(directory.resolve()),
        status="stopped",
        eula_accepted=eula_accepted,
        rcon_enabled=False,
        sort_order=await next_server_sort_order(db),
    )
    db.add(server)
    await _log_audit(
        db,
        current_user,
        audit_action,
        name,
        detail=f"directory={directory}",
        ip=request.client.host if request.client else "",
        server_id=server.id,
    )
    await db.commit()
    await db.refresh(server)
    # 管理ポートを server.properties へ反映 (Bedrock は server-portv6 も同期)。
    _sync_server_properties_for(server, create=(stype not in ("velocity", "bungeecord")))
    if getattr(server, "rcon_password", ""):
        try:
            await db.commit()
        except Exception as e:  # noqa: BLE001
            logger.warning(f"RCON password persist failed for {server.id}: {e}")
    return server
