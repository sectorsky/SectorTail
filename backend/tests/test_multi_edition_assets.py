# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and integration tests for multi-edition Minecraft version detection, procedural textures, and asset fallback.
JA: 全エディション対応の Minecraft バージョン判定、プロシージャルテクスチャ、およびアセットフォールバックの単体・統合テスト。
"""

from __future__ import annotations

import io
import os
import tempfile
from pathlib import Path

from PIL import Image
from services.item_assets.vanilla_downloader import (
    detect_server_version,
    discover_bedrock_assets,
    ensure_vanilla_client_jar,
)
from services.item_rendering.procedural import (
    generate_procedural_sprite,
    generate_procedural_texture,
    get_material_color,
)
from services.item_rendering.renderer import ItemIconRenderer


def test_edition_version_detection_paper() -> None:
    """
    EN: Verify version detection for Paper servers via jar name or unpacked mojang cache.
    JA: JAR 名または mojang キャッシュ経由での Paper サーバーバージョン判定を検証する。
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)
        (root / "paper-26.3-167.jar").touch()
        assert detect_server_version(str(root)) == "26.3"

        # Also test mojang cache jar detection
        cache_dir = root / "cache"
        cache_dir.mkdir()
        (cache_dir / "mojang_26.3.jar").touch()
        assert detect_server_version(str(root)) == "26.3"


def test_edition_version_detection_fabric() -> None:
    """
    EN: Verify version detection for Fabric loader instances using .fabric_versions metadata.
    JA: .fabric_versions メタデータを使用した Fabric サーバーのバージョン判定を検証する。
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)
        (root / ".fabric_versions").write_text("26.3,0.20.1,1.1.2\n", encoding="utf-8")
        assert detect_server_version(str(root)) == "26.3"


def test_edition_version_detection_forge_and_neoforge() -> None:
    """
    EN: Verify version extraction for Forge and NeoForge server installations.
    JA: Forge および NeoForge サーバーインストール環境のバージョン抽出を検証する。
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)
        (root / "neoforge-26.3.0.99-installer.jar").touch()
        assert detect_server_version(str(root)) == "26.3"

    with tempfile.TemporaryDirectory() as tmp_dir2:
        root2 = Path(tmp_dir2)
        (root2 / "forge-1.20.1-47.2.0-installer.jar").touch()
        assert detect_server_version(str(root2)) == "1.20.1"


def test_edition_version_detection_youer_and_purpur() -> None:
    """
    EN: Verify edition identification for Youer hybrid and Purpur/Folia forks.
    JA: Youer ハイブリッドおよび Purpur/Folia 派生サーバーのバージョン同定を検証する。
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)
        (root / "youer-26.2.jar").touch()
        assert detect_server_version(str(root)) == "26.2"

    with tempfile.TemporaryDirectory() as tmp_dir2:
        root2 = Path(tmp_dir2)
        (root2 / "purpur-26.3-2654.jar").touch()
        assert detect_server_version(str(root2)) == "26.3"

    with tempfile.TemporaryDirectory() as tmp_dir3:
        root3 = Path(tmp_dir3)
        (root3 / "folia-26.3-5.jar").touch()
        assert detect_server_version(str(root3)) == "26.3"


def test_procedural_texture_and_sprite_synthesis() -> None:
    """
    EN: Verify procedural pixel-art generation creates valid non-empty textures and sprites.
    JA: プロシージャルピクセルアート生成が有効かつ非空のテクスチャ・スプライトを生成することを検証する。
    """
    dirt_color = get_material_color("minecraft:dirt")
    assert dirt_color == (134, 96, 67)

    block_face = generate_procedural_texture("minecraft:dirt")
    assert block_face.size == (16, 16)
    assert block_face.mode == "RGBA"
    assert block_face.getbbox() == (0, 0, 16, 16)

    sword_sprite = generate_procedural_sprite("minecraft:diamond_sword")
    assert sword_sprite.size == (16, 16)
    assert sword_sprite.mode == "RGBA"
    assert sword_sprite.getbbox() is not None

    armor_sprite = generate_procedural_sprite("mod:ruby_helmet")
    assert armor_sprite.getbbox() is not None

    generic_sprite = generate_procedural_sprite("unknown_mod:alien_artifact")
    assert generic_sprite.getbbox() is not None


def test_renderer_guarantees_non_empty_output() -> None:
    """
    EN: Verify software renderer produces valid 64x64 non-empty PNG even without local archives.
    JA: ローカルアーカイブが存在しない場合でもソフトウェアレンダラーが非空の 64x64 PNG を生成することを検証する。
    """
    with tempfile.TemporaryDirectory() as empty_dir:
        png_bytes = ItemIconRenderer.render_to_png_bytes(
            empty_dir, "mock_server_id", "custom_namespace", "unknown_item"
        )
        assert len(png_bytes) > 200
        assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")

        # Load back with Pillow to verify image validity and bounding box
        img = Image.open(io.BytesIO(png_bytes))
        assert img.size == (64, 64)
        assert img.getbbox() is not None


def test_bedrock_asset_discovery() -> None:
    """
    EN: Verify discovery of Bedrock Dedicated Server resource pack archives.
    JA: Bedrock Dedicated Server のリソースパックアーカイブ検出を検証する。
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)
        rp_dir = root / "resource_packs" / "vanilla"
        rp_dir.mkdir(parents=True)
        pack_json = rp_dir / "pack_manifest.json"
        pack_json.touch()

        discovered = discover_bedrock_assets(str(root))
        assert any("pack_manifest.json" in d for d in discovered)


def test_ensure_vanilla_client_jar_cache_lookup() -> None:
    """
    EN: Verify local cache lookup finds pre-cached client jar if present.
    JA: 事前キャッシュ済み client.jar が存在する場合にローカルキャッシュ検出が成功することを検証する。
    """
    jar_path = ensure_vanilla_client_jar("26.3")
    if os.path.isfile(os.path.join("data", "cache", "vanilla_assets", "26.3", "client.jar")):
        assert jar_path is not None
        assert os.path.isfile(jar_path)


def test_2d_vs_3d_model_resolution() -> None:
    """
    EN: Verify 2D items (apple, sapling) resolve with zero elements and 3D blocks resolve with cuboids.
    JA: リンゴや苗木等の2Dアイテムはエレメント数0、ブロックは立方体エレメントとして解決されることを検証する。
    """
    from services.item_asset_service import ItemAssetService

    server_dir = "servers/Paper"
    server_id = "34989353-c1dc-4c68-8fbe-7a742367d0b1"

    apple_res = ItemAssetService.resolve_item_model(server_dir, server_id, "minecraft", "apple")
    assert len(apple_res.elements) == 0
    assert "layer0" in apple_res.textures

    sapling_res = ItemAssetService.resolve_item_model(server_dir, server_id, "minecraft", "oak_sapling")
    assert len(sapling_res.elements) == 0
    assert "layer0" in sapling_res.textures

    dirt_res = ItemAssetService.resolve_item_model(server_dir, server_id, "minecraft", "dirt")
    assert len(dirt_res.elements) > 0

    log_res = ItemAssetService.resolve_item_model(server_dir, server_id, "minecraft", "oak_log")
    assert len(log_res.elements) > 0


def test_modern_dispatch_dict_textures_and_bedrock_aliases(tmp_path, monkeypatch) -> None:
    """
    EN: Verify 1.21.4+/26.x select/condition/composite/special models, dict texture sprites, auto-UVs, and Bedrock aliases.
    JA: 1.21.4+/26.x の各種分岐モデル、辞書形式テクスチャ、自動 UV、および統合版エイリアス解決を検証する。
    """
    import io
    import json
    import zipfile

    from PIL import Image
    from services.item_asset_service import ItemAssetService
    from services.item_rendering.renderer import ItemIconRenderer

    monkeypatch.setattr("services.item_asset_service._CACHE_BASE_DIR", str(tmp_path / "item_assets_cache"))
    monkeypatch.setattr("services.item_assets.vanilla_downloader.detect_server_version", lambda *a, **kw: None)

    server_dir = tmp_path / "srv"
    mods_dir = server_dir / "mods"
    mods_dir.mkdir(parents=True)

    buf_16 = io.BytesIO()
    Image.new("RGBA", (16, 16), (200, 150, 90, 255)).save(buf_16, format="PNG")
    tex_16 = buf_16.getvalue()

    buf_64 = io.BytesIO()
    Image.new("RGBA", (64, 64), (160, 110, 60, 255)).save(buf_64, format="PNG")
    tex_64 = buf_64.getvalue()

    jar_path = mods_dir / "pack.jar"
    with zipfile.ZipFile(str(jar_path), "w") as zf:
        # 2D select/trim_material + display_context + condition
        zf.writestr(
            "assets/minecraft/items/trim_helm.json",
            json.dumps(
                {
                    "model": {
                        "type": "minecraft:select",
                        "property": "minecraft:trim_material",
                        "cases": [
                            {
                                "when": "minecraft:quartz",
                                "model": {"type": "minecraft:model", "model": "minecraft:item/trim_q"},
                            }
                        ],
                        "fallback": {"type": "minecraft:model", "model": "minecraft:item/trim_base"},
                    }
                }
            ),
        )
        zf.writestr(
            "assets/minecraft/models/item/trim_base.json",
            json.dumps({"parent": "minecraft:item/generated", "textures": {"layer0": "minecraft:item/trim_base"}}),
        )
        zf.writestr(
            "assets/minecraft/items/spear_item.json",
            json.dumps(
                {
                    "model": {
                        "type": "minecraft:select",
                        "property": "minecraft:display_context",
                        "cases": [
                            {
                                "when": ["gui", "fixed"],
                                "model": {"type": "minecraft:model", "model": "minecraft:item/spear_gui"},
                            }
                        ],
                        "fallback": {"type": "minecraft:model", "model": "minecraft:item/spear_hand"},
                    }
                }
            ),
        )
        zf.writestr(
            "assets/minecraft/models/item/spear_gui.json",
            json.dumps({"parent": "minecraft:item/handheld", "textures": {"layer0": "minecraft:item/spear_gui"}}),
        )
        # Dict texture sprite format + omitted UV pressure plate (also Bedrock alias target)
        zf.writestr(
            "assets/minecraft/items/fancy_glass.json",
            json.dumps({"model": {"type": "minecraft:model", "model": "minecraft:block/fancy_glass"}}),
        )
        zf.writestr(
            "assets/minecraft/models/block/fancy_glass.json",
            json.dumps(
                {
                    "textures": {"all": {"force_translucent": True, "sprite": "minecraft:block/glass_tex"}},
                    "elements": [
                        {
                            "from": [0, 0, 0],
                            "to": [16, 16, 16],
                            "faces": {
                                "up": {"texture": "#all"},
                                "north": {"texture": "#all"},
                                "east": {"texture": "#all"},
                            },
                        }
                    ],
                }
            ),
        )
        zf.writestr(
            "assets/minecraft/items/oak_pressure_plate.json",
            json.dumps({"model": {"type": "minecraft:model", "model": "minecraft:block/oak_pressure_plate"}}),
        )
        zf.writestr(
            "assets/minecraft/models/block/oak_pressure_plate.json",
            json.dumps(
                {
                    "textures": {"texture": "minecraft:block/planks_tex"},
                    "elements": [
                        {
                            "from": [1, 0, 1],
                            "to": [15, 1, 15],
                            "faces": {
                                "up": {"texture": "#texture"},
                                "north": {"texture": "#texture"},
                                "east": {"texture": "#texture"},
                            },
                        }
                    ],
                }
            ),
        )
        # Composite bed with translation
        zf.writestr(
            "assets/minecraft/items/combo_bed.json",
            json.dumps(
                {
                    "model": {
                        "type": "minecraft:composite",
                        "models": [
                            {"type": "minecraft:model", "model": "minecraft:block/oak_pressure_plate"},
                            {
                                "type": "minecraft:model",
                                "model": "minecraft:block/oak_pressure_plate",
                                "transformation": {"translation": [0.0, 0.0, 1.0]},
                            },
                        ],
                    }
                }
            ),
        )
        # Special shield
        zf.writestr(
            "assets/minecraft/items/shield.json",
            json.dumps({"model": {"type": "minecraft:special", "model": {"type": "minecraft:shield"}}}),
        )
        zf.writestr("assets/minecraft/textures/item/trim_base.png", tex_16)
        zf.writestr("assets/minecraft/textures/item/spear_gui.png", tex_16)
        zf.writestr("assets/minecraft/textures/block/glass_tex.png", tex_16)
        zf.writestr("assets/minecraft/textures/block/planks_tex.png", tex_16)
        zf.writestr("assets/minecraft/textures/entity/shield/shield_base_nopattern.png", tex_64)

    sid = "modern_dispatch_srv"
    ItemAssetService.ensure_server_indexed(str(server_dir), sid, force=True)

    helm = ItemAssetService.resolve_item_model(str(server_dir), sid, "minecraft", "trim_helm")
    assert helm.resolution_stage == 1 and helm.primary_texture is not None
    assert "trim_base.png" in helm.primary_texture.member_path

    spear = ItemAssetService.resolve_item_model(str(server_dir), sid, "minecraft", "spear_item")
    assert spear.resolution_stage == 1 and spear.primary_texture is not None
    assert "spear_gui.png" in spear.primary_texture.member_path

    glass = ItemAssetService.resolve_item_model(str(server_dir), sid, "minecraft", "fancy_glass")
    assert glass.resolution_stage == 1 and glass.textures.get("all") == "minecraft:block/glass_tex"
    assert glass.elements[0].faces["up"].uv == [0.0, 0.0, 16.0, 16.0]

    bed = ItemAssetService.resolve_item_model(str(server_dir), sid, "minecraft", "combo_bed")
    assert bed.resolution_stage == 1 and len(bed.elements) == 2
    assert bed.elements[1].from_pos[2] == 17.0

    # Bedrock legacy alias maps wooden_pressure_plate -> oak_pressure_plate (model + Japanese label)
    plate_res = ItemAssetService.resolve_item_model(str(server_dir), sid, "minecraft", "wooden_pressure_plate")
    assert plate_res.resolution_stage == 1
    assert plate_res.elements[0].faces["up"].uv == [1.0, 1.0, 15.0, 15.0]
    plate_png = ItemIconRenderer.render_to_png_bytes(str(server_dir), sid, "minecraft", "wooden_pressure_plate")
    assert plate_png.startswith(b"\x89PNG\r\n\x1a\n")

    loc_plate = ItemAssetService.localize_item_summary(
        str(server_dir), sid, {"item_id": "wooden_pressure_plate"}, "ja_jp"
    )
    assert loc_plate["display_name"] == "オークの感圧板"

    shield_res = ItemAssetService.resolve_item_model(str(server_dir), sid, "minecraft", "shield")
    assert shield_res.resolution_stage == 1 and shield_res.model_type == "special_entity"
    assert shield_res.primary_texture is not None
    ItemAssetService.clear_archive_cache()


def test_vanilla_26_reported_items_smoke(tmp_path, monkeypatch) -> None:
    """
    EN: Verify all reported problematic vanilla items resolve cleanly at Stage 1 when cached 26.3 client jar exists.
    JA: 26.3 クライアント JAR が存在する場合、報告対象バニラ全アイテムが第1段階で正常解決・描画されることを検証する。
    """
    import os

    from services.item_asset_service import ItemAssetService
    from services.item_rendering.renderer import ItemIconRenderer

    jar = os.path.join("data", "cache", "vanilla_assets", "26.3", "client.jar")
    if not os.path.isfile(jar):
        return

    monkeypatch.setattr("services.item_asset_service._CACHE_BASE_DIR", str(tmp_path / "item_assets_cache"))
    monkeypatch.setattr("services.item_assets.vanilla_downloader.detect_server_version", lambda *a, **kw: "26.3")

    server_dir = tmp_path / "srv"
    server_dir.mkdir()
    sid = "vanilla_smoke_srv"
    ItemAssetService.ensure_server_indexed(str(server_dir), sid, force=True)

    reported = [
        "netherite_helmet",
        "netherite_chestplate",
        "netherite_leggings",
        "netherite_boots",
        "shield",
        "diamond_spear",
        "bow",
        "glass",
        "light_blue_stained_glass",
        "oak_pressure_plate",
        "grass_block",
        "oak_leaves",
        "potion",
        "black_bed",
        "chest",
        "creeper_head",
        "lantern",
        "wooden_pressure_plate",
    ]
    for item_id in reported:
        res = ItemAssetService.resolve_item_model(str(server_dir), sid, "minecraft", item_id)
        assert res.resolution_stage == 1, f"{item_id} fell back to stage {res.resolution_stage}"
        assert res.primary_texture is not None, f"{item_id} missing primary texture"
        png = ItemIconRenderer.render_to_png_bytes(str(server_dir), sid, "minecraft", item_id)
        assert png.startswith(b"\x89PNG\r\n\x1a\n")
    ItemAssetService.clear_archive_cache()
