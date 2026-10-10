"""
Minecraft サーバーのログ行を解析して、スケジューラの単発イベントとして
record_event に橋渡しする。

scheduler_service.py から定期的に呼び出され、新しく追加されたログ行を
patternマッチして、対応する category.kind を tracker に記録する。

[追加実装]
  - log.error_log / warning_log / fatal / exception / chat / command_executed /
    load_warning などのログイベントを発火
  - player.join / leave / first_join / login_failed / kick / ban / whitelist_reject
    の発火
  - world.save_start / save_complete / save_failed / auto_save / world_corrupted /
    playerdata_save_failed の発火
  - server_state の sleep_enter / sleep_exit (PaperMC のメッセージ準拠)

ログ全行を毎回スキャンしないよう、サーバー毎に「最後に処理したログ行のインデックス」
を覚えておく。
"""

from __future__ import annotations

import logging
import re
from typing import Any

from .state_tracker import SchedulerStateTracker

logger = logging.getLogger(__name__)

# サーバー毎に最後に処理したログ行のインデックスを保持。
# log_buffer は最大 2000 行で循環するため、index は再起動でリセットされる前提。
_LAST_LOG_INDEX: dict[str, int] = {}


# ----------------------------------------------------------------------------
# 各イベントを検出するパターン群。
# (category, kind, regex) のタプルで列挙し、一致した行ごとに record_event。
# ----------------------------------------------------------------------------
_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    # プレイヤー
    ("player", "join", re.compile(r"^.*?\b([A-Za-z0-9_]{3,16})\s+joined the game\b", re.IGNORECASE)),
    ("player", "leave", re.compile(r"^.*?\b([A-Za-z0-9_]{3,16})\s+left the game\b", re.IGNORECASE)),
    ("player", "first_join", re.compile(r"first joined", re.IGNORECASE)),
    (
        "player",
        "login_failed",
        re.compile(r"failed to verify username|disconnected.*Internal Exception", re.IGNORECASE),
    ),
    ("player", "kick", re.compile(r"\bwas kicked\b|\bkicked for\b", re.IGNORECASE)),
    ("player", "ban", re.compile(r"\bwas banned\b|\bBanned by\b", re.IGNORECASE)),
    ("player", "whitelist_reject", re.compile(r"You are not whitelisted on this server", re.IGNORECASE)),
    # ワールド保存系
    ("world", "save_start", re.compile(r"\bSaving (?:the game|chunks|worlds?)\b", re.IGNORECASE)),
    ("world", "save_complete", re.compile(r"\bSaved (?:the game|chunks|worlds?)\b", re.IGNORECASE)),
    ("world", "auto_save", re.compile(r"\bAutomatic saving is now\b|\bAutosave\b", re.IGNORECASE)),
    ("world", "save_failed", re.compile(r"Failed to save (?:chunk|world|player)", re.IGNORECASE)),
    (
        "world",
        "world_corrupted",
        re.compile(r"\bChunk file at .* is in the wrong location|World data corrupt", re.IGNORECASE),
    ),
    ("world", "playerdata_save_failed", re.compile(r"Failed to save player data", re.IGNORECASE)),
    ("world", "world_file_changed", re.compile(r"world file changed externally", re.IGNORECASE)),
    # サーバー状態
    ("server_state", "sleep_enter", re.compile(r"\bsleeping\b.*\bserver\b|Going to sleep", re.IGNORECASE)),
    ("server_state", "sleep_exit", re.compile(r"\bwaking up\b|\bResuming\b.*\bserver\b", re.IGNORECASE)),
    ("server_state", "unresponsive", re.compile(r"Can't keep up!.*Running.*ms behind", re.IGNORECASE)),
    # ログ系
    ("log", "error_log", re.compile(r"\[ERROR\]|/ERROR\]", re.IGNORECASE)),
    ("log", "warning_log", re.compile(r"\[WARN(?:ING)?\]|/WARN\]", re.IGNORECASE)),
    ("log", "fatal", re.compile(r"\[FATAL\]|/FATAL\]", re.IGNORECASE)),
    ("log", "exception", re.compile(r"Exception\b|\bat [\w\.\$]+\([\w\.]+:\d+\)", re.IGNORECASE)),
    ("log", "load_warning", re.compile(r"Can't keep up!|tick took|TPS.*low", re.IGNORECASE)),
    ("log", "chat", re.compile(r"<[^>]{1,32}>\s+\S")),
    ("log", "command_executed", re.compile(r"issued server command:\s*/", re.IGNORECASE)),
]


def scan_logs_and_record(server_id: str, log_buffer: list[str], tracker: SchedulerStateTracker) -> None:
    """log_buffer をスキャンして、新しい行に含まれるイベントを record_event に流す。"""
    if not log_buffer:
        return
    last_idx = _LAST_LOG_INDEX.get(server_id, 0)
    if last_idx > len(log_buffer):
        # log_buffer が小さくなっている (リセット等)
        last_idx = 0
    new_lines = log_buffer[last_idx:]
    if not new_lines:
        return
    _LAST_LOG_INDEX[server_id] = len(log_buffer)
    any_logged = False
    for line in new_lines:
        if not line:
            continue
        any_logged = True
        for category, kind, rx in _PATTERNS:
            try:
                if rx.search(line):
                    tracker.record_event(server_id, f"{category}.{kind}")
            except Exception:  # noqa: BLE001
                continue
    if any_logged:
        # 「直近ログがあった」を log.any として記録 (no_log_for_minutes の検出に使う)
        tracker.record_event(server_id, "log.any")


def reset_log_index(server_id: str) -> None:
    """サーバープロセス再起動時などに呼び出してインデックスをリセットする。"""
    _LAST_LOG_INDEX.pop(server_id, None)


def get_external_event_kind(payload: dict[str, Any]) -> str:
    """外部 POST /scheduler/events で受信した payload から category.kind 文字列を組み立てる。"""
    cat = payload.get("category") or ""
    kind = payload.get("kind") or ""
    if cat and kind:
        return f"{cat}.{kind}"
    return str(kind or "")
