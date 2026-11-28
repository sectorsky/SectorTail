# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automated regression tests for Category 1 essential Minecraft server management capabilities.
JA: 必須Minecraftサーバー管理機能（server.properties GUI、ワールド管理、バージョン更新、インベントリ、ハードリソース制限）の自動テスト。
"""

from __future__ import annotations

import gzip
import io
import os
import shutil
import tempfile

import pytest
from models import MinecraftServer
from services.nbt_parser import (
    TAG_COMPOUND,
    TAG_END,
    TAG_LONG,
    TAG_STRING,
    extract_item_summary,
    parse_level_dat,
    parse_playerdata,
)
from services.player_history import get_player_detail, list_server_players
from services.server_properties import read_categorized_properties, save_categorized_properties
from services.server_upgrade import upgrade_server_version
from services.world_manager import get_world_info, reset_dimension


def _create_minimal_level_dat_bytes(seed: int = 123456789, level_name: str = "TestWorld") -> bytes:
    """
    EN: Construct minimal binary GZip NBT stream matching Minecraft level.dat structure.
    JA: Minecraft の level.dat 構造に合致する最小限のバイナリ GZip NBT ストリームを生成する。
    """
    buf = io.BytesIO()
    # Root compound (TAG_Compound = 10, name = "")
    buf.write(bytes([TAG_COMPOUND]))
    buf.write((0).to_bytes(2, "big"))  # empty name length

    # Child compound: "Data"
    buf.write(bytes([TAG_COMPOUND]))
    name_bytes = "Data".encode("utf-8")
    buf.write(len(name_bytes).to_bytes(2, "big"))
    buf.write(name_bytes)

    # RandomSeed (TAG_Long = 4)
    buf.write(bytes([TAG_LONG]))
    seed_key = "RandomSeed".encode("utf-8")
    buf.write(len(seed_key).to_bytes(2, "big"))
    buf.write(seed_key)
    buf.write(seed.to_bytes(8, "big", signed=True))

    # LevelName (TAG_String = 8)
    buf.write(bytes([TAG_STRING]))
    name_key = "LevelName".encode("utf-8")
    buf.write(len(name_key).to_bytes(2, "big"))
    buf.write(name_key)
    val_bytes = level_name.encode("utf-8")
    buf.write(len(val_bytes).to_bytes(2, "big"))
    buf.write(val_bytes)

    # End Data compound
    buf.write(bytes([TAG_END]))
    # End Root compound
    buf.write(bytes([TAG_END]))

    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb") as gz:
        gz.write(buf.getvalue())
    return out.getvalue()


def test_nbt_parser_level_dat():
    """
    EN: Verify NBT parser extracts seed and level name correctly from gzip data.
    JA: NBTパーサーがGZipデータからシード値とワールド名を正常に抽出することを検証する。
    """
    raw_gz = _create_minimal_level_dat_bytes(seed=9876543210, level_name="CustomWorld")
    result = parse_level_dat(raw_gz)
    assert result["seed"] == "9876543210"
    assert result["level_name"] == "CustomWorld"


def test_nbt_parser_corrupt_fallback():
    """
    EN: Verify corrupted or empty data falls back gracefully without raising unhandled exceptions.
    JA: 破損データや空データに対して例外を送出せず安全にフォールバックすることを検証する。
    """
    assert parse_level_dat(b"corrupted_non_gzip_data") == {}
    player_data = parse_playerdata(b"")
    assert player_data["health"] == 20.0
    assert player_data["inventory"]["hotbar"] == []


def test_server_properties_java_roundtrip():
    """
    EN: Verify Java server.properties categorized reading, modification, and comment preservation.
    JA: Java版 server.properties のカテゴリ別読み取り、更新、およびコメント保持を検証する。
    """
    temp_dir = tempfile.mkdtemp()
    try:
        props_path = os.path.join(temp_dir, "server.properties")
        with open(props_path, "w", encoding="utf-8") as f:
            f.write("# Minecraft server properties\n")
            f.write("difficulty=easy\n")
            f.write("pvp=true\n")
            f.write("custom-mod-key=foobar\n")

        server = MinecraftServer(id="test-srv", name="test", server_type="paper", directory=temp_dir)
        res = read_categorized_properties(server)

        assert res["server_type"] == "paper"
        assert res["is_proxy"] is False
        assert res["properties"].get("difficulty") == "easy"
        assert res["properties"].get("pvp") == "true"
        assert res["custom_properties"].get("custom-mod-key") == "foobar"

        # Update difficulty and add a custom property
        save_categorized_properties(server, {"difficulty": "hard", "new-key": "hello"})

        res2 = read_categorized_properties(server)
        assert res2["properties"]["difficulty"] == "hard"
        assert res2["custom_properties"]["new-key"] == "hello"

        # Check comment preserved
        with open(props_path, "r", encoding="utf-8") as f:
            content = f.read()
            assert "# Minecraft server properties" in content
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_server_properties_proxy_handling():
    """
    EN: Verify proxy servers return proxy notification flag without accessing server.properties.
    JA: プロキシサーバーが server.properties を参照せず proxy 通知フラグを返すことを検証する。
    """
    server = MinecraftServer(id="test-proxy", name="proxy", server_type="velocity", directory="/tmp")
    res = read_categorized_properties(server)
    assert res["is_proxy"] is True
    assert res["has_game_properties"] is False


def test_world_manager_reset_and_backup():
    """
    EN: Verify dimension reset removes target dimension files and writes safety backup archive.
    JA: ディメンションリセットが対象ファイルを削除し、安全バックアップを作成することを検証する。
    """
    temp_srv = tempfile.mkdtemp()
    try:
        # Create world structure for paper server: world, world_nether, world_the_end
        world_dir = os.path.join(temp_srv, "world")
        nether_dir = os.path.join(temp_srv, "world_nether")
        os.makedirs(world_dir, exist_ok=True)
        os.makedirs(os.path.join(nether_dir, "DIM-1", "region"), exist_ok=True)
        sample_chunk = os.path.join(nether_dir, "DIM-1", "region", "r.0.0.mca")
        with open(sample_chunk, "wb") as f:
            f.write(b"nether chunk data")

        # Write minimal level.dat
        with open(os.path.join(world_dir, "level.dat"), "wb") as f:
            f.write(_create_minimal_level_dat_bytes(11223344, "world"))

        server = MinecraftServer(id="world-srv", name="world-srv", server_type="paper", directory=temp_srv)
        info = get_world_info(server)
        assert info["level_seed"] == "11223344"
        assert any(d["id"] == "nether" and d["exists"] for d in info["dimensions"])

        # Reset nether
        reset_res = reset_dimension(server, "nether")
        backup_file = reset_res["backup_archive"]
        assert os.path.isfile(backup_file)
        assert not os.path.exists(sample_chunk)
    finally:
        shutil.rmtree(temp_srv, ignore_errors=True)


@pytest.mark.asyncio
async def test_server_upgrade_validation_and_backup():
    """
    EN: Verify in-place server version upgrade creates executable backup and rejects invalid core families.
    JA: インプレース更新が実行ファイル退避を作成し、不整合なコア系統への変更を拒否することを検証する。
    """
    temp_srv = tempfile.mkdtemp()
    try:
        current_jar = os.path.join(temp_srv, "paper-1.20.4-400.jar")
        with open(current_jar, "wb") as f:
            f.write(b"original jar payload")

        server = MinecraftServer(
            id="up-srv",
            name="up-srv",
            server_type="paper",
            mc_version="1.20.4",
            jar_file="paper-1.20.4-400.jar",
            launch_file="paper-1.20.4-400.jar",
            directory=temp_srv,
        )

        # Incompatible core family switch Paper -> Forge must raise ValueError
        with pytest.raises(ValueError):
            await upgrade_server_version(
                server,
                target_version="1.21.1",
                target_type="forge",
                download_now=False,
            )

        # Compatible switch Paper -> Purpur
        res = await upgrade_server_version(
            server,
            target_version="1.21.1",
            target_type="purpur",
            download_now=False,
        )
        assert res["backup_file"].endswith(".bak")
        assert os.path.isfile(res["backup_file"])
        assert server.server_type == "purpur"
        assert server.mc_version == "1.21.1"
    finally:
        shutil.rmtree(temp_srv, ignore_errors=True)


def test_player_history_and_detail_resolution():
    """
    EN: Verify player resolution combines usercache, stats, and online status.
    JA: プレイヤー情報解決が usercache、統計、およびオンライン状態を統合することを検証する。
    """
    temp_srv = tempfile.mkdtemp()
    try:
        import json

        cache_file = os.path.join(temp_srv, "usercache.json")
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(
                [
                    {"name": "Steve", "uuid": "00000000-0000-0000-0000-000000000001"},
                    {"name": "Alex", "uuid": "00000000-0000-0000-0000-000000000002"},
                ],
                f,
            )

        # Steve is online, Alex is offline
        players = list_server_players(temp_srv, online_names=["Steve"])
        assert len(players) == 2
        steve = next(p for p in players if p["name"] == "Steve")
        alex = next(p for p in players if p["name"] == "Alex")
        assert steve["is_online"] is True
        assert alex["is_online"] is False

        # Detail query for Steve without dat file returns default stats
        detail = get_player_detail(temp_srv, "Steve", online_names=["Steve"])
        assert detail["name"] == "Steve"
        assert detail["is_online"] is True
        assert detail["health"] == 20.0
    finally:
        shutil.rmtree(temp_srv, ignore_errors=True)


def test_nbt_item_summary_legacy_tag():
    """
    EN: Verify legacy tag compound extraction (display Name/Lore, color, Potion, Enchantments, glint, damage).
    JA: レガシー tag コンパウンド（表示名・説明文・染色・ポーション・エンチャント・輝き・耐久）の抽出を検証する。
    """
    raw_item = {
        "id": "minecraft:diamond_sword",
        "Count": 1,
        "Slot": 0,
        "tag": {
            "Damage": 42,
            "display": {
                "Name": '{"text":"Excalibur"}',
                "Lore": ['{"text":"Legendary Sword"}'],
                "color": 0xFF00AA,
            },
            "Potion": "minecraft:swiftness",
            "Enchantments": [
                {"id": "minecraft:sharpness", "lvl": 5},
            ],
        },
    }
    summary = extract_item_summary(raw_item)
    assert summary["item_id"] == "minecraft:diamond_sword"
    assert summary["custom_name"] == "Excalibur"
    assert summary["display_name"] == "Excalibur"
    assert summary["lore"] == ["Legendary Sword"]
    assert summary["damage"] == 42
    assert summary["tint_color"] == "#ff00aa"
    assert summary["sub_type_key"] == "minecraft:swiftness"
    assert summary["has_glint"] is True
    assert len(summary["enchantments"]) == 1
    assert summary["enchantments"][0]["id"] == "minecraft:sharpness"
    assert summary["enchantments"][0]["level"] == 5
    assert len(summary["render_hash"]) == 16


def test_nbt_item_summary_components():
    """
    EN: Verify modern components extraction (custom_name, lore, dyed_color, glint override, trim, damage).
    JA: 現代の components（カスタム名、説明文、染色、輝き上書き、トリム装飾、耐久値）の抽出を検証する。
    """
    raw_item = {
        "id": "diamond_chestplate",
        "count": 1,
        "slot": 102,
        "components": {
            "minecraft:custom_name": '{"text":"Aegis Armor"}',
            "minecraft:lore": ['{"text":"Protected by ancient magic"}'],
            "minecraft:dyed_color": {"rgb": 0x00FF00},
            "minecraft:enchantment_glint_override": False,
            "minecraft:damage": 15,
            "minecraft:max_damage": 528,
            "minecraft:trim": {
                "material": "minecraft:netherite",
                "pattern": "minecraft:silence",
            },
            "minecraft:enchantments": {
                "levels": {
                    "minecraft:protection": 4,
                }
            },
        },
    }
    summary = extract_item_summary(raw_item)
    assert summary["item_id"] == "minecraft:diamond_chestplate"
    assert summary["custom_name"] == "Aegis Armor"
    assert summary["lore"] == ["Protected by ancient magic"]
    assert summary["tint_color"] == "#00ff00"
    assert summary["damage"] == 15
    assert summary["max_damage"] == 528
    # Glint override explicitly False despite having protection 4
    assert summary["has_glint"] is False
    assert len(summary["enchantments"]) == 1
    assert summary["enchantments"][0]["id"] == "minecraft:protection"
    assert summary["enchantments"][0]["level"] == 4


def test_nbt_item_summary_bedrock_and_schema_validation():
    """
    EN: Verify Bedrock NBT parsing and Pydantic schema serialization compatibility.
    JA: 統合版 NBT の正規化抽出と Pydantic スキーマの相互互換性を検証する。
    """
    from schemas import ItemSummaryOut

    raw_bedrock_item = {
        "Name": "iron_sword",
        "Count": 1,
        "Damage": 5,
        "Slot": 1,
        "tag": {
            "customColor": 0x0000FF,
            "ench": [
                {"id": 9, "lvl": 2},  # Sharpness
            ],
        },
    }
    summary = extract_item_summary(raw_bedrock_item)
    assert summary["item_id"] == "minecraft:iron_sword"
    assert summary["damage"] == 5
    assert summary["tint_color"] == "#0000ff"
    assert summary["has_glint"] is True
    assert len(summary["enchantments"]) == 1
    assert summary["enchantments"][0]["id"] == "minecraft:sharpness"
    assert summary["enchantments"][0]["level"] == 2

    # Validate ItemSummaryOut schema parses both summary and legacy dict
    out = ItemSummaryOut(**summary)
    assert out.id == "minecraft:iron_sword"
    assert out.item_id == "minecraft:iron_sword"
    assert out.has_glint is True
    assert out.tint_color == "#0000ff"

    # Backward compatibility with minimal legacy schema
    legacy_out = ItemSummaryOut(slot=2, id="minecraft:stick", count=4)
    assert legacy_out.item_id == "minecraft:stick"
    assert legacy_out.raw_id == "minecraft:stick"
    assert legacy_out.count == 4
    assert legacy_out.has_glint is False
