# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Preset message templates and presets for Discord notification actions in automation profiles.
JA: オートメーションプロファイルのDiscord通知アクション向けプリセットメッセージテンプレート集。
"""

from __future__ import annotations

from typing import Any

DISCORD_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "server_restart",
        "label_key": "automation.discord_template.server_restart",
        "title_key": "automation.discord_template.server_restart_title",
        "description_key": "automation.discord_template.server_restart_description",
        "content_key": "automation.discord_template.server_restart_content",
        "color_hex": "#5865F2",  # Discord Blurple
    },
    {
        "id": "server_stop",
        "label_key": "automation.discord_template.server_stop",
        "title_key": "automation.discord_template.server_stop_title",
        "description_key": "automation.discord_template.server_stop_description",
        "content_key": "automation.discord_template.server_stop_content",
        "color_hex": "#ED4245",  # Red
    },
    {
        "id": "server_start",
        "label_key": "automation.discord_template.server_start",
        "title_key": "automation.discord_template.server_start_title",
        "description_key": "automation.discord_template.server_start_description",
        "content_key": "automation.discord_template.server_start_content",
        "color_hex": "#57F287",  # Green
    },
    {
        "id": "backup_success",
        "label_key": "automation.discord_template.backup_success",
        "title_key": "automation.discord_template.backup_success_title",
        "description_key": "automation.discord_template.backup_success_description",
        "content_key": "automation.discord_template.backup_success_content",
        "color_hex": "#3BA55D",
    },
    {
        "id": "backup_failed",
        "label_key": "automation.discord_template.backup_failed",
        "title_key": "automation.discord_template.backup_failed_title",
        "description_key": "automation.discord_template.backup_failed_description",
        "content_key": "automation.discord_template.backup_failed_content",
        "color_hex": "#FEE75C",
    },
    {
        "id": "custom",
        "label_key": "automation.discord_template.custom",
        "title_key": "",
        "description_key": "",
        "content_key": "",
        "color_hex": "#5865F2",
    },
]


def get_discord_template(template_id: str) -> dict[str, Any] | None:
    if not template_id:
        return None
    for tpl in DISCORD_TEMPLATES:
        if tpl["id"] == template_id:
            return tpl
    return None
