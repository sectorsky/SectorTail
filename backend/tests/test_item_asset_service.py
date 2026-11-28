# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit tests for local asset indexer, multi-language localization engine, and model resolver.
JA: ローカルアセット目次作成、多言語ローカライズエンジン、およびモデルリゾルバーの単体テスト。
"""

from __future__ import annotations

import json
import os
import struct
import tempfile
import zipfile
from typing import Generator

import pytest
from services.item_asset_service import ItemAssetService
from services.item_assets.constant_pool import scan_class_for_asset_paths
from services.item_assets.mesh_generator import generate_builtin_entity_mesh
from services.item_assets.vanilla_lang import get_vanilla_fallback_translation


@pytest.fixture
def temp_server_dir() -> Generator[str, None, None]:
    """
    EN: Provide temporary directory simulating a Minecraft server instance root.
    JA: Minecraft サーバーインスタンスのルートを模倣する一時ディレクトリを提供する。
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        yield tmp_dir


def _create_mock_class_bytes(strings: list[str]) -> bytes:
    """
    EN: Construct minimal Java .class binary with Constant Pool containing Tag 1 Utf8 entries.
    JA: Tag 1 Utf8 エントリを含む定数プールを持つ最小限の Java .class バイナリを生成する。
    """
    buffer = bytearray()
    # Magic 0xCAFEBABE + minor version 0 + major version 61 (Java 17)
    buffer.extend(struct.pack(">IHH", 0xCAFEBABE, 0, 61))
    # constant_pool_count is len(strings) + 1 (1-indexed in JVM specification)
    buffer.extend(struct.pack(">H", len(strings) + 1))
    for s in strings:
        utf8_bytes = s.encode("utf-8")
        buffer.append(1)  # Tag 1: CONSTANT_Utf8
        buffer.extend(struct.pack(">H", len(utf8_bytes)))
        buffer.extend(utf8_bytes)
    # Access flags, this_class, super_class, interfaces_count, fields_count, methods_count, attributes_count
    buffer.extend(struct.pack(">HHHHHHH", 0x0021, 1, 0, 0, 0, 0, 0))
    return bytes(buffer)


def test_constant_pool_scanner() -> None:
    """
    EN: Verify pure Python binary scanner extracts texture and geo model references from bytecode.
    JA: 純粋な Python バイナリスキャナがバイトコードからテクスチャおよび geo モデル参照を抽出することを確認する。
    """
    class_data = _create_mock_class_bytes(
        [
            "com/example/mod/ItemRubySword",
            "textures/item/ruby_blade.png",
            "custom_mod:geo/dragon_armor.geo.json",
            "some/unrelated/StringConstant",
        ]
    )
    result = scan_class_for_asset_paths(class_data)
    assert "textures/item/ruby_blade.png" in result
    assert "custom_mod:geo/dragon_armor.geo.json" in result


def test_mesh_generator_builtin_entity() -> None:
    """
    EN: Verify dynamic mesh generator produces valid Minecraft element cuboids and UV layouts.
    JA: 動的メッシュ生成器が有効な Minecraft 立方体エレメントおよび UV 配置を生成することを確認する。
    """
    chest_elements = generate_builtin_entity_mesh("minecraft", "chest")
    assert len(chest_elements) >= 3  # base, lid, knob
    assert all(e.from_pos and e.to_pos and e.faces for e in chest_elements)
    assert "up" in chest_elements[0].faces
    assert "down" in chest_elements[0].faces

    shield_elements = generate_builtin_entity_mesh("minecraft", "shield")
    assert len(shield_elements) >= 2  # plate, handle

    generic_elements = generate_builtin_entity_mesh("unknown_mod", "custom_block")
    assert len(generic_elements) == 1
    assert generic_elements[0].from_pos == [0.0, 0.0, 0.0]
    assert generic_elements[0].to_pos == [16.0, 16.0, 16.0]


def test_vanilla_fallback_translation() -> None:
    """
    EN: Verify bundled vanilla localization dictionary resolves core item keys in Japanese and English.
    JA: 同梱のバニラ辞書が日本語および英語で主要アイテムキーを解決できることを確認する。
    """
    assert get_vanilla_fallback_translation("item.minecraft.diamond_sword", "ja_jp") == "ダイヤモンドの剣"
    assert get_vanilla_fallback_translation("item.minecraft.diamond_sword", "en_us") == "Diamond Sword"
    assert get_vanilla_fallback_translation("block.minecraft.grass_block", "ja_jp") == "草ブロック"
    assert get_vanilla_fallback_translation("enchantment.minecraft.sharpness", "ja_jp") == "ダメージ増加"
    assert get_vanilla_fallback_translation("item.minecraft.potion.effect.healing", "ja_jp") == "治癒のポーション"


def test_asset_scanning_and_differential_indexing(temp_server_dir: str) -> None:
    """
    EN: Verify incremental ZIP scanning without full extraction and SQLite cache persistence.
    JA: 完全展開なしの差分 ZIP スキャンおよび SQLite キャッシュ永続化を確認する。
    """
    mods_dir = os.path.join(temp_server_dir, "mods")
    os.makedirs(mods_dir, exist_ok=True)
    jar_path = os.path.join(mods_dir, "testmod-1.0.jar")

    # Create a mock mod jar with assets
    lang_ja = {
        "item.testmod.ruby_sword": "ルビーの剣",
        "enchantment.testmod.frost": "凍結",
    }
    model_json = {
        "parent": "minecraft:item/handheld",
        "textures": {"layer0": "testmod:item/ruby_sword"},
    }

    with zipfile.ZipFile(jar_path, "w") as zf:
        zf.writestr(
            "assets/testmod/lang/ja_jp.json",
            json.dumps(lang_ja).encode("utf-8"),
        )
        zf.writestr(
            "assets/testmod/models/item/ruby_sword.json",
            json.dumps(model_json).encode("utf-8"),
        )
        zf.writestr(
            "assets/testmod/textures/item/ruby_sword.png",
            b"\x89PNG\r\n\x1a\n\x00mock_png",
        )

    server_id = "test-server-001"
    stats1 = ItemAssetService.scan_server_assets(temp_server_dir, server_id)
    assert stats1["scanned_archives"] >= 1
    assert stats1["total_translations"] >= 2
    assert stats1["total_assets"] >= 2

    # Second scan without modification should be differential (0 archives rescanned)
    stats2 = ItemAssetService.scan_server_assets(temp_server_dir, server_id)
    assert stats2["scanned_archives"] == 0

    # Verify translation lookup
    t_ja = ItemAssetService.translate_key(temp_server_dir, server_id, "item.testmod.ruby_sword", "ja_JP")
    assert t_ja == "ルビーの剣"

    # Verify raw texture streaming
    tex_bytes = ItemAssetService.get_item_texture_bytes(temp_server_dir, server_id, "testmod", "ruby_sword")
    assert tex_bytes == b"\x89PNG\r\n\x1a\n\x00mock_png"

    # Verify 4-stage model resolution
    model_res = ItemAssetService.resolve_item_model(temp_server_dir, server_id, "testmod", "ruby_sword")
    assert model_res.resolved is True
    assert model_res.resolution_stage == 1
    assert model_res.primary_texture is not None
    assert model_res.primary_texture.member_path == "assets/testmod/textures/item/ruby_sword.png"


def test_localization_fallback_tiers(temp_server_dir: str) -> None:
    """
    EN: Verify 5-tier translation fallback from custom name down to title-cased identifier.
    JA: カスタム名から英語フォールバック、バニラ辞書、タイトルケース識別子までの5段階フォールバックを検証する。
    """
    server_id = "test-fallback-001"

    # Tier 1: User custom name
    it1 = {"id": "minecraft:diamond_sword", "custom_name": "伝説の聖剣"}
    res1 = ItemAssetService.localize_item_summary(temp_server_dir, server_id, it1, "ja_JP")
    assert res1["display_name"] == "伝説の聖剣"

    # Tier 4: Vanilla dictionary fallback for core Minecraft items
    it4 = {"id": "minecraft:diamond_sword"}
    res4 = ItemAssetService.localize_item_summary(temp_server_dir, server_id, it4, "ja_JP")
    assert res4["display_name"] == "ダイヤモンドの剣"

    # Tier 5: Title-cased identifier for unknown custom items
    it5 = {"id": "unknown_mod:super_plasma_rifle"}
    res5 = ItemAssetService.localize_item_summary(temp_server_dir, server_id, it5, "ja_JP")
    assert res5["display_name"] == "Super Plasma Rifle"


def test_localize_player_detail(temp_server_dir: str) -> None:
    """
    EN: Verify recursive localization across hotbar, armor, offhand, ender chest, and enchantments.
    JA: ホットバー、防具、オフハンド、エンダーチェスト、およびエンチャントの再帰的ローカライズを検証する。
    """
    server_id = "test-player-detail-001"
    raw_detail = {
        "uuid": "00000000-0000-0000-0000-000000000001",
        "name": "Steve",
        "is_online": True,
        "health": 20.0,
        "food_level": 20,
        "inventory": {
            "hotbar": [
                {
                    "slot": 0,
                    "id": "minecraft:diamond_sword",
                    "count": 1,
                    "enchantments": [{"id": "minecraft:sharpness", "level": 5}],
                }
            ],
            "main": [],
            "armor": {"head": {"slot": 103, "id": "minecraft:iron_helmet", "count": 1}},
            "offhand": {
                "slot": -106,
                "id": "minecraft:shield",
                "count": 1,
            },
            "extended_slots": [],
        },
        "ender_chest": [{"slot": 0, "id": "minecraft:golden_apple", "count": 64}],
    }

    localized = ItemAssetService.localize_player_detail(raw_detail, temp_server_dir, server_id, "ja_JP")

    hotbar_item = localized["inventory"]["hotbar"][0]
    assert hotbar_item["display_name"] == "ダイヤモンドの剣"
    assert "item-icon/minecraft/diamond_sword" in hotbar_item["icon_url"]
    assert hotbar_item["render_hash"] != ""
    assert hotbar_item["enchantments"][0]["display_name"] == "ダメージ増加 V"

    armor_item = localized["inventory"]["armor"]["head"]
    assert armor_item["display_name"] == "鉄のヘルメット"

    offhand_item = localized["inventory"]["offhand"]
    assert offhand_item["display_name"] == "盾"

    ender_item = localized["ender_chest"][0]
    assert ender_item["display_name"] == "金のリンゴ"


@pytest.mark.asyncio
async def test_item_assets_api_endpoints(async_client, db_session, admin_user, admin_token, tmp_path) -> None:
    """
    EN: Integration test verifying FastAPI asset routes for textures, models, translations, and scan.
    JA: テクスチャ、モデル、翻訳、およびスキャンの FastAPI アセットルートを検証する統合テスト。
    """
    from models import MinecraftServer

    server_dir = tmp_path / "server_asset_test"
    server_dir.mkdir()
    mods_dir = server_dir / "mods"
    mods_dir.mkdir()

    jar_path = mods_dir / "custom_gear.jar"
    lang_ja = {"item.custom_gear.plasma_blade": "プラズマブレード"}
    model_json = {
        "parent": "minecraft:item/handheld",
        "textures": {"layer0": "custom_gear:item/plasma_blade"},
    }

    with zipfile.ZipFile(str(jar_path), "w") as zf:
        zf.writestr(
            "assets/custom_gear/lang/ja_jp.json",
            json.dumps(lang_ja).encode("utf-8"),
        )
        zf.writestr(
            "assets/custom_gear/models/item/plasma_blade.json",
            json.dumps(model_json).encode("utf-8"),
        )
        zf.writestr(
            "assets/custom_gear/textures/item/plasma_blade.png",
            b"\x89PNG\r\n\x1a\n\x00plasma_texture_bytes",
        )

    server_id = "test-api-server-001"
    server = MinecraftServer(
        id=server_id,
        name="Asset Test Server",
        directory=str(server_dir),
        server_type="forge",
    )
    db_session.add(server)
    await db_session.commit()

    headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Trigger manual scan
    scan_resp = await async_client.post(f"/api/assets/scan/{server_id}?force=true", headers=headers)
    assert scan_resp.status_code == 200
    assert scan_resp.json()["stats"]["scanned_archives"] >= 1

    # 2. Get existing item texture
    tex_resp = await async_client.get(
        f"/api/assets/items/{server_id}/custom_gear/plasma_blade.png",
        headers=headers,
    )
    assert tex_resp.status_code == 200
    assert tex_resp.headers["content-type"] == "image/png"
    assert tex_resp.content == b"\x89PNG\r\n\x1a\n\x00plasma_texture_bytes"

    # Unauthenticated image tag fetch
    unauth_tex = await async_client.get(f"/api/assets/items/{server_id}/custom_gear/plasma_blade.png")
    assert unauth_tex.status_code == 200
    assert unauth_tex.content == b"\x89PNG\r\n\x1a\n\x00plasma_texture_bytes"

    # 3. Get nonexistent item texture (should return fallback PNG, not 404 or 500)
    fallback_resp = await async_client.get(
        f"/api/assets/items/{server_id}/custom_gear/nonexistent_blade.png",
        headers=headers,
    )
    assert fallback_resp.status_code == 200
    assert fallback_resp.headers["content-type"] == "image/png"
    assert fallback_resp.content.startswith(b"\x89PNG\r\n\x1a\n")

    # 4. Get item model JSON
    model_resp = await async_client.get(
        f"/api/assets/models/{server_id}/custom_gear/plasma_blade",
        headers=headers,
    )
    assert model_resp.status_code == 200
    model_data = model_resp.json()
    assert model_data["namespace"] == "custom_gear"
    assert model_data["item_id"] == "plasma_blade"
    assert model_data["resolution_stage"] == 1

    # 5. Get translation
    trans_resp = await async_client.get(
        f"/api/assets/translations/{server_id}?key=item.custom_gear.plasma_blade&lang=ja_JP",
        headers=headers,
    )
    assert trans_resp.status_code == 200
    assert trans_resp.json()["translation"] == "プラズマブレード"


def test_item_localization_language_switching(temp_server_dir: str) -> None:
    """
    EN: Verify item names, blocks, and enchantments adapt correctly to Japanese and English language switching.
    JA: アイテム名、ブロック名、エンチャント名が日本語および英語の言語設定切替に正しく追従することを検証する。
    """
    server_id = "test_lang_switch_srv"
    ItemAssetService.scan_server_assets(temp_server_dir, server_id, force=True)

    dirt_item = {"slot": 0, "id": "minecraft:dirt"}
    dirt_ja = ItemAssetService.localize_item_summary(temp_server_dir, server_id, dict(dirt_item), "ja_JP")
    dirt_en = ItemAssetService.localize_item_summary(temp_server_dir, server_id, dict(dirt_item), "en_US")
    assert dirt_ja["display_name"] == "土"
    assert dirt_en["display_name"] == "Dirt"

    leaf_item = {"slot": 1, "id": "minecraft:leaf_litter"}
    leaf_ja = ItemAssetService.localize_item_summary(temp_server_dir, server_id, dict(leaf_item), "ja_JP")
    leaf_en = ItemAssetService.localize_item_summary(temp_server_dir, server_id, dict(leaf_item), "en_US")
    assert leaf_ja["display_name"] == "落ち葉"
    assert leaf_en["display_name"] == "Leaf Litter"

    custom_item = {"slot": 2, "id": "minecraft:iron_sword", "custom_name": "伝説の剣"}
    custom_ja = ItemAssetService.localize_item_summary(temp_server_dir, server_id, dict(custom_item), "ja_JP")
    custom_en = ItemAssetService.localize_item_summary(temp_server_dir, server_id, dict(custom_item), "en_US")
    assert custom_ja["display_name"] == "伝説の剣"
    assert custom_en["display_name"] == "伝説の剣"


def test_runtime_mojang_lang_json_caching_without_bundled_assets(tmp_path: object, monkeypatch: object) -> None:
    """
    EN: Ensure no bundled Mojang lang JSONs ship in the repo and runtime assetIndex caching works cleanly.
    JA: Mojang 同梱言語 JSON がリポジトリに含まれず、実行時 assetIndex キャッシュ取得が正常動作することを検証する。
    """
    import io
    from pathlib import Path

    from services.item_assets import vanilla_downloader, vanilla_lang

    # EN: Assert proprietary Mojang localization files are absent from repository tree.
    # JA: 再配布不可の公式 Mojang 言語ファイルがリポジトリ内に存在しないことを検証する。
    bundled_dir = Path(__file__).resolve().parents[1] / "services" / "item_assets" / "lang"
    assert not bundled_dir.exists()

    cache_root = Path(str(tmp_path)) / "vanilla_cache"
    monkeypatch.setattr(vanilla_downloader, "_CACHE_DIR", str(cache_root))
    vanilla_lang._RUNTIME_LANG_CACHE.clear()

    # EN: Offline check uses lightweight built-in dictionary without raising errors.
    # JA: オフライン時は組み込みフォールバック辞書で例外なく解決できることを確認する。
    assert get_vanilla_fallback_translation("item.minecraft.diamond_sword", "ja_jp") == "ダイヤモンドの剣"

    fake_hash = "0123456789abcdef0123456789abcdef01234567"
    manifest_payload = {"versions": [{"id": "1.21.4", "url": "https://piston-meta.mojang.com/v1/1.21.4.json"}]}
    version_payload = {"assetIndex": {"url": "https://piston-meta.mojang.com/v1/indexes/19.json"}}
    index_payload = {"objects": {"minecraft/lang/ja_jp.json": {"hash": fake_hash, "size": 128}}}
    lang_payload = {
        "item.minecraft.trial_key": "トライアルキー",
        "block.minecraft.pale_oak_log": "ペールオークの原木",
    }
    # Pad JSON over 100 bytes so size threshold validates cleanly
    lang_payload["item.minecraft.filler_padding"] = "x" * 100

    class _MockResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def _fake_urlopen(req, timeout=5.0):
        url = req.full_url
        if "version_manifest_v2" in url:
            return _MockResponse(json.dumps(manifest_payload).encode("utf-8"))
        if url.endswith("/1.21.4.json"):
            return _MockResponse(json.dumps(version_payload).encode("utf-8"))
        if url.endswith("/19.json"):
            return _MockResponse(json.dumps(index_payload).encode("utf-8"))
        if url.endswith(f"/{fake_hash[:2]}/{fake_hash}"):
            return _MockResponse(json.dumps(lang_payload).encode("utf-8"))
        raise AssertionError(f"Unexpected URL fetched: {url}")

    monkeypatch.setattr(vanilla_downloader.urllib.request, "urlopen", _fake_urlopen)

    cached_path = vanilla_downloader.ensure_vanilla_lang_json("1.21.4", "ja_jp")
    assert cached_path is not None
    assert Path(cached_path).is_file()
    assert get_vanilla_fallback_translation("item.minecraft.trial_key", "ja_jp") == "トライアルキー"
    assert get_vanilla_fallback_translation("block.minecraft.pale_oak_log", "ja_jp") == "ペールオークの原木"
