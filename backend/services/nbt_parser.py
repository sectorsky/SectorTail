"""
EN: Pure Python zero-dependency NBT (Named Binary Tag) decoder for Minecraft level.dat and playerdata.
JA: Minecraft の level.dat および playerdata/*.dat を安全に解析する純粋 Python ゼロ依存 NBT デコーダー。
"""

from __future__ import annotations

import gzip
import io
import json
import struct
from typing import Any, BinaryIO, Dict, List, Optional, Tuple

from core.logging import get_logger

logger = get_logger(__name__)

TAG_END = 0
TAG_BYTE = 1
TAG_SHORT = 2
TAG_INT = 3
TAG_LONG = 4
TAG_FLOAT = 5
TAG_DOUBLE = 6
TAG_BYTE_ARRAY = 7
TAG_STRING = 8
TAG_LIST = 9
TAG_COMPOUND = 10
TAG_INT_ARRAY = 11
TAG_LONG_ARRAY = 12


class NBTDecodeError(Exception):
    """
    EN: Exception raised when NBT stream cannot be decoded.
    JA: NBT ストリームのデコードに失敗した際に発生する例外。
    """


def _read_payload(stream: BinaryIO, tag_type: int) -> Any:
    """
    EN: Read payload corresponding to given NBT tag type from binary stream.
    JA: バイナリストリームから指定された NBT タグ種別に対応するペイロードを読み取る。
    """
    if tag_type == TAG_BYTE:
        data = stream.read(1)
        if len(data) < 1:
            raise NBTDecodeError("Unexpected EOF reading TAG_Byte")
        return struct.unpack(">b", data)[0]
    if tag_type == TAG_SHORT:
        data = stream.read(2)
        if len(data) < 2:
            raise NBTDecodeError("Unexpected EOF reading TAG_Short")
        return struct.unpack(">h", data)[0]
    if tag_type == TAG_INT:
        data = stream.read(4)
        if len(data) < 4:
            raise NBTDecodeError("Unexpected EOF reading TAG_Int")
        return struct.unpack(">i", data)[0]
    if tag_type == TAG_LONG:
        data = stream.read(8)
        if len(data) < 8:
            raise NBTDecodeError("Unexpected EOF reading TAG_Long")
        return struct.unpack(">q", data)[0]
    if tag_type == TAG_FLOAT:
        data = stream.read(4)
        if len(data) < 4:
            raise NBTDecodeError("Unexpected EOF reading TAG_Float")
        return struct.unpack(">f", data)[0]
    if tag_type == TAG_DOUBLE:
        data = stream.read(8)
        if len(data) < 8:
            raise NBTDecodeError("Unexpected EOF reading TAG_Double")
        return struct.unpack(">d", data)[0]
    if tag_type == TAG_BYTE_ARRAY:
        length_bytes = stream.read(4)
        if len(length_bytes) < 4:
            raise NBTDecodeError("Unexpected EOF reading TAG_Byte_Array length")
        length = struct.unpack(">i", length_bytes)[0]
        return list(stream.read(max(0, length)))
    if tag_type == TAG_STRING:
        length_bytes = stream.read(2)
        if len(length_bytes) < 2:
            raise NBTDecodeError("Unexpected EOF reading TAG_String length")
        length = struct.unpack(">H", length_bytes)[0]
        raw_str = stream.read(length)
        return raw_str.decode("utf-8", errors="replace")
    if tag_type == TAG_LIST:
        elem_type_bytes = stream.read(1)
        length_bytes = stream.read(4)
        if len(elem_type_bytes) < 1 or len(length_bytes) < 4:
            raise NBTDecodeError("Unexpected EOF reading TAG_List header")
        elem_type = struct.unpack(">b", elem_type_bytes)[0]
        length = struct.unpack(">i", length_bytes)[0]
        items: List[Any] = []
        for _ in range(max(0, length)):
            items.append(_read_payload(stream, elem_type))
        return items
    if tag_type == TAG_COMPOUND:
        compound: Dict[str, Any] = {}
        while True:
            t_byte = stream.read(1)
            if not t_byte:
                break
            child_type = struct.unpack(">b", t_byte)[0]
            if child_type == TAG_END:
                break
            name_len_bytes = stream.read(2)
            if len(name_len_bytes) < 2:
                break
            name_len = struct.unpack(">H", name_len_bytes)[0]
            name = stream.read(name_len).decode("utf-8", errors="replace")
            compound[name] = _read_payload(stream, child_type)
        return compound
    if tag_type == TAG_INT_ARRAY:
        length_bytes = stream.read(4)
        if len(length_bytes) < 4:
            raise NBTDecodeError("Unexpected EOF reading TAG_Int_Array length")
        length = struct.unpack(">i", length_bytes)[0]
        items_int: List[int] = []
        for _ in range(max(0, length)):
            chunk = stream.read(4)
            if len(chunk) < 4:
                break
            items_int.append(struct.unpack(">i", chunk)[0])
        return items_int
    if tag_type == TAG_LONG_ARRAY:
        length_bytes = stream.read(4)
        if len(length_bytes) < 4:
            raise NBTDecodeError("Unexpected EOF reading TAG_Long_Array length")
        length = struct.unpack(">i", length_bytes)[0]
        items_long: List[int] = []
        for _ in range(max(0, length)):
            chunk = stream.read(8)
            if len(chunk) < 8:
                break
            items_long.append(struct.unpack(">q", chunk)[0])
        return items_long
    return None


def parse_nbt_bytes(raw_data: bytes) -> Dict[str, Any]:
    """
    EN: Parse NBT binary bytes, decompressing gzip if necessary and returning root compound.
    JA: 必要に応じて GZip を展開し、ルート Compound を辞書として返却する。
    """
    if not raw_data:
        return {}
    if raw_data.startswith(b"\x1f\x8b"):
        try:
            raw_data = gzip.decompress(raw_data)
        except Exception as exc:
            raise NBTDecodeError(f"Failed to decompress gzip NBT: {exc}") from exc

    stream = io.BytesIO(raw_data)
    root_type_byte = stream.read(1)
    if not root_type_byte:
        return {}
    root_type = struct.unpack(">b", root_type_byte)[0]
    if root_type == TAG_END:
        return {}
    if root_type != TAG_COMPOUND:
        raise NBTDecodeError(f"Root tag must be TAG_Compound (10), got {root_type}")

    name_len_bytes = stream.read(2)
    if len(name_len_bytes) < 2:
        return {}
    name_len = struct.unpack(">H", name_len_bytes)[0]
    _root_name = stream.read(name_len).decode("utf-8", errors="replace")
    return _read_payload(stream, TAG_COMPOUND) or {}


def extract_item_summary(item_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    EN: Extract readable summary from Minecraft item compound, supporting modded IDs and extra tags.
    JA: MOD 固有のアイテム ID や付随タグを安全に処理しながら、アイテムの要約辞書を抽出する。
    """
    item_id = str(item_dict.get("id", "minecraft:air"))
    # EN: Read item count supporting both lowercase 'count' (modern format) and uppercase 'Count' (legacy format).
    # JA: 新旧フォーマットの双方に対応するため、小文字 'count' および大文字 'Count' の両方から個数を取得する。
    count = int(item_dict.get("count", item_dict.get("Count", 1)))
    slot = int(item_dict.get("Slot", item_dict.get("slot", 0)))

    display_name = ""
    tag = item_dict.get("tag", {})
    if isinstance(tag, dict):
        display = tag.get("display", {})
        if isinstance(display, dict) and "Name" in display:
            display_name = str(display["Name"])

    # EN: Support Minecraft 1.20.5+ data components for custom display names.
    # JA: Minecraft 1.20.5 以降のデータコンポーネント (components) によるカスタム表示名に対応。
    components = item_dict.get("components", {})
    if isinstance(components, dict):
        cname = components.get("minecraft:custom_name")
        if cname:
            if isinstance(cname, str) and cname.startswith("{"):
                try:
                    cname_json = json.loads(cname)
                    display_name = cname_json.get("text", cname)
                except Exception:
                    display_name = cname
            else:
                display_name = str(cname)

    return {
        "slot": slot,
        "id": item_id,
        "count": count,
        "display_name": display_name,
    }


def categorize_player_inventory(items_raw: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    EN: Group inventory slots into hotbar, main inventory, armor, offhand, and dynamic mod slots.
    JA: インベントリスロットをホットバー、メイン、防具、オフハンド、および動的 MOD スロットへ分類する。
    """
    hotbar: List[Dict[str, Any]] = []
    main_inv: List[Dict[str, Any]] = []
    armor: Dict[str, Optional[Dict[str, Any]]] = {
        "helmet": None,
        "chestplate": None,
        "leggings": None,
        "boots": None,
    }
    offhand: Optional[Dict[str, Any]] = None
    extended_slots: List[Dict[str, Any]] = []

    for item in items_raw:
        if not isinstance(item, dict):
            continue
        summary = extract_item_summary(item)
        slot = summary["slot"]

        if 0 <= slot <= 8:
            hotbar.append(summary)
        elif 9 <= slot <= 35:
            main_inv.append(summary)
        elif slot == 103:
            armor["helmet"] = summary
        elif slot == 102:
            armor["chestplate"] = summary
        elif slot == 101:
            armor["leggings"] = summary
        elif slot == 100:
            armor["boots"] = summary
        elif slot in (-106, 150):
            offhand = summary
        else:
            # EN: Slots outside standard vanilla indices (e.g. Curios, Trinkets, backpacks).
            # JA: バニラ標準範囲外のスロット（Curios, Trinkets, バックパック等）。
            extended_slots.append(summary)

    hotbar.sort(key=lambda x: x["slot"])
    main_inv.sort(key=lambda x: x["slot"])
    extended_slots.sort(key=lambda x: x["slot"])

    return {
        "hotbar": hotbar,
        "main": main_inv,
        "armor": armor,
        "offhand": offhand,
        "extended_slots": extended_slots,
    }


def parse_playerdata(raw_bytes: bytes) -> Dict[str, Any]:
    """
    EN: Parse playerdata .dat bytes into player status, inventory, ender chest, and location.
    JA: playerdata .dat バイト列からステータス、インベントリ、エンダーチェスト、座標情報を解析する。
    """
    try:
        root = parse_nbt_bytes(raw_bytes)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to parse playerdata NBT: %s", exc)
        root = {}

    inv_raw = root.get("Inventory", [])
    ender_raw = root.get("EnderItems", [])

    inventory_categorized = categorize_player_inventory(inv_raw if isinstance(inv_raw, list) else [])

    # EN: Integrate Minecraft 1.21.5+ / 26.x equipment compound if standard slots are absent.
    # JA: 標準スロットに防具が存在しない場合、1.21.5+ / 26.x の equipment タグから補完。
    eq = root.get("equipment", {})
    if isinstance(eq, dict):
        if eq.get("head") and not inventory_categorized["armor"]["helmet"]:
            inventory_categorized["armor"]["helmet"] = extract_item_summary(eq["head"])
        if eq.get("chest") and not inventory_categorized["armor"]["chestplate"]:
            inventory_categorized["armor"]["chestplate"] = extract_item_summary(eq["chest"])
        if eq.get("legs") and not inventory_categorized["armor"]["leggings"]:
            inventory_categorized["armor"]["leggings"] = extract_item_summary(eq["legs"])
        if eq.get("feet") and not inventory_categorized["armor"]["boots"]:
            inventory_categorized["armor"]["boots"] = extract_item_summary(eq["feet"])
        if eq.get("offhand") and not inventory_categorized["offhand"]:
            inventory_categorized["offhand"] = extract_item_summary(eq["offhand"])

    ender_chest: List[Dict[str, Any]] = []
    if isinstance(ender_raw, list):
        for item in ender_raw:
            if isinstance(item, dict):
                ender_chest.append(extract_item_summary(item))

    pos = root.get("Pos", [0.0, 0.0, 0.0])
    if not isinstance(pos, list) or len(pos) < 3:
        pos = [0.0, 0.0, 0.0]

    return {
        "health": float(root.get("Health", 20.0)),
        "food_level": int(root.get("foodLevel", 20)),
        "xp_level": int(root.get("XpLevel", 0)),
        "xp_progress": float(root.get("XpP", 0.0)),
        "score": int(root.get("Score", 0)),
        "dimension": str(root.get("Dimension", "minecraft:overworld")),
        "pos": [float(p) for p in pos[:3]],
        "inventory": inventory_categorized,
        "ender_chest": ender_chest,
    }


def parse_level_dat(raw_bytes: bytes) -> Dict[str, Any]:
    """
    EN: Parse level.dat bytes to extract world seed, level name, and game rules.
    JA: level.dat バイト列からワールドシード値、ワールド名称、ゲームルールを抽出する。
    """
    try:
        root = parse_nbt_bytes(raw_bytes)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to parse level.dat NBT: %s", exc)
        return {}

    data = root.get("Data", root)
    if not isinstance(data, dict):
        return {}

    seed = None
    world_gen = data.get("WorldGenSettings", {})
    if isinstance(world_gen, dict) and "seed" in world_gen:
        seed = str(world_gen["seed"])
    elif "RandomSeed" in data:
        seed = str(data["RandomSeed"])

    return {
        "level_name": str(data.get("LevelName", "")),
        "seed": seed,
        "gamemode": int(data.get("GameType", 0)),
        "difficulty": int(data.get("Difficulty", 1)),
        "hardcore": bool(data.get("hardcore", False)),
        "time": int(data.get("Time", 0)),
        "version_name": str(data.get("Version", {}).get("Name", "") if isinstance(data.get("Version"), dict) else ""),
    }
