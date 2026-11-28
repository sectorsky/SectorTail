# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and integration tests for Bedrock Dedicated Server online player querying, log history, LevelDB parsing, and API endpoints.
JA: Bedrock Dedicated Server のオンラインプレイヤー照会、参加履歴ログ解析、LevelDB 復号、および API ルーターの単体・統合テスト。
"""

from __future__ import annotations

import asyncio
import json
import struct
import zlib
from pathlib import Path
from typing import Any, Dict, List, Tuple
from unittest.mock import AsyncMock, MagicMock

import pytest
from models import MinecraftServer, User
from services.bedrock_leveldb import load_bedrock_world_players, parse_le_nbt_bytes
from services.minecraft import BedrockProcess
from services.player_history import get_player_detail, list_server_players


def _encode_varint(val: int) -> bytes:
    out = bytearray()
    while True:
        b = val & 0x7F
        val >>= 7
        if val:
            out.append(b | 0x80)
        else:
            out.append(b)
            break
    return bytes(out)


def _encode_le_nbt_value(tag_type: int, value: Any) -> bytes:
    if tag_type == 1:
        return struct.pack("<b", int(value))
    if tag_type == 2:
        return struct.pack("<h", int(value))
    if tag_type == 3:
        return struct.pack("<i", int(value))
    if tag_type == 4:
        return struct.pack("<q", int(value))
    if tag_type == 5:
        return struct.pack("<f", float(value))
    if tag_type == 6:
        return struct.pack("<d", float(value))
    if tag_type == 8:
        raw = str(value).encode("utf-8")
        return struct.pack("<H", len(raw)) + raw
    if tag_type == 9:
        elem_type, items = value
        buf = bytearray([elem_type]) + struct.pack("<i", len(items))
        for item in items:
            buf.extend(_encode_le_nbt_value(elem_type, item))
        return bytes(buf)
    if tag_type == 10:
        buf = bytearray()
        for name, (ftype, fval) in value.items():
            name_raw = name.encode("utf-8")
            buf.append(ftype)
            buf.extend(struct.pack("<H", len(name_raw)))
            buf.extend(name_raw)
            buf.extend(_encode_le_nbt_value(ftype, fval))
        buf.append(0)
        return bytes(buf)
    raise ValueError(f"Unsupported test tag type {tag_type}")


def _encode_le_nbt_root(compound_fields: Dict[str, Tuple[int, Any]]) -> bytes:
    return b"\x0a\x00\x00" + _encode_le_nbt_value(10, compound_fields)


def _build_wal_record(seq: int, entries: List[Tuple[int, bytes, bytes]]) -> bytes:
    batch = bytearray(struct.pack("<QI", seq, len(entries)))
    for ktype, key, val in entries:
        batch.append(ktype)
        batch.extend(_encode_varint(len(key)))
        batch.extend(key)
        if ktype == 1:
            batch.extend(_encode_varint(len(val)))
            batch.extend(val)
    payload = bytes(batch)
    return struct.pack("<IHB", 0, len(payload), 1) + payload


def _build_ldb_sstable(sorted_items: List[Tuple[bytes, int, int, bytes]]) -> bytes:
    """
    EN: Construct minimal compressed LevelDB SSTable using BDS raw-deflate block compression (type=4).
    JA: BDS 準拠の raw deflate ブロック圧縮 (type=4) を用いた最小構成 LevelDB SSTable を生成する。
    """
    data_buf = bytearray()
    last_ikey = b""
    for key, seq, vtype, val in sorted_items:
        ikey = key + struct.pack("<Q", (seq << 8) | vtype)
        data_buf.extend(_encode_varint(0))
        data_buf.extend(_encode_varint(len(ikey)))
        data_buf.extend(_encode_varint(len(val)))
        data_buf.extend(ikey)
        data_buf.extend(val)
        last_ikey = ikey
    data_buf.extend(struct.pack("<II", 0, 1))  # 1 restart at offset 0

    comp_obj = zlib.compressobj(level=6, wbits=-zlib.MAX_WBITS)
    comp_data = comp_obj.compress(bytes(data_buf)) + comp_obj.flush()

    data_off = 0
    data_sz = len(comp_data)
    file_buf = bytearray(comp_data)
    file_buf.append(4)  # kZlibRawCompression
    file_buf.extend(b"\x00\x00\x00\x00")

    handle = _encode_varint(data_off) + _encode_varint(data_sz)
    idx_buf = bytearray()
    idx_buf.extend(_encode_varint(0))
    idx_buf.extend(_encode_varint(len(last_ikey)))
    idx_buf.extend(_encode_varint(len(handle)))
    idx_buf.extend(last_ikey)
    idx_buf.extend(handle)
    idx_buf.extend(struct.pack("<II", 0, 1))

    comp_idx_obj = zlib.compressobj(level=6, wbits=-zlib.MAX_WBITS)
    comp_idx = comp_idx_obj.compress(bytes(idx_buf)) + comp_idx_obj.flush()

    idx_off = len(file_buf)
    idx_sz = len(comp_idx)
    file_buf.extend(comp_idx)
    file_buf.append(4)
    file_buf.extend(b"\x00\x00\x00\x00")

    footer_handles = _encode_varint(0) + _encode_varint(0) + _encode_varint(idx_off) + _encode_varint(idx_sz)
    padded_footer = footer_handles.ljust(40, b"\x00") + b"\x57\xfb\x80\x8b\x24\x75\x47\xdb"
    file_buf.extend(padded_footer)
    return bytes(file_buf)


@pytest.mark.asyncio
async def test_bedrock_two_line_list_command_parsing() -> None:
    """
    EN: Verify multi-line BDS 'list' output and >2000-line rolling log buffers resolve online players cleanly.
    JA: 統合版サーバーの複数行 'list' 出力および 2000 行リングバッファ超過環境でオンラインプレイヤー名を取得できることを検証する。
    """
    proc = BedrockProcess("test-bed-id", "/tmp/bed")
    proc.status = "running"
    proc.process = MagicMock()

    # Fill buffer to 2000-line rolling capacity first to guard against tail slicing regressions.
    for idx in range(2005):
        await proc._broadcast(f"[2026-11-13 07:00:00:000 INFO] Startup noise {idx}")

    async def fake_send(cmd: str) -> bool:
        assert cmd == "list"

        async def _emit() -> None:
            await asyncio.sleep(0.02)
            await proc._broadcast("[2026-11-13 07:13:52:489 INFO] There are 2/10 players online:")
            await asyncio.sleep(0.02)
            await proc._broadcast("[2026-11-13 07:13:52:490 INFO] Background status tick")
            await asyncio.sleep(0.02)
            await proc._broadcast("SectorSky, Alex Bedrock")

        asyncio.create_task(_emit())
        return True

    proc.send_command = fake_send  # type: ignore[method-assign]
    names = await proc.get_online_player_names(timeout=2.0)
    assert names == ["SectorSky", "Alex Bedrock"]

    # Reset cache and verify zero players count returns empty list immediately.
    proc._cached_online_names = None
    proc._cached_online_names_time = 0.0

    async def fake_send_zero(cmd: str) -> bool:
        await proc._broadcast("[2026-11-13 07:15:00:000 INFO] There are 0/10 players online:")
        return True

    proc.send_command = fake_send_zero  # type: ignore[method-assign]
    names_zero = await proc.get_online_player_names(timeout=1.0)
    assert names_zero == []


def test_bedrock_leveldb_wal_and_sst_parsing(tmp_path: Path) -> None:
    """
    EN: Verify pure-Python Bedrock LevelDB SSTable/WAL reader decodes Little-Endian player NBT across files.
    JA: ピュア Python Bedrock LevelDB リーダーが SSTable と WAL からリトルエンディアン NBT を復号できることを検証する。
    """
    srv_dir = tmp_path / "bed_srv"
    db_dir = srv_dir / "worlds" / "Bedrock level" / "db"
    db_dir.mkdir(parents=True)
    (srv_dir / "bedrock_server").write_text("", encoding="utf-8")

    ptr_nbt = _encode_le_nbt_root(
        {
            "MsaId": (8, "0e3a2395-7cc0-3693-b105-e8af6c12035c"),
            "ServerId": (8, "player_server_5b555e8d-567c-436b-be03-66643d0757d3"),
        }
    )
    old_player_nbt = _encode_le_nbt_root(
        {
            "DimensionId": (3, 0),
            "PlayerLevel": (3, 1),
        }
    )

    sst_bytes = _build_ldb_sstable(
        [
            (b"player_0e3a2395-7cc0-3693-b105-e8af6c12035c", 1, 1, ptr_nbt),
            (b"player_server_5b555e8d-567c-436b-be03-66643d0757d3", 2, 1, old_player_nbt),
        ]
    )
    (db_dir / "000005.ldb").write_bytes(sst_bytes)

    new_player_nbt = _encode_le_nbt_root(
        {
            "DimensionId": (3, 1),
            "PlayerLevel": (3, 7),
            "PlayerLevelProgress": (5, 0.25),
            "Pos": (9, (5, [12.5, 70.0, -34.25])),
            "Attributes": (
                9,
                (
                    10,
                    [
                        {"Name": (8, "minecraft:health"), "Base": (5, 20.0), "Current": (5, 16.0)},
                        {"Name": (8, "minecraft:player.hunger"), "Base": (5, 20.0), "Current": (5, 18.0)},
                    ],
                ),
            ),
            "Inventory": (
                9,
                (
                    10,
                    [
                        {"Name": (8, "minecraft:oak_log"), "Count": (1, 16), "Damage": (2, 0), "Slot": (1, 0)},
                        {"Name": (8, "minecraft:diamond_sword"), "Count": (1, 1), "Damage": (2, 12), "Slot": (1, 9)},
                        {"Name": (8, ""), "Count": (1, 0), "Damage": (2, 0), "Slot": (1, 1)},
                    ],
                ),
            ),
            "Armor": (
                9,
                (
                    10,
                    [
                        {"Name": (8, "minecraft:iron_helmet"), "Count": (1, 1), "Damage": (2, 0)},
                        {},
                        {},
                        {},
                    ],
                ),
            ),
            "Offhand": (
                9,
                (
                    10,
                    [
                        {"Name": (8, "minecraft:shield"), "Count": (1, 1), "Damage": (2, 0)},
                    ],
                ),
            ),
            "EnderChestInventory": (
                9,
                (
                    10,
                    [
                        {"Name": (8, "minecraft:apple"), "Count": (1, 5), "Damage": (2, 0), "Slot": (1, 2)},
                    ],
                ),
            ),
        }
    )

    wal_bytes = _build_wal_record(10, [(1, b"player_server_5b555e8d-567c-436b-be03-66643d0757d3", new_player_nbt)])
    # Append incomplete trailing header to simulate live server mid-flush WAL state.
    wal_bytes += struct.pack("<IHB", 123, 999, 1) + b"\x00\x01"
    (db_dir / "000006.log").write_bytes(wal_bytes)

    parsed_direct = parse_le_nbt_bytes(new_player_nbt)
    assert parsed_direct["DimensionId"] == 1

    world_data = load_bedrock_world_players(srv_dir)
    assert world_data["pointer_map"]["0e3a2395-7cc0-3693-b105-e8af6c12035c"] == (
        "player_server_5b555e8d-567c-436b-be03-66643d0757d3"
    )
    server_nbt = world_data["server_players"]["player_server_5b555e8d-567c-436b-be03-66643d0757d3"]
    # Newer WAL record overrides older SSTable record cleanly.
    assert server_nbt["DimensionId"] == 1
    assert server_nbt["PlayerLevel"] == 7


def test_bedrock_history_and_detail_resolution(tmp_path: Path) -> None:
    """
    EN: Verify Bedrock player summary listing and detail inspection resolve logs, XUIDs, vitals, and inventory.
    JA: Bedrock プレイヤーの一覧取得および詳細取得がログ履歴、XUID、バイタル、所持品を正しく解決することを検証する。
    """
    srv_dir = tmp_path / "bed_srv_full"
    db_dir = srv_dir / "worlds" / "Custom World" / "db"
    db_dir.mkdir(parents=True)
    (srv_dir / "bedrock_server").write_text("", encoding="utf-8")
    (srv_dir / "server.properties").write_text("level-name=Custom World\n", encoding="utf-8")

    player_nbt = _encode_le_nbt_root(
        {
            "DimensionId": (3, 0),
            "PlayerLevel": (3, 4),
            "PlayerLevelProgress": (5, 0.5),
            "Pos": (9, (5, [10.0, 64.0, 20.0])),
            "Attributes": (
                9,
                (
                    10,
                    [
                        {"Name": (8, "minecraft:health"), "Base": (5, 20.0), "Current": (5, 19.0)},
                        {"Name": (8, "minecraft:player.hunger"), "Base": (5, 20.0), "Current": (5, 15.0)},
                    ],
                ),
            ),
            "Inventory": (
                9,
                (
                    10,
                    [
                        {"Name": (8, "minecraft:white_wool"), "Count": (1, 3), "Damage": (2, 0), "Slot": (1, 0)},
                        {"Name": (8, "minecraft:dirt"), "Count": (1, 12), "Damage": (2, 0), "Slot": (1, 10)},
                    ],
                ),
            ),
            "Armor": (9, (10, [{}, {}, {}, {}])),
            "Offhand": (9, (10, [{}])),
            "EnderChestInventory": (9, (10, [])),
        }
    )
    wal = _build_wal_record(
        1,
        [
            (
                1,
                b"player_0e3a2395-7cc0-3693-b105-e8af6c12035c",
                _encode_le_nbt_root(
                    {
                        "MsaId": (8, "0e3a2395-7cc0-3693-b105-e8af6c12035c"),
                        "ServerId": (8, "player_server_5b555e8d-567c-436b-be03-66643d0757d3"),
                    }
                ),
            ),
            (1, b"player_server_5b555e8d-567c-436b-be03-66643d0757d3", player_nbt),
        ],
    )
    (db_dir / "000001.log").write_bytes(wal)

    extra_logs = [
        "--- [2026-11-12T22:00:00+00:00] Server bed-id session started (PID=100) ---",
        "[2026-11-13 07:09:50:922 INFO] Player connected: SectorSky, xuid: 2535459263782512",
        "[2026-11-13 07:09:53:052 INFO] Player Spawned: SectorSky xuid: 2535459263782512, pfid: CF61319FE5C020C9",
        "[2026-11-13 07:14:50:000 INFO] Player disconnected: SectorSky, xuid: 2535459263782512, pfid: CF61319FE5C020C9",
    ]

    summary_offline = list_server_players(
        str(srv_dir),
        online_names=[],
        server_id="missing-log-sid",
        server_type="bedrock",
        extra_logs=extra_logs,
    )
    assert len(summary_offline) == 1
    row = summary_offline[0]
    assert row["name"] == "SectorSky"
    assert row["uuid"] == "2535459263782512"
    assert row["is_online"] is False
    assert row["has_data"] is True
    assert row["last_seen"] is not None
    assert row["stats"]["play_time_minutes"] == 5

    # Inspect by XUID, Floodgate hex UUID, and gamertag.
    for ident in ("2535459263782512", "SectorSky", "sectorsky", "00000000-0000-0000-0009-01fc9cc29e70"):
        detail = get_player_detail(
            str(srv_dir),
            ident,
            online_names=["SectorSky"],
            server_id="missing-log-sid",
            server_type="bedrock",
            extra_logs=extra_logs,
        )
        assert detail is not None
        assert detail["name"] == "SectorSky"
        assert detail["is_online"] is True
        assert detail["health"] == 19.0
        assert detail["food_level"] == 15
        assert detail["xp_level"] == 4
        assert detail["inventory"]["hotbar"][0]["item_id"] == "minecraft:white_wool"
        assert detail["inventory"]["hotbar"][0]["damage"] is None
        assert detail["inventory"]["main"][0]["item_id"] == "minecraft:dirt"


@pytest.mark.asyncio
async def test_bedrock_players_router_endpoints(monkeypatch: Any, tmp_path: Path) -> None:
    """
    EN: Verify /history and /detail routers support Bedrock servers without issuing unsupported Java save-all commands.
    JA: /history および /detail API ルーターが Bedrock サーバーで save-all を送信せず正しく応答することを検証する。
    """
    from routers.players import online_players, player_detail, player_history_list

    srv_dir = tmp_path / "bed_router"
    srv_dir.mkdir()
    (srv_dir / "bedrock_server").write_text("", encoding="utf-8")
    (srv_dir / "allowlist.json").write_text(
        json.dumps([{"name": "SectorSky", "xuid": "2535459263782512"}]),
        encoding="utf-8",
    )

    mock_proc = BedrockProcess("bed-router-sid", str(srv_dir))
    mock_proc.status = "running"
    mock_proc.process = MagicMock()
    sent_commands: List[str] = []

    async def fake_send(cmd: str) -> bool:
        sent_commands.append(cmd)
        if cmd == "list":
            await mock_proc._broadcast("[2026-11-13 07:13:52:489 INFO] There are 1/10 players online:")
            await mock_proc._broadcast("SectorSky")
        return True

    mock_proc.send_command = fake_send  # type: ignore[method-assign]
    mock_proc.log_buffer.extend(
        [
            "[2026-11-13 07:12:00:000 INFO] Player connected: SectorSky, xuid: 2535459263782512",
        ]
    )

    mock_server = MagicMock(spec=MinecraftServer)
    mock_server.id = "bed-router-sid"
    mock_server.directory = str(srv_dir)
    mock_server.server_type = "bedrock"

    mock_user = MagicMock(spec=User)
    mock_db = AsyncMock()

    monkeypatch.setattr("routers.players._get_server", AsyncMock(return_value=mock_server))
    monkeypatch.setattr(
        "routers.players.MinecraftManager.get", lambda sid: mock_proc if sid == "bed-router-sid" else None
    )

    online_res = await online_players(server_id="bed-router-sid", db=mock_db, current_user=mock_user)
    assert online_res["players"] == ["SectorSky"]
    assert online_res["count"] == 1
    assert online_res["source"] == "live"

    history_res = await player_history_list(
        server_id="bed-router-sid",
        lang="ja_JP",
        db=mock_db,
        current_user=mock_user,
    )
    assert len(history_res) == 1
    assert history_res[0]["name"] == "SectorSky"
    assert history_res[0]["uuid"] == "2535459263782512"
    assert history_res[0]["is_online"] is True

    detail_res = await player_detail(
        server_id="bed-router-sid",
        player_identifier="2535459263782512",
        lang="ja_JP",
        db=mock_db,
        current_user=mock_user,
    )
    assert "save-all" not in sent_commands
    assert detail_res.name == "SectorSky"
    assert detail_res.uuid == "2535459263782512"
    assert detail_res.is_online is True
