# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Built-in categorized Discord message and Embed presets using dynamic {var} placeholders.
JA: 動的 {var} プレースホルダーを活用したカテゴリ別組み込み Discord メッセージ・Embed プリセット集。
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Optional

from schemas import DiscordMessageTemplatePayload


def _builtin(
    tpl_id: str,
    category: str,
    template: dict[str, Any],
) -> dict[str, Any]:
    return {
        "id": f"builtin:{tpl_id}",
        "name": tpl_id,
        "category": category,
        "scope": "builtin",
        "server_id": None,
        "description": "",
        "is_builtin": True,
        "label_key": f"discord_tpl.builtin.{tpl_id}.label",
        "description_key": f"discord_tpl.builtin.{tpl_id}.desc",
        "template": DiscordMessageTemplatePayload(**template).model_dump(),
        "created_at": None,
        "updated_at": None,
    }


BUILTIN_DISCORD_TEMPLATES: list[dict[str, Any]] = [
    # Server lifecycle events
    _builtin(
        "server_start",
        "server_event",
        {
            "embed_enabled": True,
            "embed_title": "🟢 {server_name} started",
            "embed_description": "Server is now online (`{server_type}` {mc_version}) on port `{server_port}`.",
            "embed_color": "#57F287",
            "embed_thumbnail_url": "{server_icon_url}",
            "embed_fields": [
                {"name": "Players", "value": "{online_players} / {max_players}", "inline": True},
                {"name": "Time", "value": "{discord_relative_time}", "inline": True},
            ],
            "embed_footer": "SectorTail",
            "embed_timestamp": True,
        },
    ),
    _builtin(
        "server_stop",
        "server_event",
        {
            "embed_enabled": True,
            "embed_title": "🔴 {server_name} stopped",
            "embed_description": "Server shut down {discord_relative_time}.",
            "embed_color": "#ED4245",
            "embed_thumbnail_url": "{server_icon_url}",
            "embed_footer": "SectorTail",
            "embed_timestamp": True,
        },
    ),
    _builtin(
        "server_crash",
        "server_event",
        {
            "content": "⚠️ **{server_name}** crashed unexpectedly.",
            "embed_enabled": True,
            "embed_title": "⚠️ Crash Detected: {server_name}",
            "embed_description": "{detail}",
            "embed_color": "#FEE75C",
            "embed_thumbnail_url": "{server_icon_url}",
            "embed_fields": [
                {"name": "Version", "value": "{server_type} {mc_version}", "inline": True},
                {"name": "Occurred", "value": "{discord_timestamp}", "inline": True},
            ],
            "embed_footer": "SectorTail",
            "embed_timestamp": True,
        },
    ),
    _builtin(
        "server_restart",
        "server_event",
        {
            "embed_enabled": True,
            "embed_title": "🔄 {server_name} restarted",
            "embed_description": "Server restart completed {discord_relative_time}.",
            "embed_color": "#5865F2",
            "embed_thumbnail_url": "{server_icon_url}",
            "embed_footer": "SectorTail",
            "embed_timestamp": True,
        },
    ),
    _builtin(
        "backup_success",
        "server_event",
        {
            "embed_enabled": True,
            "embed_title": "💾 Backup Completed: {server_name}",
            "embed_description": "Archive created successfully.",
            "embed_color": "#3BA55D",
            "embed_thumbnail_url": "{server_icon_url}",
            "embed_fields": [
                {"name": "File", "value": "`{backup_filename}`", "inline": True},
                {"name": "Size", "value": "{backup_size}", "inline": True},
            ],
            "embed_footer": "SectorTail • {timestamp}",
            "embed_timestamp": True,
        },
    ),
    _builtin(
        "backup_failed",
        "server_event",
        {
            "embed_enabled": True,
            "embed_title": "❌ Backup Failed: {server_name}",
            "embed_description": "{detail}",
            "embed_color": "#ED4245",
            "embed_thumbnail_url": "{server_icon_url}",
            "embed_footer": "SectorTail • {timestamp}",
            "embed_timestamp": True,
        },
    ),
    # Player cards
    _builtin(
        "player_join_card_2d",
        "player",
        {
            "embed_enabled": True,
            "embed_author_name": "{player} joined {server_name}",
            "embed_author_icon_url": "{player_avatar_2d_url}",
            "embed_description": "Edition: **{player_edition}** • Online: **{online_players}/{max_players}**",
            "embed_color": "#57F287",
            "embed_thumbnail_url": "{player_avatar_2d_url}",
            "embed_footer": "{server_name} • {date} {time}",
            "embed_footer_icon_url": "{server_icon_url}",
            "embed_timestamp": True,
        },
    ),
    _builtin(
        "player_join_card_3d",
        "player",
        {
            "embed_enabled": True,
            "embed_title": "👋 {player} joined!",
            "embed_description": "Welcome to **{server_name}** ({player_edition}).\nPlayers online: **{online_players}/{max_players}**",
            "embed_color": "#57F287",
            "embed_thumbnail_url": "{player_avatar_3d_url}",
            "embed_fields": [
                {"name": "UUID", "value": "`{player_uuid}`", "inline": True},
                {"name": "Time", "value": "{discord_relative_time}", "inline": True},
            ],
            "embed_footer": "{server_name}",
            "embed_footer_icon_url": "{server_icon_url}",
            "embed_timestamp": True,
        },
    ),
    _builtin(
        "player_leave_card",
        "player",
        {
            "embed_enabled": True,
            "embed_author_name": "{player} left {server_name}",
            "embed_author_icon_url": "{player_avatar_2d_url}",
            "embed_description": "Remaining online: **{online_players}/{max_players}** ({discord_relative_time})",
            "embed_color": "#99AAB5",
            "embed_footer": "{server_name}",
            "embed_footer_icon_url": "{server_icon_url}",
            "embed_timestamp": True,
        },
    ),
    # Chat relay presets
    _builtin(
        "chat_plain",
        "chat_relay",
        {
            "content": "**{player}**: {message}",
            "embed_enabled": False,
        },
    ),
    _builtin(
        "chat_embed_2d",
        "chat_relay",
        {
            "embed_enabled": True,
            "embed_author_name": "{player}",
            "embed_author_icon_url": "{player_avatar_2d_url}",
            "embed_description": "{message}",
            "embed_color": "#5865F2",
            "embed_footer": "{server_name} ({player_edition})",
            "embed_footer_icon_url": "{server_icon_url}",
        },
    ),
    _builtin(
        "chat_embed_3d",
        "chat_relay",
        {
            "embed_enabled": True,
            "embed_author_name": "{player} • {server_name}",
            "embed_author_icon_url": "{player_avatar_3d_url}",
            "embed_description": "{message}",
            "embed_color": "#9B59B6",
            "embed_thumbnail_url": "{player_avatar_3d_url}",
            "embed_footer": "{player_edition}",
            "embed_footer_icon_url": "{server_icon_url}",
        },
    ),
    _builtin(
        "chat_webhook_persona",
        "chat_relay",
        {
            "content": "{message}",
            "embed_enabled": False,
            "webhook_username": "{player}",
            "webhook_avatar_url": "{player_avatar_2d_url}",
        },
    ),
    # Automation presets
    _builtin(
        "maintenance_notice",
        "automation",
        {
            "embed_enabled": True,
            "embed_title": "🛠️ Scheduled Maintenance: {server_name}",
            "embed_description": "Automated task **{task_name}** (`{profile_name}`) started {discord_relative_time}.",
            "embed_color": "#FEE75C",
            "embed_thumbnail_url": "{server_icon_url}",
            "embed_fields": [
                {"name": "Trigger", "value": "{trigger_reason}", "inline": True},
                {"name": "Online", "value": "{online_players}/{max_players}", "inline": True},
            ],
            "embed_footer": "SectorTail Automation",
            "embed_timestamp": True,
        },
    ),
    _builtin(
        "periodic_status_card",
        "automation",
        {
            "embed_enabled": True,
            "embed_title": "📊 {server_name} Status",
            "embed_description": "Current players: **{player_list}**",
            "embed_color": "#5865F2",
            "embed_thumbnail_url": "{server_icon_url}",
            "embed_fields": [
                {"name": "Players", "value": "{online_players}/{max_players}", "inline": True},
                {"name": "CPU / RAM", "value": "{cpu_percent} / {memory_mb}", "inline": True},
                {"name": "TPS / MSPT", "value": "{tps} / {mspt}", "inline": True},
                {"name": "Uptime", "value": "{uptime}", "inline": True},
            ],
            "embed_footer": "{server_type} {mc_version} • {timestamp}",
            "embed_timestamp": True,
        },
    ),
    # Alert presets
    _builtin(
        "alert_firing_card",
        "alert",
        {
            "embed_enabled": True,
            "embed_title": "🚨 [{alert_severity}] {alert_rule_name}",
            "embed_description": "**{server_name}** exceeded threshold for `{alert_metric}`.",
            "embed_color": "#ED4245",
            "embed_thumbnail_url": "{server_icon_url}",
            "embed_fields": [
                {"name": "Current", "value": "{alert_value}", "inline": True},
                {"name": "Threshold", "value": "{alert_threshold}", "inline": True},
                {"name": "Detected", "value": "{discord_relative_time}", "inline": True},
            ],
            "embed_footer": "SectorTail Alerts",
            "embed_timestamp": True,
        },
    ),
    _builtin(
        "alert_resolved_card",
        "alert",
        {
            "embed_enabled": True,
            "embed_title": "✅ Resolved: {alert_rule_name}",
            "embed_description": "**{server_name}** metric `{alert_metric}` returned to normal.",
            "embed_color": "#57F287",
            "embed_thumbnail_url": "{server_icon_url}",
            "embed_fields": [
                {"name": "Current", "value": "{alert_value}", "inline": True},
                {"name": "Threshold", "value": "{alert_threshold}", "inline": True},
                {"name": "Resolved", "value": "{discord_relative_time}", "inline": True},
            ],
            "embed_footer": "SectorTail Alerts",
            "embed_timestamp": True,
        },
    ),
]


def list_builtin_templates(category: Optional[str] = None) -> list[dict[str, Any]]:
    """
    EN: Return shallow-copied built-in Discord message templates filtered optionally by category.
    JA: カテゴリ指定に応じて組み込み Discord メッセージテンプレート一覧の複製を返す。
    """
    cat = (category or "").strip().lower()
    items = [deepcopy(item) for item in BUILTIN_DISCORD_TEMPLATES if not cat or item["category"] == cat]
    return items
