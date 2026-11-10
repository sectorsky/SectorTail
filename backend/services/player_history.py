"""
EN: Player history and offline/online inventory and gameplay statistics resolution service.
JA: オンライン/オフラインプレイヤー履歴、所持品・エンダーチェスト、および統計データを集計するサービス。
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from core.logging import get_logger
from services.nbt_parser import parse_playerdata

logger = get_logger(__name__)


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


def _read_stats_json(server_dir: str, uuid_str: str) -> Dict[str, Any]:
    """
    EN: Parse stats/<uuid>.json for gameplay metrics such as playtime, deaths, and mob kills.
    JA: stats/<uuid>.json からプレイ時間、死亡回数、討伐数等の統計メトリクスを抽出する。
    """
    clean_uuid = uuid_str.replace("-", "")
    stats_dir = os.path.join(server_dir, "world", "stats")
    if not os.path.isdir(stats_dir):
        # Fallback to direct stats folder
        stats_dir = os.path.join(server_dir, "stats")

    candidates = [
        os.path.join(stats_dir, f"{uuid_str}.json"),
        os.path.join(stats_dir, f"{clean_uuid}.json"),
    ]
    target_file = next((c for c in candidates if os.path.isfile(c)), None)
    if not target_file:
        return {}

    try:
        with open(target_file, "r", encoding="utf-8", errors="replace") as f:
            raw = json.load(f)
            custom = raw.get("stats", {}).get("minecraft:custom", {})
            # Ticks (20 ticks = 1 second)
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


def list_server_players(server_dir: str, online_names: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """
    EN: List all known players joining the server with online status and statistics.
    JA: サーバーに参加履歴のある全プレイヤーをオンライン状態・統計情報付きで一覧化する。
    """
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

        # EN: Inspect playerdata file modification time for last seen timestamp.
        # JA: playerdata ファイルの最終更新時刻から最終ログイン日時を推定。
        pdata_path = os.path.join(server_dir, "world", "playerdata", f"{uuid_str}.dat")
        if not os.path.isfile(pdata_path):
            pdata_path = os.path.join(server_dir, "playerdata", f"{uuid_str}.dat")

        last_seen = None
        if os.path.isfile(pdata_path):
            try:
                mtime = os.path.getmtime(pdata_path)
                last_seen = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
            except OSError:
                pass

        results.append({
            "uuid": uuid_str,
            "name": name,
            "is_online": name in online_set,
            "last_seen": last_seen,
            "stats": stats,
            "has_data": os.path.isfile(pdata_path),
        })

    # EN: Include any currently online players who might not yet be in usercache.
    # JA: usercache 未反映だが現在オンラインのプレイヤーが存在する場合に補完追加。
    for on_name in online_set:
        if not any(r["name"] == on_name for r in results):
            results.append({
                "uuid": "",
                "name": on_name,
                "is_online": True,
                "last_seen": datetime.now(timezone.utc).isoformat(),
                "stats": {},
                "has_data": False,
            })

    results.sort(key=lambda x: (not x["is_online"], x["name"].lower()))
    return results


def get_player_detail(server_dir: str, player_identifier: str, online_names: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    EN: Extract detailed inventory, ender chest, and metrics for a specific player by UUID or name.
    JA: UUID またはプレイヤー名から特定プレイヤーのインベントリ、エンダーチェスト、詳細ステータスを抽出する。
    """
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

    # EN: Locate playerdata file.
    # JA: playerdata ファイルの所在を探索。
    candidates = [
        os.path.join(server_dir, "world", "playerdata", f"{uuid_str}.dat"),
        os.path.join(server_dir, "playerdata", f"{uuid_str}.dat"),
    ]
    pdata_file = next((c for c in candidates if os.path.isfile(c)), None)

    playerdata_parsed: Dict[str, Any] = {}
    if pdata_file:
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
        "inventory": playerdata_parsed.get("inventory", {
            "hotbar": [],
            "main": [],
            "armor": {"helmet": None, "chestplate": None, "leggings": None, "boots": None},
            "offhand": None,
            "extended_slots": [],
        }),
        "ender_chest": playerdata_parsed.get("ender_chest", []),
        "stats": stats,
    }
