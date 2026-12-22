# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Bedrock Dedicated Server player history, XUID metadata, and LevelDB detail resolution.
JA: Bedrock Dedicated Server 向けプレイヤー参加履歴、XUID メタデータ、および LevelDB 詳細データ解決サービス。
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from core.logging import get_instance_log_path, get_logger

from services.bedrock_leveldb import load_bedrock_world_players
from services.nbt_parser import categorize_player_inventory, extract_item_summary

logger = get_logger(__name__)

_BEDROCK_LOG_PREFIX = (
    r"^(?:NO\s+LOG\s+FILE!\s*-\s*)?"
    r"(?:\[(?:(?P<ts>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})(?:[:.]\d+)?\s+)?INFO\]\s*)?"
)
_CONNECTED_RE = re.compile(
    _BEDROCK_LOG_PREFIX + r"Player connected:\s*(?P<name>.+?),\s*xuid:\s*(?P<xuid>[^,\s]+)(?:,.*)?\s*$"
)
_SPAWNED_RE = re.compile(
    _BEDROCK_LOG_PREFIX
    + r"Player Spawned:\s*(?P<name>.+?),?\s+xuid:\s*(?P<xuid>[^,\s]+)(?:,\s*pfid:\s*(?P<pfid>[^,\s]+))?(?:,.*)?\s*$"
)
_DISCONNECTED_RE = re.compile(
    _BEDROCK_LOG_PREFIX
    + r"Player disconnected:\s*(?P<name>.+?)(?:,\s*xuid:\s*(?P<xuid>[^,\s]+))?(?:,\s*pfid:\s*(?P<pfid>[^,\s]+))?(?:,.*)?\s*$"
)
_SESSION_START_RE = re.compile(r"^---\s*\[(?P<iso>[^\]]+)\]\s*Server\s+\S+\s+session started")
_SERVER_STOP_RE = re.compile(
    r"^(?:\[(?P<ts>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})(?::\d+)?\s+INFO\]\s*)?"
    r"(?:Server stop requested|Quit correctly)\b"
)

_BEDROCK_DIM_MAP: Dict[int, str] = {
    0: "minecraft:overworld",
    1: "minecraft:the_nether",
    2: "minecraft:the_end",
}

_ARMOR_SLOT_ORDER: tuple[str, ...] = ("helmet", "chestplate", "leggings", "boots")
_DAMAGEABLE_SUFFIXES: tuple[str, ...] = (
    "_sword",
    "_pickaxe",
    "_axe",
    "_shovel",
    "_hoe",
    "_helmet",
    "_chestplate",
    "_leggings",
    "_boots",
    "bow",
    "crossbow",
    "trident",
    "shield",
    "elytra",
    "shears",
    "flint_and_steel",
    "fishing_rod",
    "mace",
    "brush",
    "carrot_on_a_stick",
    "warped_fungus_on_a_stick",
)


def is_bedrock_server(server_dir: str, server_type: Optional[str] = None) -> bool:
    """
    EN: Determine whether a server directory or explicit server_type belongs to Bedrock Edition.
    JA: サーバー種別またはディレクトリ構造から Bedrock Edition サーバーかどうかを判定する。
    """
    if server_type is not None:
        return server_type.strip().lower() == "bedrock"
    srv = Path(server_dir)
    if not srv.is_dir():
        return False
    for marker in ("bedrock_server", "bedrock_server.exe", ".bedrock_version", "allowlist.json", "permissions.json"):
        if (srv / marker).exists():
            return True
    has_worlds = (srv / "worlds").is_dir()
    has_java_usercache = (srv / "usercache.json").is_file()
    return has_worlds and not has_java_usercache


def _parse_local_log_ts(ts_str: Optional[str]) -> Optional[datetime]:
    """
    EN: Parse Bedrock console local timestamp into timezone-aware UTC datetime.
    JA: Bedrock コンソールのローカルタイムスタンプを UTC タイムゾーン付き datetime へ変換する。
    """
    if not ts_str:
        return None
    try:
        naive = datetime.strptime(ts_str.strip(), "%Y-%m-%d %H:%M:%S")
        return naive.astimezone().astimezone(timezone.utc)
    except ValueError:
        return None


def _collect_bedrock_log_lines(
    server_dir: str, server_id: Optional[str] = None, extra_logs: Optional[Sequence[str]] = None
) -> List[str]:
    """
    EN: Gather chronological console log lines from instance logs, local logs, and live buffer tail.
    JA: インスタンスログ、ローカルログ、およびメモリバッファ末尾から重複なく時系列ログ行を収集する。
    """
    log_files: List[Path] = []
    if server_id:
        active = get_instance_log_path(server_id)
        inst_dir = active.parent
        if inst_dir.is_dir():
            rotated = sorted(inst_dir.glob(f"{server_id}_*.log"), key=lambda p: p.stat().st_mtime)
            log_files.extend(rotated)
            if active.is_file():
                log_files.append(active)

    local_logs_dir = Path(server_dir) / "logs"
    if local_logs_dir.is_dir():
        for p in sorted(local_logs_dir.glob("*.log"), key=lambda path: path.stat().st_mtime):
            if p not in log_files:
                log_files.append(p)

    lines: List[str] = []
    for path in log_files:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                for raw_line in fh:
                    stripped = raw_line.rstrip("\r\n")
                    if stripped:
                        lines.append(stripped)
        except OSError:
            continue

    if extra_logs:
        buf = [ln.rstrip("\r\n") for ln in extra_logs if ln and ln.strip()]
        if not lines:
            lines.extend(buf)
        elif buf:
            # EN: Append only buffer lines appearing after the last flushed instance log line.
            # JA: 永続化済みログの最終行より後ろに存在するライブバッファ行のみを追記する。
            tail_anchor = lines[-1]
            tail_idx = -1
            for idx in range(len(buf) - 1, -1, -1):
                if buf[idx] == tail_anchor:
                    tail_idx = idx
                    break
            lines.extend(buf[tail_idx + 1 :] if tail_idx >= 0 else buf)
    return lines


def lookup_recent_bedrock_xuid_from_logs(
    server_dir: str,
    player_name: str,
    server_id: Optional[str] = None,
    extra_logs: Optional[Sequence[str]] = None,
) -> str:
    """
    EN: Reverse-scan recent Bedrock console logs to resolve the latest non-zero numeric XUID for a gamertag.
    JA: 直近の Bedrock コンソールログを末尾から逆走査し、指定ゲーマータグの最新非ゼロ数値 XUID を取得する。
    """
    target_lower = (player_name or "").strip().lower()
    if not target_lower or (not server_dir and not server_id and not extra_logs):
        return ""
    lines = _collect_bedrock_log_lines(server_dir, server_id=server_id, extra_logs=extra_logs)
    for line in reversed(lines):
        for rx in (_CONNECTED_RE, _SPAWNED_RE, _DISCONNECTED_RE):
            m = rx.match(line)
            if not m:
                continue
            cand_name = (m.group("name") or "").strip().lower()
            if cand_name != target_lower:
                continue
            cand_xuid = str(m.group("xuid") or "").strip()
            if cand_xuid and cand_xuid != "0" and cand_xuid.isdigit():
                return cand_xuid
    return ""


def _read_bedrock_json_xuid_map(server_dir: str) -> Dict[str, str]:
    """
    EN: Build lowercase gamertag to XUID lookup table from Bedrock allowlist.json and permissions.json.
    JA: Bedrock の allowlist.json および permissions.json からゲーマータグと XUID の対応表を構築する。
    """
    mapping: Dict[str, str] = {}
    srv = Path(server_dir)
    for fname in ("allowlist.json", "whitelist.json", "permissions.json"):
        fpath = srv / fname
        if not fpath.is_file():
            continue
        try:
            payload = json.loads(fpath.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(payload, list):
            continue
        for entry in payload:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name") or "").strip()
            xuid = str(entry.get("xuid") or "").strip()
            if name and xuid and xuid != "0":
                mapping[name.lower()] = xuid
    return mapping


def _xuid_to_floodgate_uuid(xuid: str) -> Optional[str]:
    """
    EN: Compute Floodgate-style hyphenated UUID representation from numeric XUID when valid.
    JA: 有効な数値 XUID からハイフン区切りの Floodgate 互換 UUID 表現を算出する。
    """
    if not xuid or not xuid.isdigit():
        return None
    try:
        hex16 = f"{int(xuid):016x}"
        return f"00000000-0000-0000-{hex16[:4]}-{hex16[4:]}"
    except ValueError:
        return None


def _parse_log_player_records(
    server_dir: str,
    online_names: Sequence[str],
    server_id: Optional[str] = None,
    extra_logs: Optional[Sequence[str]] = None,
) -> List[Dict[str, Any]]:
    """
    EN: Reconstruct Bedrock player join history, XUIDs, last-seen timestamps, and playtime from logs.
    JA: コンソールログから Bedrock プレイヤーの参加履歴、XUID、最終接続日時、およびプレイ時間を再構築する。
    """
    lines = _collect_bedrock_log_lines(server_dir, server_id=server_id, extra_logs=extra_logs)
    xuid_hints = _read_bedrock_json_xuid_map(server_dir)

    records_by_key: Dict[str, Dict[str, Any]] = {}
    name_to_key: Dict[str, str] = {}
    xuid_to_key: Dict[str, str] = {}

    def _get_or_create(name: str, xuid: str = "") -> Dict[str, Any]:
        clean_name = name.strip()
        clean_xuid = xuid.strip()
        if clean_xuid in ("", "0"):
            clean_xuid = xuid_hints.get(clean_name.lower(), "")

        key: Optional[str] = None
        if clean_xuid and clean_xuid in xuid_to_key:
            key = xuid_to_key[clean_xuid]
        elif clean_name.lower() in name_to_key:
            key = name_to_key[clean_name.lower()]
            # EN: Upgrade name-only key to canonical XUID mapping once XUID is learned.
            # JA: XUID が判明した時点で名前キーを正規の XUID 対応へ統合する。
            if clean_xuid:
                xuid_to_key[clean_xuid] = key

        if key is None:
            key = f"xuid:{clean_xuid}" if clean_xuid else f"name:{clean_name.lower()}"
            records_by_key[key] = {
                "name": clean_name,
                "xuid": clean_xuid,
                "pfid": "",
                "last_seen_dt": None,
                "active_connect_dt": None,
                "accumulated_seconds": 0.0,
            }
            if clean_xuid:
                xuid_to_key[clean_xuid] = key
            if clean_name:
                name_to_key[clean_name.lower()] = key

        rec = records_by_key[key]
        if clean_name:
            rec["name"] = clean_name
            name_to_key[clean_name.lower()] = key
        if clean_xuid and not rec["xuid"]:
            rec["xuid"] = clean_xuid
            xuid_to_key[clean_xuid] = key
        return rec

    for line in lines:
        if _SESSION_START_RE.match(line):
            for rec in records_by_key.values():
                rec["active_connect_dt"] = None
            continue

        m_stop = _SERVER_STOP_RE.match(line)
        if m_stop:
            stop_dt = _parse_local_log_ts(m_stop.group("ts"))
            for rec in records_by_key.values():
                start_dt = rec.get("active_connect_dt")
                if start_dt is not None and stop_dt is not None and stop_dt >= start_dt:
                    rec["accumulated_seconds"] += (stop_dt - start_dt).total_seconds()
                    rec["last_seen_dt"] = stop_dt
                rec["active_connect_dt"] = None
            continue

        m_conn = _CONNECTED_RE.match(line)
        if m_conn:
            dt = _parse_local_log_ts(m_conn.group("ts"))
            rec = _get_or_create(m_conn.group("name"), m_conn.group("xuid"))
            if dt is not None:
                if rec["active_connect_dt"] is None:
                    rec["active_connect_dt"] = dt
                if rec["last_seen_dt"] is None or dt >= rec["last_seen_dt"]:
                    rec["last_seen_dt"] = dt
            continue

        m_spawn = _SPAWNED_RE.match(line)
        if m_spawn:
            dt = _parse_local_log_ts(m_spawn.group("ts"))
            rec = _get_or_create(m_spawn.group("name"), m_spawn.group("xuid"))
            if m_spawn.group("pfid"):
                rec["pfid"] = m_spawn.group("pfid").strip()
            if dt is not None:
                if rec["active_connect_dt"] is None:
                    rec["active_connect_dt"] = dt
                if rec["last_seen_dt"] is None or dt >= rec["last_seen_dt"]:
                    rec["last_seen_dt"] = dt
            continue

        m_disc = _DISCONNECTED_RE.match(line)
        if m_disc:
            dt = _parse_local_log_ts(m_disc.group("ts"))
            rec = _get_or_create(m_disc.group("name"), m_disc.group("xuid") or "")
            if m_disc.group("pfid"):
                rec["pfid"] = m_disc.group("pfid").strip()
            if dt is not None:
                start_dt = rec.get("active_connect_dt")
                if start_dt is not None and dt >= start_dt:
                    rec["accumulated_seconds"] += (dt - start_dt).total_seconds()
                rec["active_connect_dt"] = None
                if rec["last_seen_dt"] is None or dt >= rec["last_seen_dt"]:
                    rec["last_seen_dt"] = dt

    online_lower = {n.strip().lower() for n in online_names if n and n.strip()}
    for on_name in online_names:
        clean = on_name.strip()
        if clean:
            _get_or_create(clean)

    now_utc = datetime.now(timezone.utc)
    result: List[Dict[str, Any]] = []
    for rec in records_by_key.values():
        is_online = rec["name"].lower() in online_lower
        total_sec = float(rec["accumulated_seconds"])
        if is_online and rec["active_connect_dt"] is not None:
            total_sec += max(0.0, (now_utc - rec["active_connect_dt"]).total_seconds())
            rec["last_seen_dt"] = now_utc
        elif is_online and rec["last_seen_dt"] is None:
            rec["last_seen_dt"] = now_utc

        last_dt: Optional[datetime] = rec["last_seen_dt"]
        result.append(
            {
                "name": rec["name"],
                "xuid": rec["xuid"],
                "pfid": rec["pfid"],
                "is_online": is_online,
                "last_seen": last_dt.isoformat() if last_dt else None,
                "play_time_minutes": int(round(total_sec / 60.0)),
            }
        )
    return result


def _attr_value(nbt_data: Dict[str, Any], attr_name: str, default: float) -> float:
    attrs = nbt_data.get("Attributes")
    if isinstance(attrs, list):
        for entry in attrs:
            if isinstance(entry, dict) and entry.get("Name") == attr_name:
                val = entry.get("Current", entry.get("Base", default))
                try:
                    return float(val)
                except (TypeError, ValueError):
                    return default
    return default


def _is_damageable_item(item_id: str) -> bool:
    clean = item_id.lower()
    return any(clean.endswith(suffix) for suffix in _DAMAGEABLE_SUFFIXES)


def _normalize_bedrock_item_dict(raw_item: Any, force_slot: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """
    EN: Filter empty Bedrock slot entries and normalize root Damage metadata prior to NBT summary extraction.
    JA: Bedrock の空スロット定義を除外し、要約抽出前にルート Damage メタデータを正規化する。
    """
    if not isinstance(raw_item, dict):
        return None
    raw_name = str(raw_item.get("Name") or raw_item.get("id") or "").strip()
    try:
        count = int(raw_item.get("Count") if "Count" in raw_item else raw_item.get("count", 0))
    except (TypeError, ValueError):
        count = 0
    if not raw_name or raw_name == "minecraft:air" or count <= 0:
        return None

    item = dict(raw_item)
    if force_slot is not None:
        item["Slot"] = force_slot
    tag = item.get("tag")
    has_tag_damage = isinstance(tag, dict) and "Damage" in tag
    if not has_tag_damage and "Damage" in item:
        try:
            dmg_val = int(item["Damage"])
        except (TypeError, ValueError):
            dmg_val = 0
        if dmg_val <= 0 or not _is_damageable_item(raw_name):
            item.pop("Damage", None)
    return item


def _sanitize_bedrock_item(raw_item: Any, force_slot: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """
    EN: Filter empty Bedrock slot entries and extract canonical ItemSummary metadata.
    JA: Bedrock の空スロット定義を除外し、標準のアイテム要約メタデータを抽出する。
    """
    item = _normalize_bedrock_item_dict(raw_item, force_slot=force_slot)
    if item is None:
        return None
    return extract_item_summary(item)


def _bedrock_nbt_to_detail(
    nbt_data: Dict[str, Any],
    name: str,
    uuid_str: str,
    is_online: bool,
    stats: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    EN: Convert decoded Bedrock Little-Endian player NBT compound into canonical PlayerDetailOut payload.
    JA: デコード済みの Bedrock プレイヤー NBT コンパウンドを標準の PlayerDetailOut ペイロード形式へ変換する。
    """
    health = _attr_value(nbt_data, "minecraft:health", 20.0)
    food_level = int(round(_attr_value(nbt_data, "minecraft:player.hunger", 20.0)))
    xp_level = int(nbt_data.get("PlayerLevel", round(_attr_value(nbt_data, "minecraft:player.level", 0.0))))
    xp_progress = float(nbt_data.get("PlayerLevelProgress", _attr_value(nbt_data, "minecraft:player.experience", 0.0)))
    dim_id = int(nbt_data.get("DimensionId", 0)) if nbt_data.get("DimensionId") is not None else 0
    dim = _BEDROCK_DIM_MAP.get(dim_id, "minecraft:overworld")

    raw_pos = nbt_data.get("Pos")
    pos = (
        [float(raw_pos[0]), float(raw_pos[1]), float(raw_pos[2])]
        if isinstance(raw_pos, list) and len(raw_pos) >= 3
        else [0.0, 64.0, 0.0]
    )

    main_items_raw: List[Dict[str, Any]] = []
    for idx, entry in enumerate(nbt_data.get("Inventory") or []):
        slot_raw = entry.get("Slot", idx) if isinstance(entry, dict) else idx
        cleaned = _normalize_bedrock_item_dict(entry, force_slot=int(slot_raw))
        if cleaned is not None:
            main_items_raw.append(cleaned)

    inv_cat = categorize_player_inventory(main_items_raw)

    armor_list = nbt_data.get("Armor")
    if isinstance(armor_list, list):
        for idx, slot_key in enumerate(_ARMOR_SLOT_ORDER):
            if idx < len(armor_list):
                parsed = _sanitize_bedrock_item(armor_list[idx], force_slot=103 - idx)
                if parsed:
                    inv_cat["armor"][slot_key] = parsed

    offhand_list = nbt_data.get("Offhand")
    if isinstance(offhand_list, list) and offhand_list:
        parsed_offhand = _sanitize_bedrock_item(offhand_list[0], force_slot=-106)
        if parsed_offhand:
            inv_cat["offhand"] = parsed_offhand

    ender_chest: List[Dict[str, Any]] = []
    for idx, entry in enumerate(nbt_data.get("EnderChestInventory") or []):
        slot_raw = entry.get("Slot", idx) if isinstance(entry, dict) else idx
        parsed_ender = _sanitize_bedrock_item(entry, force_slot=int(slot_raw))
        if parsed_ender:
            ender_chest.append(parsed_ender)
    ender_chest.sort(key=lambda x: x["slot"])

    return {
        "uuid": uuid_str,
        "name": name,
        "is_online": is_online,
        "health": health,
        "food_level": food_level,
        "xp_level": xp_level,
        "xp_progress": xp_progress,
        "score": int(nbt_data.get("Score", 0) or 0),
        "dimension": dim,
        "pos": pos,
        "inventory": inv_cat,
        "ender_chest": ender_chest,
        "stats": stats or {"play_time_minutes": 0},
    }


def _resolve_leveldb_nbt_for_player(
    player_rec: Dict[str, Any],
    total_players: int,
    world_data: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """
    EN: Resolve Bedrock LevelDB NBT document for a player via direct pointer match or unambiguous solo match.
    JA: ポインタ参照または単一プレイヤー環境の一意対応により Bedrock LevelDB の NBT データを取得する。
    """
    server_players: Dict[str, Dict[str, Any]] = world_data.get("server_players") or {}
    pointer_map: Dict[str, str] = world_data.get("pointer_map") or {}
    if not server_players:
        return None

    for candidate in (player_rec.get("xuid", ""), player_rec.get("name", "")):
        if candidate and candidate in pointer_map:
            ref = pointer_map[candidate]
            if ref in server_players:
                return server_players[ref]
        fg = _xuid_to_floodgate_uuid(candidate)
        if fg and fg in pointer_map:
            ref = pointer_map[fg]
            if ref in server_players:
                return server_players[ref]

    # EN: Solo-player world DBs contain exactly one server record even though console logs omit MsaId.
    # JA: 単独プレイヤーのワールド DB はログに MsaId が出力されなくても単一のサーバー側データと一意に一致する。
    if len(server_players) == 1 and total_players <= 1:
        return next(iter(server_players.values()))
    return None


def list_bedrock_players(
    server_dir: str,
    online_names: Optional[List[str]] = None,
    server_id: Optional[str] = None,
    extra_logs: Optional[Sequence[str]] = None,
) -> List[Dict[str, Any]]:
    """
    EN: List Bedrock Dedicated Server players combining console logs, online state, and LevelDB existence.
    JA: コンソールログ、オンライン状態、および LevelDB 存在確認を統合して Bedrock サーバーのプレイヤー一覧を返す。
    """
    online_list = online_names or []
    records = _parse_log_player_records(server_dir, online_list, server_id=server_id, extra_logs=extra_logs)
    world_data = load_bedrock_world_players(server_dir)
    total_players = len(records)

    summaries: List[Dict[str, Any]] = []
    for rec in records:
        matched_nbt = _resolve_leveldb_nbt_for_player(rec, total_players, world_data)
        summaries.append(
            {
                "uuid": rec["xuid"] or "",
                "name": rec["name"],
                "is_online": rec["is_online"],
                "last_seen": rec["last_seen"],
                "stats": {"play_time_minutes": rec["play_time_minutes"]},
                "has_data": matched_nbt is not None,
            }
        )

    summaries.sort(key=lambda x: (not x["is_online"], x.get("last_seen") or "", x["name"].lower()), reverse=False)
    summaries.sort(key=lambda x: (x["is_online"], x.get("last_seen") or ""), reverse=True)
    return summaries


def get_bedrock_player_detail(
    server_dir: str,
    player_identifier: str,
    online_names: Optional[List[str]] = None,
    server_id: Optional[str] = None,
    extra_logs: Optional[Sequence[str]] = None,
) -> Optional[Dict[str, Any]]:
    """
    EN: Resolve complete Bedrock player vitals, inventory, ender chest, and session stats by name, XUID, or UUID.
    JA: 名前・XUID・UUID のいずれかから Bedrock プレイヤーの詳細バイタル・所持品・エンダーチェスト・統計を取得する。
    """
    ident = (player_identifier or "").strip()
    if not ident:
        return None
    ident_lower = ident.lower()

    online_list = online_names or []
    records = _parse_log_player_records(server_dir, online_list, server_id=server_id, extra_logs=extra_logs)
    world_data = load_bedrock_world_players(server_dir)

    matched_rec: Optional[Dict[str, Any]] = None
    for rec in records:
        fg_uuid = _xuid_to_floodgate_uuid(rec.get("xuid", "")) or ""
        if (
            rec["name"].lower() == ident_lower
            or (rec.get("xuid") and rec["xuid"] == ident)
            or (fg_uuid and fg_uuid.lower() == ident_lower)
        ):
            matched_rec = rec
            break

    if matched_rec is not None:
        stats = {"play_time_minutes": matched_rec["play_time_minutes"]}
        nbt_data = _resolve_leveldb_nbt_for_player(matched_rec, len(records), world_data)
        uuid_out = matched_rec["xuid"] or ident
        if nbt_data is not None:
            return _bedrock_nbt_to_detail(
                nbt_data,
                name=matched_rec["name"],
                uuid_str=uuid_out,
                is_online=matched_rec["is_online"],
                stats=stats,
            )
        return {
            "uuid": uuid_out,
            "name": matched_rec["name"],
            "is_online": matched_rec["is_online"],
            "health": 20.0,
            "food_level": 20,
            "xp_level": 0,
            "xp_progress": 0.0,
            "score": 0,
            "dimension": "minecraft:overworld",
            "pos": [0.0, 64.0, 0.0],
            "inventory": {
                "hotbar": [],
                "main": [],
                "armor": {"helmet": None, "chestplate": None, "leggings": None, "boots": None},
                "offhand": None,
                "extended_slots": [],
            },
            "ender_chest": [],
            "stats": stats,
        }

    # EN: Fallback lookup when caller passes a raw LevelDB key/MsaId directly before log discovery.
    # JA: ログ記録前の直接 LevelDB キーまたは MsaId 指定に対するフォールバック解決。
    pointer_map: Dict[str, str] = world_data.get("pointer_map") or {}
    server_players: Dict[str, Dict[str, Any]] = world_data.get("server_players") or {}
    server_ref = pointer_map.get(ident) or pointer_map.get(ident_lower) or ident
    if server_ref in server_players:
        return _bedrock_nbt_to_detail(
            server_players[server_ref],
            name=ident,
            uuid_str=ident,
            is_online=False,
            stats={"play_time_minutes": 0},
        )
    return None
