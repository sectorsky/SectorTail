"""
EN: Bundled fallback translation dictionary for standard vanilla Minecraft items, blocks, and enchantments.
JA: 標準バニラ Minecraft アイテム、ブロック、およびエンチャント用の組み込みフォールバック翻訳辞書。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional

_LANG_DIR = Path(__file__).resolve().parent / "lang"
_LOADED_JA_JP: Optional[Dict[str, str]] = None
_LOADED_EN_US: Optional[Dict[str, str]] = None


def _load_json_lang(filename: str) -> Dict[str, str]:
    """
    EN: Safely load official Minecraft translation JSON from bundled assets directory.
    JA: 組み込みアセットディレクトリから公式 Minecraft 翻訳 JSON を安全にロードする。
    """
    path = _LANG_DIR / filename
    if path.is_file():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {}
    return {}


def _get_ja_jp_dict() -> Dict[str, str]:
    """
    EN: Retrieve cached or loaded ja_jp official translation dictionary.
    JA: キャッシュ済みまたは新規ロードされた ja_jp 公式翻訳辞書を取得する。
    """
    global _LOADED_JA_JP
    if _LOADED_JA_JP is None:
        _LOADED_JA_JP = _load_json_lang("ja_jp.json")
    return _LOADED_JA_JP


def _get_en_us_dict() -> Dict[str, str]:
    """
    EN: Retrieve cached or loaded en_us official translation dictionary.
    JA: キャッシュ済みまたは新規ロードされた en_us 公式翻訳辞書を取得する。
    """
    global _LOADED_EN_US
    if _LOADED_EN_US is None:
        _LOADED_EN_US = _load_json_lang("en_us.json")
    return _LOADED_EN_US


_VANILLA_JA_JP: Dict[str, str] = {
    # Swords & Tools
    "item.minecraft.wooden_sword": "木の剣",
    "item.minecraft.stone_sword": "石の剣",
    "item.minecraft.iron_sword": "鉄の剣",
    "item.minecraft.golden_sword": "金の剣",
    "item.minecraft.diamond_sword": "ダイヤの剣",
    "item.minecraft.netherite_sword": "ネザライトの剣",
    "item.minecraft.wooden_pickaxe": "木のツルハシ",
    "item.minecraft.stone_pickaxe": "石のツルハシ",
    "item.minecraft.iron_pickaxe": "鉄のツルハシ",
    "item.minecraft.golden_pickaxe": "金のツルハシ",
    "item.minecraft.diamond_pickaxe": "ダイヤのツルハシ",
    "item.minecraft.netherite_pickaxe": "ネザライトのツルハシ",
    "item.minecraft.wooden_axe": "木の斧",
    "item.minecraft.stone_axe": "石の斧",
    "item.minecraft.iron_axe": "鉄の斧",
    "item.minecraft.golden_axe": "金の斧",
    "item.minecraft.diamond_axe": "ダイヤの斧",
    "item.minecraft.netherite_axe": "ネザライトの斧",
    "item.minecraft.wooden_shovel": "木のシャベル",
    "item.minecraft.stone_shovel": "石のシャベル",
    "item.minecraft.iron_shovel": "鉄のシャベル",
    "item.minecraft.golden_shovel": "金のシャベル",
    "item.minecraft.diamond_shovel": "ダイヤのシャベル",
    "item.minecraft.netherite_shovel": "ネザライトのシャベル",
    "item.minecraft.wooden_hoe": "木のクワ",
    "item.minecraft.stone_hoe": "石のクワ",
    "item.minecraft.iron_hoe": "鉄のクワ",
    "item.minecraft.golden_hoe": "金のクワ",
    "item.minecraft.diamond_hoe": "ダイヤのクワ",
    "item.minecraft.netherite_hoe": "ネザライトのクワ",
    "item.minecraft.bow": "弓",
    "item.minecraft.crossbow": "クロスボウ",
    "item.minecraft.arrow": "矢",
    "item.minecraft.shield": "盾",
    "item.minecraft.trident": "トライデント",
    "item.minecraft.elytra": "エリトラ",
    "item.minecraft.shears": "ハサミ",
    "item.minecraft.flint_and_steel": "火打石と打ち金",
    "item.minecraft.fishing_rod": "釣竿",
    # Armor
    "item.minecraft.leather_helmet": "革の帽子",
    "item.minecraft.leather_chestplate": "革の上着",
    "item.minecraft.leather_leggings": "革のズボン",
    "item.minecraft.leather_boots": "革のブーツ",
    "item.minecraft.iron_helmet": "鉄のヘルメット",
    "item.minecraft.iron_chestplate": "鉄のチェストプレート",
    "item.minecraft.iron_leggings": "鉄のレギンス",
    "item.minecraft.iron_boots": "鉄のブーツ",
    "item.minecraft.golden_helmet": "金のヘルメット",
    "item.minecraft.golden_chestplate": "金のチェストプレート",
    "item.minecraft.golden_leggings": "金のレギンス",
    "item.minecraft.golden_boots": "金のブーツ",
    "item.minecraft.diamond_helmet": "ダイヤのヘルメット",
    "item.minecraft.diamond_chestplate": "ダイヤのチェストプレート",
    "item.minecraft.diamond_leggings": "ダイヤのレギンス",
    "item.minecraft.diamond_boots": "ダイヤのブーツ",
    "item.minecraft.netherite_helmet": "ネザライトのヘルメット",
    "item.minecraft.netherite_chestplate": "ネザライトのチェストプレート",
    "item.minecraft.netherite_leggings": "ネザライトのレギンス",
    "item.minecraft.netherite_boots": "ネザライトのブーツ",
    # Materials & Minerals
    "item.minecraft.stick": "棒",
    "item.minecraft.coal": "石炭",
    "item.minecraft.charcoal": "木炭",
    "item.minecraft.raw_iron": "鉄の原石",
    "item.minecraft.iron_ingot": "鉄インゴット",
    "item.minecraft.raw_gold": "金の原石",
    "item.minecraft.gold_ingot": "金インゴット",
    "item.minecraft.gold_nugget": "金塊",
    "item.minecraft.diamond": "ダイヤモンド",
    "item.minecraft.emerald": "エメラルド",
    "item.minecraft.netherite_ingot": "ネザライトインゴット",
    "item.minecraft.netherite_scrap": "ネザライトの欠片",
    "item.minecraft.redstone": "レッドストーンダスト",
    "item.minecraft.lapis_lazuli": "ラピスラズリ",
    "item.minecraft.copper_ingot": "銅インゴット",
    "item.minecraft.amethyst_shard": "アメジストの欠片",
    "item.minecraft.string": "糸",
    "item.minecraft.feather": "羽根",
    "item.minecraft.gunpowder": "火薬",
    "item.minecraft.wheat": "コムギ",
    "item.minecraft.flint": "火打石",
    "item.minecraft.leather": "革",
    "item.minecraft.brick": "レンガ",
    "item.minecraft.nether_star": "ネザースター",
    "item.minecraft.ender_pearl": "エンダーパール",
    "item.minecraft.eye_of_ender": "エンダーアイ",
    "item.minecraft.experience_bottle": "エンチャントの瓶",
    # Food
    "item.minecraft.apple": "リンゴ",
    "item.minecraft.golden_apple": "金色のリンゴ",
    "item.minecraft.enchanted_golden_apple": "エンチャントされた金色のリンゴ",
    "item.minecraft.bread": "パン",
    "item.minecraft.cooked_beef": "ステーキ",
    "item.minecraft.cooked_porkchop": "焼き豚",
    "item.minecraft.cooked_chicken": "焼き鳥",
    "item.minecraft.golden_carrot": "金のニンジン",
    # Blocks
    "block.minecraft.stone": "石",
    "block.minecraft.granite": "花崗岩",
    "block.minecraft.diorite": "閃緑岩",
    "block.minecraft.andesite": "安山岩",
    "block.minecraft.grass_block": "草ブロック",
    "block.minecraft.dirt": "土",
    "block.minecraft.cobblestone": "丸石",
    "block.minecraft.oak_planks": "オークの板材",
    "block.minecraft.bedrock": "岩盤",
    "block.minecraft.sand": "砂",
    "block.minecraft.gravel": "砂利",
    "block.minecraft.glass": "ガラス",
    "block.minecraft.obsidian": "黒曜石",
    "block.minecraft.torch": "松明",
    "block.minecraft.chest": "チェスト",
    "block.minecraft.trapped_chest": "トラップチェスト",
    "block.minecraft.ender_chest": "エンダーチェスト",
    "block.minecraft.shulker_box": "シュルカーボックス",
    "block.minecraft.crafting_table": "作業台",
    "block.minecraft.furnace": "かまど",
    "block.minecraft.anvil": "金床",
    # Potions & Effects
    "item.minecraft.potion": "ポーション",
    "item.minecraft.splash_potion": "スプラッシュポーション",
    "item.minecraft.lingering_potion": "残留ポーション",
    "item.minecraft.tipped_arrow": "効能付きの矢",
    "item.minecraft.potion.effect.empty": "効果なしのポーション",
    "item.minecraft.potion.effect.water": "水入り瓶",
    "item.minecraft.potion.effect.healing": "治癒のポーション",
    "item.minecraft.potion.effect.swiftness": "俊敏のポーション",
    "item.minecraft.potion.effect.slowness": "鈍化のポーション",
    "item.minecraft.potion.effect.strength": "力のポーション",
    "item.minecraft.potion.effect.regeneration": "再生のポーション",
    "item.minecraft.potion.effect.invisibility": "透明化のポーション",
    "item.minecraft.potion.effect.night_vision": "暗視のポーション",
    "item.minecraft.potion.effect.fire_resistance": "耐火のポーション",
    "item.minecraft.potion.effect.poison": "毒のポーション",
    "item.minecraft.potion.effect.weakness": "弱化のポーション",
    "item.minecraft.potion.effect.slow_falling": "低速落下のポーション",
    # Enchantments
    "enchantment.minecraft.protection": "ダメージ軽減",
    "enchantment.minecraft.fire_protection": "火炎耐性",
    "enchantment.minecraft.feather_falling": "落下耐性",
    "enchantment.minecraft.blast_protection": "爆発耐性",
    "enchantment.minecraft.projectile_protection": "飛び道具耐性",
    "enchantment.minecraft.respiration": "水中呼吸",
    "enchantment.minecraft.aqua_affinity": "水中採掘",
    "enchantment.minecraft.thorns": "棘の鎧",
    "enchantment.minecraft.depth_strider": "水中歩行",
    "enchantment.minecraft.frost_walker": "氷渡り",
    "enchantment.minecraft.binding_curse": "束縛の呪い",
    "enchantment.minecraft.soul_speed": "ソウルスピード",
    "enchantment.minecraft.swift_sneak": "スニーク速度上昇",
    "enchantment.minecraft.sharpness": "ダメージ増加",
    "enchantment.minecraft.smite": "アンデッド特効",
    "enchantment.minecraft.bane_of_arthropods": "虫特効",
    "enchantment.minecraft.knockback": "ノックバック",
    "enchantment.minecraft.fire_aspect": "火属性",
    "enchantment.minecraft.looting": "ドロップ増加",
    "enchantment.minecraft.sweeping": "範囲ダメージ増加",
    "enchantment.minecraft.efficiency": "効率強化",
    "enchantment.minecraft.silk_touch": "シルクタッチ",
    "enchantment.minecraft.unbreaking": "耐久力",
    "enchantment.minecraft.fortune": "幸運",
    "enchantment.minecraft.power": "射撃ダメージ増加",
    "enchantment.minecraft.punch": "パンチ",
    "enchantment.minecraft.flame": "フレイム",
    "enchantment.minecraft.infinity": "無限",
    "enchantment.minecraft.luck_of_the_sea": "宝釣り",
    "enchantment.minecraft.lure": "入れ食い",
    "enchantment.minecraft.loyalty": "忠誠",
    "enchantment.minecraft.impaling": "水生特効",
    "enchantment.minecraft.riptide": "激流",
    "enchantment.minecraft.channeling": "召雷",
    "enchantment.minecraft.multishot": "拡散",
    "enchantment.minecraft.quick_charge": "高速装填",
    "enchantment.minecraft.piercing": "貫通",
    "enchantment.minecraft.mending": "修繕",
    "enchantment.minecraft.vanishing_curse": "消滅の呪い",
    # Enchantment levels
    "enchantment.level.1": "I",
    "enchantment.level.2": "II",
    "enchantment.level.3": "III",
    "enchantment.level.4": "IV",
    "enchantment.level.5": "V",
}

_VANILLA_EN_US: Dict[str, str] = {
    "item.minecraft.potion.effect.healing": "Potion of Healing",
    "item.minecraft.potion.effect.harming": "Potion of Harming",
    "item.minecraft.potion.effect.swiftness": "Potion of Swiftness",
    "item.minecraft.potion.effect.slowness": "Potion of Slowness",
    "item.minecraft.potion.effect.strength": "Potion of Strength",
    "item.minecraft.potion.effect.regeneration": "Potion of Regeneration",
    "item.minecraft.potion.effect.invisibility": "Potion of Invisibility",
    "item.minecraft.potion.effect.leaping": "Potion of Leaping",
    "item.minecraft.potion.effect.fire_resistance": "Potion of Fire Resistance",
    "item.minecraft.potion.effect.water_breathing": "Potion of Water Breathing",
    "item.minecraft.potion.effect.night_vision": "Potion of Night Vision",
    "item.minecraft.potion.effect.poison": "Potion of Poison",
    "item.minecraft.potion.effect.weakness": "Potion of Weakness",
    "item.minecraft.potion.effect.slow_falling": "Potion of Slow Falling",
    "item.minecraft.potion.effect.turtle_master": "Potion of the Turtle Master",
}


def get_vanilla_fallback_translation(key: str, locale: str = "ja_jp") -> Optional[str]:
    """
    EN: Retrieve bundled vanilla Minecraft translation value by translation key and locale.
    JA: 翻訳キーとロケールから組み込みのバニラ Minecraft 翻訳値を取得する。
    """
    clean_locale = (locale or "").lower().replace("-", "_")
    if clean_locale.startswith("ja"):
        ja_dict = _get_ja_jp_dict()
        if key in ja_dict:
            return ja_dict[key]
        return _VANILLA_JA_JP.get(key)
    if clean_locale.startswith("en"):
        en_dict = _get_en_us_dict()
        if key in en_dict:
            return en_dict[key]
        if key in _VANILLA_EN_US:
            return _VANILLA_EN_US[key]
        if key.startswith("item.minecraft.") or key.startswith("block.minecraft."):
            name_part = key.split(".")[-1]
            return name_part.replace("_", " ").title()
        if key.startswith("enchantment.minecraft."):
            name_part = key.split(".")[-1]
            return name_part.replace("_", " ").title()
    return None
