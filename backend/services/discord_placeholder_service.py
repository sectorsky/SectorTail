# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Single-pass dynamic placeholder catalog and context builder shared across all Discord delivery paths.
JA: すべての Discord 送信経路で共通利用する単一パス動的プレースホルダー辞書およびコンテキスト構築サービス。
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from core.logging import get_logger
from sqlalchemy import select

from services import metrics_service
from services.discord_avatar_service import resolve_player_identity_and_avatars
from services.minecraft import MinecraftManager
from services.server_capabilities import get_server_capabilities
from services.server_properties import read_server_max_players_for_type

logger = get_logger(__name__)

# EN: Internal sentinel replaced with attachment://server-icon.png only in Embed media fields.
# JA: Embed 画像系フィールド内でのみ attachment://server-icon.png へ置換される内部センチネル値。
SERVER_ICON_SENTINEL = "__SECTORTAIL_SERVER_ICON__"
SERVER_ICON_ATTACHMENT_NAME = "server-icon.png"

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")
_ALL_CONTEXTS = ["chat_relay", "server_event", "automation", "alert"]


def _ph(
    key: str,
    category: str,
    *,
    is_url: bool = False,
    available_in: list[str] | None = None,
    sample_value: str = "",
    requires: str = "",
) -> dict[str, Any]:
    """
    EN: Build a placeholder entry. `requires` names the automation run context it needs, if any.
    JA: プレースホルダー定義を生成する。`requires` は値の取得に必要なオートメーションの実行情報を表す。
    """
    return {
        "key": key,
        "token": f"{{{key}}}",
        "category": category,
        "label_key": f"discord_ph.label.{key}",
        "description_key": f"discord_ph.desc.{key}",
        "is_url": is_url,
        "available_in": list(available_in if available_in is not None else _ALL_CONTEXTS),
        "sample_value": sample_value,
        "requires": requires,
    }


DISCORD_PLACEHOLDER_CATALOG: list[dict[str, Any]] = [
    # Player
    _ph("player", "player", available_in=["chat_relay", "automation"], sample_value="Steve", requires="player"),
    _ph(
        "player_uuid",
        "player",
        available_in=["chat_relay", "automation"],
        sample_value="8667ba71-b85a-4004-af54-457a9734eed7",
        requires="player",
    ),
    _ph("player_xuid", "player", available_in=["chat_relay", "automation"], sample_value="2535432196048835", requires="player"),
    _ph(
        "player_avatar_2d_url",
        "player",
        is_url=True,
        available_in=["chat_relay", "automation"],
        sample_value="https://mc-heads.net/avatar/MHF_Steve/128",
        requires="player",
    ),
    _ph(
        "player_avatar_3d_url",
        "player",
        is_url=True,
        available_in=["chat_relay", "automation"],
        sample_value="https://mc-heads.net/head/MHF_Steve/128",
        requires="player",
    ),
    _ph("player_edition", "player", available_in=["chat_relay", "automation"], sample_value="Java", requires="player"),
    # Server
    _ph("server_name", "server", sample_value="Main Survival"),
    _ph("server_slug", "server", sample_value="survival-main"),
    _ph("server_id", "server", sample_value="srv-example-01"),
    _ph("server_icon_url", "server", is_url=True, sample_value="attachment://server-icon.png"),
    _ph("server_type", "server", sample_value="paper"),
    _ph("mc_version", "server", sample_value="1.21.11"),
    _ph("server_status", "server", sample_value="running"),
    _ph("server_port", "server", sample_value="25565"),
    # Runtime & metrics
    _ph("online_players", "metrics", sample_value="3"),
    _ph("max_players", "metrics", sample_value="20"),
    _ph("player_list", "metrics", sample_value="Steve, Alex, CreeperFan"),
    _ph("cpu_percent", "metrics", sample_value="24.5%"),
    _ph("memory_mb", "metrics", sample_value="2048 MB"),
    _ph("tps", "metrics", sample_value="20.0"),
    _ph("mspt", "metrics", sample_value="12.4 ms"),
    _ph("uptime", "metrics", sample_value="3h 42m"),
    # Context-specific
    _ph("message", "context", available_in=["chat_relay"], sample_value="Hello everyone!"),
    _ph("event", "context", available_in=["server_event", "automation"], sample_value="start", requires="event"),
    _ph("event_label", "context", available_in=["server_event", "automation"], sample_value="Started", requires="event"),
    _ph("detail", "context", available_in=["server_event", "automation", "alert"], sample_value="Startup completed normally.", requires="detail"),
    _ph("profile_name", "context", available_in=["automation"], sample_value="Nightly Maintenance"),
    _ph("task_name", "context", available_in=["automation"], sample_value="discord_send"),
    _ph("trigger_reason", "context", available_in=["automation"], sample_value="cron"),
    _ph(
        "backup_filename",
        "context",
        available_in=["server_event", "automation"],
        sample_value="world-20261221-0400.zip",
        requires="backup",
    ),
    _ph("backup_size", "context", available_in=["server_event", "automation"], sample_value="512.4 MB", requires="backup"),
    _ph("alert_severity", "context", available_in=["alert"], sample_value="warning"),
    _ph("alert_metric", "context", available_in=["alert"], sample_value="mc_cpu_percent"),
    _ph("alert_value", "context", available_in=["alert"], sample_value="92.3%"),
    _ph("alert_threshold", "context", available_in=["alert"], sample_value="85%"),
    _ph("alert_rule_name", "context", available_in=["alert"], sample_value="High CPU Alert"),
    # Time & Discord timestamps
    _ph("timestamp", "time", sample_value="2026-12-21 12:00:00 JST"),
    _ph("date", "time", sample_value="2026-12-21"),
    _ph("time", "time", sample_value="12:00:00"),
    _ph("unix_time", "time", sample_value="1797822000"),
    _ph("discord_timestamp", "time", sample_value="<t:1797822000:F>"),
    _ph("discord_relative_time", "time", sample_value="<t:1797822000:R>"),
]


def list_placeholder_catalog() -> list[dict[str, Any]]:
    """
    EN: Return shallow copies of all registered Discord placeholder definitions.
    JA: 登録済みの全 Discord プレースホルダー定義一覧を返す。
    """
    return [dict(item, available_in=list(item["available_in"])) for item in DISCORD_PLACEHOLDER_CATALOG]


def expand_discord_placeholders(
    text: str,
    values: dict[str, str],
    *,
    is_url: bool = False,
    allow_attachment_sentinel: bool = False,
) -> tuple[str, bool]:
    """
    EN: Expand single-brace {var} tokens in a single regex pass to prevent nested placeholder injection.
        Preserves unknown tokens verbatim and maps server_icon_url to attachment:// only in Embed media slots.
    JA: 二重展開インジェクションを防ぐため単一パスで {var} を置換する。
        未知トークンはそのまま保持し、server_icon_url は Embed 画像系スロットでのみ attachment:// へ変換する。
    """
    if not text:
        return "", False

    raw = str(text)
    if is_url:
        trimmed = raw.strip()
        if trimmed == "{server_icon_url}":
            if allow_attachment_sentinel and values.get("server_icon_url") == SERVER_ICON_SENTINEL:
                return f"attachment://{SERVER_ICON_ATTACHMENT_NAME}", True
            return "", False

    uses_icon = False

    def _replace(match: re.Match[str]) -> str:
        nonlocal uses_icon
        key = match.group(1)
        if key not in values:
            return match.group(0)
        val = values[key]
        if val == SERVER_ICON_SENTINEL:
            if allow_attachment_sentinel and is_url:
                uses_icon = True
                return f"attachment://{SERVER_ICON_ATTACHMENT_NAME}"
            return ""
        return str(val)

    expanded = _PLACEHOLDER_RE.sub(_replace, raw)
    return expanded, uses_icon


def _format_uptime(started_at: Optional[datetime]) -> str:
    if started_at is None:
        return "-"
    try:
        ref = started_at if started_at.tzinfo is not None else started_at.replace(tzinfo=timezone.utc)
        total_sec = max(0, int((datetime.now(timezone.utc) - ref).total_seconds()))
        days, rem = divmod(total_sec, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, _ = divmod(rem, 60)
        if days > 0:
            return f"{days}d {hours}h {minutes}m"
        if hours > 0:
            return f"{hours}h {minutes}m"
        if minutes > 0:
            return f"{minutes}m"
        return f"{total_sec}s"
    except Exception:  # noqa: BLE001
        return "-"


def _fmt_metric(value: Any, suffix: str = "", digits: int = 1) -> str:
    if value is None or value == "":
        return "-"
    try:
        num = float(value)
        return f"{num:.{digits}f}{suffix}"
    except (TypeError, ValueError):
        return "-"


def _read_bedrock_version_file(server_dir: str) -> str:
    if not server_dir:
        return ""
    vf = os.path.join(server_dir, ".bedrock_version")
    if not os.path.isfile(vf):
        return ""
    try:
        with open(vf, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


async def _load_app_locale_settings(db: Any = None) -> tuple[str, str]:
    """
    EN: Read configured app timezone and language from AppSetting without failing in clean test DBs.
    JA: AppSetting から設定済みタイムゾーンと言語を取得する（未初期化 DB でも既定値へフォールバック）。
    """
    from database import AsyncSessionLocal
    from models import AppSetting

    tz_name = "UTC"
    lang = "en_US"
    try:
        if db is not None:
            rows = (
                await db.execute(select(AppSetting).where(AppSetting.key.in_(("timezone", "language"))))
            ).scalars().all()
        else:
            async with AsyncSessionLocal() as session:
                rows = (
                    await session.execute(select(AppSetting).where(AppSetting.key.in_(("timezone", "language"))))
                ).scalars().all()
        for row in rows:
            if row.key == "timezone" and row.value:
                tz_name = str(row.value).strip()
            elif row.key == "language" and row.value:
                lang = str(row.value).strip()
    except Exception as exc:  # noqa: BLE001
        logger.debug("Discord placeholder locale fallback: %s", str(exc))
    return tz_name, lang


async def build_discord_placeholder_context(
    *,
    server: Any = None,
    server_id: str = "",
    player_name: str = "",
    player_xuid: str = "",
    player_uuid: str = "",
    player_edition: str = "",
    message: str = "",
    event: str = "",
    event_label: str = "",
    detail: str = "",
    profile_name: str = "",
    task_name: str = "",
    trigger_reason: str = "",
    backup_filename: str = "",
    backup_size: str = "",
    alert_severity: str = "",
    alert_metric: str = "",
    alert_value: str = "",
    alert_threshold: str = "",
    alert_rule_name: str = "",
    db: Any = None,
    lang: Optional[str] = None,
    allow_network_avatar: bool = True,
    http_client: Optional[httpx.AsyncClient] = None,
) -> tuple[dict[str, str], Optional[str]]:
    """
    EN: Build complete placeholder dictionary and local server-icon.png path for Discord message rendering.
    JA: Discord メッセージ描画用の全プレースホルダー値辞書とローカル server-icon.png パスを構築する。
    """
    tz_name, configured_lang = await _load_app_locale_settings(db=db)
    eff_lang = (lang or configured_lang or "en_US").strip()
    is_ja = eff_lang.lower().startswith("ja")

    # EN: Lazy-import automation_engine modules to avoid circular imports via discord_delivery_service.
    # JA: discord_delivery_service 経由の循環 import を回避するため automation_engine を遅延 import する。
    from services.automation_engine.state_tracker import AutomationStateTracker
    from services.automation_engine.timezone_resolver import resolve_tz

    # EN: Use zoneinfo -> pytz -> UTC fallback so Termux/minimal Linux honor configured app timezones.
    # JA: Termux 等 tzdata 非搭載環境でも設定タイムゾーンを適用するため resolve_tz を経由する。
    tz_info = resolve_tz(tz_name)

    now_utc = datetime.now(timezone.utc)
    now_local = now_utc.astimezone(tz_info)
    unix_ts = int(now_utc.timestamp())

    eff_server_id = str(getattr(server, "id", "") or server_id or "").strip()
    if server is None and eff_server_id:
        try:
            from database import AsyncSessionLocal
            from models import MinecraftServer

            if db is not None:
                server = (
                    await db.execute(select(MinecraftServer).where(MinecraftServer.id == eff_server_id))
                ).scalar_one_or_none()
            else:
                async with AsyncSessionLocal() as session:
                    server = (
                        await session.execute(select(MinecraftServer).where(MinecraftServer.id == eff_server_id))
                    ).scalar_one_or_none()
        except Exception as exc:  # noqa: BLE001
            logger.debug("Discord placeholder server lookup skipped (%s): %s", eff_server_id, str(exc))

    server_slug = str(getattr(server, "name", "") or "").strip()
    server_display = str(getattr(server, "display_name", "") or server_slug or eff_server_id).strip()
    server_type = str(getattr(server, "server_type", "") or "").strip().lower()
    server_dir = str(getattr(server, "directory", "") or "").strip()
    raw_port = getattr(server, "port", None)
    server_status = str(getattr(server, "status", "") or "").strip()
    caps = get_server_capabilities(server_type) if server_type else None
    tracker = AutomationStateTracker.instance()

    if server_type and caps is not None and not caps.is_listening:
        server_port = "-"
    elif raw_port not in (None, "", 0):
        server_port = str(raw_port).strip()
    else:
        server_port = ""

    mc_version = str(getattr(server, "mc_version", "") or "").strip()
    if server_type == "bedrock":
        from services.server_download import normalize_bedrock_version

        mc_version = (
            str(getattr(server, "bedrock_version", "") or "").strip()
            or _read_bedrock_version_file(server_dir)
            or normalize_bedrock_version(mc_version)
            or tracker.get_detected_version(eff_server_id)
            or mc_version
        )

    server_icon_path: Optional[str] = None
    server_icon_val = ""
    if server_dir:
        icon_cand = os.path.join(server_dir, SERVER_ICON_ATTACHMENT_NAME)
        if os.path.isfile(icon_cand):
            server_icon_path = icon_cand
            server_icon_val = SERVER_ICON_SENTINEL

    latest_metrics = metrics_service.get_latest_metrics(eff_server_id) if eff_server_id else {}
    player_snap = metrics_service.get_cached_player_snapshot(eff_server_id) if eff_server_id else None
    proc = MinecraftManager.get(eff_server_id) if eff_server_id else None

    if proc is not None and getattr(proc, "status", ""):
        server_status = str(proc.status)

    event_status_override = {
        "crash": "crashed",
        "stop": "stopped",
        "force_kill": "stopped",
        "start": "running",
        "restart": "running",
    }.get(str(event or "").strip().lower())
    if event_status_override:
        server_status = event_status_override

    none_label = "なし" if is_ja else "None"
    clean_event_player = str(player_name or "").strip()
    is_join_event = str(event or "") == "player.join" or str(trigger_reason or "") == "player.join"
    is_leave_event = str(event or "") == "player.leave" or str(trigger_reason or "") == "player.leave"

    if eff_server_id and caps is not None and not caps.supports_player_tracking:
        online_players_str = "-"
        player_list_str = "-"
        max_players_raw = None
    elif eff_server_id and server_status and server_status != "running":
        online_players_str = "0"
        player_list_str = none_label
        max_players_raw = (
            player_snap.get("max_players")
            if player_snap and player_snap.get("max_players") is not None
            else (latest_metrics.get("player_max") or latest_metrics.get("max_players"))
        )
        if max_players_raw is None and server_dir:
            max_players_raw = read_server_max_players_for_type(server_dir, server_type)
    else:
        # EN: Merge live tracker names with player_snap without falling back to stale disconnect history LRU.
        # JA: 切断済み履歴 LRU へ誤フォールバックせず、player_snap の空配列を尊重しつつライブ追跡集合を統合する。
        names_map: dict[str, str] = {}
        if player_snap is not None:
            for n in player_snap.get("names") or ():
                cn = str(n or "").strip()
                if cn:
                    names_map[cn.lower()] = cn
        if eff_server_id:
            for n in tracker.get_tracked_online_players(eff_server_id):
                cn = str(n or "").strip()
                if cn:
                    names_map.setdefault(cn.lower(), cn)
        if is_join_event and clean_event_player:
            names_map[clean_event_player.lower()] = clean_event_player
        elif is_leave_event and clean_event_player:
            names_map.pop(clean_event_player.lower(), None)

        online_names = sorted(names_map.values(), key=lambda s: s.lower())
        if names_map:
            online_count_raw: Any = len(online_names)
        elif player_snap is not None and player_snap.get("count") is not None:
            base_cnt = int(player_snap["count"])
            online_count_raw = max(0, base_cnt - 1) if (is_leave_event and clean_event_player) else base_cnt
        else:
            online_count_raw = latest_metrics.get("player_count", latest_metrics.get("players_online", 0))
            if is_leave_event and clean_event_player and isinstance(online_count_raw, (int, float)):
                online_count_raw = max(0, int(online_count_raw) - 1)
        online_players_str = str(online_count_raw) if online_count_raw is not None else "0"

        max_players_raw = player_snap.get("max_players") if player_snap else None
        if max_players_raw is None:
            max_players_raw = latest_metrics.get("player_max")
        if max_players_raw is None:
            max_players_raw = latest_metrics.get("max_players")
        if max_players_raw is None and server_dir:
            max_players_raw = read_server_max_players_for_type(server_dir, server_type)

        player_list_str = ", ".join(online_names[:20]) if online_names else none_label
        if len(online_names) > 20:
            player_list_str = f"{player_list_str} (+{len(online_names) - 20})"

    cpu_raw = latest_metrics.get("cpu_percent")
    mem_raw = latest_metrics.get("memory_mb")
    if proc is not None and server_status == "running" and (cpu_raw is None or mem_raw is None):
        try:
            usage = proc.get_resource_usage()
            if isinstance(usage, dict):
                if cpu_raw is None:
                    cpu_raw = usage.get("cpu")
                if mem_raw is None:
                    mem_raw = usage.get("memory_mb")
        except Exception:  # noqa: BLE001
            pass

    tps_raw = latest_metrics.get("mc_tps") if latest_metrics.get("mc_tps") is not None else latest_metrics.get("tps")
    mspt_raw = (
        latest_metrics.get("mc_mspt") if latest_metrics.get("mc_mspt") is not None else latest_metrics.get("mspt")
    )

    started_at = getattr(proc, "started_at", None) or getattr(server, "last_started_at", None)
    uptime_str = _format_uptime(started_at) if server_status == "running" else "-"

    identity = await resolve_player_identity_and_avatars(
        player_name=player_name,
        server_dir=server_dir,
        server_id=eff_server_id,
        server_type=server_type or "vanilla",
        xuid=player_xuid,
        uuid_hint=player_uuid,
        edition_hint=player_edition,
        http_client=http_client,
        allow_network=allow_network_avatar,
    )

    tz_abbr = now_local.strftime("%Z") or "UTC"
    values: dict[str, str] = {
        # Player
        "player": identity["player"],
        "player_uuid": identity["player_uuid"],
        "player_xuid": identity["player_xuid"],
        "player_avatar_2d_url": identity["player_avatar_2d_url"],
        "player_avatar_3d_url": identity["player_avatar_3d_url"],
        "player_edition": identity["player_edition"],
        # Server
        "server_name": server_display,
        "server_slug": server_slug,
        "server_id": eff_server_id,
        "server_icon_url": server_icon_val,
        "server_type": server_type,
        "mc_version": mc_version,
        "server_status": server_status,
        "server_port": server_port,
        # Metrics
        "online_players": online_players_str,
        "max_players": str(max_players_raw) if max_players_raw is not None else "-",
        "player_list": player_list_str,
        "cpu_percent": _fmt_metric(cpu_raw, "%", 1),
        "memory_mb": _fmt_metric(mem_raw, " MB", 0),
        "tps": _fmt_metric(tps_raw, "", 1),
        "mspt": _fmt_metric(mspt_raw, " ms", 1),
        "uptime": uptime_str,
        # Context
        "message": str(message or ""),
        "event": str(event or ""),
        "event_label": str(event_label or event or ""),
        "detail": str(detail or ""),
        "profile_name": str(profile_name or ""),
        "task_name": str(task_name or ""),
        "trigger_reason": str(trigger_reason or ""),
        "backup_filename": str(backup_filename or ""),
        "backup_size": str(backup_size or ""),
        "alert_severity": str(alert_severity or ""),
        "alert_metric": str(alert_metric or ""),
        "alert_value": str(alert_value or ""),
        "alert_threshold": str(alert_threshold or ""),
        "alert_rule_name": str(alert_rule_name or ""),
        # Time
        "timestamp": f"{now_local.strftime('%Y-%m-%d %H:%M:%S')} {tz_abbr}",
        "date": now_local.strftime("%Y-%m-%d"),
        "time": now_local.strftime("%H:%M:%S"),
        "unix_time": str(unix_ts),
        "discord_timestamp": f"<t:{unix_ts}:F>",
        "discord_relative_time": f"<t:{unix_ts}:R>",
    }
    return values, server_icon_path
