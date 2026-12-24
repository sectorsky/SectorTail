# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automation task list normalization, validation, and secret masking pipeline.
JA: オートメーションタスク配列の正規化、バリデーション、および秘匿情報のマスキング処理。

Responsibilities:
  - Normalize stored task JSON arrays with standardized metadata and backward compatibility.
  - Generate masked representations for safe emission to logs, notifications, and audit histories.
  - Resolve legacy task type aliases and enforce conditional parameter pruning.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Iterable

from services.world_reset.errors import WorldResetError
from services.world_reset.options import parse_options

from .task_definitions import get_task_definition, secret_fields_for

logger = logging.getLogger(__name__)


DEFAULT_META: dict[str, Any] = {
    "enabled": True,
    "continue_on_failure": False,
    "retry_count": 0,
    "retry_interval_seconds": 5,
    "timeout_seconds": 0,
    "label": "",
}


WORLD_RESET_TASK = "world_reset"

# EN: Actions on a whole server group, and the ones that may be combined with them.
# JA: サーバーグループ全体へのアクションと、それらと組み合わせて使えるアクション。
GROUP_TASKS: frozenset[str] = frozenset({"group_start", "group_stop", "group_restart"})
GROUP_SCOPE_TASKS: frozenset[str] = GROUP_TASKS | {
    "command",
    "backup_run_profile",
    "wait",
    "notify",
    "webhook",
    "http_request",
    "discord_send",
}

TASK_TYPE_ALIASES: dict[str, str] = {
    "start": "server_start",
    "stop": "server_stop",
    "restart": "server_restart",
    "force_stop": "server_force_stop",
    "force_restart": "server_force_restart",
    "backup": "backup_run_profile",
    "clone": "clone_server",
    "broadcast": "notify",
    "send_command": "command",
}


def resolve_task_type(raw_type: str | None) -> str:
    if not raw_type:
        return ""
    return TASK_TYPE_ALIASES.get(raw_type, raw_type)


def normalize_task(raw: Any, default_server: str | None = None) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {**DEFAULT_META, "task_type": "", "server_id": None, "params": {}}
    task_type = resolve_task_type(raw.get("task_type") or raw.get("type"))

    params = raw.get("params")
    if not isinstance(params, dict):
        params = {}
        for key, value in raw.items():
            if key in (
                "type",
                "task_type",
                "enabled",
                "continue_on_failure",
                "retry_count",
                "retry_interval_seconds",
                "timeout_seconds",
                "label",
                "server_id",
                "params",
            ):
                continue
            params[key] = value

    server_id = raw.get("server_id") or params.get("server_id") or default_server or None
    if server_id:
        params["server_id"] = server_id

    if task_type == "clone_server":
        params.setdefault("name_template", "{server_name} - Clone")
        params.setdefault("port_mode", "inherit")
        params.setdefault("overwrite_existing", True)
        params.setdefault("copy_tags", True)

    if task_type == WORLD_RESET_TASK:
        # EN: Fields are pruned by the values they depend on, so those must be present before pruning.
        # JA: 各項目は依存先の値に応じて除外されるため、その値を先に補っておく。
        params.setdefault("timing", "scheduled")
        params.setdefault("mode", "terrain")
        params.setdefault("backup_enabled", True)

    # EN: A retry could reset twice, and a timeout cannot stop file changes already in progress.
    # JA: 再試行は二重リセットにつながり、タイムアウトは進行中のファイル処理を止められない。
    fixed_control = task_type == WORLD_RESET_TASK
    return {
        "task_type": task_type,
        "enabled": bool(raw.get("enabled", DEFAULT_META["enabled"])),
        "continue_on_failure": bool(raw.get("continue_on_failure", DEFAULT_META["continue_on_failure"])),
        "retry_count": 0
        if fixed_control
        else max(0, int(raw.get("retry_count", DEFAULT_META["retry_count"]) or 0)),
        "retry_interval_seconds": max(
            0, int(raw.get("retry_interval_seconds", DEFAULT_META["retry_interval_seconds"]) or 0)
        ),
        "timeout_seconds": 0
        if fixed_control
        else max(0, int(raw.get("timeout_seconds", DEFAULT_META["timeout_seconds"]) or 0)),
        "label": str(raw.get("label", DEFAULT_META["label"]) or ""),
        "server_id": server_id,
        "params": params,
    }


def normalize_task_list(raw: Any, default_server: str | None = None) -> list[dict[str, Any]]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or "[]")
        except Exception:  # noqa: BLE001
            raw = []
    if not isinstance(raw, list):
        return []
    return [normalize_task(item, default_server) for item in raw]


def parse_tasks_field(value: Any, default_server: str | None = None) -> list[dict[str, Any]]:
    return normalize_task_list(value, default_server)


def contains_world_reset(tasks: Any, default_server: str | None = None) -> bool:
    """
    EN: Return whether an automation can erase a world. Disabled steps count, since re-enabling needs no new review.
    JA: オートメーションがワールドを消去し得るかを返す。無効なアクションも後から有効化できるため対象に含める。
    """
    return any(task["task_type"] == WORLD_RESET_TASK for task in parse_tasks_field(tasks, default_server))


# ---------------------------------------------------------------------------
# 秘匿マスキング
# ---------------------------------------------------------------------------
# 公開定数: 他ハンドラ (task_handler_io 等) からも参照する。
MASK = "********"
_MASK = MASK  # 後方互換のため private 別名を残す

_SENSITIVE_KEY_RE = re.compile(
    r"(authorization|x-api-key|api[_-]?key|api[_-]?secret|"
    r"token|secret|password|passwd|cookie|set-cookie|"
    r"x-auth|bearer|credential)",
    re.IGNORECASE,
)

# EN: Regex pattern matching Discord webhook URLs for mandatory secret masking.
# JA: 秘匿マスキング対象となる Discord Webhook URL のドメインパターン。
_DISCORD_WEBHOOK_URL_RE = re.compile(
    r"https?://(?:[a-zA-Z0-9.-]+\.)?discord(?:app)?\.com/api/webhooks/",
    re.IGNORECASE,
)


def is_sensitive_key(name: str) -> bool:
    if not name:
        return False
    return bool(_SENSITIVE_KEY_RE.search(str(name)))


def _looks_like_discord_webhook_url(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    return bool(_DISCORD_WEBHOOK_URL_RE.search(value))


def _mask_headers(headers: Any) -> Any:
    if isinstance(headers, list):
        out_list: list[dict[str, Any]] = []
        for item in headers:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or item.get("key") or "")
            value = item.get("value")
            if value and is_sensitive_key(name):
                value = _MASK
            out_list.append({"name": name, "value": value})
        return out_list
    if isinstance(headers, dict):
        out_dict: dict[str, Any] = {}
        for k, v in headers.items():
            if v and is_sensitive_key(k):
                out_dict[k] = _MASK
            else:
                out_dict[k] = v
        return out_dict
    return headers


def mask_task_for_log(task: dict[str, Any]) -> dict[str, Any]:
    """
    EN: Mask confidential task parameter fields (credentials, webhook URLs, tokens) with asterisks.
    JA: ログや履歴への記録前にタスク設定内の機密フィールド（認証情報、Webhook URL、トークン）をマスクする。
    """
    if not isinstance(task, dict):
        return {}
    task_type = task.get("task_type") or ""
    secrets = set(secret_fields_for(task_type))
    safe = {k: v for k, v in task.items() if k != "params"}
    params = dict(task.get("params") or {})

    # 1. 明示的 secret_fields に基づくマスキング
    for key in list(params.keys()):
        if key in secrets and params.get(key):
            params[key] = _MASK

    # 2. キー名ベースの自動マスキング
    for key in list(params.keys()):
        if key in ("body", "headers", "url", "payload"):
            continue
        if is_sensitive_key(key) and params.get(key):
            params[key] = _MASK

    # 3. headers の中身を選択的にマスキング
    if "headers" in params:
        params["headers"] = _mask_headers(params["headers"])

    # 4. URL に含まれる ?token=xxx 等をマスキング
    url_val = params.get("url")
    if isinstance(url_val, str):
        if _looks_like_discord_webhook_url(url_val):
            params["url"] = _MASK
        elif "?" in url_val:
            try:
                base, qs = url_val.split("?", 1)
                pairs: list[str] = []
                for pair in qs.split("&"):
                    if "=" in pair:
                        k, v = pair.split("=", 1)
                        if is_sensitive_key(k) and v:
                            v = _MASK
                        pairs.append(f"{k}={v}")
                    else:
                        pairs.append(pair)
                params["url"] = base + ("?" + "&".join(pairs) if pairs else "")
            except Exception:  # noqa: BLE001
                pass

    # 5. EN: Force masking for any string value matching Discord webhook URL formats.
    #    JA: Discord Webhook URL 形式に一致するあらゆる文字列フィールドを強制マスキング。
    for key in list(params.keys()):
        val = params.get(key)
        if isinstance(val, str) and _looks_like_discord_webhook_url(val):
            params[key] = _MASK

    # 6. EN: Mask webhook URLs inside raw payload JSON strings.
    #    JA: raw_payload_json 内部の Webhook URL を伏字化。
    rpj = params.get("raw_payload_json")
    if isinstance(rpj, str) and _looks_like_discord_webhook_url(rpj):
        params["raw_payload_json"] = _DISCORD_WEBHOOK_URL_RE.sub(
            "https://discord.com/api/webhooks/********",
            rpj,
        )

    safe["params"] = params
    return safe


def mask_tasks_for_log(tasks: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return [mask_task_for_log(t) for t in tasks or []]


def task_summary_for_log(task: dict[str, Any]) -> str:
    if not isinstance(task, dict):
        return ""
    label = task.get("label") or task.get("task_type") or "?"
    return f"task[{label}]"


# ---------------------------------------------------------------------------
# show_when ベースの送信前 pruning
# ---------------------------------------------------------------------------
def visible_params(task: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(task, dict):
        return {}
    df = get_task_definition(task.get("task_type") or "")
    if not df:
        return dict(task.get("params") or {})
    schema = df.get("schema") or []
    params = dict(task.get("params") or {})
    visible: dict[str, Any] = {}
    visible_names: set[str] = set()
    for field in schema:
        if _is_field_visible(field, params):
            visible_names.add(field["name"])
    for k, v in params.items():
        if k in visible_names or k == "server_id":
            visible[k] = v
    return visible


def _is_field_visible(field: dict[str, Any], params: dict[str, Any]) -> bool:
    cond = field.get("show_when")
    if not cond:
        return True
    for key, expected in cond.items():
        actual = params.get(key)
        if isinstance(expected, list):
            if actual not in expected:
                return False
        else:
            if actual != expected:
                return False
    return True


# ---------------------------------------------------------------------------
# バリデーション (バックエンド側)
# ---------------------------------------------------------------------------
SERVER_REQUIRED_TASKS: frozenset[str] = frozenset(
    {
        "server_start",
        "server_stop",
        "server_restart",
        "server_force_stop",
        "server_force_restart",
        "backup_run_profile",
        "clone_server",
        "command",
        WORLD_RESET_TASK,
    }
)


def validate_task(task: dict[str, Any]) -> tuple[bool, str | None]:
    if not isinstance(task, dict):
        return False, "not a dict"
    task_type = task.get("task_type")
    if not task_type:
        return False, "task_type is required"
    df = get_task_definition(task_type)
    if not df:
        return True, None
    params = task.get("params") or {}
    if task_type in SERVER_REQUIRED_TASKS and not (task.get("server_id") or params.get("server_id")):
        return False, "server_id is required"
    for field in df.get("schema") or []:
        if not _is_field_visible(field, params):
            continue
        if field.get("required"):
            value = params.get(field["name"])
            if isinstance(value, (list, dict)) and not value:
                if field["name"] == "server_id":
                    continue
                return False, f"{field['name']} is required"
            if value is None or (isinstance(value, str) and not value.strip()):
                if field["name"] == "server_id":
                    continue
                return False, f"{field['name']} is required"

    if task_type == WORLD_RESET_TASK:
        try:
            parse_options(visible_params(task))
        except WorldResetError as exc:
            return False, f"world_reset_{exc.code}"

    # EN: Additional validation for discord_send tasks (ensuring credential ID/URL, channel Snowflake, and payload).
    # JA: discord_send タスクの追加検証（資格情報ID/URL・チャンネルID形式・送信本文の存在確認）。
    if task_type == "discord_send":
        mode = str(params.get("mode") or "webhook").lower()
        if mode == "webhook":
            cred = params.get("webhook_credential_id")
            if isinstance(cred, str):
                cred = cred.strip()
            url = params.get("webhook_url")
            if isinstance(url, str):
                url = url.strip()
            if not cred and not url:
                return False, "discord_webhook_target_required"
        elif mode == "bot":
            cred = params.get("bot_credential_id")
            if isinstance(cred, str):
                cred = cred.strip()
            if not cred:
                return False, "discord_bot_credential_required"
            ch = str(params.get("channel_id") or "").strip()
            if ch and not re.match(r"^\d{17,20}$", ch):
                return False, "discord_channel_id_invalid"
        has_content = bool(str(params.get("content") or "").strip())
        has_raw = bool(str(params.get("raw_payload_json") or "").strip())
        has_embed = bool(params.get("embed_enabled")) and any(
            [
                str(params.get("embed_title") or "").strip(),
                str(params.get("embed_description") or "").strip(),
                str(params.get("embed_footer") or "").strip(),
                str(params.get("embed_thumbnail_url") or "").strip(),
                str(params.get("embed_image_url") or "").strip(),
                bool(params.get("embed_fields")),
            ]
        )
        if not (has_content or has_embed or has_raw):
            return False, "discord_payload_empty"

    return True, None
