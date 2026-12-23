# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft console log scanner detecting pattern matches and recording automation trigger events.
JA: Minecraftコンソールログを走査してパターン一致を検出しオートメーショントリガーイベントを記録するブリッジ。
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Optional

from .event_matching import line_matches
from .state_tracker import AutomationStateTracker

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

# EN: Bedrock Dedicated Server log line prefixes and player lifecycle formats (supports spaced Gamertags and extra fields).
# JA: Bedrock Dedicated Server のログプレフィックスおよびプレイヤー接続・スポーン・切断形式（空白入りゲーマータグ・追加項目対応）。
_BEDROCK_PREFIX = (
    r"^(?:NO\s+LOG\s+FILE!\s*-\s*)?"
    r"(?:\[(?:\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:[:.]\d+)?\s+)?[A-Z]+\]\s*)?"
)
_BEDROCK_CONNECTED_RE = re.compile(
    _BEDROCK_PREFIX + r"Player connected:\s*(?P<name>.+?),\s*xuid:\s*(?P<xuid>[^,\s]+)(?:,.*)?\s*$"
)
_BEDROCK_SPAWNED_RE = re.compile(
    _BEDROCK_PREFIX + r"Player Spawned:\s*(?P<name>.+?),?\s+xuid:\s*(?P<xuid>[^,\s]+)(?:,.*)?\s*$"
)
_BEDROCK_DISCONNECTED_RE = re.compile(
    _BEDROCK_PREFIX + r"Player disconnected:\s*(?P<name>.+?)(?:,\s*xuid:\s*(?P<xuid>[^,\s]+))?(?:,.*)?\s*$"
)
_BEDROCK_VERSION_RE = re.compile(
    _BEDROCK_PREFIX + r"Version:?\s*(?P<ver>\d+\.\d+\.\d+(?:\.\d+)?)\b"
)

# EN: Official Java Edition / modded server log headers (Vanilla, Paper, Spigot, Purpur, Folia, Youer, Fabric, Forge, NeoForge).
# JA: Java 版バニラ・Paper・Spigot・Purpur・Folia・Youer・Fabric・Forge・NeoForge 共通の公式サーバーログヘッダ。
_JAVA_LOG_HEADER_RE = re.compile(
    r"^(?:\[\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:\s+[A-Z]+)?\]|"
    r"\[\d{2}[A-Za-z]{3}\d{4}\s+\d{2}:\d{2}:\d{2}(?:\.\d+)?\])\s*"
    r"(?:\[[^\]]+\]\s*)*:\s*"
)
_JAVA_LEVEL_INFO_RE = re.compile(
    r"^(?:\[\d{2}:\d{2}:\d{2}(?:\.\d+)?\s+INFO\]|"
    r"(?:\[[^\]]+\]\s*)+\[[^/\]]+/(?:INFO)\](?:\s*\[[^\]]+\])*:)"
)
_JAVA_UUID_BODY_RE = re.compile(
    r"^UUID of player (?P<name>[^<>\[\]]+?)\s+is\s+(?P<uuid>[0-9a-fA-F\-]{32,36})\s*$",
    re.IGNORECASE,
)
_JAVA_JOIN_BODY_RE = re.compile(
    r"^(?P<name>[^<>\[\]\s][^<>\[\]]{0,31}?)(?:\s*\(formerly known as [^)]+\))?\s+joined the game\s*$",
    re.IGNORECASE,
)
_JAVA_LEAVE_BODY_RE = re.compile(
    r"^(?P<name>[^<>\[\]\s][^<>\[\]]{0,31}?)\s+left the game\s*$",
    re.IGNORECASE,
)
_CHAT_BODY_RE = re.compile(r"^(?:\[Not Secure\]\s*)?<[^>]{1,32}>\s+\S")

# EN: Proxy server lifecycle formats (Velocity, BungeeCord, Geyser Standalone, WaterdogPE).
# JA: 主要プロキシサーバー（Velocity・BungeeCord・Geyser Standalone・WaterdogPE）の接続・切断ログ形式。
_VELOCITY_CONN_RE = re.compile(
    r"^\[connected player\]\s+(?P<name>[^\s(/]+(?:\s+[^\s(/]+)*)\s+\(/[^)]+\)\s+has\s+(?P<act>connected|disconnected)\b",
    re.IGNORECASE,
)
_BUNGEECORD_CONNECT_RE = re.compile(
    r"^\[(?:/[^|\]]+\|(?P<name1>[^\]]+)|(?P<name2>[^|\]]+)\|/[^\]]+)\]\s+<->\s+InitialHandler\s+has\s+connected\b",
    re.IGNORECASE,
)
_BUNGEECORD_DISCONNECT_RE = re.compile(
    r"^\[(?:/[^|\]]+\|(?P<name1>[^\]]+)|(?P<name2>[^|\]]+?)(?:\|/[^\]]+)?)\]\s+->\s+UpstreamBridge\s+has\s+disconnected\b",
    re.IGNORECASE,
)
_GEYSER_CONNECT_RE = re.compile(
    r"^(?P<name>.+?)\s+\(logged in as:\s*(?P<bname>[^)]+)\)\s+has connected to the Java server\b",
    re.IGNORECASE,
)
_GEYSER_DISCONNECT_RE = re.compile(
    r"^(?P<name>.+?)\s+has disconnected from the Java server\b",
    re.IGNORECASE,
)
_WATERDOG_HANDLER_RE = re.compile(
    r"^\[(?:/[^|\]]+\|(?P<name1>[^\]]+)|(?P<name2>[^|\]]+)\|/[^\]]+)\]\s+<->\s+UpstreamHandler\s+has\s+(?P<act>connected|disconnected)\b",
    re.IGNORECASE,
)
_WATERDOG_PLAYER_RE = re.compile(
    r"^Player\s+(?P<name>.+?)\s+\(xuid=(?P<xuid>\d+)\)\s+(?P<act>connected|disconnected)\b",
    re.IGNORECASE,
)

# EN: Deduplicate repeated proxy connect/disconnect lines for the same player within a short window.
# JA: 同一プレイヤーに対する短時間内の重複プロキシ接続・切断ログ発火を抑止する。
_RECENT_PROXY_EVENTS: dict[tuple[str, str, str], float] = {}
_PROXY_DEDUP_SECONDS = 5.0

_PLAYER_EXTRACTORS: dict[str, list[re.Pattern[str]]] = {
    "kick": [
        re.compile(r"^(?P<name>[^<>\[\]]+?)\s+was kicked\b", re.IGNORECASE),
        re.compile(r"^Kicked\s+(?P<name>[^\s:]+)\s*:", re.IGNORECASE),
    ],
    "ban": [
        re.compile(r"^(?P<name>[^<>\[\]]+?)\s+was banned\b", re.IGNORECASE),
        re.compile(r"^Banned\s+(?:player\s+)?(?P<name>[^\s:]+)(?:\s*:|\s*$)", re.IGNORECASE),
    ],
    "whitelist_reject": [
        re.compile(r"^Disconnecting\s+(?P<name>[^\s(]+)(?:\s+\([^)]*\))?:\s*You are not white-?listed", re.IGNORECASE),
        re.compile(r"GameProfile\{[^}]*name=(?P<name>[^,}\s']+)", re.IGNORECASE),
    ],
    "login_failed": [
        re.compile(r"^Disconnecting\s+(?P<name>[^\s(]+)(?:\s+\([^)]*\))?:", re.IGNORECASE),
        re.compile(r"^(?P<name>[^\s:]+)\s+lost connection:", re.IGNORECASE),
        re.compile(r"GameProfile\{[^}]*name=(?P<name>[^,}\s']+)", re.IGNORECASE),
    ],
    "first_join": [
        re.compile(r"^(?P<name>[^<>\[\]\s][^<>\[\]]{0,31}?)\s+first joined\b", re.IGNORECASE),
        re.compile(r"Welcome\s+(?P<name>[^\s,!]+)", re.IGNORECASE),
    ],
}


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
    ("player", "ban", re.compile(r"\bwas banned\b|\bBanned by\b|\bBanned (?:player )?(?!by\b)\S+", re.IGNORECASE)),
    ("player", "whitelist_reject", re.compile(r"You are not white-?listed on this server", re.IGNORECASE)),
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


def _normalize_xuid(raw: Optional[str]) -> str:
    clean = str(raw or "").strip()
    if not clean or clean == "0" or not clean.isdigit():
        return ""
    return clean


def _normalize_uuid(raw: Optional[str]) -> tuple[str, str]:
    """
    EN: Return (hyphenated_uuid, derived_xuid_if_floodgate) for valid 32-hex UUID strings.
    JA: 有効な 32 桁 hex UUID をハイフン区切りへ正規化し、Floodgate 形式なら数値 XUID も逆算して返す。
    """
    undashed = str(raw or "").strip().replace("-", "").lower()
    if not re.fullmatch(r"[0-9a-f]{32}", undashed):
        return "", ""
    hyph = f"{undashed[0:8]}-{undashed[8:12]}-{undashed[12:16]}-{undashed[16:20]}-{undashed[20:32]}"
    derived_xuid = ""
    if undashed.startswith("0000000000000000"):
        xuid_val = int(undashed[16:], 16)
        if xuid_val > 0:
            derived_xuid = str(xuid_val)
    return hyph, derived_xuid


def _extract_event_player_name(kind: str, body: str) -> str:
    for rx in _PLAYER_EXTRACTORS.get(kind, ()):
        m = rx.search(body)
        if m:
            cand = str(m.group("name") or "").strip()
            if cand and not cand.startswith("<") and not cand.startswith("["):
                return cand
    return ""


def _build_player_event_meta(
    tracker: AutomationStateTracker,
    server_id: str,
    player_name: str,
    *,
    xuid: str = "",
    uuid: str = "",
    edition: str = "",
    extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    ident = tracker.get_player_identity(server_id, player_name)
    meta: dict[str, Any] = {"player": player_name}
    eff_xuid = _normalize_xuid(xuid) or ident.get("xuid", "")
    eff_uuid = uuid or ident.get("uuid", "")
    eff_ed = (edition or ident.get("edition") or "").strip().lower()
    if eff_xuid:
        meta["xuid"] = eff_xuid
    if eff_uuid:
        meta["uuid"] = eff_uuid
    if eff_ed:
        meta["edition"] = eff_ed
    if extra:
        meta.update(extra)
    return meta


def _emit_proxy_player_event(
    tracker: AutomationStateTracker,
    server_id: str,
    player_name: str,
    action: str,
    now_mono: float,
    *,
    xuid: str = "",
    edition: str = "",
) -> None:
    clean_name = (player_name or "").strip()
    if not clean_name:
        return
    dedup_key = (server_id, action, clean_name.lower())
    prev_ts = _RECENT_PROXY_EVENTS.get(dedup_key)
    if prev_ts is not None and (now_mono - prev_ts) <= _PROXY_DEDUP_SECONDS:
        return
    _RECENT_PROXY_EVENTS[dedup_key] = now_mono
    eff_xuid = _normalize_xuid(xuid)
    tracker.record_player_identity(server_id, clean_name, xuid=eff_xuid, edition=edition)
    if action == "join":
        tracker.record_player_join(server_id, clean_name)
        ev_kind = "player.join"
    else:
        tracker.record_player_leave(server_id, clean_name)
        ev_kind = "player.leave"
    meta = _build_player_event_meta(tracker, server_id, clean_name, xuid=eff_xuid, edition=edition)
    tracker.record_event(server_id, ev_kind, meta=meta)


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
    tracker: AutomationStateTracker,
    *,
    total_lines: Optional[int] = None,
) -> None:
    """
    EN: Scan server log buffer for new lines matching Bedrock/Java patterns and record automation events.
    JA: サーバーログバッファの新規行を走査し、統合版・Java版のパターン一致を検出してオートメーションイベントを記録する。
    """
    if not log_buffer:
        return
    new_lines = _slice_new_lines(server_id, log_buffer, total_lines)
    if not new_lines:
        return

    now_mono = time.monotonic()
    # EN: Expire stale Bedrock connected and proxy dedup markers to keep memory bounded on long-lived servers.
    # JA: 長期稼働時のメモリ増加を防ぐため期限切れの Bedrock 接続直後・プロキシ重複抑止マーカーを掃除する。
    for mk, ts in list(_RECENT_BEDROCK_CONNECTED.items()):
        if mk[0] == server_id and (now_mono - ts) > _BEDROCK_SPAWN_DEDUP_SECONDS:
            _RECENT_BEDROCK_CONNECTED.pop(mk, None)
    for pk, ts in list(_RECENT_PROXY_EVENTS.items()):
        if pk[0] == server_id and (now_mono - ts) > _PROXY_DEDUP_SECONDS:
            _RECENT_PROXY_EVENTS.pop(pk, None)

    any_logged = False
    line_filters = tracker.log_filters.get(server_id) or {}
    for raw_line in new_lines:
        if not raw_line:
            continue
        clean_line = _strip_formatting(raw_line)
        if not clean_line:
            continue
        if "[SectorTail" in clean_line or "[Sector-Tail" in clean_line or "[i18n:" in clean_line:
            continue
        any_logged = True

        # EN: Match user-defined text patterns before typed events, because typed matches skip the rest of the loop.
        # JA: 種別イベントに一致した行は以降の処理を飛ばすため、利用者定義の文字列照合を先に行う。
        for match_kind, line_filter in line_filters.items():
            if line_matches(line_filter, clean_line):
                tracker.record_event(server_id, match_kind, meta={"detail": clean_line[:300]})

        # 0. Bedrock バージョン文字列検出
        m_bver = _BEDROCK_VERSION_RE.match(clean_line)
        if m_bver:
            tracker.record_detected_version(server_id, m_bver.group("ver").strip())

        # 1. Bedrock Dedicated Server 接続・スポーン・切断イベント
        m_bconn = _BEDROCK_CONNECTED_RE.match(clean_line)
        if m_bconn:
            name = m_bconn.group("name").strip()
            xuid = _normalize_xuid(m_bconn.group("xuid"))
            if name:
                _RECENT_BEDROCK_CONNECTED[(server_id, name.lower())] = now_mono
                tracker.record_player_identity(server_id, name, xuid=xuid, edition="bedrock")
                tracker.record_player_join(server_id, name)
                tracker.record_event(
                    server_id,
                    "player.join",
                    meta=_build_player_event_meta(tracker, server_id, name, xuid=xuid, edition="bedrock"),
                )
            continue

        m_bspawn = _BEDROCK_SPAWNED_RE.match(clean_line)
        if m_bspawn:
            name = m_bspawn.group("name").strip()
            xuid = _normalize_xuid(m_bspawn.group("xuid"))
            if name:
                marker_ts = _RECENT_BEDROCK_CONNECTED.pop((server_id, name.lower()), None)
                tracker.record_player_identity(server_id, name, xuid=xuid, edition="bedrock")
                tracker.record_player_join(server_id, name)
                # EN: Emit fallback join only when 'Player connected:' was not already observed recently.
                # JA: 直前に 'Player connected:' が未検出だった場合のみ補完として参加イベントを発火する。
                if marker_ts is None or (now_mono - marker_ts) > _BEDROCK_SPAWN_DEDUP_SECONDS:
                    tracker.record_event(
                        server_id,
                        "player.join",
                        meta=_build_player_event_meta(
                            tracker,
                            server_id,
                            name,
                            xuid=xuid,
                            edition="bedrock",
                            extra={"source": "spawned"},
                        ),
                    )
            continue

        m_bdisc = _BEDROCK_DISCONNECTED_RE.match(clean_line)
        if m_bdisc:
            name = m_bdisc.group("name").strip()
            xuid = _normalize_xuid(m_bdisc.group("xuid"))
            if name:
                _RECENT_BEDROCK_CONNECTED.pop((server_id, name.lower()), None)
                tracker.record_player_identity(server_id, name, xuid=xuid, edition="bedrock")
                tracker.record_player_leave(server_id, name)
                tracker.record_event(
                    server_id,
                    "player.leave",
                    meta=_build_player_event_meta(tracker, server_id, name, xuid=xuid, edition="bedrock"),
                )
            continue

        # 2. Java 版（Vanilla / Paper / Spigot / Purpur / Folia / Youer / Forge / Fabric / NeoForge）・プロキシ・チャット分離
        has_hdr, body = _extract_java_body(clean_line)
        if _CHAT_BODY_RE.match(body):
            tracker.record_event(server_id, "log.chat")
            continue

        if has_hdr and body:
            m_juuid = _JAVA_UUID_BODY_RE.match(body)
            if m_juuid:
                name = m_juuid.group("name").strip()
                norm_uuid, derived_xuid = _normalize_uuid(m_juuid.group("uuid"))
                if name and norm_uuid:
                    ed = "bedrock" if derived_xuid else "java"
                    tracker.record_player_identity(server_id, name, xuid=derived_xuid, uuid=norm_uuid, edition=ed)
                continue

            m_jjoin = _JAVA_JOIN_BODY_RE.match(body)
            if m_jjoin:
                name = m_jjoin.group("name").strip()
                ident = tracker.get_player_identity(server_id, name)
                eff_ed = ident.get("edition") or ("bedrock" if name.startswith(".") else "java")
                tracker.record_player_identity(server_id, name, edition=eff_ed)
                tracker.record_player_join(server_id, name)
                tracker.record_event(
                    server_id,
                    "player.join",
                    meta=_build_player_event_meta(tracker, server_id, name, edition=eff_ed),
                )
                continue

            m_jleave = _JAVA_LEAVE_BODY_RE.match(body)
            if m_jleave:
                name = m_jleave.group("name").strip()
                ident = tracker.get_player_identity(server_id, name)
                eff_ed = ident.get("edition") or ("bedrock" if name.startswith(".") else "java")
                tracker.record_player_identity(server_id, name, edition=eff_ed)
                tracker.record_player_leave(server_id, name)
                tracker.record_event(
                    server_id,
                    "player.leave",
                    meta=_build_player_event_meta(tracker, server_id, name, edition=eff_ed),
                )
                continue

            # 2b. 主要プロキシ（Velocity / BungeeCord / Geyser Standalone / WaterdogPE）接続・切断イベント
            m_vel = _VELOCITY_CONN_RE.match(body)
            if m_vel:
                act = "join" if m_vel.group("act").lower() == "connected" else "leave"
                _emit_proxy_player_event(tracker, server_id, m_vel.group("name"), act, now_mono)
                continue

            m_bc_in = _BUNGEECORD_CONNECT_RE.match(body)
            if m_bc_in:
                p_name = m_bc_in.group("name1") or m_bc_in.group("name2") or ""
                _emit_proxy_player_event(tracker, server_id, p_name, "join", now_mono)
                continue

            m_bc_out = _BUNGEECORD_DISCONNECT_RE.match(body)
            if m_bc_out:
                p_name = m_bc_out.group("name1") or m_bc_out.group("name2") or ""
                _emit_proxy_player_event(tracker, server_id, p_name, "leave", now_mono)
                continue

            m_gey_in = _GEYSER_CONNECT_RE.match(body)
            if m_gey_in:
                p_name = m_gey_in.group("bname") or m_gey_in.group("name") or ""
                _emit_proxy_player_event(tracker, server_id, p_name, "join", now_mono, edition="bedrock")
                continue

            m_gey_out = _GEYSER_DISCONNECT_RE.match(body)
            if m_gey_out:
                _emit_proxy_player_event(
                    tracker, server_id, m_gey_out.group("name"), "leave", now_mono, edition="bedrock"
                )
                continue

            m_wd = _WATERDOG_HANDLER_RE.match(body)
            if m_wd:
                p_name = m_wd.group("name1") or m_wd.group("name2") or ""
                act = "join" if m_wd.group("act").lower() == "connected" else "leave"
                _emit_proxy_player_event(tracker, server_id, p_name, act, now_mono, edition="bedrock")
                continue

            m_wdp = _WATERDOG_PLAYER_RE.match(body)
            if m_wdp:
                act = "join" if m_wdp.group("act").lower() == "connected" else "leave"
                _emit_proxy_player_event(
                    tracker,
                    server_id,
                    m_wdp.group("name"),
                    act,
                    now_mono,
                    xuid=m_wdp.group("xuid"),
                    edition="bedrock",
                )
                continue

        # 3. その他汎用ログイベント（非チャット行のみ・詳細および対象プレイヤー抽出付き）
        event_body = body if has_hdr else clean_line
        snippet = event_body[:300]
        for category, kind, rx in _PATTERNS:
            try:
                if rx.search(clean_line):
                    ev_meta: dict[str, Any] = {"detail": snippet}
                    if category == "player":
                        p_name = _extract_event_player_name(kind, event_body)
                        if p_name:
                            ev_meta = _build_player_event_meta(
                                tracker,
                                server_id,
                                p_name,
                                extra={"detail": snippet},
                            )
                    tracker.record_event(server_id, f"{category}.{kind}", meta=ev_meta)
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
    for key in [k for k in _RECENT_PROXY_EVENTS if k[0] == server_id]:
        _RECENT_PROXY_EVENTS.pop(key, None)
