"""
Discord 送信テンプレート (第3回追加)。

フロントエンドのテンプレート選択時の「初期値自動反映」内容と一致させるため、
バックエンドにも同じ定義を持たせる (フロントは frontend/src/lib/scheduler/discordTemplates.ts)。

各テンプレートは以下を返す:
  - title_key       : Embed タイトルの i18n キー
  - description_key : Embed 説明の i18n キー
  - color_hex       : Embed 色 (#RRGGBB)
  - content_key     : 本文の i18n キー (Embed 無効時にも使われる)

UI で「テンプレート」が選択された瞬間、フロント側がこの定義を読み出して
タスクの params にプレフィルする。バックエンドはテンプレ名 (params.template)
を直接解釈する必要はなく、最終的に届く params (title/description/...) を
そのまま送信に利用する。

テンプレート定義をバックエンドにも置く理由:
  - API レスポンス /api/scheduler/definitions に "discord_templates" として
    含め、フロントが独立メンテせずに済むようにする。
  - 将来テンプレートを増やすときの一箇所メンテで済む。
"""

from __future__ import annotations

from typing import Any


DISCORD_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "server_restart",
        "label_key": "scheduler.discord_template.server_restart",
        "title_key": "scheduler.discord_template.server_restart_title",
        "description_key": "scheduler.discord_template.server_restart_description",
        "content_key": "scheduler.discord_template.server_restart_content",
        "color_hex": "#5865F2",  # Discord Blurple
    },
    {
        "id": "server_stop",
        "label_key": "scheduler.discord_template.server_stop",
        "title_key": "scheduler.discord_template.server_stop_title",
        "description_key": "scheduler.discord_template.server_stop_description",
        "content_key": "scheduler.discord_template.server_stop_content",
        "color_hex": "#ED4245",  # Red
    },
    {
        "id": "server_start",
        "label_key": "scheduler.discord_template.server_start",
        "title_key": "scheduler.discord_template.server_start_title",
        "description_key": "scheduler.discord_template.server_start_description",
        "content_key": "scheduler.discord_template.server_start_content",
        "color_hex": "#57F287",  # Green
    },
    {
        "id": "backup_success",
        "label_key": "scheduler.discord_template.backup_success",
        "title_key": "scheduler.discord_template.backup_success_title",
        "description_key": "scheduler.discord_template.backup_success_description",
        "content_key": "scheduler.discord_template.backup_success_content",
        "color_hex": "#3BA55D",
    },
    {
        "id": "backup_failed",
        "label_key": "scheduler.discord_template.backup_failed",
        "title_key": "scheduler.discord_template.backup_failed_title",
        "description_key": "scheduler.discord_template.backup_failed_description",
        "content_key": "scheduler.discord_template.backup_failed_content",
        "color_hex": "#FEE75C",
    },
    {
        "id": "custom",
        "label_key": "scheduler.discord_template.custom",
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
