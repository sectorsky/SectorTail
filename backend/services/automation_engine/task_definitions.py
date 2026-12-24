# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automation task registry defining supported task types, categories, and parameter schemas.
JA: オートメーションで利用可能なタスク種別、分類カテゴリ、およびパラメータスキーマの定義レジストリ。
"""

from __future__ import annotations

from typing import Any

# 利用可能コンテキスト
CTX_SERVER = "server"  # サーバー単位画面でも全体管理画面でも使える
CTX_GLOBAL = "global"  # 全体管理画面でしか意味を持たない
# EN: Offered to automations of a server group. Any server it names has to be a member.
# JA: サーバーグループのオートメーションで使える。指定できるサーバーはメンバーに限る。
CTX_GROUP = "group"

# 危険度
DANGER_NORMAL = "normal"
DANGER_CAUTION = "caution"
DANGER_DANGER = "danger"

# 値タイプ
VT_STRING = "string"
VT_INT = "int"
VT_BOOL = "bool"
VT_ENUM = "enum"
VT_SECRET = "secret"
VT_BACKUP_PROFILE = "backup_profile"
VT_SERVER = "server"
VT_TEXTAREA = "textarea"
VT_DATETIME = "datetime"
VT_TIME = "time"
VT_WEEKDAYS = "weekdays"
VT_HEADERS = "headers"
#
VT_DISCORD_CREDENTIAL = "discord_credential"
VT_AUTOMATION_PROFILE = "automation_profile"
VT_EMBED_FIELDS = "embed_fields"
VT_COLOR = "color"
VT_WORLD_TARGETS = "world_targets"


# ---------------------------------------------------------------------------
# 分類一覧
# ---------------------------------------------------------------------------
TASK_CATEGORIES: list[dict[str, Any]] = [
    {
        "id": "server_control",
        "label_key": "automation.task_cat.server_control",
        "description_key": "automation.task_cat_desc.server_control",
    },
    {"id": "backup", "label_key": "automation.task_cat.backup", "description_key": "automation.task_cat_desc.backup"},
    {
        "id": "execution_control",
        "label_key": "automation.task_cat.execution_control",
        "description_key": "automation.task_cat_desc.execution_control",
    },
    {
        "id": "notification",
        "label_key": "automation.task_cat.notification",
        "description_key": "automation.task_cat_desc.notification",
    },
    {"id": "custom", "label_key": "automation.task_cat.custom", "description_key": "automation.task_cat_desc.custom"},
    {
        "id": "schedule_control",
        "label_key": "automation.task_cat.schedule_control",
        "description_key": "automation.task_cat_desc.schedule_control",
    },
]


def _field(
    name: str,
    value_type: str,
    *,
    required: bool = False,
    default: Any = None,
    placeholder_key: str | None = None,
    tooltip_key: str | None = None,
    label_key: str | None = None,
    choices: list[str] | None = None,
    secret: bool = False,
    min_value: int | None = None,
    max_value: int | None = None,
    server_scope_only: bool = False,
    global_scope_only: bool = False,
    show_when: dict[str, Any] | None = None,
    disabled_when: dict[str, Any] | None = None,
    advanced: bool = False,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    EN: Helper to build parameter field metadata descriptors for task definition schemas.
    JA: タスク定義スキーマ向けにパラメータフィールド記述子辞書を生成するヘルパー。
    """
    entry: dict[str, Any] = {
        "name": name,
        "value_type": value_type,
        "required": required,
        "default": default,
        "secret": secret or value_type == VT_SECRET,
        "label_key": label_key or f"automation.task_field.{name}",
        "tooltip_key": tooltip_key or f"automation.task_field_tip.{name}",
        "placeholder_key": placeholder_key or f"automation.task_field_ph.{name}",
    }
    if choices:
        entry["choices"] = list(choices)
    if min_value is not None:
        entry["min"] = int(min_value)
    if max_value is not None:
        entry["max"] = int(max_value)
    if server_scope_only:
        entry["server_scope_only"] = True
    if global_scope_only:
        entry["global_scope_only"] = True
    if show_when:
        entry["show_when"] = dict(show_when)
    if disabled_when:
        entry["disabled_when"] = dict(disabled_when)
    if advanced:
        entry["advanced"] = True
    if meta:
        entry["meta"] = dict(meta)
    return entry


def _task(
    task_type: str,
    category: str,
    *,
    contexts: list[str],
    danger: str = DANGER_NORMAL,
    handler: str = "",
    schema: list[dict[str, Any]] | None = None,
    implemented: bool = True,
    secret_fields: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "task_type": task_type,
        "category": category,
        "contexts": list(contexts),
        "danger": danger,
        "handler": handler or task_type,
        "schema": schema or [],
        "implemented": bool(implemented),
        "secret_fields": list(secret_fields or []),
        "label_key": f"automation.task_label.{task_type}",
        "description_key": f"automation.task_desc.{task_type}",
        "tooltip_key": f"automation.task_tip.{task_type}",
    }


# server スコープ用「対象サーバー選択」フィールド (global のみで表示)
_SERVER_FIELD = _field(
    "server_id",
    VT_SERVER,
    required=False,
    global_scope_only=True,
    label_key="automation.task_field.server_id",
    tooltip_key="automation.task_field_tip.server_id",
    placeholder_key="automation.task_field_ph.server_id",
)


# ── 待機 (wait) ────────────────────────────────────────────────────────
_WAIT_SCHEMA = [
    _field(
        "mode",
        VT_ENUM,
        required=True,
        default="relative",
        choices=["relative", "datetime", "weekly"],
        label_key="automation.task_field.wait_mode",
        tooltip_key="automation.task_field_tip.wait_mode",
        placeholder_key="automation.task_field_ph.wait_mode",
    ),
    _field("relative_days", VT_INT, default=0, min_value=0, max_value=365, show_when={"mode": "relative"}),
    _field("relative_hours", VT_INT, default=0, min_value=0, max_value=8760, show_when={"mode": "relative"}),
    _field("relative_minutes", VT_INT, default=0, min_value=0, max_value=59, show_when={"mode": "relative"}),
    _field("relative_seconds", VT_INT, default=5, min_value=0, max_value=59, show_when={"mode": "relative"}),
    _field("run_at", VT_DATETIME, required=False, show_when={"mode": "datetime"}),
    _field("weekdays", VT_WEEKDAYS, default=[1, 2, 3, 4, 5], show_when={"mode": "weekly"}),
    _field("time_of_day", VT_TIME, default="09:00", show_when={"mode": "weekly"}),
    _field(
        "timezone",
        VT_STRING,
        required=False,
        advanced=True,
        label_key="automation.task_field.wait_timezone",
        tooltip_key="automation.task_field_tip.wait_timezone",
        placeholder_key="automation.task_field_ph.wait_timezone",
    ),
    _field("seconds", VT_INT, required=False, advanced=True, min_value=0, show_when={"mode": "relative"}),
]


# ── 通知送信 (notify) ───────────────────────────────────────────────────
_NOTIFY_SCHEMA = [
    _SERVER_FIELD,
    _field(
        "title",
        VT_STRING,
        required=True,
        label_key="automation.task_field.notify_title",
        tooltip_key="automation.task_field_tip.notify_title",
        placeholder_key="automation.task_field_ph.notify_title",
    ),
    _field(
        "body",
        VT_TEXTAREA,
        required=True,
        label_key="automation.task_field.notify_body",
        tooltip_key="automation.task_field_tip.notify_body",
        placeholder_key="automation.task_field_ph.notify_body",
    ),
    _field(
        "category",
        VT_ENUM,
        default="info",
        advanced=True,
        choices=["info", "warning", "error", "success"],
        label_key="automation.task_field.notify_category",
        tooltip_key="automation.task_field_tip.notify_category",
        placeholder_key="automation.task_field_ph.notify_category",
    ),
]


# ── ワールドリセット (world_reset) ──────────────────────────────────────
_WORLD_RESET_SCHEMA = [
    _SERVER_FIELD,
    _field("timing", VT_ENUM, required=True, default="scheduled", choices=["scheduled", "next_start"]),
    _field(
        "mode",
        VT_ENUM,
        required=True,
        default="terrain",
        choices=["terrain", "recreate"],
        label_key="automation.task_field.world_mode",
        tooltip_key="automation.task_field_tip.world_mode",
        placeholder_key="automation.task_field_ph.world_mode",
    ),
    _field(
        "targets",
        VT_WORLD_TARGETS,
        required=True,
        default=["overworld", "nether", "the_end"],
        show_when={"mode": "terrain"},
    ),
    _field(
        "seed_mode", VT_ENUM, default="random", choices=["random", "current", "fixed"], show_when={"mode": "recreate"}
    ),
    _field("seed", VT_STRING, required=True, show_when={"mode": "recreate", "seed_mode": "fixed"}),
    _field("keep_player_data", VT_BOOL, default=True, show_when={"mode": "recreate"}),
    _field("keep_packs", VT_BOOL, default=True, show_when={"mode": "recreate"}),
    _field(
        "announce_minutes", VT_INT, default=5, min_value=0, max_value=60, show_when={"timing": "scheduled"}
    ),
    _field("backup_keep", VT_INT, default=3, min_value=1, max_value=50, show_when={"backup_enabled": True}),
    _field("backup_enabled", VT_BOOL, default=True, advanced=True),
    _field("backup_disabled_ack", VT_BOOL, default=False, advanced=True, show_when={"backup_enabled": False}),
    _field(
        "on_start_failure",
        VT_ENUM,
        default="block",
        choices=["block", "start"],
        advanced=True,
        show_when={"timing": "next_start"},
    ),
]


# ── Webhook (汎用) ───────────────────────────────────────────────────────
_WEBHOOK_SCHEMA = [
    _field(
        "url",
        VT_STRING,
        required=True,
        label_key="automation.task_field.webhook_url",
        tooltip_key="automation.task_field_tip.webhook_url",
        placeholder_key="automation.task_field_ph.webhook_url",
    ),
    _field(
        "method",
        VT_ENUM,
        required=True,
        default="POST",
        choices=["GET", "POST", "PUT", "PATCH", "DELETE"],
        label_key="automation.task_field.webhook_method",
        tooltip_key="automation.task_field_tip.webhook_method",
        placeholder_key="automation.task_field_ph.webhook_method",
    ),
    _field(
        "content_type",
        VT_ENUM,
        default="application/json",
        advanced=True,
        choices=["application/json", "application/x-www-form-urlencoded", "text/plain", "application/xml"],
        label_key="automation.task_field.webhook_content_type",
        tooltip_key="automation.task_field_tip.webhook_content_type",
        placeholder_key="automation.task_field_ph.webhook_content_type",
    ),
    _field(
        "body",
        VT_TEXTAREA,
        required=False,
        advanced=True,
        label_key="automation.task_field.webhook_body",
        tooltip_key="automation.task_field_tip.webhook_body",
        placeholder_key="automation.task_field_ph.webhook_body",
    ),
    _field(
        "headers",
        VT_HEADERS,
        required=False,
        advanced=True,
        label_key="automation.task_field.webhook_headers",
        tooltip_key="automation.task_field_tip.webhook_headers",
        placeholder_key="automation.task_field_ph.webhook_headers",
    ),
    _field(
        "timeout_seconds",
        VT_INT,
        default=15,
        min_value=1,
        max_value=300,
        advanced=True,
        label_key="automation.task_field.webhook_timeout",
        tooltip_key="automation.task_field_tip.webhook_timeout",
        placeholder_key="automation.task_field_ph.webhook_timeout",
    ),
]


# ── HTTPリクエスト ──────────────────────────────────────────────────────
_HTTP_SCHEMA = [
    _field(
        "url",
        VT_STRING,
        required=True,
        label_key="automation.task_field.http_url",
        tooltip_key="automation.task_field_tip.http_url",
        placeholder_key="automation.task_field_ph.http_url",
    ),
    _field(
        "method",
        VT_ENUM,
        required=True,
        default="GET",
        choices=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"],
        label_key="automation.task_field.http_method",
        tooltip_key="automation.task_field_tip.http_method",
        placeholder_key="automation.task_field_ph.http_method",
    ),
    _field(
        "body",
        VT_TEXTAREA,
        required=False,
        advanced=True,
        label_key="automation.task_field.http_body",
        tooltip_key="automation.task_field_tip.http_body",
        placeholder_key="automation.task_field_ph.http_body",
    ),
    _field(
        "headers",
        VT_HEADERS,
        required=False,
        advanced=True,
        label_key="automation.task_field.http_headers",
        tooltip_key="automation.task_field_tip.http_headers",
        placeholder_key="automation.task_field_ph.http_headers",
    ),
    _field(
        "timeout_seconds",
        VT_INT,
        default=30,
        min_value=1,
        max_value=300,
        advanced=True,
        label_key="automation.task_field.http_timeout",
        tooltip_key="automation.task_field_tip.http_timeout",
        placeholder_key="automation.task_field_ph.http_timeout",
    ),
]


# ── Discord送信 (discord_send) ───────────────────────────────────────────
# 動的フォーム:
#   1) mode で webhook / bot を切替
#   2) Webhook方式: webhook_credential_id (推奨) または webhook_url 直接
#   3) Bot方式: bot_credential_id (必須) + channel_id (条件付き必須)
#   4) template 選択でタイトル/説明/色の初期値を自動反映 (フロント実装)
#   5) embed_enabled=true で Embed 詳細フィールド群を表示
#   6) raw JSON 詳細設定 (advanced) — 上級者向け
#
# チャンネルID の活性/非活性制御は disabled_when では表現できない
# (= 選択中の資格情報セット側のメタ状態に依存) ため、フロントの
# TaskDynamicForm が channel_id フィールドを特別扱いで処理する。
_DISCORD_SCHEMA = [
    _SERVER_FIELD,
    _field(
        "mode",
        VT_ENUM,
        required=True,
        default="webhook",
        choices=["webhook", "bot"],
        label_key="automation.task_field.discord_mode",
        tooltip_key="automation.task_field_tip.discord_mode",
        placeholder_key="automation.task_field_ph.discord_mode",
    ),
    # Webhook 方式
    _field(
        "webhook_credential_id",
        VT_DISCORD_CREDENTIAL,
        required=False,
        show_when={"mode": "webhook"},
        meta={"credential_kind": "webhook"},
        label_key="automation.task_field.discord_webhook_cred",
        tooltip_key="automation.task_field_tip.discord_webhook_cred",
        placeholder_key="automation.task_field_ph.discord_webhook_cred",
    ),
    _field(
        "webhook_url",
        VT_STRING,
        required=False,
        secret=True,
        show_when={"mode": "webhook"},
        label_key="automation.task_field.discord_webhook_url",
        tooltip_key="automation.task_field_tip.discord_webhook_url",
        placeholder_key="automation.task_field_ph.discord_webhook_url",
    ),
    # Bot 方式
    _field(
        "bot_credential_id",
        VT_DISCORD_CREDENTIAL,
        required=True,
        show_when={"mode": "bot"},
        meta={"credential_kind": "bot"},
        label_key="automation.task_field.discord_bot_cred",
        tooltip_key="automation.task_field_tip.discord_bot_cred",
        placeholder_key="automation.task_field_ph.discord_bot_cred",
    ),
    # チャンネルID は資格情報セット側に値があれば disabled 表示 (フロント側制御)
    _field(
        "channel_id",
        VT_STRING,
        required=False,
        show_when={"mode": "bot"},
        label_key="automation.task_field.discord_channel_id",
        tooltip_key="automation.task_field_tip.discord_channel_id",
        placeholder_key="automation.task_field_ph.discord_channel_id",
    ),
    # 共通: 本文 / テンプレート
    _field(
        "template",
        VT_ENUM,
        required=False,
        default="",
        choices=["", "server_restart", "server_stop", "server_start", "backup_success", "backup_failed", "custom"],
        label_key="automation.task_field.discord_template",
        tooltip_key="automation.task_field_tip.discord_template",
        placeholder_key="automation.task_field_ph.discord_template",
    ),
    _field(
        "content",
        VT_TEXTAREA,
        required=False,
        label_key="automation.task_field.discord_content",
        tooltip_key="automation.task_field_tip.discord_content",
        placeholder_key="automation.task_field_ph.discord_content",
    ),
    # Embed
    _field(
        "embed_enabled",
        VT_BOOL,
        default=False,
        label_key="automation.task_field.discord_embed_enabled",
        tooltip_key="automation.task_field_tip.discord_embed_enabled",
        placeholder_key="automation.task_field_ph.discord_embed_enabled",
    ),
    _field(
        "embed_title",
        VT_STRING,
        required=False,
        show_when={"embed_enabled": True},
        label_key="automation.task_field.discord_embed_title",
        tooltip_key="automation.task_field_tip.discord_embed_title",
        placeholder_key="automation.task_field_ph.discord_embed_title",
    ),
    _field(
        "embed_description",
        VT_TEXTAREA,
        required=False,
        show_when={"embed_enabled": True},
        label_key="automation.task_field.discord_embed_description",
        tooltip_key="automation.task_field_tip.discord_embed_description",
        placeholder_key="automation.task_field_ph.discord_embed_description",
    ),
    _field(
        "embed_color",
        VT_COLOR,
        default="#5865F2",
        show_when={"embed_enabled": True},
        label_key="automation.task_field.discord_embed_color",
        tooltip_key="automation.task_field_tip.discord_embed_color",
        placeholder_key="automation.task_field_ph.discord_embed_color",
    ),
    _field(
        "embed_fields",
        VT_EMBED_FIELDS,
        required=False,
        default=[],
        show_when={"embed_enabled": True},
        label_key="automation.task_field.discord_embed_fields",
        tooltip_key="automation.task_field_tip.discord_embed_fields",
        placeholder_key="automation.task_field_ph.discord_embed_fields",
    ),
    _field(
        "embed_footer",
        VT_STRING,
        required=False,
        advanced=True,
        show_when={"embed_enabled": True},
        label_key="automation.task_field.discord_embed_footer",
        tooltip_key="automation.task_field_tip.discord_embed_footer",
        placeholder_key="automation.task_field_ph.discord_embed_footer",
    ),
    _field(
        "embed_timestamp",
        VT_BOOL,
        default=False,
        advanced=True,
        show_when={"embed_enabled": True},
        label_key="automation.task_field.discord_embed_timestamp",
        tooltip_key="automation.task_field_tip.discord_embed_timestamp",
        placeholder_key="automation.task_field_ph.discord_embed_timestamp",
    ),
    _field(
        "embed_thumbnail_url",
        VT_STRING,
        required=False,
        advanced=True,
        show_when={"embed_enabled": True},
        label_key="automation.task_field.discord_embed_thumbnail",
        tooltip_key="automation.task_field_tip.discord_embed_thumbnail",
        placeholder_key="automation.task_field_ph.discord_embed_thumbnail",
    ),
    _field(
        "embed_image_url",
        VT_STRING,
        required=False,
        advanced=True,
        show_when={"embed_enabled": True},
        label_key="automation.task_field.discord_embed_image",
        tooltip_key="automation.task_field_tip.discord_embed_image",
        placeholder_key="automation.task_field_ph.discord_embed_image",
    ),
    _field(
        "embed_author_name",
        VT_STRING,
        required=False,
        advanced=True,
        show_when={"embed_enabled": True},
        label_key="automation.task_field.discord_author_name",
        tooltip_key="automation.task_field_tip.discord_author_name",
        placeholder_key="automation.task_field_ph.discord_author_name",
    ),
    _field(
        "embed_author_icon_url",
        VT_STRING,
        required=False,
        advanced=True,
        show_when={"embed_enabled": True},
        label_key="automation.task_field.discord_author_icon",
        tooltip_key="automation.task_field_tip.discord_author_icon",
        placeholder_key="automation.task_field_ph.discord_author_icon",
    ),
    _field(
        "embed_footer_icon_url",
        VT_STRING,
        required=False,
        advanced=True,
        show_when={"embed_enabled": True},
        label_key="automation.task_field.discord_footer_icon",
        tooltip_key="automation.task_field_tip.discord_footer_icon",
        placeholder_key="automation.task_field_ph.discord_footer_icon",
    ),
    _field(
        "webhook_username",
        VT_STRING,
        required=False,
        advanced=True,
        show_when={"mode": "webhook"},
        label_key="automation.task_field.discord_webhook_username",
        tooltip_key="automation.task_field_tip.discord_webhook_username",
        placeholder_key="automation.task_field_ph.discord_webhook_username",
    ),
    _field(
        "webhook_avatar_url",
        VT_STRING,
        required=False,
        advanced=True,
        show_when={"mode": "webhook"},
        label_key="automation.task_field.discord_webhook_avatar",
        tooltip_key="automation.task_field_tip.discord_webhook_avatar",
        placeholder_key="automation.task_field_ph.discord_webhook_avatar",
    ),
    _field(
        "allow_mentions",
        VT_BOOL,
        default=False,
        advanced=True,
        label_key="automation.task_field.discord_allow_mentions",
        tooltip_key="automation.task_field_tip.discord_allow_mentions",
        placeholder_key="automation.task_field_ph.discord_allow_mentions",
    ),
    # 上級者向け raw JSON 上書き
    _field(
        "raw_payload_json",
        VT_TEXTAREA,
        required=False,
        advanced=True,
        label_key="automation.task_field.discord_raw_json",
        tooltip_key="automation.task_field_tip.discord_raw_json",
        placeholder_key="automation.task_field_ph.discord_raw_json",
    ),
    _field(
        "timeout_seconds",
        VT_INT,
        default=15,
        min_value=1,
        max_value=120,
        advanced=True,
        label_key="automation.task_field.discord_timeout",
        tooltip_key="automation.task_field_tip.discord_timeout",
        placeholder_key="automation.task_field_ph.discord_timeout",
    ),
]


# ── スケジュール有効化 / 無効化 ──────────────────────────────────────────
_SCHEDULE_ENABLE_SCHEMA = [
    _field(
        "target_profile_id",
        VT_AUTOMATION_PROFILE,
        required=True,
        label_key="automation.task_field.target_profile_id",
        tooltip_key="automation.task_field_tip.target_profile_id",
        placeholder_key="automation.task_field_ph.target_profile_id",
    ),
]

_SCHEDULE_DISABLE_SCHEMA = [
    _field(
        "target_profile_id",
        VT_AUTOMATION_PROFILE,
        required=True,
        label_key="automation.task_field.target_profile_id",
        tooltip_key="automation.task_field_tip.target_profile_id",
        placeholder_key="automation.task_field_ph.target_profile_id",
    ),
]


ALL_TASKS: list[dict[str, Any]] = [
    # ────── サーバー制御 ──────────────────────────────────────────
    _task(
        "group_start",
        "server_control",
        contexts=[CTX_GROUP],
        danger=DANGER_NORMAL,
        handler="group_start",
        implemented=True,
        schema=[],
    ),
    _task(
        "group_stop",
        "server_control",
        contexts=[CTX_GROUP],
        danger=DANGER_CAUTION,
        handler="group_stop",
        implemented=True,
        schema=[],
    ),
    _task(
        "group_restart",
        "server_control",
        contexts=[CTX_GROUP],
        danger=DANGER_CAUTION,
        handler="group_restart",
        implemented=True,
        schema=[],
    ),
    _task(
        "server_start",
        "server_control",
        contexts=[CTX_SERVER, CTX_GLOBAL],
        danger=DANGER_NORMAL,
        handler="server_start",
        schema=[_SERVER_FIELD],
    ),
    _task(
        "server_stop",
        "server_control",
        contexts=[CTX_SERVER, CTX_GLOBAL],
        danger=DANGER_CAUTION,
        handler="server_stop",
        schema=[_SERVER_FIELD],
    ),
    _task(
        "server_restart",
        "server_control",
        contexts=[CTX_SERVER, CTX_GLOBAL],
        danger=DANGER_CAUTION,
        handler="server_restart",
        schema=[_SERVER_FIELD],
    ),
    _task(
        "server_force_stop",
        "server_control",
        contexts=[CTX_SERVER, CTX_GLOBAL],
        danger=DANGER_DANGER,
        handler="server_force_stop",
        schema=[_SERVER_FIELD],
    ),
    _task(
        "server_force_restart",
        "server_control",
        contexts=[CTX_SERVER, CTX_GLOBAL],
        danger=DANGER_DANGER,
        handler="server_force_restart",
        schema=[_SERVER_FIELD],
    ),
    _task(
        "world_reset",
        "server_control",
        contexts=[CTX_SERVER, CTX_GLOBAL],
        danger=DANGER_DANGER,
        handler="world_reset",
        schema=_WORLD_RESET_SCHEMA,
    ),
    # ────── バックアップ ──────────────────────────────────────────
    _task(
        "backup_run_profile",
        "backup",
        contexts=[CTX_SERVER, CTX_GLOBAL, CTX_GROUP],
        danger=DANGER_NORMAL,
        handler="backup_run_profile",
        schema=[
            _SERVER_FIELD,
            _field(
                "profile_id",
                VT_BACKUP_PROFILE,
                required=True,
                label_key="automation.task_field.backup_profile_id",
                tooltip_key="automation.task_field_tip.backup_profile_id",
                placeholder_key="automation.task_field_ph.backup_profile_id",
            ),
        ],
    ),
    _task(
        "clone_server",
        "backup",
        contexts=[CTX_SERVER, CTX_GLOBAL],
        danger=DANGER_NORMAL,
        handler="clone_server",
        implemented=True,
        schema=[
            _SERVER_FIELD,
            _field(
                "name_template",
                VT_STRING,
                default="{server_name} - Clone",
                required=False,
                label_key="automation.task_field.name_template",
                tooltip_key="automation.task_field_tip.name_template",
                placeholder_key="automation.task_field_ph.name_template",
            ),
            _field(
                "port_mode",
                VT_ENUM,
                default="inherit",
                choices=["inherit", "auto"],
                label_key="automation.task_field.port_mode",
                tooltip_key="automation.task_field_tip.port_mode",
            ),
            _field(
                "overwrite_existing",
                VT_BOOL,
                default=True,
                label_key="automation.task_field.overwrite_existing",
                tooltip_key="automation.task_field_tip.overwrite_existing",
            ),
            _field(
                "copy_tags",
                VT_BOOL,
                default=True,
                label_key="automation.task_field.copy_tags",
                tooltip_key="automation.task_field_tip.copy_tags",
            ),
        ],
    ),
    # ────── 任意処理 ─────────────────────────────────────────────
    _task(
        "command",
        "custom",
        contexts=[CTX_SERVER, CTX_GLOBAL, CTX_GROUP],
        danger=DANGER_CAUTION,
        handler="command",
        schema=[
            _SERVER_FIELD,
            _field(
                "command",
                VT_STRING,
                required=True,
                tooltip_key="automation.task_field_tip.command",
                placeholder_key="automation.task_field_ph.command",
            ),
        ],
    ),
    _task(
        "script",
        "custom",
        contexts=[CTX_SERVER, CTX_GLOBAL],
        danger=DANGER_DANGER,
        handler="script",
        schema=[
            _SERVER_FIELD,
            _field(
                "script",
                VT_TEXTAREA,
                required=True,
                tooltip_key="automation.task_field_tip.script",
                placeholder_key="automation.task_field_ph.script",
            ),
            _field(
                "shell",
                VT_ENUM,
                default="bash",
                choices=["bash", "sh", "powershell", "cmd"],
                tooltip_key="automation.task_field_tip.shell",
                placeholder_key="automation.task_field_ph.shell",
            ),
            _field(
                "working_dir",
                VT_STRING,
                required=False,
                tooltip_key="automation.task_field_tip.working_dir",
                placeholder_key="automation.task_field_ph.working_dir",
            ),
        ],
    ),
    # ────── 実行制御 (待機) ─────────────────────────────────────
    _task(
        "wait",
        "execution_control",
        contexts=[CTX_SERVER, CTX_GLOBAL, CTX_GROUP],
        danger=DANGER_NORMAL,
        handler="wait",
        implemented=True,
        schema=_WAIT_SCHEMA,
    ),
    # ────── 通知・外部連携 ──────────────────────────────────────
    _task(
        "notify",
        "notification",
        contexts=[CTX_SERVER, CTX_GLOBAL, CTX_GROUP],
        danger=DANGER_NORMAL,
        handler="notify",
        implemented=True,
        schema=_NOTIFY_SCHEMA,
    ),
    _task(
        "webhook",
        "notification",
        contexts=[CTX_SERVER, CTX_GLOBAL, CTX_GROUP],
        danger=DANGER_CAUTION,
        handler="webhook",
        implemented=True,
        secret_fields=[],
        schema=_WEBHOOK_SCHEMA,
    ),
    _task(
        "http_request",
        "notification",
        contexts=[CTX_SERVER, CTX_GLOBAL, CTX_GROUP],
        danger=DANGER_CAUTION,
        handler="http_request",
        implemented=True,
        secret_fields=[],
        schema=_HTTP_SCHEMA,
    ),
    # ────── Discord 送信 ─────────────────────────────────────────
    _task(
        "discord_send",
        "notification",
        contexts=[CTX_SERVER, CTX_GLOBAL, CTX_GROUP],
        danger=DANGER_CAUTION,
        handler="discord_send",
        implemented=True,
        secret_fields=["webhook_url"],  # URL も明示秘匿対象
        schema=_DISCORD_SCHEMA,
    ),
    # ────── スケジュール制御 ─────────────────────────────────────
    _task(
        "automation_enable",
        "schedule_control",
        contexts=[CTX_GLOBAL],
        danger=DANGER_NORMAL,
        handler="automation_enable",
        implemented=True,
        schema=_SCHEDULE_ENABLE_SCHEMA,
    ),
    _task(
        "automation_disable",
        "schedule_control",
        contexts=[CTX_GLOBAL],
        danger=DANGER_CAUTION,
        handler="automation_disable",
        implemented=True,
        schema=_SCHEDULE_DISABLE_SCHEMA,
    ),
]


# ---------------------------------------------------------------------------
# 公開ヘルパー
# ---------------------------------------------------------------------------
def get_task_definition(task_type: str) -> dict[str, Any] | None:
    for entry in ALL_TASKS:
        if entry["task_type"] == task_type:
            return entry
    return None


def get_task_categories() -> list[dict[str, Any]]:
    return list(TASK_CATEGORIES)


def get_all_tasks() -> list[dict[str, Any]]:
    return list(ALL_TASKS)


def secret_fields_for(task_type: str) -> list[str]:
    df = get_task_definition(task_type)
    if not df:
        return []
    explicit = list(df.get("secret_fields") or [])
    derived = [f["name"] for f in df.get("schema") or [] if f.get("secret")]
    seen: set[str] = set()
    out: list[str] = []
    for name in explicit + derived:
        if name in seen:
            continue
        seen.add(name)
        out.append(name)
    return out


def is_task_dangerous(task_type: str) -> bool:
    df = get_task_definition(task_type)
    return bool(df and df.get("danger") == DANGER_DANGER)


def task_handler_id(task_type: str) -> str:
    df = get_task_definition(task_type)
    return (df or {}).get("handler", task_type)
