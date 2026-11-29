# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Four-stage 3D model and texture resolver for Minecraft items, modded content, and custom renderers.
JA: Minecraft アイテム、Mod コンテンツ、および独自描画に対応する4段階モデル＆テクスチャリゾルバ。
"""

from __future__ import annotations

import copy
import json
import math
import posixpath
from typing import Any, Callable, Dict, List, Optional, Tuple

from services.item_assets.constant_pool import scan_class_for_asset_paths
from services.item_assets.mesh_generator import (
    generate_banner_elements,
    generate_bed_elements,
    generate_chest_elements,
    generate_conduit_elements,
    generate_copper_golem_elements,
    generate_decorated_pot_elements,
    generate_generic_cuboid,
    generate_head_elements,
    generate_shield_elements,
    generate_shulker_elements,
)
from services.item_assets.types import ModelElement, ModelFace, ModelResolutionResult, TextureSource
from services.item_assets.vanilla_lang import _VANILLA_JA_JP

# EN: Suffixes denoting solid 3D block forms when fallback resolution encounters unindexed assets.
# JA: 未索引アセットのフォールバック解決時に立体 3D ブロック形状とみなす識別子サフィックス群。
_STAGE4_3D_BLOCK_SUFFIXES: tuple[str, ...] = (
    "_block",
    "_log",
    "_wood",
    "_hyphae",
    "_stem",
    "_planks",
    "_stairs",
    "_slab",
    "_wall",
    "_fence",
    "_fence_gate",
    "_ore",
    "_bricks",
    "_wool",
    "_concrete",
    "_terracotta",
    "_leaves",
    "_stone",
    "_sand",
    "_dirt",
    "_ice",
    "_glass",
)

# EN: Exact identifiers and suffixes representing flat 2D sprites or cross-billboard items in GUI slots.
# JA: インベントリスロット上で 2D スプライトまたは平面アイコンとして描画されるアイテム識別子群。
_STAGE4_2D_EXACT_IDS: frozenset[str] = frozenset(
    {
        "allium",
        "amethyst_shard",
        "apple",
        "armor_stand",
        "arrow",
        "azure_bluet",
        "bamboo",
        "beef",
        "beetroot",
        "blue_orchid",
        "bone",
        "book",
        "bow",
        "bread",
        "brewing_stand",
        "bucket",
        "cake",
        "campfire",
        "candle",
        "carrot",
        "cauldron",
        "chain",
        "charcoal",
        "chicken",
        "clock",
        "coal",
        "cobweb",
        "cod",
        "compass",
        "cookie",
        "cornflower",
        "crossbow",
        "dandelion",
        "diamond",
        "emerald",
        "ender_pearl",
        "eye_of_ender",
        "feather",
        "fern",
        "flint",
        "flower_pot",
        "glass_pane",
        "hopper",
        "ink_sac",
        "iron_bars",
        "item_frame",
        "kelp",
        "ladder",
        "lantern",
        "leather",
        "lily_of_the_valley",
        "lily_pad",
        "mace",
        "map",
        "melon_slice",
        "mutton",
        "nether_star",
        "oxeye_daisy",
        "painting",
        "paper",
        "pointed_dripstone",
        "poppy",
        "porkchop",
        "potato",
        "rabbit",
        "rail",
        "redstone",
        "saddle",
        "salmon",
        "seagrass",
        "shears",
        "spectral_arrow",
        "stick",
        "string",
        "sugar_cane",
        "torch",
        "trident",
        "vine",
        "wheat",
    }
)

_STAGE4_2D_SUFFIXES: tuple[str, ...] = (
    "_apple",
    "_arrow",
    "_axe",
    "_berries",
    "_blade",
    "_boat",
    "_book",
    "_boots",
    "_bottle",
    "_bucket",
    "_candle",
    "_chestplate",
    "_door",
    "_dust",
    "_dye",
    "_egg",
    "_fungus",
    "_helmet",
    "_hoe",
    "_ingot",
    "_lantern",
    "_leggings",
    "_minecart",
    "_mushroom",
    "_nugget",
    "_pane",
    "_pickaxe",
    "_pie",
    "_potion",
    "_rail",
    "_rod",
    "_roots",
    "_sapling",
    "_scrap",
    "_seeds",
    "_shard",
    "_shovel",
    "_sign",
    "_soup",
    "_spear",
    "_sprouts",
    "_stew",
    "_sword",
    "_torch",
    "_tulip",
)

_STAGE4_2D_PREFIXES: tuple[str, ...] = (
    "music_disc_",
    "cooked_",
    "raw_",
    "potion",
)

# EN: Canonical Minecraft dye / banner color hex table (indexed by color identifier).
# JA: 色識別子に対応する Minecraft 標準の染料 / バナーカラー 16進数テーブル。
_BANNER_COLORS: Dict[str, str] = {
    "white": "#f9fffe",
    "orange": "#f9801d",
    "magenta": "#c74ebd",
    "light_blue": "#3ab3da",
    "yellow": "#fed83d",
    "lime": "#80c71f",
    "pink": "#f38baa",
    "gray": "#474f52",
    "light_gray": "#9d9d97",
    "cyan": "#169c9c",
    "purple": "#8932b8",
    "blue": "#3c44aa",
    "brown": "#835432",
    "green": "#5e7c16",
    "red": "#b02e26",
    "black": "#1d1d21",
}

# EN: Mapping from Bedrock / legacy unflattened item IDs to modern Java item IDs for asset & i18n fallback.
# JA: 統合版や旧版のフラット化前アイテム ID を現行 Java 版アイテム ID へ変換するアセット・翻訳フォールバック辞書。
BEDROCK_TO_JAVA_ITEM_ALIASES: Dict[str, str] = {
    "wooden_pressure_plate": "oak_pressure_plate",
    "wooden_button": "oak_button",
    "wooden_door": "oak_door",
    "trapdoor": "oak_trapdoor",
    "wooden_trapdoor": "oak_trapdoor",
    "fence": "oak_fence",
    "wooden_fence": "oak_fence",
    "fence_gate": "oak_fence_gate",
    "wooden_fence_gate": "oak_fence_gate",
    "wooden_slab": "oak_slab",
    "wooden_stairs": "oak_stairs",
    "planks": "oak_planks",
    "log": "oak_log",
    "log2": "acacia_log",
    "leaves": "oak_leaves",
    "leaves2": "acacia_leaves",
    "sapling": "oak_sapling",
    "boat": "oak_boat",
    "chest_boat": "oak_chest_boat",
    "sign": "oak_sign",
    "standing_sign": "oak_sign",
    "wall_sign": "oak_sign",
    "totem": "totem_of_undying",
    "waterlily": "lily_pad",
    "reeds": "sugar_cane",
    "web": "cobweb",
    "brick_block": "bricks",
    "netherbrick": "nether_brick",
    "nether_brick": "nether_bricks",
    "slime": "slime_block",
    "noteblock": "note_block",
    "mob_spawner": "spawner",
    "snow_layer": "snow",
    "golden_rail": "powered_rail",
    "melon_block": "melon",
    "melon": "melon_slice",
    "speckled_melon": "glistering_melon_slice",
    "fish": "cod",
    "cooked_fish": "cooked_cod",
    "clownfish": "tropical_fish",
    "fireworks": "firework_rocket",
    "firework_charge": "firework_star",
    "bed": "red_bed",
    "banner": "white_banner",
    "skull": "skeleton_skull",
    "wool": "white_wool",
    "carpet": "white_carpet",
    "stained_glass": "white_stained_glass",
    "stained_glass_pane": "white_stained_glass_pane",
    "hardened_clay": "terracotta",
    "stained_hardened_clay": "white_terracotta",
    "concrete": "white_concrete",
    "concrete_powder": "white_concrete_powder",
    "tallgrass": "short_grass",
    "double_plant": "sunflower",
    "yellow_flower": "dandelion",
    "red_flower": "poppy",
    "stonebrick": "stone_bricks",
    "stone_slab": "smooth_stone_slab",
    "stone_block_slab": "smooth_stone_slab",
    "lit_redstone_lamp": "redstone_lamp",
    "lit_furnace": "furnace",
    "unpowered_repeater": "repeater",
    "powered_repeater": "repeater",
    "unpowered_comparator": "comparator",
    "powered_comparator": "comparator",
    "daylight_detector_inverted": "daylight_detector",
    "muttonraw": "mutton",
    "muttoncooked": "cooked_mutton",
    "beef_cooked": "cooked_beef",
    "porkchop_cooked": "cooked_porkchop",
    "chicken_cooked": "cooked_chicken",
    "appleenchanted": "enchanted_golden_apple",
    "turtle_shell_piece": "turtle_scute",
    "scute": "turtle_scute",
    "horsearmorleather": "leather_horse_armor",
    "horsearmoriron": "iron_horse_armor",
    "horsearmorgold": "golden_horse_armor",
    "horsearmordiamond": "diamond_horse_armor",
    "dye": "ink_sac",
    "magma": "magma_block",
    "end_bricks": "end_stone_bricks",
    "lit_pumpkin": "jack_o_lantern",
    "monster_egg": "infested_stone",
    "quartz_ore": "nether_quartz_ore",
    "redstone_ore": "redstone_ore",
    "lit_redstone_ore": "redstone_ore",
    "portal": "nether_portal",
    "grass": "grass_block",
}


def resolve_java_item_alias(clean_id: str) -> Optional[str]:
    """
    EN: Map a Bedrock or legacy item ID (without namespace) to its canonical modern Java ID if known.
    JA: 名前空間を除いた統合版・旧版アイテム ID を対応する現行 Java 版アイテム ID へ変換する。
    """
    if not clean_id:
        return None
    key = clean_id.lower()
    if key in BEDROCK_TO_JAVA_ITEM_ALIASES:
        return BEDROCK_TO_JAVA_ITEM_ALIASES[key]
    if key.startswith("silver_"):
        return "light_gray_" + key[len("silver_") :]
    if key.startswith("record_"):
        return "music_disc_" + key[len("record_") :]
    return None


def _int_color_to_hex(val: Any) -> Optional[str]:
    """
    EN: Convert a signed 32-bit ARGB/RGB integer from item tint definitions into a '#rrggbb' hex string.
    JA: アイテムティント定義内の符号付き32ビット整数カラーを '#rrggbb' 形式の16進文字列へ変換する。
    """
    if not isinstance(val, int) or isinstance(val, bool):
        return None
    return f"#{val & 0xFFFFFF:06x}"


def _parse_tints_list(raw_tints: Any) -> Dict[int, str]:
    """
    EN: Extract per-tintindex default hex colors from a 1.21.4+ item model 'tints' definition array.
    JA: 1.21.4 以降の 'tints' 定義配列からティントインデックス別のデフォルト色を抽出する。
    """
    result: Dict[int, str] = {}
    if not isinstance(raw_tints, list):
        return result
    for idx, entry in enumerate(raw_tints):
        if not isinstance(entry, dict):
            continue
        t_type = str(entry.get("type", "")).lower()
        if "value" in entry:
            hex_c = _int_color_to_hex(entry.get("value"))
            if hex_c:
                result[idx] = hex_c
        elif "default" in entry:
            hex_c = _int_color_to_hex(entry.get("default"))
            if hex_c:
                result[idx] = hex_c
        elif t_type.endswith("grass"):
            # EN: Standard plains biome grass tint fallback when no biome context is attached.
            # JA: バイオーム情報がない場合の標準平原バイオーム草色フォールバック。
            result[idx] = "#91bd59"
        elif t_type.endswith("dye"):
            result[idx] = "#a06540"
        elif t_type.endswith("potion"):
            result[idx] = "#385dc6"
    return result


def _default_face_uv(face_name: str, fp: List[float], tp: List[float]) -> List[float]:
    """
    EN: Derive automatic orthographic 0..16 UV coordinates from cuboid bounds when 'uv' is omitted.
    JA: モデル面に 'uv' 指定が省略されている際、直方体境界座標から自動正射影 UV を算出する。
    """
    x0, y0, z0 = fp[0], fp[1], fp[2]
    x1, y1, z1 = tp[0], tp[1], tp[2]
    if face_name == "north":
        return [16.0 - x1, 16.0 - y1, 16.0 - x0, 16.0 - y0]
    if face_name == "south":
        return [x0, 16.0 - y1, x1, 16.0 - y0]
    if face_name == "west":
        return [z0, 16.0 - y1, z1, 16.0 - y0]
    if face_name == "east":
        return [16.0 - z1, 16.0 - y1, 16.0 - z0, 16.0 - y0]
    if face_name == "up":
        return [x0, z0, x1, z1]
    if face_name == "down":
        return [x0, 16.0 - z1, x1, 16.0 - z0]
    return [0.0, 0.0, 16.0, 16.0]


def _infer_stage4_is_2d_item(ns: str, item_id: str, primary_tex: Optional[TextureSource]) -> bool:
    """
    EN: Infer whether an unindexed Stage 4 asset represents a flat 2D item sprite rather than a 3D block.
    JA: 未索引アイテムの第4段階フォールバック時に、立体ブロックではなく平面 2D スプライトかを推論する。
    """
    item_lower = (item_id or "").strip().lower()
    if primary_tex is not None:
        tex_path = primary_tex.member_path.replace("\\", "/").lower()
        if "/textures/item/" in tex_path or "/textures/items/" in tex_path:
            return True

    if (ns or "minecraft").lower() == "minecraft" and f"item.minecraft.{item_lower}" in _VANILLA_JA_JP:
        return True

    if item_lower.endswith(_STAGE4_3D_BLOCK_SUFFIXES):
        return False

    if item_lower in _STAGE4_2D_EXACT_IDS:
        return True
    if item_lower.endswith(_STAGE4_2D_SUFFIXES):
        return True
    if item_lower.startswith(_STAGE4_2D_PREFIXES):
        return True
    return False


class ModelResolver:
    """
    EN: High-performance local model and texture resolver implementing 4-stage resolution pipeline.
    JA: 4段階の解決パイプラインを実装したローカル完結型モデル＆テクスチャ解決エンジン。
    """

    def __init__(
        self,
        read_archive_bytes_fn: Callable[[str, str], Optional[bytes]],
        find_indexed_assets_fn: Callable[[str, str, Optional[str]], List[Dict[str, str]]],
    ) -> None:
        """
        EN: Initialize model resolver with archive reading and asset query callbacks.
        JA: アーカイブ読み取りおよびアセット検索コールバックを用いてモデルリゾルバを初期化する。
        """
        self._read_bytes = read_archive_bytes_fn
        self._find_assets = find_indexed_assets_fn

    def resolve_item(self, namespace: str, item_id: str) -> ModelResolutionResult:
        """
        EN: Execute 4-stage resolution pipeline to discover model geometry, textures, and transformations.
        JA: 4段階の解決パイプラインを実行し、モデルジオメトリ、テクスチャ、および変換定義を解決する。
        """
        ns = (namespace or "minecraft").lower()
        clean_id = (item_id or "").lower()

        def _try_stages_1_to_3(q_ns: str, q_id: str) -> Optional[ModelResolutionResult]:
            stage1_res = self._resolve_stage1_json_model(q_ns, q_id)
            if stage1_res is not None:
                return stage1_res
            stage2_res = self._resolve_stage2_special_formats(q_ns, q_id)
            if stage2_res is not None:
                return stage2_res
            stage3_res = self._resolve_stage3_dynamic_entity_mesh(q_ns, q_id)
            if stage3_res is not None:
                return stage3_res
            return None

        direct = _try_stages_1_to_3(ns, clean_id)
        if direct is not None:
            return direct

        alias_id = resolve_java_item_alias(clean_id) if ns == "minecraft" else None
        if alias_id and alias_id != clean_id:
            aliased = _try_stages_1_to_3("minecraft", alias_id)
            if aliased is not None:
                aliased.namespace = ns
                aliased.item_id = clean_id
                return aliased

        # Stage 4: Fuzzy index matching and Java bytecode constant pool scan
        res = self._resolve_stage4_fuzzy_and_bytecode(ns, clean_id)
        if not res.primary_texture and alias_id and alias_id != clean_id:
            alias_res = self._resolve_stage4_fuzzy_and_bytecode("minecraft", alias_id)
            if alias_res.primary_texture:
                alias_res.namespace = ns
                alias_res.item_id = clean_id
                return alias_res
        return res

    @staticmethod
    def _pick_best_asset(candidates: List[Dict[str, str]], exact_path: Optional[str] = None) -> Dict[str, str]:
        """
        EN: Select the highest-priority asset match, preferring exact path matches and non-vanilla overrides.
        JA: 完全一致パスおよびバニラキャッシュ以外のパック上書きを優先して最適なアセット候補を選択する。
        """
        if len(candidates) <= 1:
            return candidates[0]
        target_lower = (exact_path or "").replace("\\", "/").lower()

        def _score(item: Dict[str, str]) -> Tuple[int, int, int]:
            mp = item.get("member_path", "").replace("\\", "/").lower()
            ap = item.get("archive_path", "").replace("\\", "/").lower()
            if target_lower:
                if mp == target_lower:
                    path_rank = 0
                elif mp.endswith(target_lower) or mp.endswith(f"/{target_lower}"):
                    path_rank = 1
                else:
                    path_rank = 2
            else:
                path_rank = 0
            vanilla_rank = 1 if "vanilla_assets" in ap else 0
            return (path_rank, vanilla_rank, len(mp))

        return min(candidates, key=_score)

    def _resolve_stage1_json_model(self, ns: str, item_id: str) -> Optional[ModelResolutionResult]:
        """
        EN: Stage 1 resolver inspecting items/{id}.json, models/item/{id}.json, and parent inheritance trees.
        JA: items/{id}.json、models/item/{id}.json、および parent 継承ツリーを走査する第1段階リゾルバ。
        """
        items_cand = f"assets/{ns}/items/{item_id}.json"
        items_assets = self._find_assets(ns, "model", items_cand)
        if items_assets:
            chosen_item = self._pick_best_asset(items_assets, items_cand)
            item_def = self._load_json(chosen_item["archive_path"], chosen_item["member_path"])
            if isinstance(item_def, dict) and isinstance(item_def.get("model"), dict):
                def_res = self._resolve_item_definition_node(ns, item_id, item_def["model"])
                if def_res is not None:
                    return def_res

        candidate_paths = [
            f"assets/{ns}/models/item/{item_id}.json",
            f"assets/{ns}/models/block/{item_id}.json",
        ]

        found_member: Optional[Dict[str, str]] = None
        for cand in candidate_paths:
            assets = self._find_assets(ns, "model", cand)
            if assets:
                found_member = self._pick_best_asset(assets, cand)
                break

        if not found_member:
            return None

        model_json = self._load_json(found_member["archive_path"], found_member["member_path"])
        if not model_json:
            return None

        return self._build_result_from_model_json(ns, item_id, model_json)

    def _build_result_from_model_json(
        self,
        ns: str,
        item_id: str,
        model_json: Dict[str, Any],
        layer_tints: Optional[Dict[int, str]] = None,
    ) -> Optional[ModelResolutionResult]:
        """
        EN: Compile a loaded model JSON (handling Forge separate_transforms and parent merging) into a result.
        JA: 読み込んだモデル JSON（Forge separate_transforms および親継承マージを含む）を解決結果へ変換する。
        """
        # Check for Forge/NeoForge separate_transforms and OBJ model loaders
        loader = model_json.get("loader", "")
        if loader in ("forge:separate_transforms", "neoforge:separate_transforms"):
            perspectives = model_json.get("perspectives", {})
            if isinstance(perspectives, dict) and "gui" in perspectives:
                gui_model = perspectives["gui"]
                if isinstance(gui_model, dict):
                    if gui_model.get("loader") in ("forge:obj", "neoforge:obj"):
                        return self._build_obj_model_result(
                            ns, item_id, gui_model, resolution_stage=1, layer_tints=layer_tints
                        )
                    if "parent" in gui_model:
                        resolved_gui = self._resolve_model_by_ref(ns, gui_model["parent"])
                        if resolved_gui:
                            model_json = resolved_gui
                            loader = model_json.get("loader", loader)

        if loader in ("forge:obj", "neoforge:obj"):
            return self._build_obj_model_result(
                ns, item_id, model_json, resolution_stage=1, layer_tints=layer_tints
            )

        merged_textures, merged_elements, display, is_builtin = self._merge_model_hierarchy(ns, model_json)

        # If it is a builtin/entity parent, delegate to Stage 3 dynamic builder
        if is_builtin:
            return None

        if not merged_textures and not merged_elements:
            return None

        primary_tex = self._resolve_primary_texture(ns, merged_textures)

        return ModelResolutionResult(
            namespace=ns,
            item_id=item_id,
            resolution_stage=1,
            model_type="json_standard",
            textures=merged_textures,
            primary_texture=primary_tex,
            elements=merged_elements,
            display=display,
            loader=loader if loader else None,
            raw_model_json=model_json,
            layer_tints=dict(layer_tints) if layer_tints else {},
        )

    def _resolve_item_definition_node(
        self,
        ns: str,
        item_id: str,
        node: Any,
        depth: int = 0,
    ) -> Optional[ModelResolutionResult]:
        """
        EN: Recursively evaluate 1.21.4+ items/*.json dispatch nodes (model, select, condition, range_dispatch, composite, special).
        JA: 1.21.4+ items/*.json の分岐ノード（model, select, condition, range_dispatch, composite, special）を再帰評価する。
        """
        if not isinstance(node, dict) or depth > 12:
            return None

        node_type = str(node.get("type", "")).lower()

        if node_type.endswith(":model") or (not node_type and isinstance(node.get("model"), str)):
            target_model = node.get("model")
            if not target_model or not isinstance(target_model, str):
                return None
            resolved_inner = self._resolve_model_by_ref(ns, target_model)
            if not resolved_inner:
                return None
            tints = _parse_tints_list(node.get("tints"))
            return self._build_result_from_model_json(ns, item_id, resolved_inner, layer_tints=tints)

        if node_type.endswith(":select"):
            prop = str(node.get("property", "")).lower()
            cases = node.get("cases", [])
            chosen_case: Any = None
            if isinstance(cases, list):
                if prop.endswith("display_context"):
                    for case in cases:
                        if not isinstance(case, dict):
                            continue
                        when_val = case.get("when")
                        if when_val == "gui" or (isinstance(when_val, list) and "gui" in when_val):
                            chosen_case = case.get("model")
                            break
                elif "fallback" not in node:
                    preferred_values = ("standing", "normal", "15", "full", "none")
                    for pref in preferred_values:
                        for case in cases:
                            if not isinstance(case, dict):
                                continue
                            when_val = case.get("when")
                            if when_val == pref or (isinstance(when_val, list) and pref in when_val):
                                chosen_case = case.get("model")
                                break
                        if chosen_case is not None:
                            break
                    if chosen_case is None and cases and isinstance(cases[0], dict):
                        chosen_case = cases[0].get("model")

            if chosen_case is None:
                chosen_case = node.get("fallback")
            if chosen_case is None and isinstance(cases, list) and cases and isinstance(cases[0], dict):
                chosen_case = cases[0].get("model")
            return self._resolve_item_definition_node(ns, item_id, chosen_case, depth + 1)

        if node_type.endswith(":condition"):
            branch = node.get("on_false") if node.get("on_false") is not None else node.get("on_true")
            res = self._resolve_item_definition_node(ns, item_id, branch, depth + 1)
            if res is None and branch is not node.get("on_true") and node.get("on_true") is not None:
                return self._resolve_item_definition_node(ns, item_id, node.get("on_true"), depth + 1)
            return res

        if node_type.endswith(":range_dispatch"):
            if node.get("fallback") is not None:
                return self._resolve_item_definition_node(ns, item_id, node.get("fallback"), depth + 1)
            entries = node.get("entries", [])
            if isinstance(entries, list) and entries:
                mid = entries[len(entries) // 2] if len(entries) > 2 else entries[0]
                if isinstance(mid, dict):
                    return self._resolve_item_definition_node(ns, item_id, mid.get("model"), depth + 1)
            return None

        if node_type.endswith(":composite"):
            return self._resolve_composite_item_node(ns, item_id, node, depth + 1)

        if node_type.endswith(":special"):
            return self._resolve_special_item_node(ns, item_id, node)

        return None

    def _resolve_composite_item_node(
        self,
        ns: str,
        item_id: str,
        node: Dict[str, Any],
        depth: int,
    ) -> Optional[ModelResolutionResult]:
        """
        EN: Merge multi-part 3D or layered 2D models declared inside a minecraft:composite definition.
        JA: minecraft:composite 定義内の複数 3D パートまたは多層 2D モデルを統合解決する。
        """
        sub_nodes = node.get("models", [])
        if not isinstance(sub_nodes, list) or not sub_nodes:
            return None

        combined_textures: Dict[str, str] = {}
        combined_elements: List[ModelElement] = []
        combined_display: Dict[str, Any] = {}
        combined_tints: Dict[int, str] = {}
        first_primary: Optional[TextureSource] = None
        layer_cursor = 0

        for idx, sub_entry in enumerate(sub_nodes):
            sub_res = self._resolve_item_definition_node(ns, item_id, sub_entry, depth + 1)
            if sub_res is None:
                continue
            if first_primary is None:
                first_primary = sub_res.primary_texture
            for dk, dv in sub_res.display.items():
                if dk not in combined_display:
                    combined_display[dk] = dv

            trans = [0.0, 0.0, 0.0]
            if isinstance(sub_entry, dict) and isinstance(sub_entry.get("transformation"), dict):
                raw_t = sub_entry["transformation"].get("translation", [0.0, 0.0, 0.0])
                if isinstance(raw_t, list) and len(raw_t) >= 3:
                    trans = [float(raw_t[0]) * 16.0, float(raw_t[1]) * 16.0, float(raw_t[2]) * 16.0]

            if sub_res.elements:
                prefix = f"sub{idx}_"
                for tk, tv in sub_res.textures.items():
                    combined_textures[f"{prefix}{tk}"] = tv
                for elem in sub_res.elements:
                    cloned = copy.deepcopy(elem)
                    cloned.from_pos = [cloned.from_pos[i] + trans[i] for i in range(3)]
                    cloned.to_pos = [cloned.to_pos[i] + trans[i] for i in range(3)]
                    for f in cloned.faces.values():
                        if f.texture.startswith("#"):
                            f.texture = f"#{prefix}{f.texture[1:]}"
                    combined_elements.append(cloned)
                for ti, hex_c in sub_res.layer_tints.items():
                    combined_tints[ti] = hex_c
            else:
                # Stack 2D layers cleanly without collisions
                for i in range(16):
                    lk = f"layer{i}"
                    if lk not in sub_res.textures:
                        break
                    combined_textures[f"layer{layer_cursor}"] = sub_res.textures[lk]
                    if i in sub_res.layer_tints:
                        combined_tints[layer_cursor] = sub_res.layer_tints[i]
                    layer_cursor += 1

        if not combined_textures and not combined_elements:
            return None

        if first_primary is None:
            first_primary = self._resolve_primary_texture(ns, combined_textures)

        return ModelResolutionResult(
            namespace=ns,
            item_id=item_id,
            resolution_stage=1,
            model_type="composite",
            textures=combined_textures,
            primary_texture=first_primary,
            elements=combined_elements,
            display=combined_display,
            layer_tints=combined_tints,
        )

    def _resolve_special_item_node(
        self,
        ns: str,
        item_id: str,
        node: Dict[str, Any],
    ) -> Optional[ModelResolutionResult]:
        """
        EN: Resolve 1.21.4+ minecraft:special item nodes (shield, chest, banner, shulker_box, head, decorated_pot, conduit, copper_golem_statue).
        JA: 1.21.4+ minecraft:special アイテム定義（盾・チェスト・旗・シュルカー・頭・飾り壺・コンジット・カッパーゴーレム像）を解決する。
        """
        spec = node.get("model", {})
        if not isinstance(spec, dict):
            return None
        spec_type = str(spec.get("type", "")).lower()

        textures: Dict[str, str] = {}
        elements: List[ModelElement] = []
        layer_tints: Dict[int, str] = {}

        if spec_type.endswith(":shield"):
            elements = generate_shield_elements("#texture")
            tex_ref = self._pick_existing_texture_ref(
                ns, ["minecraft:entity/shield/shield_base_nopattern", "minecraft:entity/shield_base_nopattern"]
            )
            textures = {"texture": tex_ref}
        elif spec_type.endswith(":chest"):
            tex_raw = str(spec.get("texture", "minecraft:normal"))
            t_ns, t_name = tex_raw.split(":", 1) if ":" in tex_raw else (ns, tex_raw)
            textures = {"texture": f"{t_ns}:entity/chest/{t_name}"}
            elements = generate_chest_elements("#texture")
        elif spec_type.endswith(":shulker_box"):
            tex_raw = str(spec.get("texture", f"minecraft:{item_id}"))
            t_ns, t_name = tex_raw.split(":", 1) if ":" in tex_raw else (ns, tex_raw)
            textures = {"texture": f"{t_ns}:entity/shulker/{t_name}"}
            elements = generate_shulker_elements("#texture")
        elif spec_type.endswith(":banner"):
            color = str(spec.get("color", "white")).lower()
            elements = generate_banner_elements("#texture", tintindex=0)
            tex_ref = self._pick_existing_texture_ref(
                ns, ["minecraft:entity/banner/banner_base", "minecraft:entity/banner_base"]
            )
            textures = {"texture": tex_ref}
            if color in _BANNER_COLORS:
                layer_tints[0] = _BANNER_COLORS[color]
        elif spec_type.endswith(":head") or spec_type.endswith(":player_head"):
            kind = str(spec.get("kind", "player")).lower()
            if spec_type.endswith(":player_head"):
                kind = "player"
            head_tex_map = {
                "skeleton": ["minecraft:entity/skeleton/skeleton"],
                "wither_skeleton": ["minecraft:entity/skeleton/wither_skeleton"],
                "zombie": ["minecraft:entity/zombie/zombie"],
                "creeper": ["minecraft:entity/creeper/creeper"],
                "piglin": ["minecraft:entity/piglin/piglin"],
                "dragon": ["minecraft:entity/enderdragon/dragon"],
                "player": ["minecraft:entity/player/wide/steve", "minecraft:entity/steve"],
            }
            tex_ref = self._pick_existing_texture_ref(ns, head_tex_map.get(kind, [f"minecraft:entity/{kind}/{kind}"]))
            textures = {"texture": tex_ref}
            elements = generate_head_elements(kind, "#texture")
        elif spec_type.endswith(":decorated_pot"):
            textures = {
                "texture": "minecraft:entity/decorated_pot/decorated_pot_side",
                "base": "minecraft:entity/decorated_pot/decorated_pot_base",
            }
            elements = generate_decorated_pot_elements("#texture", "#base")
        elif spec_type.endswith(":conduit"):
            textures = {"texture": "minecraft:entity/conduit/base"}
            elements = generate_conduit_elements("#texture")
        elif spec_type.endswith(":copper_golem_statue"):
            tex_ref = str(spec.get("texture", "minecraft:entity/copper_golem/copper_golem"))
            textures = {"texture": tex_ref}
            elements = generate_copper_golem_elements("#texture")
        elif spec_type.endswith(":trident"):
            return None
        else:
            return None

        primary_tex = self._resolve_primary_texture(ns, textures)
        display: Dict[str, Any] = {}
        base_ref = node.get("base")
        if isinstance(base_ref, str):
            base_json = self._resolve_model_by_ref(ns, base_ref)
            if base_json:
                _, _, display, _ = self._merge_model_hierarchy(ns, base_json)

        return ModelResolutionResult(
            namespace=ns,
            item_id=item_id,
            resolution_stage=1,
            model_type="special_entity",
            textures=textures,
            primary_texture=primary_tex,
            elements=elements,
            display=display,
            layer_tints=layer_tints,
        )

    def _pick_existing_texture_ref(self, default_ns: str, candidate_refs: List[str]) -> str:
        """
        EN: Return the first candidate texture reference that actually exists in the indexed archives.
        JA: インデックス済みアーカイブ内に実在する最初のテクスチャ参照を返却する。
        """
        for ref in candidate_refs:
            t_ns, rel = ref.split(":", 1) if ":" in ref else (default_ns, ref)
            clean = rel.replace("textures/", "").replace(".png", "")
            target = f"assets/{t_ns}/textures/{clean}.png"
            if self._find_assets(t_ns, "texture", target):
                return ref
        return candidate_refs[0]

    def _resolve_stage2_special_formats(self, ns: str, item_id: str) -> Optional[ModelResolutionResult]:
        """
        EN: Stage 2 resolver for OBJ models, GeckoLib .geo.json, and Bedrock resource packs.
        JA: OBJ モデル、GeckoLib .geo.json、および統合版リソースパックを処理する第2段階リゾルバ。
        """
        # 1) GeckoLib / AzureLib .geo.json
        geo_assets = self._find_assets(ns, "geo", f"{item_id}.geo.json")
        if not geo_assets:
            geo_assets = self._find_assets(ns, "geo", item_id)

        if geo_assets:
            geo_info = geo_assets[0]
            geo_json = self._load_json(geo_info["archive_path"], geo_info["member_path"])
            if geo_json:
                elements = self._parse_geckolib_geometry(geo_json)
                tex_assets = self._find_assets(ns, "texture", f"{item_id}.png")
                primary_tex: Optional[TextureSource] = None
                if tex_assets:
                    primary_tex = TextureSource(
                        namespace=ns,
                        texture_path=tex_assets[0]["member_path"],
                        archive_path=tex_assets[0]["archive_path"],
                        member_path=tex_assets[0]["member_path"],
                    )
                return ModelResolutionResult(
                    namespace=ns,
                    item_id=item_id,
                    resolution_stage=2,
                    model_type="geckolib",
                    textures={"layer0": primary_tex.member_path} if primary_tex else {},
                    primary_texture=primary_tex,
                    elements=elements,
                    raw_model_json=geo_json,
                )

        # 2) OBJ Model Loader (forge:obj / neoforge:obj)
        model_assets = self._find_assets(ns, "model", f"{item_id}.json")
        for m in model_assets:
            m_json = self._load_json(m["archive_path"], m["member_path"])
            if m_json and m_json.get("loader") in ("forge:obj", "neoforge:obj"):
                return self._build_obj_model_result(ns, item_id, m_json, resolution_stage=2)

        # 3) Bedrock Resource Pack Texture Atlas Mapping (item_texture.json / terrain_texture.json)
        for q_ns in ([ns] if ns == "minecraft" else [ns, "minecraft"]):
            b_maps = self._find_assets(q_ns, "bedrock_texmap", item_id)
            if not b_maps:
                continue
            target_tex_ref = b_maps[0]["member_path"]
            textures = {"layer0": target_tex_ref}
            primary_tex = TextureSource(
                namespace=q_ns,
                texture_path=target_tex_ref,
                archive_path=b_maps[0]["archive_path"],
                member_path=None,
            )
            return ModelResolutionResult(
                namespace=ns,
                item_id=item_id,
                resolution_stage=2,
                model_type="bedrock_atlas",
                textures=textures,
                primary_texture=primary_tex,
            )

        return None

    def _build_obj_model_result(
        self,
        ns: str,
        item_id: str,
        m_json: Dict[str, Any],
        resolution_stage: int = 2,
        layer_tints: Optional[Dict[int, str]] = None,
    ) -> ModelResolutionResult:
        """
        EN: Resolve Forge/NeoForge OBJ + MTL resources into projectable polygon ModelElements.
        JA: Forge / NeoForge の OBJ および MTL リソースを解析し、投影可能なポリゴン ModelElement 群へ構築する。
        """
        raw_json_tex = m_json.get("textures", {})
        textures: Dict[str, str] = dict(raw_json_tex) if isinstance(raw_json_tex, dict) else {}
        elements: List[ModelElement] = []

        model_ref = str(m_json.get("model") or "").strip()
        flip_v = m_json.get("flip_v", True) is not False
        if model_ref:
            obj_ns, obj_rel = model_ref.split(":", 1) if ":" in model_ref else (ns, model_ref)
            clean_rel = obj_rel.strip().lstrip("/")
            if not clean_rel.lower().endswith(".obj"):
                clean_rel = f"{clean_rel}.obj"
            obj_name = posixpath.basename(clean_rel)
            candidates = self._find_assets(obj_ns.lower(), "obj", obj_name)
            if not candidates and obj_ns.lower() != "minecraft":
                candidates = self._find_assets("minecraft", "obj", obj_name)
            if candidates:
                best_obj = self._pick_best_asset(candidates, clean_rel)
                raw_obj = self._read_bytes(best_obj["archive_path"], best_obj["member_path"])
                if raw_obj:
                    mtl_textures, obj_elements = self._parse_obj_geometry(
                        raw_obj.decode("utf-8", errors="replace"),
                        best_obj["archive_path"],
                        best_obj["member_path"],
                        obj_ns.lower(),
                        flip_v=flip_v,
                        explicit_textures=textures,
                    )
                    for k, v in mtl_textures.items():
                        textures.setdefault(k, v)
                    elements = obj_elements

        primary_tex = self._resolve_primary_texture(ns, textures)
        display_val = m_json.get("display", {}) if isinstance(m_json.get("display"), dict) else {}
        return ModelResolutionResult(
            namespace=ns,
            item_id=item_id,
            resolution_stage=resolution_stage,
            model_type="obj",
            textures=textures,
            primary_texture=primary_tex,
            elements=elements,
            display=display_val,
            loader=str(m_json.get("loader") or "forge:obj"),
            raw_model_json=m_json,
            layer_tints=dict(layer_tints) if layer_tints else {},
        )

    def _parse_mtl_materials(
        self,
        archive_path: str,
        obj_member_path: str,
        mtl_filename: str,
        default_ns: str,
    ) -> Dict[str, str]:
        """
        EN: Parse Wavefront .mtl material library adjacent to an .obj model to extract diffuse map_Kd textures.
        JA: .obj モデルに隣接する Wavefront .mtl マテリアル定義を解析し、拡散テクスチャ (map_Kd) 参照を抽出する。
        """
        materials: Dict[str, str] = {}
        clean_mtl = mtl_filename.strip().replace("\\", "/")
        if ":" in clean_mtl:
            m_ns, m_rel = clean_mtl.split(":", 1)
            candidate_member = f"assets/{m_ns}/models/{m_rel.lstrip('/')}"
        else:
            obj_dir = posixpath.dirname(obj_member_path.replace("\\", "/"))
            candidate_member = posixpath.normpath(posixpath.join(obj_dir, clean_mtl))
        raw = self._read_bytes(archive_path, candidate_member)
        if not raw and ":" not in clean_mtl:
            raw = self._read_bytes(archive_path, clean_mtl)
        if not raw:
            return materials

        current_mtl: Optional[str] = None
        for line in raw.decode("utf-8", errors="replace").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            parts = stripped.split(None, 1)
            if len(parts) < 2:
                continue
            directive, arg = parts[0].lower(), parts[1].strip()
            if directive == "newmtl":
                current_mtl = arg
            elif directive == "map_kd" and current_mtl:
                tokens = arg.split()
                tex_token = tokens[-1]
                if tex_token.startswith("#"):
                    materials[current_mtl] = tex_token
                elif ":" in tex_token:
                    materials[current_mtl] = tex_token
                else:
                    materials[current_mtl] = f"{default_ns}:{tex_token}"
        return materials

    def _parse_obj_geometry(
        self,
        obj_text: str,
        archive_path: str,
        obj_member_path: str,
        default_ns: str,
        flip_v: bool = True,
        explicit_textures: Optional[Dict[str, str]] = None,
    ) -> Tuple[Dict[str, str], List[ModelElement]]:
        """
        EN: Parse Wavefront .obj vertices, UVs, normals, and faces into normalized polygon ModelElements.
        JA: Wavefront .obj の頂点・UV・法線・面定義をパースし、投影用に正規化した ModelElement へ変換する。
        """
        verts: List[Tuple[float, float, float]] = []
        uvs: List[Tuple[float, float]] = []
        normals: List[Tuple[float, float, float]] = []
        mtl_textures: Dict[str, str] = {}
        current_mtl: Optional[str] = None
        parsed_tris: List[Tuple[List[Tuple[float, float, float]], List[Tuple[float, float]], Tuple[float, float, float], str]] = []

        def _resolve_idx(raw_idx: str, total: int) -> Optional[int]:
            if not raw_idx:
                return None
            try:
                val = int(raw_idx)
            except ValueError:
                return None
            idx = (total + val) if val < 0 else (val - 1)
            return idx if 0 <= idx < total else None

        for raw_line in obj_text.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            tag = parts[0]
            if tag == "v" and len(parts) >= 4:
                try:
                    verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
                except ValueError:
                    continue
            elif tag == "vt" and len(parts) >= 3:
                try:
                    u_v = float(parts[1])
                    v_v = float(parts[2]) if flip_v else (1.0 - float(parts[2]))
                    uvs.append((u_v, v_v))
                except ValueError:
                    continue
            elif tag == "vn" and len(parts) >= 4:
                try:
                    normals.append((float(parts[1]), float(parts[2]), float(parts[3])))
                except ValueError:
                    continue
            elif tag == "mtllib" and len(parts) >= 2:
                mtl_textures.update(self._parse_mtl_materials(archive_path, obj_member_path, parts[1], default_ns))
            elif tag == "usemtl" and len(parts) >= 2:
                current_mtl = parts[1]
            elif tag == "f" and len(parts) >= 4:
                face_items: List[Tuple[Tuple[float, float, float], Tuple[float, float], Optional[Tuple[float, float, float]]]] = []
                valid_face = True
                for tok in parts[1:]:
                    segs = tok.split("/")
                    vi = _resolve_idx(segs[0], len(verts))
                    if vi is None:
                        valid_face = False
                        break
                    ti = _resolve_idx(segs[1], len(uvs)) if len(segs) > 1 and segs[1] else None
                    ni = _resolve_idx(segs[2], len(normals)) if len(segs) > 2 and segs[2] else None
                    face_items.append(
                        (
                            verts[vi],
                            uvs[ti] if ti is not None else (0.0, 0.0),
                            normals[ni] if ni is not None else None,
                        )
                    )
                if not valid_face or len(face_items) < 3:
                    continue
                tex_key = (
                    f"#{current_mtl}"
                    if current_mtl and (current_mtl in mtl_textures or (explicit_textures and current_mtl in explicit_textures))
                    else "#texture"
                )
                for tri_i in range(1, len(face_items) - 1):
                    if len(parsed_tris) >= 2000:
                        break
                    a, b, c = face_items[0], face_items[tri_i], face_items[tri_i + 1]
                    explicit_norms = [n for n in (a[2], b[2], c[2]) if n is not None]
                    if explicit_norms:
                        nx = sum(n[0] for n in explicit_norms) / len(explicit_norms)
                        ny = sum(n[1] for n in explicit_norms) / len(explicit_norms)
                        nz = sum(n[2] for n in explicit_norms) / len(explicit_norms)
                    else:
                        ux, uy, uz = b[0][0] - a[0][0], b[0][1] - a[0][1], b[0][2] - a[0][2]
                        vx, vy, vz = c[0][0] - a[0][0], c[0][1] - a[0][1], c[0][2] - a[0][2]
                        nx = uy * vz - uz * vy
                        ny = uz * vx - ux * vz
                        nz = ux * vy - uy * vx
                    nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
                    unit_n = (nx / nlen, ny / nlen, nz / nlen) if nlen > 1e-9 else (0.0, 1.0, 0.0)
                    parsed_tris.append(([a[0], b[0], c[0]], [a[1], b[1], c[1]], unit_n, tex_key))

        if not parsed_tris:
            return mtl_textures, []

        # EN: Normalize unit-scale OBJ coordinates ([0..1] or [-0.5..0.5]) into Minecraft 0..16 block units.
        # JA: ブロック単位（[0..1] や [-0.5..0.5]）で記述された OBJ 頂点群を Minecraft 標準の 0..16 空間へ正規化する。
        xs = [p[0] for tri in parsed_tris for p in tri[0]]
        ys = [p[1] for tri in parsed_tris for p in tri[0]]
        zs = [p[2] for tri in parsed_tris for p in tri[0]]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        min_z, max_z = min(zs), max(zs)
        max_span = max(max_x - min_x, max_y - min_y, max_z - min_z)
        max_abs = max(abs(min_x), abs(max_x), abs(min_y), abs(max_y), abs(min_z), abs(max_z))
        scale_factor = 16.0 if (max_span <= 2.5 and max_abs <= 2.0) else 1.0
        off_x = 8.0 if (scale_factor == 16.0 and min_x < -0.05 and max_x <= 1.05) else 0.0
        off_y = 8.0 if (scale_factor == 16.0 and min_y < -0.05 and max_y <= 1.05) else 0.0
        off_z = 8.0 if (scale_factor == 16.0 and min_z < -0.05 and max_z <= 1.05) else 0.0

        def _tx_pt(pt: Tuple[float, float, float]) -> List[float]:
            return [pt[0] * scale_factor + off_x, pt[1] * scale_factor + off_y, pt[2] * scale_factor + off_z]

        faces_dict: Dict[str, ModelFace] = {}
        fallback_tex = (
            next((f"#{k}" for k in (explicit_textures or {}) if not k.startswith("#")), None)
            or next((f"#{k}" for k in mtl_textures), "#texture")
        )
        for idx, (pts, tri_uvs, unit_n, tex_ref) in enumerate(parsed_tris):
            resolved_ref = tex_ref if tex_ref != "#texture" else fallback_tex
            faces_dict[f"f_{idx}"] = ModelFace(
                texture=resolved_ref,
                uv=[0.0, 0.0, 16.0, 16.0],
                vertices=[_tx_pt(p) for p in pts],
                uv_points=[[u[0], u[1]] for u in tri_uvs],
                normal=[unit_n[0], unit_n[1], unit_n[2]],
            )

        bbox_min = [
            min_x * scale_factor + off_x,
            min_y * scale_factor + off_y,
            min_z * scale_factor + off_z,
        ]
        bbox_max = [
            max_x * scale_factor + off_x,
            max_y * scale_factor + off_y,
            max_z * scale_factor + off_z,
        ]
        if "texture" not in mtl_textures and mtl_textures:
            first_tex = next(iter(mtl_textures.values()))
            mtl_textures.setdefault("texture", first_tex)
        return mtl_textures, [ModelElement(from_pos=bbox_min, to_pos=bbox_max, faces=faces_dict)]

    def _resolve_stage3_dynamic_entity_mesh(self, ns: str, item_id: str) -> Optional[ModelResolutionResult]:
        """
        EN: Stage 3 resolver generating dynamic cuboid mesh for builtin/entity items without static presets.
        JA: 静的プリセットを用いず builtin/entity 対象アイテムの動的直方体メッシュを生成する第3段階リゾルバ。
        """
        item_lower = item_id.lower()
        elements: List[ModelElement] = []
        entity_category = ""
        layer_tints: Dict[int, str] = {}

        if "chest" in item_lower:
            elements = generate_chest_elements("#texture")
            entity_category = "chest"
        elif "shulker" in item_lower:
            elements = generate_shulker_elements("#texture")
            entity_category = "shulker"
        elif "shield" in item_lower:
            elements = generate_shield_elements("#texture")
            entity_category = "shield"
        elif "bed" in item_lower:
            elements = generate_bed_elements("#texture")
            entity_category = "bed"
        elif "banner" in item_lower:
            elements = generate_banner_elements("#texture", tintindex=0)
            entity_category = "banner"
            color_prefix = item_lower.replace("_banner", "")
            if color_prefix in _BANNER_COLORS:
                layer_tints[0] = _BANNER_COLORS[color_prefix]
        elif "head" in item_lower or "skull" in item_lower:
            elements = generate_head_elements(item_lower, "#texture")
            entity_category = "entity"
        elif "decorated_pot" in item_lower:
            elements = generate_decorated_pot_elements("#texture", "#texture")
            entity_category = "decorated_pot"
        elif "conduit" in item_lower:
            elements = generate_conduit_elements("#texture")
            entity_category = "conduit"

        if not elements:
            return None

        # Search index for related entity textures (e.g. assets/{ns}/textures/entity/{category}/...)
        tex_candidates = self._find_assets(ns, "texture", entity_category)
        primary_tex: Optional[TextureSource] = None
        if tex_candidates:
            preferred = item_lower
            if entity_category == "shield":
                preferred = "shield_base_nopattern"
            elif entity_category == "chest" and item_lower == "chest":
                preferred = "normal"
            elif entity_category == "chest" and "ender" in item_lower:
                preferred = "ender"
            elif entity_category == "banner":
                preferred = "banner_base"
            best_cand = next(
                (c for c in tex_candidates if preferred in c["member_path"].lower()),
                tex_candidates[0],
            )
            primary_tex = TextureSource(
                namespace=ns,
                texture_path=best_cand["member_path"],
                archive_path=best_cand["archive_path"],
                member_path=best_cand["member_path"],
            )

        return ModelResolutionResult(
            namespace=ns,
            item_id=item_id,
            resolution_stage=3,
            model_type="dynamic_mesh",
            textures={"texture": primary_tex.member_path} if primary_tex else {},
            primary_texture=primary_tex,
            elements=elements,
            layer_tints=layer_tints,
        )

    def _resolve_stage4_fuzzy_and_bytecode(self, ns: str, item_id: str) -> ModelResolutionResult:
        """
        EN: Stage 4 fallback executing fuzzy index matching and compiled bytecode Constant Pool scanning.
        JA: ファジーインデックス検索およびコンパイル済みバイトコード Constant Pool 走査を行う第4段階フォールバック。
        """
        # 1) Fuzzy match in indexed textures (item/{id}.png, block/{id}.png, or containing id)
        fuzzy_matches = self._find_assets(ns, "texture", item_id)
        primary_tex: Optional[TextureSource] = None

        if fuzzy_matches:
            best_match = next(
                (m for m in fuzzy_matches if m["member_path"].endswith(f"{item_id}.png")), fuzzy_matches[0]
            )
            primary_tex = TextureSource(
                namespace=ns,
                texture_path=best_match["member_path"],
                archive_path=best_match["archive_path"],
                member_path=best_match["member_path"],
            )

        # 2) Bytecode constant pool scan if still unresolved
        if not primary_tex:
            class_assets = self._find_assets(ns, "class", "")
            for c in class_assets[:30]:  # Cap scan at first 30 classes per mod for speed
                raw_bytes = self._read_bytes(c["archive_path"], c["member_path"])
                if not raw_bytes:
                    continue
                extracted_paths = scan_class_for_asset_paths(raw_bytes)
                for ep in extracted_paths:
                    if ep.endswith(".png") and ("item" in ep or "block" in ep or item_id in ep):
                        target_tex = self._find_assets(ns, "texture", ep.split("/")[-1])
                        if target_tex:
                            primary_tex = TextureSource(
                                namespace=ns,
                                texture_path=target_tex[0]["member_path"],
                                archive_path=target_tex[0]["archive_path"],
                                member_path=target_tex[0]["member_path"],
                            )
                            break
                if primary_tex:
                    break

        if _infer_stage4_is_2d_item(ns, item_id, primary_tex):
            layer0 = primary_tex.member_path if primary_tex else f"{ns}:item/{item_id}"
            return ModelResolutionResult(
                namespace=ns,
                item_id=item_id,
                resolution_stage=4,
                model_type="builtin/generated",
                textures={"layer0": layer0},
                primary_texture=primary_tex,
                elements=[],
            )

        layer0 = primary_tex.member_path if primary_tex else f"{ns}:block/{item_id}"
        return ModelResolutionResult(
            namespace=ns,
            item_id=item_id,
            resolution_stage=4,
            model_type="inferred",
            textures={"layer0": layer0},
            primary_texture=primary_tex,
            elements=generate_generic_cuboid(texture_key="#layer0"),
        )

    def _merge_model_hierarchy(
        self, ns: str, root_model: Dict[str, Any], max_depth: int = 10
    ) -> tuple[Dict[str, str], List[ModelElement], Dict[str, Any], bool]:
        """
        EN: Recursively traverse and merge parent model JSON trees, accumulating textures and elements.
        JA: parent モデル JSON 階層を再帰走査・マージし、テクスチャ辞書および直方体定義を蓄積する。
        """
        merged_textures: Dict[str, str] = {}
        merged_elements: List[ModelElement] = []
        display: Dict[str, Any] = {}
        is_builtin = False

        curr_model = root_model
        curr_ns = ns
        depth = 0

        while curr_model and depth < max_depth:
            depth += 1

            # Accumulate textures (child takes precedence over parent; supports 26.x dict texture entries)
            tex_block = curr_model.get("textures", {})
            if isinstance(tex_block, dict):
                for k, v in tex_block.items():
                    if k in merged_textures:
                        continue
                    if isinstance(v, str):
                        merged_textures[k] = v
                    elif isinstance(v, dict) and isinstance(v.get("sprite"), str):
                        merged_textures[k] = v["sprite"]

            # Accumulate display transforms
            disp_block = curr_model.get("display", {})
            if isinstance(disp_block, dict):
                for k, v in disp_block.items():
                    if k not in display:
                        display[k] = v

            # Elements (child elements override parent elements completely)
            if not merged_elements and "elements" in curr_model and isinstance(curr_model["elements"], list):
                merged_elements = self._parse_json_elements(curr_model["elements"])

            parent_ref = curr_model.get("parent")
            if not parent_ref or not isinstance(parent_ref, str):
                break

            if parent_ref == "builtin/entity" or parent_ref.startswith("builtin/entity"):
                is_builtin = True
                break

            if parent_ref == "builtin/generated" or parent_ref.startswith("builtin/"):
                break

            if ":" in parent_ref:
                curr_ns = parent_ref.split(":", 1)[0].lower() or curr_ns
            curr_model = self._resolve_model_by_ref(curr_ns, parent_ref)
            if curr_model is None and curr_ns != "minecraft" and ":" not in parent_ref:
                curr_ns = "minecraft"
                curr_model = self._resolve_model_by_ref("minecraft", parent_ref)

        # Resolve texture variables (e.g. "#layer0" -> "minecraft:item/stick")
        resolved_textures = self._resolve_texture_variables(merged_textures)
        return resolved_textures, merged_elements, display, is_builtin

    def _resolve_texture_variables(self, textures: Dict[str, str]) -> Dict[str, str]:
        """
        EN: Resolve internal Minecraft texture variable references like #all or #layer0.
        JA: #all や #layer0 などの Minecraft 内部テクスチャ変数参照を解決する。
        """
        resolved = dict(textures)
        changed = True
        iterations = 0
        while changed and iterations < 5:
            changed = False
            iterations += 1
            for k, v in resolved.items():
                if v.startswith("#"):
                    target_key = v[1:]
                    if target_key in resolved and not resolved[target_key].startswith("#"):
                        resolved[k] = resolved[target_key]
                        changed = True
        return resolved

    def _resolve_model_by_ref(self, default_ns: str, model_ref: str) -> Optional[Dict[str, Any]]:
        """
        EN: Load referenced model JSON by namespace and resource location path.
        JA: 名前空間とリソースパス参照から対象モデル JSON をロードする。
        """
        clean_ref = model_ref.strip()
        ns = default_ns
        path = clean_ref
        if ":" in clean_ref:
            ns, path = clean_ref.split(":", 1)
            ns = ns.lower()

        candidate_paths = [
            f"assets/{ns}/models/{path}.json",
            f"assets/{ns}/items/{path}.json",
            f"assets/{ns}/{path}.json",
        ]

        for cand in candidate_paths:
            assets = self._find_assets(ns, "model", cand)
            if assets:
                best = self._pick_best_asset(assets, cand)
                return self._load_json(best["archive_path"], best["member_path"])

        return None

    def _resolve_primary_texture(self, default_ns: str, textures: Dict[str, str]) -> Optional[TextureSource]:
        """
        EN: Determine primary texture source from resolved model texture dictionary.
        JA: 解決されたモデルテクスチャ辞書からプライマリテクスチャソースを特定する。
        """
        if not textures:
            return None

        priority_keys = ["layer0", "texture", "all", "front", "side", "top", "end", "particle"]
        chosen_val: Optional[str] = None

        for pk in priority_keys:
            if pk in textures and not textures[pk].startswith("#"):
                chosen_val = textures[pk]
                break

        if not chosen_val:
            chosen_val = next((v for v in textures.values() if not v.startswith("#")), None)

        if not chosen_val:
            return None

        clean_tex = chosen_val.strip().replace("\\", "/")
        ns = default_ns
        if clean_tex.lower().startswith("assets/"):
            parts = clean_tex.split("/", 3)
            if len(parts) >= 4:
                ns = parts[1].lower()
                clean_tex = parts[3]
        elif ":" in clean_tex:
            ns, clean_tex = clean_tex.split(":", 1)
            ns = ns.lower()

        if clean_tex.lower().startswith("textures/"):
            clean_tex = clean_tex[len("textures/") :]
        if clean_tex.lower().endswith((".png", ".tga")):
            clean_tex = clean_tex[:-4]

        # EN: Search .png before .tga across Java assets and Bedrock pack layouts so TGA-only packs still resolve.
        # JA: .png を優先しつつ .tga や統合版パス構造も探索し、TGA のみのリソースパックでも主テクスチャを解決する。
        for ext in (".png", ".tga"):
            target_member = f"assets/{ns}/textures/{clean_tex}{ext}"
            candidates = self._find_assets(ns, "texture", target_member)
            if not candidates:
                bedrock_member = f"textures/{clean_tex}{ext}"
                candidates = self._find_assets(ns, "texture", bedrock_member)
            if not candidates:
                fname = clean_tex.split("/")[-1] + ext
                candidates = self._find_assets(ns, "texture", fname)

            if candidates:
                best = self._pick_best_asset(candidates, target_member)
                return TextureSource(
                    namespace=ns,
                    texture_path=best["member_path"],
                    archive_path=best["archive_path"],
                    member_path=best["member_path"],
                )

        return None

    def _parse_json_elements(self, raw_elements: List[Dict[str, Any]]) -> List[ModelElement]:
        """
        EN: Parse JSON elements array into structured ModelElement instances.
        JA: JSON の elements 配列を構造化された ModelElement インスタンス群にパースする。
        """
        elements: List[ModelElement] = []
        for e in raw_elements:
            if not isinstance(e, dict):
                continue
            fp = [float(x) for x in e.get("from", [0.0, 0.0, 0.0])[:3]]
            tp = [float(x) for x in e.get("to", [16.0, 16.0, 16.0])[:3]]
            faces_dict: Dict[str, ModelFace] = {}
            for fname, fval in e.get("faces", {}).items():
                if isinstance(fval, dict):
                    raw_uv = fval.get("uv")
                    uv_vals = (
                        [float(u) for u in raw_uv[:4]]
                        if isinstance(raw_uv, list) and len(raw_uv) >= 4
                        else _default_face_uv(fname, fp, tp)
                    )
                    faces_dict[fname] = ModelFace(
                        texture=str(fval.get("texture", "#texture")),
                        uv=uv_vals,
                        cullface=fval.get("cullface"),
                        rotation=int(fval.get("rotation", 0)),
                        tintindex=fval.get("tintindex"),
                    )
            elements.append(
                ModelElement(
                    from_pos=fp,
                    to_pos=tp,
                    faces=faces_dict,
                    rotation=e.get("rotation"),
                    shade=bool(e.get("shade", True)),
                )
            )
        return elements

    def _parse_geckolib_geometry(self, geo_json: Dict[str, Any]) -> List[ModelElement]:
        """
        EN: Convert GeckoLib bone cube geometries into standard ModelElement cuboids.
        JA: GeckoLib のボーン内キューブ定義を標準の ModelElement 直方体群へ変換する。
        """
        elements: List[ModelElement] = []
        # Support both format_version 1.12.0 format (minecraft:geometry) and legacy format
        geos = geo_json.get("minecraft:geometry", geo_json.get("geometry", []))
        if isinstance(geos, dict):
            geos = [geos]

        for g in geos:
            if not isinstance(g, dict):
                continue
            bones = g.get("bones", [])
            for b in bones:
                if not isinstance(b, dict):
                    continue
                cubes = b.get("cubes", [])
                for c in cubes:
                    if not isinstance(c, dict):
                        continue
                    origin = c.get("origin", [0.0, 0.0, 0.0])
                    size = c.get("size", [16.0, 16.0, 16.0])
                    if len(origin) >= 3 and len(size) >= 3:
                        fp = [float(origin[0]), float(origin[1]), float(origin[2])]
                        tp = [fp[0] + float(size[0]), fp[1] + float(size[1]), fp[2] + float(size[2])]
                        elements.extend(generate_generic_cuboid(fp, tp, "#texture"))
        return elements

    def _load_json(self, archive_path: str, member_path: str) -> Optional[Dict[str, Any]]:
        """
        EN: Read and parse JSON content directly from archive member stream without disk extraction.
        JA: ディスク展開を行わずアーカイブストリームから直接 JSON をパースして取得する。
        """
        raw = self._read_bytes(archive_path, member_path)
        if not raw:
            return None
        try:
            val = json.loads(raw.decode("utf-8", errors="replace"))
            return val if isinstance(val, dict) else None
        except Exception:  # noqa: BLE001
            return None
