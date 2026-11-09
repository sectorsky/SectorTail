"""
スケジューラ「タスク」タブ拡張 — タスク配列の正規化と秘匿マスキング。

責務:
  - DB 保存上の `profile.tasks` (JSON 配列) を、共通メタ付きの新形式へ正規化する
  - 旧形式 (フラットな {type, command, server_id, profile_id, seconds, message})
    も受け取れる後方互換を保つ
  - 実行時のログ / 通知 / 履歴に出してよい "安全表現" を生成する (秘匿マスキング)
  - 旧 task_type 名 → 新 task_type 名のエイリアス解決

[第2回拡張]
  - HTTP / Webhook 系の headers / URL クエリ / body に対する自動マスキング
  - show_when ベースの送信前 pruning

[第3回拡張]
  - Discord Webhook URL (キー名は "url" 系) は本来「secret」キー名規則に当たらない
    が、Discord 送信タスク (discord_send) の場合は `webhook_url` を必ずマスク対象に。
  - URL 値が `discord.com/api/webhooks/` または `discordapp.com/api/webhooks/`
    を含むものは「URL そのものが秘匿」とみなして強制マスキング。
  - 新値タイプ (embed_fields / discord_credential / scheduler_profile) の
    pruning 動作を保証する。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Iterable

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


TASK_TYPE_ALIASES: dict[str, str] = {
    "start": "server_start",
    "stop": "server_stop",
    "restart": "server_restart",
    "force_stop": "server_force_stop",
    "force_restart": "server_force_restart",
    "backup": "backup_run_profile",
    "clone": "clone_server",
    "broadcast": "notify",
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

    return {
        "task_type": task_type,
        "enabled": bool(raw.get("enabled", DEFAULT_META["enabled"])),
        "continue_on_failure": bool(raw.get("continue_on_failure", DEFAULT_META["continue_on_failure"])),
        "retry_count": max(0, int(raw.get("retry_count", DEFAULT_META["retry_count"]) or 0)),
        "retry_interval_seconds": max(
            0, int(raw.get("retry_interval_seconds", DEFAULT_META["retry_interval_seconds"]) or 0)
        ),
        "timeout_seconds": max(0, int(raw.get("timeout_seconds", DEFAULT_META["timeout_seconds"]) or 0)),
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

# [第3回] Discord Webhook URL のドメインパターン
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
    """ログ / 通知 / 履歴に流す前に、秘匿フィールドを ***** で潰す。

    [第3回追加]
      ・discord_send タスクは webhook_url を必ず ***** にする
        (secret_fields に明示登録済み)。
      ・URL の値が Discord Webhook 風であれば、キー名が secret 系で無くとも
        強制マスキング (例: raw_payload_json 内の url など)。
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

    # 5. [第3回] Discord webhook URL を含むあらゆる string キーを強制マスキング
    for key in list(params.keys()):
        val = params.get(key)
        if isinstance(val, str) and _looks_like_discord_webhook_url(val):
            params[key] = _MASK

    # 6. [第3回] raw_payload_json 中の Webhook URL を簡易マスキング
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

    # [第3回] discord_send の追加バリデーション:
    #   - Webhook方式は webhook_credential_id か webhook_url のいずれかが必要
    #   - Bot方式は bot_credential_id 必須 + チャンネルID は資格情報セット側か
    #     params 側のどちらかに必要 (両方欠ければ NG)
    #   ※ 資格情報セット側の値 (default_channel_id) はバックエンドのハンドラ実行時に
    #     解決するため、保存時バリデーションではフォーマットレベル + params.channel_id
    #     の有無のみ確認する。実行時に「資格情報セット側にも params 側にも無い」場合は
    #     ハンドラ側で改めて NG にする (task_handler_discord._exec_bot 参照)。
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
            # params.channel_id が空でも、資格情報セット側に default_channel_id があれば
            # 実行時に解決できる。保存時点ではこの情報が無いため、params.channel_id の
            # 空チェックは「警告レベル」とし、保存自体は許容する (= 実行時にハンドラが
            # 最終チェックする)。
            # ただし両方欠落しているケースを保存時に拒否したい場合は、フロント側で
            # channelIdHelper.mode === 'manual' のときに required を強化している。

    return True, None
