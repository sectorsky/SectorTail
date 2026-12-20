# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft console log scanner detecting pattern matches and recording scheduler trigger events.
JA: Minecraftコンソールログを走査してパターン一致を検出しスケジューラトリガーイベントを記録するブリッジ。
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Optional

from .state_tracker import SchedulerStateTracker

logger = logging.getLogger(__name__)

# EN: Track last scanned line index (list-length fallback) and monotonic total-line cursor across ring buffer rotation.
# JA: サーバーごとに走査済みインデックスおよび 2000 行リングバッファローテーション対応の単調増加行カーソルを保持する。
_LAST_LOG_INDEX: dict[str, int] = {}
_LAST_LOG_SEQ: dict[str, int] = {}

# EN: Deduplicate Bedrock 'Player connected:' immediately followed by 'Player Spawned:' for the same gamertag.
# JA: Bedrock の 'Player connected:' 直後に出力される 'Player Spawned:' による同一参加の二重発火を抑止する。
_RECENT_BEDROCK_CONNECTED: dict[tuple[str, str], float] = {}
_BEDROCK_SPAWN_DEDUP_SECONDS = 120.0

_RE_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b[@-Z\\-_]")
_RE_MC_SECTION = re.compile(r"§[0-9a-fk-orxA-FK-ORX]")

# EN: Bedrock Dedicated Server log line prefixes and player lifecycle formats (supports spaced Gamertags).
# JA: Bedrock Dedicated Server のログプレフィックスおよびプレイヤー接続・スポーン・切断形式（空白を含むゲーマータグ対応）。
_BEDROCK_CONNECTED_RE = re.compile(
    r"^(?:\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?::\d+)?\s+[A-Z]+\]\s*)?"
    r"Player connected:\s*(?P<name>.+?),\s*xuid:\s*(?P<xuid>\S+)\s*$"
)
_BEDROCK_SPAWNED_RE = re.compile(
    r"^(?:\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?::\d+)?\s+[A-Z]+\]\s*)?"
    r"Player Spawned:\s*(?P<name>.+?)\s+xuid:\s*(?P<xuid>[^,\s]+)(?:,\s*pfid:\s*(?P<pfid>\S+))?\s*$"
)
_BEDROCK_DISCONNECTED_RE = re.compile(
    r"^(?:\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?::\d+)?\s+[A-Z]+\]\s*)?"
    r"Player disconnected:\s*(?P<name>.+?),\s*xuid:\s*(?P<xuid>[^,\s]+)(?:,\s*pfid:\s*(?P<pfid>\S+))?\s*$"
)

# EN: Official Java Edition / modded server log headers (Vanilla, Paper, Spigot, Purpur, Fabric, Forge, NeoForge).
# JA: Java 版バニラ・Paper・Spigot・Purpur・Fabric・Forge・NeoForge 共通の公式サーバーログヘッダ。
_JAVA_LOG_HEADER_RE = re.compile(
    r"^(?:\[\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:\s+[A-Z]+)?\]|"
    r"\[\d{2}[A-Za-z]{3}\d{4}\s+\d{2}:\d{2}:\d{2}(?:\.\d+)?\])\s*"
    r"(?:\[[^\]]+\]\s*)*:\s*"
)
_JAVA_LEVEL_INFO_RE = re.compile(
    r"^(?:\[\d{2}:\d{2}:\d{2}(?:\.\d+)?\s+INFO\]|"
    r"(?:\[[^\]]+\]\s*)+\[[^/\]]+/(?:INFO)\](?:\s*\[[^\]]+\])*:)"
)
_JAVA_JOIN_BODY_RE = re.compile(
    r"^(?P<name>[A-Za-z0-9_.\-]{2,32})(?:\s*\(formerly known as [^)]+\))?\s+joined the game\s*$",
    re.IGNORECASE,
)
_JAVA_LEAVE_BODY_RE = re.compile(
    r"^(?P<name>[A-Za-z0-9_.\-]{2,32})\s+left the game\s*$",
    re.IGNORECASE,
)
_CHAT_BODY_RE = re.compile(r"^<[^>]{1,32}>\s+\S")


# ----------------------------------------------------------------------------
# EN: Log event detection patterns matched against non-chat server console lines.
# JA: 非チャット行に対して走査し各カテゴリイベントを発火するパターン一覧。
# ----------------------------------------------------------------------------
_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    # プレイヤー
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
    ("log", "command_executed", re.compile(r"issued server command:\s*/", re.IGNORECASE)),
]


def _strip_formatting(line: str) -> str:
    """
    EN: Strip ANSI escapes, Minecraft formatting codes, and carriage returns from console lines.
    JA: コンソール行から ANSI エスケープ・Minecraft §カラーコード・キャリッジリターンを除去する。
    """
    cleaned = _RE_ANSI_ESCAPE.sub("", line or "")
    cleaned = _RE_MC_SECTION.sub("", cleaned)
    return cleaned.rstrip("\r\n").strip()


def _extract_java_body(clean_line: str) -> tuple[bool, str]:
    """
    EN: Extract body following an authentic Java/modded server log header to block chat-spoofed system messages.
    JA: Java 版／各種ローダーの公式ログヘッダを検証して本文を抽出し、チャット発言によるシステム行偽装を遮断する。
    """
    m_hdr = _JAVA_LOG_HEADER_RE.match(clean_line)
    if m_hdr:
        # EN: Reject ERROR/WARN/chat relay prefixes when evaluating join/leave lifecycle events.
        # JA: WARN/ERROR レベル行やチャット行でない正規ログ本文を抽出する。
        hdr_part = clean_line[: m_hdr.end()]
        if re.search(r"(?:/|\[)(?:WARN|WARNING|ERROR|FATAL)\b", hdr_part, re.IGNORECASE):
            return False, ""
        return True, clean_line[m_hdr.end() :].strip()
    if _JAVA_LEVEL_INFO_RE.match(clean_line):
        body = _JAVA_LEVEL_INFO_RE.sub("", clean_line, count=1).strip()
        return True, body
    return False, clean_line


def _slice_new_lines(
    server_id: str,
    log_buffer: list[str],
    total_lines: Optional[int],
) -> list[str]:
    """
    EN: Slice newly appended log lines safely across 2000-line ring-buffer rotation using monotonic total_lines.
    JA: 単調増加する総行数カーソルを用いて 2000 行リングバッファ回転後も漏れなく新規行を抽出する。
    """
    if total_lines is not None:
        cur_seq = int(total_lines)
        last_seq = _LAST_LOG_SEQ.get(server_id, 0)
        if cur_seq < last_seq:
            last_seq = 0
        added = cur_seq - last_seq
        _LAST_LOG_SEQ[server_id] = cur_seq
        if added <= 0:
            return []
        return log_buffer[-min(added, len(log_buffer)) :]

    last_idx = _LAST_LOG_INDEX.get(server_id, 0)
    if last_idx > len(log_buffer):
        last_idx = 0
    new_lines = log_buffer[last_idx:]
    if not new_lines:
        return []
    _LAST_LOG_INDEX[server_id] = len(log_buffer)
    return new_lines


def scan_logs_and_record(
    server_id: str,
    log_buffer: list[str],
    tracker: SchedulerStateTracker,
    *,
    total_lines: Optional[int] = None,
) -> None:
    """
    EN: Scan server log buffer for new lines matching Bedrock/Java patterns and record scheduler events.
    JA: サーバーログバッファの新規行を走査し、統合版・Java版のパターン一致を検出してスケジューライベントを記録する。
    """
    if not log_buffer:
        return
    new_lines = _slice_new_lines(server_id, log_buffer, total_lines)
    if not new_lines:
        return

    now_mono = time.monotonic()
    # EN: Expire stale Bedrock connected markers to keep memory bounded on long-lived servers.
    # JA: 長期稼働時のメモリ増加を防ぐため期限切れの Bedrock 接続直後マーカーを掃除する。
    for mk, ts in list(_RECENT_BEDROCK_CONNECTED.items()):
        if mk[0] == server_id and (now_mono - ts) > _BEDROCK_SPAWN_DEDUP_SECONDS:
            _RECENT_BEDROCK_CONNECTED.pop(mk, None)

    any_logged = False
    for raw_line in new_lines:
        if not raw_line:
            continue
        clean_line = _strip_formatting(raw_line)
        if not clean_line:
            continue
        if "[SectorTail" in clean_line or "[Sector-Tail" in clean_line or "[i18n:" in clean_line:
            continue
        any_logged = True

        # 1. Bedrock Dedicated Server 接続・スポーン・切断イベント
        m_bconn = _BEDROCK_CONNECTED_RE.match(clean_line)
        if m_bconn:
            name = m_bconn.group("name").strip()
            xuid = m_bconn.group("xuid").strip()
            if name:
                _RECENT_BEDROCK_CONNECTED[(server_id, name.lower())] = now_mono
                tracker.record_player_join(server_id, name)
                tracker.record_event(
                    server_id,
                    "player.join",
                    meta={"player": name, "xuid": xuid, "edition": "bedrock"},
                )
            continue

        m_bspawn = _BEDROCK_SPAWNED_RE.match(clean_line)
        if m_bspawn:
            name = m_bspawn.group("name").strip()
            xuid = m_bspawn.group("xuid").strip()
            if name:
                marker_ts = _RECENT_BEDROCK_CONNECTED.pop((server_id, name.lower()), None)
                tracker.record_player_join(server_id, name)
                # EN: Emit fallback join only when 'Player connected:' was not already observed recently.
                # JA: 直前に 'Player connected:' が未検出だった場合のみ補完として参加イベントを発火する。
                if marker_ts is None or (now_mono - marker_ts) > _BEDROCK_SPAWN_DEDUP_SECONDS:
                    tracker.record_event(
                        server_id,
                        "player.join",
                        meta={"player": name, "xuid": xuid, "edition": "bedrock", "source": "spawned"},
                    )
            continue

        m_bdisc = _BEDROCK_DISCONNECTED_RE.match(clean_line)
        if m_bdisc:
            name = m_bdisc.group("name").strip()
            xuid = m_bdisc.group("xuid").strip()
            if name:
                _RECENT_BEDROCK_CONNECTED.pop((server_id, name.lower()), None)
                tracker.record_player_leave(server_id, name)
                tracker.record_event(
                    server_id,
                    "player.leave",
                    meta={"player": name, "xuid": xuid, "edition": "bedrock"},
                )
            continue

        # 2. Java 版（Vanilla / Paper / Spigot / Purpur / Forge / Fabric / NeoForge）およびチャット偽装分離
        has_hdr, body = _extract_java_body(clean_line)
        if _CHAT_BODY_RE.match(body):
            tracker.record_event(server_id, "log.chat")
            continue

        if has_hdr and body:
            m_jjoin = _JAVA_JOIN_BODY_RE.match(body)
            if m_jjoin:
                name = m_jjoin.group("name").strip()
                tracker.record_player_join(server_id, name)
                tracker.record_event(server_id, "player.join", meta={"player": name, "edition": "java"})
                continue

            m_jleave = _JAVA_LEAVE_BODY_RE.match(body)
            if m_jleave:
                name = m_jleave.group("name").strip()
                tracker.record_player_leave(server_id, name)
                tracker.record_event(server_id, "player.leave", meta={"player": name, "edition": "java"})
                continue

        # 3. その他汎用ログイベント（非チャット行のみ）
        for category, kind, rx in _PATTERNS:
            try:
                if rx.search(clean_line):
                    tracker.record_event(server_id, f"{category}.{kind}")
            except Exception:  # noqa: BLE001
                continue

    if any_logged:
        # 「直近ログがあった」を log.any として記録 (no_log_for_minutes の検出に使う)
        tracker.record_event(server_id, "log.any")


def reset_log_index(server_id: str) -> None:
    """
    EN: Reset scanned log line cursor and dedup markers when server process restarts.
    JA: サーバープロセスの再起動時などに走査済みログ行カーソルおよび重複抑止マーカーをリセットする。
    """
    _LAST_LOG_INDEX.pop(server_id, None)
    _LAST_LOG_SEQ.pop(server_id, None)
    for key in [k for k in _RECENT_BEDROCK_CONNECTED if k[0] == server_id]:
        _RECENT_BEDROCK_CONNECTED.pop(key, None)


def get_external_event_kind(payload: dict[str, Any]) -> str:
    """
    EN: Extract and normalize event kind identifier from external event webhook payload.
    JA: 外部イベントWebhookペイロードからイベント種別識別子を抽出・正規化する。
    """
    cat = payload.get("category") or ""
    kind = payload.get("kind") or ""
    if cat and kind:
        return f"{cat}.{kind}"
    return str(kind or "")
