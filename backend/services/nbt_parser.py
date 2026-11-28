# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pure Python zero-dependency NBT (Named Binary Tag) decoder for Minecraft level.dat and playerdata.
JA: Minecraft の level.dat および playerdata/*.dat を安全に解析する純粋 Python ゼロ依存 NBT デコーダー。
"""

from __future__ import annotations

import gzip
import io
import json
import struct
from typing import Any, BinaryIO, Dict, List, Optional

from core.logging import get_logger

from services.player_files_service import (
    build_item_icon_url,
    compute_item_render_hash,
    format_item_display_name,
    normalize_item_id,
)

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


_DEFAULT_GLINT_ITEMS = {
    "minecraft:enchanted_golden_apple",
    "minecraft:nether_star",
    "minecraft:end_crystal",
    "minecraft:experience_bottle",
}

_BEDROCK_ENCHANT_ID_MAP: Dict[int, str] = {
    0: "minecraft:protection",
    1: "minecraft:fire_protection",
    2: "minecraft:feather_falling",
    3: "minecraft:blast_protection",
    4: "minecraft:projectile_protection",
    5: "minecraft:thorns",
    6: "minecraft:respiration",
    7: "minecraft:depth_strider",
    8: "minecraft:aqua_affinity",
    9: "minecraft:sharpness",
    10: "minecraft:smite",
    11: "minecraft:bane_of_arthropods",
    12: "minecraft:knockback",
    13: "minecraft:fire_aspect",
    14: "minecraft:looting",
    15: "minecraft:efficiency",
    16: "minecraft:silk_touch",
    17: "minecraft:unbreaking",
    18: "minecraft:fortune",
    19: "minecraft:power",
    20: "minecraft:punch",
    21: "minecraft:flame",
    22: "minecraft:infinity",
    23: "minecraft:luck_of_the_sea",
    24: "minecraft:lure",
    25: "minecraft:frost_walker",
    26: "minecraft:mending",
    27: "minecraft:binding_curse",
    28: "minecraft:vanishing_curse",
    29: "minecraft:impaling",
    30: "minecraft:riptide",
    31: "minecraft:loyalty",
    32: "minecraft:channeling",
    33: "minecraft:multishot",
    34: "minecraft:piercing",
    35: "minecraft:quick_charge",
    36: "minecraft:soul_speed",
    37: "minecraft:swift_sneak",
}


def _extract_text_component(val: Any) -> str:
    """
    EN: Parse Minecraft text component into clean human-readable plain text.
    JA: Minecraft のテキストコンポーネント（JSON または平文）を解析してプレーンテキストを抽出する。
    """
    if val is None:
        return ""
    if isinstance(val, (int, float, bool)):
        return str(val)
    if isinstance(val, dict):
        text = str(val.get("text", ""))
        extra = val.get("extra", [])
        if isinstance(extra, list):
            text += "".join(_extract_text_component(x) for x in extra)
        return text
    if isinstance(val, list):
        return "".join(_extract_text_component(x) for x in val)
    if isinstance(val, str):
        cleaned = val.strip()
        if (cleaned.startswith("{") and cleaned.endswith("}")) or (cleaned.startswith("[") and cleaned.endswith("]")):
            try:
                parsed = json.loads(cleaned)
                return _extract_text_component(parsed)
            except Exception:  # noqa: BLE001
                return cleaned
        return cleaned
    return str(val)


def _rgb_to_hex(rgb_val: Any) -> Optional[str]:
    """
    EN: Convert RGB integer or compound dictionary to 6-digit hex color (#RRGGBB).
    JA: RGB 整数またはコンパウンド辞書から 6 桁の 16 進カラーコード (#RRGGBB) を生成する。
    """
    if rgb_val is None:
        return None
    if isinstance(rgb_val, dict):
        rgb_val = rgb_val.get("rgb", rgb_val.get("color"))
    if isinstance(rgb_val, (int, float)):
        int_val = int(rgb_val) & 0xFFFFFF
        return f"#{int_val:06x}"
    if isinstance(rgb_val, str) and rgb_val.startswith("#") and len(rgb_val) == 7:
        return rgb_val.lower()
    return None


def extract_item_summary(item_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    EN: Extract readable summary from Minecraft item compound, supporting modded IDs, data components, and Bedrock.
    JA: MOD 固有ID、1.20.5+ コンポーネント、および統合版 NBT を安全に処理してアイテムメタデータを抽出する。
    """
    raw_id = str(item_dict.get("id") or item_dict.get("Name") or item_dict.get("name") or "minecraft:air")
    item_id = normalize_item_id(raw_id)
    # EN: Read item count supporting both lowercase 'count' (modern format) and uppercase 'Count' (legacy format).
    # JA: 新旧フォーマットの双方に対応するため、小文字 'count' および大文字 'Count' の両方から個数を取得する。
    count = int(item_dict.get("count", item_dict.get("Count", 1)))
    slot = int(item_dict.get("Slot", item_dict.get("slot", 0)))

    custom_name: Optional[str] = None
    display_name = ""
    lore: List[str] = []
    enchantments: List[Dict[str, Any]] = []
    has_glint = False
    glint_override: Optional[bool] = None
    tint_color: Optional[str] = None
    damage: Optional[int] = None
    max_damage: Optional[int] = None
    sub_type_key: Optional[str] = None
    trim: Optional[Dict[str, Any]] = None

    # EN: Root level Damage attribute found in Bedrock or older items.
    # JA: 統合版またはレガシーアイテムに存在するルート階層の Damage 属性。
    if "Damage" in item_dict and isinstance(item_dict["Damage"], (int, float)):
        damage = int(item_dict["Damage"])
    elif "damage" in item_dict and isinstance(item_dict["damage"], (int, float)):
        damage = int(item_dict["damage"])

    # EN: Parse Java 1.20.4 and legacy tag compound.
    # JA: Java 1.20.4 以前のレガシー tag コンパウンドの解析。
    tag = item_dict.get("tag", {})
    if isinstance(tag, dict):
        display = tag.get("display", {})
        if isinstance(display, dict):
            if "Name" in display:
                custom_name = _extract_text_component(display["Name"])
            if "Lore" in display and isinstance(display["Lore"], list):
                lore = [_extract_text_component(line) for line in display["Lore"] if line]
            if "color" in display:
                tint_color = _rgb_to_hex(display["color"])

        if not tint_color and "customColor" in tag:
            tint_color = _rgb_to_hex(tag["customColor"])
        if not tint_color and "CustomPotionColor" in tag:
            tint_color = _rgb_to_hex(tag["CustomPotionColor"])
        if "Potion" in tag:
            sub_type_key = str(tag["Potion"])
        if "Damage" in tag and isinstance(tag["Damage"], (int, float)):
            damage = int(tag["Damage"])
        if "Trim" in tag and isinstance(tag["Trim"], dict):
            trim = tag["Trim"]
        if "instrument" in tag:
            sub_type_key = str(tag["instrument"])
        if not sub_type_key and "title" in tag:
            sub_type_key = str(tag["title"])

        # Java enchantments list: [{'id': 'minecraft:sharpness', 'lvl': 5}]
        for ench_key in ("Enchantments", "StoredEnchantments"):
            ench_list = tag.get(ench_key, [])
            if isinstance(ench_list, list):
                for e in ench_list:
                    if isinstance(e, dict):
                        eid = normalize_item_id(str(e.get("id", "")))
                        lvl = int(e.get("lvl", e.get("level", 1)))
                        enchantments.append(
                            {
                                "id": eid,
                                "level": lvl,
                                "display_name": format_item_display_name(eid),
                            }
                        )

        # Bedrock numeric enchantments: [{'id': 9, 'lvl': 1}]
        ench_bedrock = tag.get("ench", [])
        if isinstance(ench_bedrock, list):
            for e in ench_bedrock:
                if isinstance(e, dict):
                    raw_eid = e.get("id")
                    if isinstance(raw_eid, int):
                        eid = _BEDROCK_ENCHANT_ID_MAP.get(raw_eid, f"bedrock:{raw_eid}")
                    else:
                        eid = normalize_item_id(str(raw_eid or ""))
                    lvl = int(e.get("lvl", e.get("level", 1)))
                    enchantments.append(
                        {
                            "id": eid,
                            "level": lvl,
                            "display_name": format_item_display_name(eid),
                        }
                    )

    # EN: Parse Java 1.20.5+ data components.
    # JA: Java 1.20.5 以降のデータコンポーネント (components) の解析。
    components = item_dict.get("components", {})
    if isinstance(components, dict):
        if "minecraft:custom_name" in components:
            custom_name = _extract_text_component(components["minecraft:custom_name"])
        if "minecraft:item_name" in components:
            display_name = _extract_text_component(components["minecraft:item_name"])
        if "minecraft:lore" in components and isinstance(components["minecraft:lore"], list):
            lore = [_extract_text_component(line) for line in components["minecraft:lore"] if line]
        if "minecraft:dyed_color" in components:
            tint_color = _rgb_to_hex(components["minecraft:dyed_color"])

        potion_comp = components.get("minecraft:potion_contents")
        if isinstance(potion_comp, dict):
            if "potion" in potion_comp:
                sub_type_key = str(potion_comp["potion"])
            if not tint_color and "custom_color" in potion_comp:
                tint_color = _rgb_to_hex(potion_comp["custom_color"])
        elif isinstance(potion_comp, str):
            sub_type_key = potion_comp

        if "minecraft:enchantment_glint_override" in components:
            glint_override = bool(components["minecraft:enchantment_glint_override"])
        if "minecraft:damage" in components and isinstance(components["minecraft:damage"], (int, float)):
            damage = int(components["minecraft:damage"])
        if "minecraft:max_damage" in components and isinstance(components["minecraft:max_damage"], (int, float)):
            max_damage = int(components["minecraft:max_damage"])
        if "minecraft:trim" in components and isinstance(components["minecraft:trim"], dict):
            trim = components["minecraft:trim"]
        if "minecraft:instrument" in components:
            sub_type_key = str(components["minecraft:instrument"])

        book_comp = components.get("minecraft:written_book_content", components.get("minecraft:writable_book_content"))
        if isinstance(book_comp, dict) and "title" in book_comp:
            sub_type_key = str(book_comp["title"])

        for comp_key in ("minecraft:enchantments", "minecraft:stored_enchantments"):
            comp_val = components.get(comp_key)
            if isinstance(comp_val, dict):
                levels = comp_val.get("levels", comp_val)
                if isinstance(levels, dict):
                    for eid, lvl in levels.items():
                        if isinstance(lvl, (int, float)):
                            norm_eid = normalize_item_id(str(eid))
                            enchantments.append(
                                {
                                    "id": norm_eid,
                                    "level": int(lvl),
                                    "display_name": format_item_display_name(norm_eid),
                                }
                            )

    # EN: Resolve glint status respecting explicit override or active enchantments.
    # JA: 明示的な上書きまたはエンチャント付与状態を考慮して輝き有無を決定。
    if glint_override is not None:
        has_glint = glint_override
    else:
        has_glint = bool(len(enchantments) > 0 or item_id in _DEFAULT_GLINT_ITEMS)

    # EN: Resolve display name fallback.
    # JA: 表示名未設定時のフォールバック解決。
    if custom_name:
        display_name = custom_name
    elif not display_name:
        display_name = format_item_display_name(item_id)

    icon_url = build_item_icon_url(item_id)
    render_hash = compute_item_render_hash(
        item_id=item_id,
        sub_type_key=sub_type_key,
        tint_color=tint_color,
        has_glint=has_glint,
        trim=trim,
    )

    return {
        "slot": slot,
        "id": item_id,
        "item_id": item_id,
        "raw_id": raw_id,
        "count": count,
        "display_name": display_name,
        "custom_name": custom_name,
        "lore": lore,
        "enchantments": enchantments,
        "has_glint": has_glint,
        "tint_color": tint_color,
        "damage": damage,
        "max_damage": max_damage,
        "sub_type_key": sub_type_key,
        "icon_url": icon_url,
        "render_hash": render_hash,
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

    # EN: Integrate Minecraft 1.21.5+ / 26.x equipment compound with canonical slot numbers if standard slots are absent.
    # JA: 標準スロットに防具が存在しない場合、1.21.5+ / 26.x の equipment タグへ正規スロット番号を補完して統合。
    eq = root.get("equipment", {})
    if isinstance(eq, dict):
        equipment_armor_slots = (
            ("head", "helmet", 103),
            ("chest", "chestplate", 102),
            ("legs", "leggings", 101),
            ("feet", "boots", 100),
        )
        for eq_key, armor_key, canonical_slot in equipment_armor_slots:
            raw_eq = eq.get(eq_key)
            if isinstance(raw_eq, dict) and not inventory_categorized["armor"][armor_key]:
                summary = extract_item_summary(raw_eq)
                if "Slot" not in raw_eq and "slot" not in raw_eq:
                    summary["slot"] = canonical_slot
                inventory_categorized["armor"][armor_key] = summary
        raw_offhand = eq.get("offhand")
        if isinstance(raw_offhand, dict) and not inventory_categorized["offhand"]:
            summary = extract_item_summary(raw_offhand)
            if "Slot" not in raw_offhand and "slot" not in raw_offhand:
                summary["slot"] = -106
            inventory_categorized["offhand"] = summary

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
