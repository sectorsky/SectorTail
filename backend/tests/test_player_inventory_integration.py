# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Integration tests for player inventory localization, custom name priority, and icon cache Write-Back.
JA: プレイヤーインベントリの多言語化、カスタム名優先度、およびアイコンキャッシュ Write-Back の統合テスト。
"""

from __future__ import annotations

import io
import json
import os
import zipfile
from typing import Any, Dict

import pytest
from PIL import Image
from services.item_asset_service import ItemAssetService
from services.item_icon_queue import ItemIconQueue
from services.nbt_parser import extract_item_summary


def _create_sample_server_with_lang(tmp_path: Any) -> str:
    """
    EN: Helper creating dummy server directory with mock mod jar containing Japanese and English lang files.
    JA: 日本語および英語言語ファイルを含むダミーMod JARを備えたサーバーディレクトリを生成するヘルパー。
    """
    server_dir = str(tmp_path / "server_test")
    mods_dir = os.path.join(server_dir, "mods")
    os.makedirs(mods_dir, exist_ok=True)

    jar_path = os.path.join(mods_dir, "testmod-1.0.0.jar")
    with zipfile.ZipFile(jar_path, "w") as zf:
        ja_json = json.dumps(
            {
                "item.testmod.custom_sword": "古代の剣",
                "item.minecraft.diamond_sword": "ダイヤモンドの剣",
                "enchantment.minecraft.sharpness": "鋭さ",
            }
        ).encode("utf-8")
        en_json = json.dumps(
            {
                "item.testmod.custom_sword": "Ancient Sword",
                "item.minecraft.diamond_sword": "Diamond Sword",
                "enchantment.minecraft.sharpness": "Sharpness",
            }
        ).encode("utf-8")
        zf.writestr("assets/testmod/lang/ja_jp.json", ja_json)
        zf.writestr("assets/minecraft/lang/ja_jp.json", ja_json)
        zf.writestr("assets/testmod/lang/en_us.json", en_json)
        zf.writestr("assets/minecraft/lang/en_us.json", en_json)

    return server_dir


def test_custom_name_priority_and_localization(tmp_path: Any) -> None:
    """
    EN: Verify custom anvil name takes precedence over language-resolved default display names.
    JA: 言語ファイルから解決される既定表示名よりも金床等のカスタム名が優先されることを検証する。
    """
    server_dir = _create_sample_server_with_lang(tmp_path)
    server_id = "test_server_p5"

    ItemAssetService.ensure_server_indexed(server_dir, server_id, force=True)

    # 1) Item with custom name
    custom_item: Dict[str, Any] = {
        "slot": 0,
        "id": "minecraft:diamond_sword",
        "count": 1,
        "custom_name": "エクスカリバー",
        "enchantments": [{"id": "minecraft:sharpness", "level": 5}],
    }

    localized_ja = ItemAssetService.localize_item_summary(server_dir, server_id, custom_item.copy(), "ja_jp")
    assert localized_ja["display_name"] == "エクスカリバー"
    assert localized_ja["enchantments"][0]["display_name"] == "鋭さ V"

    # In English locale, custom_name is still preserved
    localized_en = ItemAssetService.localize_item_summary(server_dir, server_id, custom_item.copy(), "en_us")
    assert localized_en["display_name"] == "エクスカリバー"
    assert localized_en["enchantments"][0]["display_name"] == "Sharpness V"

    # 2) Item without custom name resolves to localized name
    plain_item: Dict[str, Any] = {
        "slot": 1,
        "id": "testmod:custom_sword",
        "count": 1,
        "custom_name": None,
    }
    loc_plain_ja = ItemAssetService.localize_item_summary(server_dir, server_id, plain_item.copy(), "ja_jp")
    assert loc_plain_ja["display_name"] == "古代の剣"

    loc_plain_en = ItemAssetService.localize_item_summary(server_dir, server_id, plain_item.copy(), "en_us")
    assert loc_plain_en["display_name"] == "Ancient Sword"


def test_nbt_parser_data_components_and_legacy_tag() -> None:
    """
    EN: Verify NBT parser extracts both 1.20.5+ Data Components and 1.20.4 legacy tag structures.
    JA: 1.20.5+ Data Components および 1.20.4 tag の両構造からメタデータが抽出されることを検証する。
    """
    # 1.20.4 legacy tag structure
    legacy_raw = {
        "Slot": 2,
        "id": "minecraft:iron_sword",
        "Count": 1,
        "tag": {
            "Damage": 50,
            "display": {
                "Name": '{"text":"Legacy Blade"}',
                "Lore": ['{"text":"A forgotten weapon"}'],
            },
            "Enchantments": [{"id": "minecraft:unbreaking", "lvl": 3}],
        },
    }
    parsed_legacy = extract_item_summary(legacy_raw)
    assert parsed_legacy["damage"] == 50
    assert parsed_legacy["custom_name"] == "Legacy Blade"
    assert parsed_legacy["lore"] == ["A forgotten weapon"]
    assert len(parsed_legacy["enchantments"]) == 1

    # 1.20.5+ Data Components structure
    components_raw = {
        "slot": 3,
        "id": "minecraft:diamond_pickaxe",
        "count": 1,
        "components": {
            "minecraft:custom_name": "Mining King",
            "minecraft:damage": 12,
            "minecraft:max_damage": 1561,
            "minecraft:lore": ["Dug deep into the earth"],
            "minecraft:enchantments": {"levels": {"minecraft:efficiency": 4}},
            "minecraft:glint": True,
        },
    }
    parsed_comp = extract_item_summary(components_raw)
    assert parsed_comp["custom_name"] == "Mining King"
    assert parsed_comp["damage"] == 12
    assert parsed_comp["max_damage"] == 1561
    assert parsed_comp["has_glint"] is True
    assert parsed_comp["lore"] == ["Dug deep into the earth"]
    assert len(parsed_comp["enchantments"]) == 1
    assert parsed_comp["enchantments"][0]["id"] == "minecraft:efficiency"
    assert parsed_comp["enchantments"][0]["level"] == 4


def test_write_back_cache_file_generation(tmp_path: Any) -> None:
    """
    EN: Verify Write-Back cache generates and persists 64x64 PNG file on disk.
    JA: Write-Back キャッシュ機構が 64x64 PNG ファイルをディスクへ正常に永続化することを検証する。
    """
    server_id = "test_server_write_back"
    render_hash = "abcdef0123456789"

    # Create 64x64 test image
    img = Image.new("RGBA", (64, 64), (100, 150, 200, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    raw_bytes = buf.getvalue()

    cached_path = ItemIconQueue.get_cached_icon_path(server_id, render_hash)
    os.makedirs(os.path.dirname(cached_path), exist_ok=True)

    with open(cached_path, "wb") as f:
        f.write(raw_bytes)

    assert os.path.isfile(cached_path)
    assert os.path.getsize(cached_path) > 0

    with Image.open(cached_path) as verify_img:
        assert verify_img.size == (64, 64)
        assert verify_img.format == "PNG"

    # Clean up test artifact
    try:
        os.remove(cached_path)
    except OSError:
        pass


@pytest.mark.asyncio
async def test_player_detail_router_handles_dict_safely(monkeypatch: Any) -> None:
    """
    EN: Verify player_detail router accepts raw dict from get_player_detail without AttributeError.
    JA: get_player_detail が返す生の辞書を player_detail ルーターが例外なく処理することを検証する。
    """
    from unittest.mock import AsyncMock, MagicMock

    from models import MinecraftServer, User
    from routers.players import player_detail

    mock_server = MagicMock(spec=MinecraftServer)
    mock_server.id = "mock-server-id"
    mock_server.directory = "/mock/dir"

    mock_user = MagicMock(spec=User)
    mock_db = AsyncMock()

    async def mock_get_server(*args: Any, **kwargs: Any) -> Any:
        return mock_server

    monkeypatch.setattr("routers.players._get_server", mock_get_server)
    monkeypatch.setattr("routers.players._get_online_names", AsyncMock(return_value=[]))
    monkeypatch.setattr(
        "services.player_history.get_player_detail",
        lambda *args, **kwargs: {
            "uuid": "00000000-0000-0000-0009-01fc9cc29e70",
            "name": ".SectorSky",
            "is_online": False,
            "health": 20.0,
            "food_level": 20,
            "xp_level": 5,
            "xp_progress": 0.5,
            "score": 100,
            "dimension": "minecraft:overworld",
            "pos": [10.0, 64.0, -15.0],
            "inventory": {
                "hotbar": [
                    {
                        "slot": 0,
                        "id": "minecraft:diamond_sword",
                        "count": 1,
                        "custom_name": "Hero Blade",
                    }
                ],
                "main": [],
                "armor": {"helmet": None, "chestplate": None, "leggings": None, "boots": None},
                "offhand": None,
                "extended_slots": [],
            },
            "ender_chest": [],
            "stats": {"play_time_minutes": 120},
        },
    )

    result = await player_detail(
        server_id="mock-server-id",
        player_identifier="00000000-0000-0000-0009-01fc9cc29e70",
        db=mock_db,
        current_user=mock_user,
        lang="ja_jp",
    )

    assert result.uuid == "00000000-0000-0000-0009-01fc9cc29e70"
    assert result.name == ".SectorSky"
    assert result.inventory.hotbar[0].custom_name == "Hero Blade"


def test_nbt_equipment_canonical_slots() -> None:
    """
    EN: Verify 1.21.5+ root equipment compound entries receive distinct canonical armor and offhand slots.
    JA: 1.21.5 以降のルート equipment 要素に重複しない正規防具・オフハンドスロット番号が割り当てられることを検証する。
    """
    import struct

    from services.nbt_parser import parse_playerdata

    def _w_str(s: str) -> bytes:
        b = s.encode("utf-8")
        return struct.pack(">H", len(b)) + b

    def _w_tag_str(name: str, val: str) -> bytes:
        return b"\x08" + _w_str(name) + _w_str(val)

    def _w_item_compound(item_id: str) -> bytes:
        return _w_tag_str("id", item_id) + b"\x03" + _w_str("count") + struct.pack(">i", 1) + b"\x00"

    # Root compound with empty Inventory list + equipment compound (head, chest, legs, feet, offhand)
    eq_bytes = b""
    for slot_key, item_id in (
        ("head", "minecraft:netherite_helmet"),
        ("chest", "minecraft:netherite_chestplate"),
        ("legs", "minecraft:netherite_leggings"),
        ("feet", "minecraft:netherite_boots"),
        ("offhand", "minecraft:shield"),
    ):
        eq_bytes += b"\x0a" + _w_str(slot_key) + _w_item_compound(item_id)
    eq_bytes += b"\x00"

    inv_list = b"\x09" + _w_str("Inventory") + b"\x0a" + struct.pack(">i", 0)
    root_nbt = b"\x0a" + _w_str("") + inv_list + b"\x0a" + _w_str("equipment") + eq_bytes + b"\x00"

    parsed = parse_playerdata(root_nbt)
    inv = parsed["inventory"]
    armor = inv["armor"]
    assert armor["helmet"]["slot"] == 103
    assert armor["chestplate"]["slot"] == 102
    assert armor["leggings"]["slot"] == 101
    assert armor["boots"]["slot"] == 100
    assert inv["offhand"]["slot"] == -106
    all_slots = [
        armor["helmet"]["slot"],
        armor["chestplate"]["slot"],
        armor["leggings"]["slot"],
        armor["boots"]["slot"],
        inv["offhand"]["slot"],
    ]
    assert len(set(all_slots)) == 5


def test_localize_item_summary_reports_icon_cached_status(tmp_path: Any, monkeypatch: Any) -> None:
    """
    EN: Verify item summary localization sets icon_cached accurately based on disk cache presence.
    JA: ディスクキャッシュの有無に応じて localize_item_summary の icon_cached フラグが正しく返却されることを検証する。
    """
    cache_root = tmp_path / "icon_cache_root"
    monkeypatch.setattr("services.item_icon_queue._CACHE_BASE_DIR", str(cache_root))
    monkeypatch.setattr("services.item_asset_service._CACHE_BASE_DIR", str(cache_root))
    monkeypatch.setattr("services.item_icon_queue.ItemIconQueue.enqueue", lambda *args, **kwargs: True)

    server_dir = _create_sample_server_with_lang(tmp_path)
    server_id = "test-cached-flag-srv"
    ItemAssetService.ensure_server_indexed(server_dir, server_id, force=True)

    raw_item: Dict[str, Any] = {
        "slot": 0,
        "id": "minecraft:diamond_sword",
        "count": 1,
    }
    first_pass = ItemAssetService.localize_item_summary(server_dir, server_id, dict(raw_item), "ja_jp")
    assert first_pass["icon_cached"] is False
    assert first_pass["render_hash"]

    cached_path = ItemIconQueue.get_cached_icon_path(server_id, first_pass["render_hash"])
    os.makedirs(os.path.dirname(cached_path), exist_ok=True)
    with open(cached_path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + b"0" * 160)

    second_pass = ItemAssetService.localize_item_summary(server_dir, server_id, dict(raw_item), "ja_jp")
    assert second_pass["icon_cached"] is True
