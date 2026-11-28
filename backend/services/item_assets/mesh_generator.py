# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Dynamic 3D cuboid mesh generator for Minecraft builtin/entity item models without fixed static presets.
JA: 固定プリセットを用いず builtin/entity 対象アイテムの 3D 直方体メッシュを動的構築するジェネレーター。
"""

from __future__ import annotations

from typing import Dict, List

from services.item_assets.types import ModelElement, ModelFace


def _entity_box_uvs(
    u: float,
    v: float,
    w: float,
    h: float,
    d: float,
    tex_w: float,
    tex_h: float,
    texture_key: str = "#texture",
    tintindex: int = -1,
) -> Dict[str, ModelFace]:
    """
    EN: Convert Minecraft Entity Box UV layout (u, v, w, h, d) into 0..16 ModelFace definitions.
    JA: Minecraft エンティティのボックス UV 展開座標 (u, v, w, h, d) を 0..16 空間の ModelFace 群へ変換する。
    """
    sx = 16.0 / tex_w
    sy = 16.0 / tex_h
    uvs = {
        "east": [u * sx, (v + d) * sy, (u + d) * sx, (v + d + h) * sy],
        "north": [(u + d) * sx, (v + d) * sy, (u + d + w) * sx, (v + d + h) * sy],
        "west": [(u + d + w) * sx, (v + d) * sy, (u + d + w + d) * sx, (v + d + h) * sy],
        "south": [(u + d + w + d) * sx, (v + d) * sy, (u + d + w + d + w) * sx, (v + d + h) * sy],
        "up": [(u + d) * sx, v * sy, (u + d + w) * sx, (v + d) * sy],
        "down": [(u + d + w) * sx, v * sy, (u + d + w + w) * sx, (v + d) * sy],
    }
    return {fname: ModelFace(texture=texture_key, uv=uv, tintindex=tintindex) for fname, uv in uvs.items()}


def generate_chest_elements(texture_key: str = "#texture") -> List[ModelElement]:
    """
    EN: Dynamically construct 3D cuboid elements for single chest (base, lid, and lock latch).
    JA: 単体チェスト用の 3D 直方体エレメント（底部・蓋・留め具）を動的に構築する。
    """
    # 1) Base body
    base = ModelElement(
        from_pos=[1.0, 0.0, 1.0],
        to_pos=[15.0, 10.0, 15.0],
        faces={
            "north": ModelFace(texture=texture_key, uv=[3.5, 8.25, 7.0, 10.75]),
            "south": ModelFace(texture=texture_key, uv=[10.5, 8.25, 14.0, 10.75]),
            "west": ModelFace(texture=texture_key, uv=[7.0, 8.25, 10.5, 10.75]),
            "east": ModelFace(texture=texture_key, uv=[0.0, 8.25, 3.5, 10.75]),
            "up": ModelFace(texture=texture_key, uv=[3.5, 4.75, 7.0, 8.25]),
            "down": ModelFace(texture=texture_key, uv=[7.0, 4.75, 10.5, 8.25]),
        },
    )
    # 2) Lid
    lid = ModelElement(
        from_pos=[1.0, 9.0, 1.0],
        to_pos=[15.0, 14.0, 15.0],
        faces={
            "north": ModelFace(texture=texture_key, uv=[3.5, 3.5, 7.0, 4.75]),
            "south": ModelFace(texture=texture_key, uv=[10.5, 3.5, 14.0, 4.75]),
            "west": ModelFace(texture=texture_key, uv=[7.0, 3.5, 10.5, 4.75]),
            "east": ModelFace(texture=texture_key, uv=[0.0, 3.5, 3.5, 4.75]),
            "up": ModelFace(texture=texture_key, uv=[3.5, 0.0, 7.0, 3.5]),
            "down": ModelFace(texture=texture_key, uv=[7.0, 0.0, 10.5, 3.5]),
        },
    )
    # 3) Latch
    latch = ModelElement(
        from_pos=[7.0, 7.0, 0.0],
        to_pos=[9.0, 11.0, 1.0],
        faces={
            "north": ModelFace(texture=texture_key, uv=[0.25, 0.25, 0.75, 1.25]),
            "south": ModelFace(texture=texture_key, uv=[0.25, 0.25, 0.75, 1.25]),
            "west": ModelFace(texture=texture_key, uv=[0.0, 0.25, 0.25, 1.25]),
            "east": ModelFace(texture=texture_key, uv=[0.75, 0.25, 1.0, 1.25]),
            "up": ModelFace(texture=texture_key, uv=[0.25, 0.0, 0.75, 0.25]),
            "down": ModelFace(texture=texture_key, uv=[0.25, 0.0, 0.75, 0.25]),
        },
    )
    return [base, lid, latch]


def generate_shulker_elements(texture_key: str = "#texture") -> List[ModelElement]:
    """
    EN: Dynamically construct 3D cuboid elements for a shulker box (bottom and top shells).
    JA: シュルカーボックス用の 3D 直方体エレメント（下部殻・上部殻）を動的に構築する。
    """
    bottom = ModelElement(
        from_pos=[0.0, 0.0, 0.0],
        to_pos=[16.0, 8.0, 16.0],
        faces={
            "north": ModelFace(texture=texture_key, uv=[0.0, 8.0, 4.0, 10.0]),
            "south": ModelFace(texture=texture_key, uv=[4.0, 8.0, 8.0, 10.0]),
            "west": ModelFace(texture=texture_key, uv=[8.0, 8.0, 12.0, 10.0]),
            "east": ModelFace(texture=texture_key, uv=[12.0, 8.0, 16.0, 10.0]),
            "up": ModelFace(texture=texture_key, uv=[4.0, 4.0, 8.0, 8.0]),
            "down": ModelFace(texture=texture_key, uv=[8.0, 4.0, 12.0, 8.0]),
        },
    )
    top = ModelElement(
        from_pos=[0.0, 8.0, 0.0],
        to_pos=[16.0, 16.0, 16.0],
        faces={
            "north": ModelFace(texture=texture_key, uv=[0.0, 4.0, 4.0, 6.0]),
            "south": ModelFace(texture=texture_key, uv=[4.0, 4.0, 8.0, 6.0]),
            "west": ModelFace(texture=texture_key, uv=[8.0, 4.0, 12.0, 6.0]),
            "east": ModelFace(texture=texture_key, uv=[12.0, 4.0, 16.0, 6.0]),
            "up": ModelFace(texture=texture_key, uv=[4.0, 0.0, 8.0, 4.0]),
            "down": ModelFace(texture=texture_key, uv=[8.0, 0.0, 12.0, 4.0]),
        },
    )
    return [bottom, top]


def generate_shield_elements(texture_key: str = "#texture") -> List[ModelElement]:
    """
    EN: Dynamically construct 3D cuboid elements for a shield (plate and grip handle) matching 64x64 entity UV.
    JA: 64x64 エンティティ UV に準拠した盾用 3D 直方体エレメント（防護板および把手部）を動的に構築する。
    """
    plate = ModelElement(
        from_pos=[2.0, 0.0, 7.5],
        to_pos=[14.0, 22.0, 8.5],
        faces=_entity_box_uvs(0.0, 0.0, 12.0, 22.0, 1.0, 64.0, 64.0, texture_key=texture_key),
    )
    handle = ModelElement(
        from_pos=[7.0, 8.0, 8.5],
        to_pos=[9.0, 14.0, 14.5],
        faces=_entity_box_uvs(26.0, 0.0, 2.0, 6.0, 6.0, 64.0, 64.0, texture_key=texture_key),
    )
    return [plate, handle]


def generate_bed_elements(texture_key: str = "#texture") -> List[ModelElement]:
    """
    EN: Dynamically construct 3D cuboid elements for a bed (mattress cushion and 4 legs).
    JA: ベッド用の 3D 直方体エレメント（マットレス部および4脚）を動的に構築する。
    """
    mattress = ModelElement(
        from_pos=[0.0, 3.0, 0.0],
        to_pos=[16.0, 9.0, 16.0],
        faces={
            "north": ModelFace(texture=texture_key, uv=[0.0, 7.0, 4.0, 8.5]),
            "south": ModelFace(texture=texture_key, uv=[4.0, 7.0, 8.0, 8.5]),
            "west": ModelFace(texture=texture_key, uv=[8.0, 7.0, 12.0, 8.5]),
            "east": ModelFace(texture=texture_key, uv=[12.0, 7.0, 16.0, 8.5]),
            "up": ModelFace(texture=texture_key, uv=[4.0, 3.0, 8.0, 7.0]),
            "down": ModelFace(texture=texture_key, uv=[8.0, 3.0, 12.0, 7.0]),
        },
    )
    legs: List[ModelElement] = []
    leg_coords = [
        ([0.0, 0.0, 0.0], [3.0, 3.0, 3.0]),
        ([13.0, 0.0, 0.0], [16.0, 3.0, 3.0]),
        ([0.0, 0.0, 13.0], [3.0, 3.0, 16.0]),
        ([13.0, 0.0, 13.0], [16.0, 3.0, 16.0]),
    ]
    for from_pos, to_pos in leg_coords:
        legs.append(
            ModelElement(
                from_pos=from_pos,
                to_pos=to_pos,
                faces={
                    "north": ModelFace(texture=texture_key, uv=[12.5, 5.0, 13.25, 5.75]),
                    "south": ModelFace(texture=texture_key, uv=[12.5, 5.0, 13.25, 5.75]),
                    "west": ModelFace(texture=texture_key, uv=[12.5, 5.0, 13.25, 5.75]),
                    "east": ModelFace(texture=texture_key, uv=[12.5, 5.0, 13.25, 5.75]),
                    "down": ModelFace(texture=texture_key, uv=[12.5, 5.75, 13.25, 6.5]),
                },
            )
        )
    return [mattress, *legs]


def generate_banner_elements(texture_key: str = "#texture", tintindex: int = 0) -> List[ModelElement]:
    """
    EN: Dynamically construct 3D cuboid elements for a standing banner (pole, crossbar, and cloth flap).
    JA: バナー用 3D 直方体エレメント（支柱、横木、旗布）を 64x64 エンティティ UV で動的に構築する。
    """
    pole = ModelElement(
        from_pos=[9.0, 0.0, 8.0],
        to_pos=[11.0, 42.0, 10.0],
        faces=_entity_box_uvs(44.0, 0.0, 2.0, 42.0, 2.0, 64.0, 64.0, texture_key=texture_key, tintindex=-1),
    )
    crossbar = ModelElement(
        from_pos=[0.0, 40.0, 7.0],
        to_pos=[20.0, 42.0, 9.0],
        faces=_entity_box_uvs(0.0, 42.0, 20.0, 2.0, 2.0, 64.0, 64.0, texture_key=texture_key, tintindex=-1),
    )
    cloth = ModelElement(
        from_pos=[0.0, 2.0, 7.5],
        to_pos=[20.0, 40.0, 8.5],
        faces=_entity_box_uvs(0.0, 0.0, 20.0, 40.0, 1.0, 64.0, 64.0, texture_key=texture_key, tintindex=tintindex),
    )
    return [pole, crossbar, cloth]


def generate_head_elements(item_id: str, texture_key: str = "#texture") -> List[ModelElement]:
    """
    EN: Dynamically construct 3D head/skull cuboid with entity-specific texture dimensions (64x32, 64x64, or 256x256).
    JA: モブ種別ごとのテクスチャ解像度（64x32 / 64x64 / 256x256）に応じた頭・頭蓋骨の 3D 直方体を構築する。
    """
    lower = item_id.lower()
    if "dragon" in lower:
        faces = _entity_box_uvs(112.0, 30.0, 16.0, 16.0, 16.0, 256.0, 256.0, texture_key=texture_key)
    elif "creeper" in lower or "skeleton" in lower:
        faces = _entity_box_uvs(0.0, 0.0, 8.0, 8.0, 8.0, 64.0, 32.0, texture_key=texture_key)
    elif "piglin" in lower:
        faces = _entity_box_uvs(0.0, 0.0, 10.0, 8.0, 8.0, 64.0, 64.0, texture_key=texture_key)
    else:
        faces = _entity_box_uvs(0.0, 0.0, 8.0, 8.0, 8.0, 64.0, 64.0, texture_key=texture_key)

    return [
        ModelElement(
            from_pos=[2.0, 2.0, 2.0],
            to_pos=[14.0, 14.0, 14.0],
            faces=faces,
        )
    ]


def generate_decorated_pot_elements(side_key: str = "#texture", base_key: str = "#base") -> List[ModelElement]:
    """
    EN: Dynamically construct 3D cuboid elements for a decorated pot (terracotta body, neck, and rim).
    JA: 飾り壺用 3D 直方体エレメント（胴体・首部・口縁）を動的に構築する。
    """
    body = ModelElement(
        from_pos=[1.0, 0.0, 1.0],
        to_pos=[15.0, 16.0, 15.0],
        faces={
            "north": ModelFace(texture=side_key, uv=[1.0, 0.0, 15.0, 16.0]),
            "south": ModelFace(texture=side_key, uv=[1.0, 0.0, 15.0, 16.0]),
            "east": ModelFace(texture=side_key, uv=[1.0, 0.0, 15.0, 16.0]),
            "west": ModelFace(texture=side_key, uv=[1.0, 0.0, 15.0, 16.0]),
            "up": ModelFace(texture=base_key, uv=[0.0, 6.5, 7.0, 13.5]),
            "down": ModelFace(texture=base_key, uv=[7.0, 6.5, 14.0, 13.5]),
        },
    )
    neck = ModelElement(
        from_pos=[5.0, 16.0, 5.0],
        to_pos=[11.0, 17.0, 11.0],
        faces=_entity_box_uvs(0.0, 6.0, 6.0, 1.0, 6.0, 32.0, 32.0, texture_key=base_key),
    )
    rim = ModelElement(
        from_pos=[4.0, 17.0, 4.0],
        to_pos=[12.0, 20.0, 12.0],
        faces=_entity_box_uvs(0.0, 0.0, 8.0, 3.0, 8.0, 32.0, 32.0, texture_key=base_key),
    )
    return [body, neck, rim]


def generate_conduit_elements(texture_key: str = "#texture") -> List[ModelElement]:
    """
    EN: Dynamically construct 3D cuboid core element for a conduit using its 32x16 entity shell UV.
    JA: コンジットの 32x16 シェル UV を用いて 3D 直方体コアエレメントを構築する。
    """
    return [
        ModelElement(
            from_pos=[4.0, 4.0, 4.0],
            to_pos=[12.0, 12.0, 12.0],
            faces=_entity_box_uvs(0.0, 0.0, 6.0, 6.0, 6.0, 32.0, 16.0, texture_key=texture_key),
        )
    ]


def generate_copper_golem_elements(texture_key: str = "#texture") -> List[ModelElement]:
    """
    EN: Dynamically construct 3D cuboid elements for a copper golem statue using 64x64 entity UV.
    JA: 64x64 エンティティ UV を用いてカッパーゴーレムの像の 3D 直方体エレメントを構築する。
    """
    head = ModelElement(
        from_pos=[3.0, 7.0, 3.0],
        to_pos=[13.0, 16.0, 13.0],
        faces=_entity_box_uvs(0.0, 0.0, 10.0, 10.0, 10.0, 64.0, 64.0, texture_key=texture_key),
    )
    body = ModelElement(
        from_pos=[4.5, 0.0, 5.0],
        to_pos=[11.5, 7.0, 11.0],
        faces=_entity_box_uvs(0.0, 16.0, 7.0, 6.0, 6.0, 64.0, 64.0, texture_key=texture_key),
    )
    return [body, head]


def generate_generic_cuboid(
    from_pos: List[float] | None = None,
    to_pos: List[float] | None = None,
    texture_key: str = "#texture",
) -> List[ModelElement]:
    """
    EN: Generate fallback standard cuboid element for generic block or item mesh.
    JA: 汎用ブロックまたはアイテムメッシュ用の標準直方体エレメントを生成する。
    """
    fp = from_pos or [0.0, 0.0, 0.0]
    tp = to_pos or [16.0, 16.0, 16.0]
    return [
        ModelElement(
            from_pos=fp,
            to_pos=tp,
            faces={
                "north": ModelFace(texture=texture_key, uv=[0.0, 0.0, 16.0, 16.0]),
                "south": ModelFace(texture=texture_key, uv=[0.0, 0.0, 16.0, 16.0]),
                "west": ModelFace(texture=texture_key, uv=[0.0, 0.0, 16.0, 16.0]),
                "east": ModelFace(texture=texture_key, uv=[0.0, 0.0, 16.0, 16.0]),
                "up": ModelFace(texture=texture_key, uv=[0.0, 0.0, 16.0, 16.0]),
                "down": ModelFace(texture=texture_key, uv=[0.0, 0.0, 16.0, 16.0]),
            },
        )
    ]


def generate_builtin_entity_mesh(ns: str, item_id: str, texture_key: str = "#texture") -> List[ModelElement]:
    """
    EN: Route item identifier to corresponding dynamic cuboid mesh generator for builtin entity models.
    JA: builtin エンティティモデルに対しアイテム識別子を適切な動的直方体メッシュ生成器へ振り分ける。
    """
    item_lower = item_id.lower()
    if "chest" in item_lower:
        return generate_chest_elements(texture_key)
    if "shulker" in item_lower:
        return generate_shulker_elements(texture_key)
    if "shield" in item_lower:
        return generate_shield_elements(texture_key)
    if "bed" in item_lower:
        return generate_bed_elements(texture_key)
    if "banner" in item_lower:
        return generate_banner_elements(texture_key)
    if "head" in item_lower or "skull" in item_lower:
        return generate_head_elements(item_lower, texture_key)
    if "decorated_pot" in item_lower:
        return generate_decorated_pot_elements(texture_key)
    if "conduit" in item_lower:
        return generate_conduit_elements(texture_key)
    if "copper_golem" in item_lower:
        return generate_copper_golem_elements(texture_key)
    return generate_generic_cuboid(texture_key=texture_key)
