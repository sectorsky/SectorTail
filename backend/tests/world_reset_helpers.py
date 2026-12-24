# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Builders of on-disk worlds that mirror the folder layouts written by real servers.
JA: 実際のサーバーが生成するフォルダ構成を再現した、テスト用ワールドの生成ヘルパー。
"""

from __future__ import annotations

import gzip
import struct
from pathlib import Path
from types import SimpleNamespace
from typing import Any

SEED = 12345


def _name(text: str) -> bytes:
    raw = text.encode("utf-8")
    return struct.pack(">H", len(raw)) + raw


def _compound(name: str, body: bytes) -> bytes:
    return b"\x0a" + _name(name) + body + b"\x00"


def level_dat(seed: int | None) -> bytes:
    generation = b"" if seed is None else _compound("WorldGenSettings", b"\x04" + _name("seed") + struct.pack(">q", seed))
    body = generation + b"\x08" + _name("LevelName") + _name("world")
    return gzip.compress(_compound("", _compound("Data", body)))


def seed_dat(seed: int) -> bytes:
    return gzip.compress(_compound("", _compound("data", b"\x04" + _name("seed") + struct.pack(">q", seed))))


def _write(root: Path, files: dict[str, bytes]) -> None:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def _terrain(root: str, *state: str) -> dict[str, bytes]:
    files = {f"{root}/{kind}/r.0.0.mca": f"{root}/{kind}".encode() for kind in ("region", "poi", "entities")}
    return {**files, **{f"{root}/{name}": b"state" for name in state}}


_PLAYER_LEGACY = {"world/playerdata/p.dat": b"p", "world/stats/p.json": b"s", "world/advancements/p.json": b"a"}
_PLAYER_MODERN = {"world/players/data/p.dat": b"p", "world/players/stats/p.json": b"s"}
_PACKS = {"world/datapacks/pack/pack.mcmeta": b"{}"}

LAYOUTS: dict[str, tuple[str, dict[str, bytes]]] = {
    "vanilla_legacy": (
        "vanilla",
        {
            "world/level.dat": level_dat(SEED),
            "world/data/raids.dat": b"raids",
            "world/data/map_0.dat": b"map",
            **_terrain("world"),
            **_terrain("world/DIM-1", "data/raids.dat", "data/world_border.dat"),
            **_terrain("world/DIM1", "data/raids_end.dat"),
            **_PLAYER_LEGACY,
            **_PACKS,
        },
    ),
    "paper_legacy": (
        "paper",
        {
            "world/level.dat": level_dat(SEED),
            "world/uid.dat": b"uid",
            "world/paper-world.yml": b"cfg",
            **_terrain("world"),
            "world_nether/level.dat": level_dat(SEED),
            "world_nether/paper-world.yml": b"cfg",
            **_terrain("world_nether/DIM-1", "data/raids.dat"),
            "world_the_end/level.dat": level_dat(SEED),
            **_terrain("world_the_end/DIM1"),
            **_PLAYER_LEGACY,
            **_PACKS,
        },
    ),
    "vanilla_modern": (
        "vanilla",
        {
            "world/level.dat": level_dat(None),
            "world/data/minecraft/world_gen_settings.dat": seed_dat(SEED),
            **_terrain("world/dimensions/minecraft/overworld", "data/minecraft/raids.dat"),
            **_terrain("world/dimensions/minecraft/the_nether"),
            **_terrain("world/dimensions/minecraft/the_end", "data/minecraft/ender_dragon_fight.dat"),
            **_PLAYER_MODERN,
            **_PACKS,
        },
    ),
    "paper_modern": (
        "paper",
        {
            "world/level.dat": level_dat(None),
            "world/dimensions/minecraft/overworld/paper-world.yml": b"cfg",
            "world/dimensions/minecraft/overworld/data/minecraft/world_gen_settings.dat": seed_dat(SEED),
            "world/dimensions/minecraft/the_nether/data/minecraft/world_gen_settings.dat": seed_dat(SEED),
            "world/dimensions/minecraft/the_nether/paper-world.yml": b"cfg",
            **_terrain("world/dimensions/minecraft/overworld"),
            **_terrain("world/dimensions/minecraft/the_nether"),
            **_terrain("world/dimensions/minecraft/the_end", "data/minecraft/ender_dragon_fight.dat"),
            **_PLAYER_MODERN,
            **_PACKS,
        },
    ),
}


def make_server(root: Path, layout: str, **attributes: Any) -> SimpleNamespace:
    """
    EN: Write a server folder of the named layout and return a stand-in for its database row.
    JA: 指定した構成のサーバーフォルダを書き出し、DB の行に相当する代替オブジェクトを返す。
    """
    root.mkdir(parents=True, exist_ok=True)
    if layout == "bedrock":
        server_type = "bedrock"
        seed = b"\x04\x0a\x00RandomSeed" + struct.pack("<q", SEED)
        world = "worlds/Bedrock level"
        _write(
            root,
            {
                f"{world}/level.dat": b"\x0a\x00\x00\x00\x00\x00\x00\x00" + seed,
                f"{world}/db/000005.ldb": b"terrain and players",
                f"{world}/world_behavior_packs.json": b"[]",
            },
        )
        properties = "level-name=Bedrock level\nlevel-seed=old\n"
    else:
        server_type, files = LAYOUTS[layout]
        _write(root, files)
        properties = "#comment\nmotd=hello\nlevel-name = world\nlevel-seed=old\nserver-port=25565\n"
    (root / "server.properties").write_text(properties, encoding="utf-8")
    values = {"id": "srv", "name": "srv", "display_name": "", "server_type": server_type, "status": "stopped"}
    return SimpleNamespace(directory=str(root), **{**values, **attributes})


def add_world(root: Path, name: str) -> None:
    _write(root, {f"{name}/level.dat": level_dat(99), **_terrain(name)})


def add_dimension(root: Path, key: str) -> None:
    _write(root, _terrain(f"world/dimensions/{key}"))


def snapshot(root: Path) -> dict[str, bytes]:
    """
    EN: Capture every file under a folder, so that two states can be compared exactly.
    JA: フォルダ配下の全ファイルを取得し、2 つの状態を厳密に比較できるようにする。
    """
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()}
