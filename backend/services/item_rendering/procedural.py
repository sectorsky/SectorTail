# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Procedural pixel-art texture and sprite synthesis for Minecraft block and item fallbacks.
JA: Minecraft ブロックおよびアイテムのフォールバック用プロシージャルピクセルアート合成エンジン。
"""

from __future__ import annotations

import hashlib
from typing import Optional, Tuple

from PIL import Image, ImageDraw

_MATERIAL_PALETTES = {
    "dirt": (134, 96, 67),
    "grass": (125, 179, 74),
    "leaf": (89, 134, 38),
    "stone": (128, 128, 128),
    "deepslate": (70, 70, 75),
    "iron": (216, 216, 216),
    "gold": (250, 214, 55),
    "diamond": (77, 238, 234),
    "emerald": (23, 221, 98),
    "redstone": (235, 34, 34),
    "lapis": (35, 78, 182),
    "coal": (45, 45, 45),
    "copper": (194, 107, 78),
    "netherite": (68, 58, 59),
    "wood": (160, 115, 65),
    "log": (150, 105, 55),
    "planks": (175, 130, 80),
    "potion": (220, 60, 180),
    "apple": (210, 40, 40),
    "bread": (195, 140, 60),
    "water": (45, 100, 220),
    "lava": (235, 105, 20),
}


def get_material_color(item_id: str) -> Tuple[int, int, int]:
    """
    EN: Derive deterministic Minecraft-aesthetic base RGB color from item identifier.
    JA: アイテム識別子から決定論的な Minecraft 風ベース RGB カラーを算出する。
    """
    clean = item_id.lower().replace("minecraft:", "")
    for key, color in _MATERIAL_PALETTES.items():
        if key in clean:
            return color

    digest = hashlib.md5(clean.encode("utf-8")).digest()
    r = 90 + (digest[0] % 120)
    g = 90 + (digest[1] % 120)
    b = 90 + (digest[2] % 120)
    return (r, g, b)


def _adjust_color(base: Tuple[int, int, int], factor: float) -> Tuple[int, int, int]:
    """
    EN: Scale RGB values by lighting factor clamped between 0 and 255.
    JA: RGB 各値を 0 から 255 の範囲に収めながら光量乗数で増減調整する。
    """
    return (
        max(0, min(255, int(base[0] * factor))),
        max(0, min(255, int(base[1] * factor))),
        max(0, min(255, int(base[2] * factor))),
    )


def generate_procedural_texture(item_id: str) -> Image.Image:
    """
    EN: Generate 16x16 pixel-art block face texture with bevel shading and surface grain.
    JA: 面取り陰影と表面テクスチャ粒状感を持つ 16x16 ピクセルアートブロック面を生成する。
    """
    base_rgb = get_material_color(item_id)
    img = Image.new("RGBA", (16, 16), (base_rgb[0], base_rgb[1], base_rgb[2], 255))
    pixels = img.load()

    digest = hashlib.md5(item_id.encode("utf-8")).digest()

    light = _adjust_color(base_rgb, 1.25)
    dark = _adjust_color(base_rgb, 0.75)

    # 1) Top and Left bevel border highlight
    for x in range(16):
        pixels[x, 0] = (light[0], light[1], light[2], 255)
    for y in range(16):
        pixels[0, y] = (light[0], light[1], light[2], 255)

    # 2) Bottom and Right bevel border shadow
    for x in range(16):
        pixels[x, 15] = (dark[0], dark[1], dark[2], 255)
    for y in range(16):
        pixels[15, y] = (dark[0], dark[1], dark[2], 255)

    # 3) Inner surface pseudo-random grain
    for y in range(1, 15):
        for x in range(1, 15):
            idx = (y * 14 + x) % len(digest)
            variation = ((digest[idx] % 5) - 2) * 0.08
            pv = _adjust_color(base_rgb, 1.0 + variation)
            pixels[x, y] = (pv[0], pv[1], pv[2], 255)

    return img


def generate_procedural_sprite(item_id: str, tint_rgb: Optional[Tuple[int, int, int]] = None) -> Image.Image:
    """
    EN: Generate stylized 16x16 2D item sprite guaranteeing non-transparent output.
    JA: 完全な非透明出力を保証しながら様式化された 16x16 2D アイテムスプライトを生成する。
    """
    base_rgb = tint_rgb or get_material_color(item_id)
    clean = item_id.lower().replace("minecraft:", "")
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    handle_color = (130, 90, 50, 255)
    blade_color = (base_rgb[0], base_rgb[1], base_rgb[2], 255)
    highlight = _adjust_color(base_rgb, 1.3)
    highlight_color = (highlight[0], highlight[1], highlight[2], 255)

    is_sword = any(k in clean for k in ("sword", "blade", "dagger"))
    is_tool = any(k in clean for k in ("pickaxe", "axe", "shovel", "hoe"))
    is_armor = any(k in clean for k in ("helmet", "chestplate", "leggings", "boots"))

    if is_sword:
        # Diagonal sword blade and hilt
        draw.line([(2, 13), (4, 11)], fill=handle_color, width=1)
        draw.line([(3, 11), (5, 13)], fill=(80, 80, 80, 255), width=1)
        draw.line([(5, 10), (13, 2)], fill=blade_color, width=2)
        draw.point((13, 2), fill=highlight_color)
    elif is_tool:
        # Diagonal tool handle + head arc
        draw.line([(3, 13), (12, 4)], fill=handle_color, width=1)
        draw.arc([8, 1, 15, 8], start=180, end=360, fill=blade_color, width=2)
    elif is_armor:
        # Armor silhouette outline
        draw.rounded_rectangle([3, 2, 12, 13], radius=2, fill=blade_color, outline=highlight_color)
    else:
        # Rounded standard item shape
        draw.rounded_rectangle([3, 3, 12, 12], radius=3, fill=blade_color, outline=highlight_color)

    return img
