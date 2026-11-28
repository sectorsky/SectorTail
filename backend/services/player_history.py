# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Player history and offline/online inventory and gameplay statistics resolution service.
JA: オンライン/オフラインプレイヤー履歴、所持品・エンダーチェスト、および統計データを集計するサービス。
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.logging import get_logger

from services import bedrock_players
from services.nbt_parser import parse_nbt_bytes, parse_playerdata
from services.path_safety import UnsafePathError, resolve_within

logger = get_logger(__name__)

_UUID_TOKEN_RE = re.compile(r"^[0-9a-fA-F-]{1,64}$")


def _safe_level_segment(raw_val: str) -> str:
    cleaned = (raw_val or "").replace("\\", "/").strip()
    if not cleaned or cleaned in (".", "..") or "/" in cleaned or ".." in cleaned or "\x00" in cleaned:
        return "world"
    return cleaned


def _get_level_name(server_dir: str) -> str:
    """
    EN: Read level-name property from server.properties, defaulting to 'world'.
    JA: server.properties から level-name 設定値を読み取り、未設定時は 'world' を返す。
    """
    props_path = os.path.join(server_dir, "server.properties")
    if os.path.isfile(props_path):
        try:
            with open(props_path, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if line.startswith("level-name="):
                        val = line.split("=", 1)[1].strip()
                        if val:
                            return _safe_level_segment(val)
        except Exception:  # noqa: BLE001
            pass
    return "world"


def _read_usercache(server_dir: str) -> List[Dict[str, Any]]:
    """
    EN: Read usercache.json mapping player names to UUIDs safely.
    JA: プレイヤー名と UUID を対応付ける usercache.json を安全に読み取る。
    """
    cache_path = os.path.join(server_dir, "usercache.json")
    if not os.path.isfile(cache_path):
        return []
    try:
        with open(cache_path, "r", encoding="utf-8", errors="replace") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to read usercache.json at %s: %s", server_dir, exc)
        return []


def _find_playerdata_file(server_dir: str, uuid_str: str) -> Optional[str]:
    """
    EN: Locate playerdata .dat file across legacy and Paper 26.x directory layouts.
    JA: レガシーおよび Paper 26.x 等のディレクトリ構造を網羅して playerdata .dat を探索する。
    """
    if not uuid_str or not _UUID_TOKEN_RE.match(uuid_str):
        return None
    level_name = _get_level_name(server_dir)
    clean_uuid = uuid_str.replace("-", "")
    rel_candidates = [
        # Paper 26.x+ layout (<world>/players/data/<uuid>.dat)
        f"{level_name}/players/data/{uuid_str}.dat",
        f"world/players/data/{uuid_str}.dat",
        f"{level_name}/players/data/{clean_uuid}.dat",
        f"world/players/data/{clean_uuid}.dat",
        # Legacy Minecraft layout (<world>/playerdata/<uuid>.dat)
        f"{level_name}/playerdata/{uuid_str}.dat",
        f"world/playerdata/{uuid_str}.dat",
        f"{level_name}/playerdata/{clean_uuid}.dat",
        f"world/playerdata/{clean_uuid}.dat",
        # Root fallbacks
        f"playerdata/{uuid_str}.dat",
        f"players/data/{uuid_str}.dat",
    ]
    for rel in rel_candidates:
        try:
            cand = str(resolve_within(server_dir, rel))
        except UnsafePathError:
            continue
        if os.path.isfile(cand):
            return cand
    return None


def _list_all_playerdata_files(server_dir: str) -> List[Tuple[str, str]]:
    """
    EN: Enumerate all existing playerdata .dat files, returning (uuid_str, path) pairs.
    JA: 存在する全ての playerdata .dat ファイルを走査し、(UUID, パス) のペア一覧を返す。
    """
    level_name = _get_level_name(server_dir)
    search_rels = [
        f"{level_name}/players/data",
        "world/players/data",
        f"{level_name}/playerdata",
        "world/playerdata",
        "playerdata",
        "players/data",
    ]
    found: Dict[str, str] = {}
    for rel_dir in search_rels:
        try:
            dir_path = resolve_within(server_dir, rel_dir)
        except UnsafePathError:
            continue
        if not dir_path.is_dir():
            continue
        try:
            for fname in os.listdir(dir_path):
                if not fname.endswith(".dat"):
                    continue
                uuid_part = fname[:-4]
                if not uuid_part or uuid_part in found:
                    continue
                try:
                    file_path = resolve_within(dir_path, fname)
                except UnsafePathError:
                    continue
                if file_path.is_file():
                    found[uuid_part] = str(file_path)
        except OSError:
            pass
    return list(found.items())


def _extract_name_from_pdata(pdata_path: str) -> Optional[str]:
    """
    EN: Extract player last known name from Bukkit metadata in playerdata NBT.
    JA: playerdata NBT 内の Bukkit メタデータから最終記録プレイヤー名を取得する。
    """
    try:
        with open(pdata_path, "rb") as f:
            nbt = parse_nbt_bytes(f.read())
            bukkit = nbt.get("bukkit", {})
            if isinstance(bukkit, dict):
                name = bukkit.get("lastKnownName")
                if name:
                    return str(name)
    except Exception:  # noqa: BLE001
        pass
    return None


def _read_stats_json(server_dir: str, uuid_str: str) -> Dict[str, Any]:
    """
    EN: Parse stats/<uuid>.json across Paper 26.x and legacy layouts for gameplay metrics.
    JA: Paper 26.x およびレガシー構造から stats/<uuid>.json を探索し、統計メトリクスを抽出する。
    """
    if not uuid_str or not _UUID_TOKEN_RE.match(uuid_str):
        return {}
    level_name = _get_level_name(server_dir)
    clean_uuid = uuid_str.replace("-", "")
    rel_candidates = [
        f"{level_name}/players/stats/{uuid_str}.json",
        f"world/players/stats/{uuid_str}.json",
        f"{level_name}/players/stats/{clean_uuid}.json",
        f"world/players/stats/{clean_uuid}.json",
        f"{level_name}/stats/{uuid_str}.json",
        f"world/stats/{uuid_str}.json",
        f"{level_name}/stats/{clean_uuid}.json",
        f"world/stats/{clean_uuid}.json",
        f"stats/{uuid_str}.json",
        f"players/stats/{uuid_str}.json",
    ]
    target_file: Optional[str] = None
    for rel in rel_candidates:
        try:
            cand = str(resolve_within(server_dir, rel))
        except UnsafePathError:
            continue
        if os.path.isfile(cand):
            target_file = cand
            break
    if not target_file:
        return {}

    try:
        with open(target_file, "r", encoding="utf-8", errors="replace") as f:
            raw = json.load(f)
            custom = raw.get("stats", {}).get("minecraft:custom", {})
            # Ticks (20 ticks = 1 second, 1200 ticks = 1 minute)
            play_ticks = custom.get("minecraft:play_one_minute", custom.get("minecraft:play_time", 0))
            return {
                "play_time_minutes": int(play_ticks // 1200),
                "deaths": int(custom.get("minecraft:deaths", 0)),
                "mob_kills": int(custom.get("minecraft:mob_kills", 0)),
                "player_kills": int(custom.get("minecraft:player_kills", 0)),
                "damage_dealt": int(custom.get("minecraft:damage_dealt", 0)),
                "damage_taken": int(custom.get("minecraft:damage_taken", 0)),
            }
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to read stats json for %s: %s", uuid_str, exc)
        return {}


def list_server_players(
    server_dir: str,
    online_names: Optional[List[str]] = None,
    server_id: Optional[str] = None,
    server_type: Optional[str] = None,
    extra_logs: Optional[Sequence[str]] = None,
) -> List[Dict[str, Any]]:
    """
    EN: List all known players joining the server with online status and statistics.
    JA: サーバーに参加履歴のある全プレイヤーをオンライン状態・統計情報付きで一覧化する。
    """
    if bedrock_players.is_bedrock_server(server_dir, server_type):
        return bedrock_players.list_bedrock_players(
            server_dir,
            online_names=online_names,
            server_id=server_id,
            extra_logs=extra_logs,
        )

    online_set = set(online_names or [])
    cached_players = _read_usercache(server_dir)

    results: List[Dict[str, Any]] = []
    seen_uuids = set()

    for entry in cached_players:
        if not isinstance(entry, dict):
            continue
        uuid_str = entry.get("uuid", "")
        name = entry.get("name", "")
        if not uuid_str or not name:
            continue
        seen_uuids.add(uuid_str)

        stats = _read_stats_json(server_dir, uuid_str)
        pdata_path = _find_playerdata_file(server_dir, uuid_str)

        last_seen = None
        if pdata_path and os.path.isfile(pdata_path):
            try:
                mtime = os.path.getmtime(pdata_path)
                last_seen = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
            except OSError:
                pass

        results.append(
            {
                "uuid": uuid_str,
                "name": name,
                "is_online": name in online_set,
                "last_seen": last_seen,
                "stats": stats,
                "has_data": bool(pdata_path and os.path.isfile(pdata_path)),
            }
        )

    # EN: Scan disk for any playerdata .dat files not present in usercache.json.
    # JA: usercache.json に存在しない disk 上の playerdata .dat ファイルを走査して追加。
    for file_uuid, pdata_path in _list_all_playerdata_files(server_dir):
        if file_uuid in seen_uuids:
            continue
        seen_uuids.add(file_uuid)

        inferred_name = _extract_name_from_pdata(pdata_path) or file_uuid
        stats = _read_stats_json(server_dir, file_uuid)

        last_seen = None
        try:
            mtime = os.path.getmtime(pdata_path)
            last_seen = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
        except OSError:
            pass

        results.append(
            {
                "uuid": file_uuid,
                "name": inferred_name,
                "is_online": inferred_name in online_set,
                "last_seen": last_seen,
                "stats": stats,
                "has_data": True,
            }
        )

    # EN: Include any currently online players who might not yet have disk data.
    # JA: まだディスクデータが保存されていない現在オンラインのプレイヤーを補完追加。
    for on_name in online_set:
        if not any(r["name"] == on_name for r in results):
            results.append(
                {
                    "uuid": "",
                    "name": on_name,
                    "is_online": True,
                    "last_seen": datetime.now(timezone.utc).isoformat(),
                    "stats": {},
                    "has_data": False,
                }
            )

    results.sort(key=lambda x: (not x["is_online"], x["name"].lower()))
    return results


def get_player_detail(
    server_dir: str,
    player_identifier: str,
    online_names: Optional[List[str]] = None,
    server_id: Optional[str] = None,
    server_type: Optional[str] = None,
    extra_logs: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """
    EN: Extract detailed inventory, ender chest, and metrics for a specific player by UUID or name.
    JA: UUID またはプレイヤー名から特定プレイヤーのインベントリ、エンダーチェスト、詳細ステータスを抽出する。
    """
    if bedrock_players.is_bedrock_server(server_dir, server_type):
        return bedrock_players.get_bedrock_player_detail(
            server_dir,
            player_identifier,
            online_names=online_names,
            server_id=server_id,
            extra_logs=extra_logs,
        )

    uuid_str = player_identifier
    player_name = player_identifier

    # EN: Resolve UUID and username from usercache.
    # JA: usercache を参照して UUID とプレイヤー名を相互解決。
    cached_players = _read_usercache(server_dir)
    for entry in cached_players:
        if entry.get("uuid") == player_identifier:
            player_name = entry.get("name", player_name)
            break
        if entry.get("name", "").lower() == player_identifier.lower():
            uuid_str = entry.get("uuid", uuid_str)
            player_name = entry.get("name", player_name)
            break

    # EN: Locate playerdata file using layout resolver.
    # JA: レイアウト解決関数を用いて playerdata ファイルの所在を探索。
    pdata_file = _find_playerdata_file(server_dir, uuid_str)

    # EN: Fallback: if player_identifier is a username, search .dat files for matching lastKnownName.
    # JA: フォールバック: プレイヤー名指定時に usercache 未登録の場合、.dat の lastKnownName から逆引き。
    if not pdata_file and player_name:
        for file_uuid, candidate_path in _list_all_playerdata_files(server_dir):
            inferred = _extract_name_from_pdata(candidate_path)
            if inferred and inferred.lower() == player_name.lower():
                pdata_file = candidate_path
                uuid_str = file_uuid
                player_name = inferred
                break

    playerdata_parsed: Dict[str, Any] = {}
    if pdata_file and os.path.isfile(pdata_file):
        try:
            with open(pdata_file, "rb") as f:
                playerdata_parsed = parse_playerdata(f.read())
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to parse playerdata for %s: %s", uuid_str, exc)

    stats = _read_stats_json(server_dir, uuid_str)
    online_set = set(online_names or [])

    return {
        "uuid": uuid_str,
        "name": player_name,
        "is_online": player_name in online_set,
        "health": playerdata_parsed.get("health", 20.0),
        "food_level": playerdata_parsed.get("food_level", 20),
        "xp_level": playerdata_parsed.get("xp_level", 0),
        "xp_progress": playerdata_parsed.get("xp_progress", 0.0),
        "score": playerdata_parsed.get("score", 0),
        "dimension": playerdata_parsed.get("dimension", "minecraft:overworld"),
        "pos": playerdata_parsed.get("pos", [0.0, 0.0, 0.0]),
        "inventory": playerdata_parsed.get(
            "inventory",
            {
                "hotbar": [],
                "main": [],
                "armor": {"helmet": None, "chestplate": None, "leggings": None, "boots": None},
                "offhand": None,
                "extended_slots": [],
            },
        ),
        "ender_chest": playerdata_parsed.get("ender_chest", []),
        "stats": stats,
    }
