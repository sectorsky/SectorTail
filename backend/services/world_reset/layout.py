# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Detect how a server stores its worlds and which files belong to each resettable target.
JA: サーバーのワールド保存構成と、リセット対象ごとに該当するファイルを判別する。

EN: Java Edition 26.1 moved every dimension to <level>/dimensions/<namespace>/<path>. Earlier versions use
    <level>/region plus DIM-1 / DIM1, and Bukkit-based servers of that era keep them in sibling folders.
    Detection fails closed: anything ambiguous raises WorldResetError instead of guessing a folder to delete.
JA: Java 版 26.1 以降は全次元を <level>/dimensions/<namespace>/<path> に保存する。それより前は
    <level>/region と DIM-1 / DIM1 を使い、当時の Bukkit 系サーバーは隣のフォルダに分けて保存する。
    判別できない場合は削除対象を推測せず、WorldResetError を送出して中止する。
"""

from __future__ import annotations

import os
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from services.nbt_parser import parse_level_dat, parse_nbt_bytes
from services.path_safety import UnsafePathError, resolve_within
from services.server_capabilities import SERVER_CAPABILITIES
from services.server_properties import _parse_properties
from services.world_reset.errors import WorldResetError

QUARANTINE_DIR = ".sectortail-world-reset"

OVERWORLD = "overworld"
NETHER = "nether"
THE_END = "the_end"
MAIN_TARGETS = (OVERWORLD, NETHER, THE_END)

_VANILLA_KEYS = {OVERWORLD: "overworld", NETHER: "the_nether", THE_END: "the_end"}
_LEGACY_DIRS = {NETHER: ("_nether", "DIM-1"), THE_END: ("_the_end", "DIM1")}
_TERRAIN_DIRS = ("region", "poi", "entities")
# EN: Saved state that refers to erased chunks. Other data files hold seeds, game rules, maps, and world borders.
# JA: 消去するチャンクに紐づく保存データ。それ以外の data にはシード値・ゲームルール・地図・境界が含まれる。
_CHUNK_STATE_FILES = (
    "data/raids.dat",
    "data/raids_end.dat",
    "data/minecraft/raids.dat",
    "data/minecraft/ender_dragon_fight.dat",
)
_PLUGIN_SERVER_TYPES = frozenset({"paper", "purpur", "folia", "spigot", "youer"})
_PLAYER_DATA = ("players", "playerdata", "advancements", "stats")
# EN: The Nether and End copies of paper-world.yml are left out for 26.1+: Paper treats a dimension folder that
#     exists without its seed file as damaged and refuses to start.
# JA: 26.1 以降のネザーとエンドの paper-world.yml は含めない。Paper はシード値ファイルのない次元フォルダを
#     破損とみなし、起動を中止するため。
_JAVA_PACK_DATA = ("datapacks", "paper-world.yml", "dimensions/minecraft/overworld/paper-world.yml")
_BEDROCK_PACK_DATA = (
    "world_behavior_packs.json",
    "world_resource_packs.json",
    "behavior_packs",
    "resource_packs",
)
_MAX_DIMENSION_DEPTH = 4
_BEDROCK_SEED_TAG = b"\x04\x0a\x00RandomSeed"
_LEVEL_NAME_OTHER_SEPARATOR = re.compile(r"^\s*level-name\s*(?:[:\s]|$)")


@dataclass(frozen=True)
class ResetTarget:
    """
    EN: One resettable dimension or additional world. Paths are relative to the server directory.
    JA: リセット可能な次元または追加ワールド 1 件。パスはサーバーフォルダからの相対表記。
    """

    id: str
    label: str
    root: str
    kind: str
    paths: tuple[str, ...]


@dataclass(frozen=True)
class WorldLayout:
    """
    EN: Resolved world storage of one server.
    JA: 1 台のサーバーについて判別したワールド保存構成。
    """

    server_dir: Path
    edition: str
    level_name: str
    world_root: str
    level_roots: tuple[str, ...]
    targets: tuple[ResetTarget, ...]
    ambiguous: frozenset[str] = field(default_factory=frozenset)
    seed: Optional[str] = None
    preserved_extras: tuple[str, ...] = ()
    modern: bool = False

    @property
    def is_bedrock(self) -> bool:
        return self.edition == "bedrock"

    def target(self, target_id: str) -> Optional[ResetTarget]:
        return next((item for item in self.targets if item.id == target_id), None)


def supports_worlds(server_type: str) -> bool:
    """
    EN: Return whether the server type stores worlds; proxies, companion apps, and unknown types do not qualify.
    JA: ワールドを保存する種別かを返す。プロキシ、補助アプリ、未知の種別は対象外とする。
    """
    capability = SERVER_CAPABILITIES.get((server_type or "").strip().lower())
    return capability is not None and not capability.is_proxy_or_aux


def read_properties(server_dir: Path) -> dict[str, str]:
    """
    EN: Read server.properties, rejecting spellings of level-name that Minecraft accepts but our parser does not.
    JA: server.properties を読み込む。Minecraft では有効でも本実装の解析対象外となる level-name の書式は拒否する。
    """
    path = server_dir / "server.properties"
    if not path.is_file():
        return {}
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        raise WorldResetError("properties_unreadable", str(exc)) from exc
    previous = ""
    for line in lines:
        continued = (len(previous) - len(previous.rstrip("\\"))) % 2 == 1
        if (continued and "level-name" in line) or (_LEVEL_NAME_OTHER_SEPARATOR.match(line) and "=" not in line):
            raise WorldResetError("properties_unreadable", "unsupported level-name syntax")
        previous = line
    return _parse_properties(lines)


def _validate_level_name(name: str) -> str:
    if (
        not name
        or name in {".", ".."}
        or name.startswith(".")
        or ".." in name
        or any(ch in name for ch in "/\\:")
        or any(ord(ch) < 32 for ch in name)
    ):
        raise WorldResetError("unsafe_level_name", repr(name))
    return name


def _reject_symlink(server_dir: Path, rel: str) -> None:
    """
    EN: Refuse paths that leave the server directory or pass through a symlink.
    JA: サーバーフォルダの外へ出るパスと、シンボリックリンクを経由するパスを拒否する。
    """
    current = server_dir
    for part in Path(rel).parts:
        current = current / part
        if current.is_symlink():
            raise WorldResetError("symlink_unsupported", rel)
    try:
        resolve_within(server_dir, rel)
    except UnsafePathError as exc:
        raise WorldResetError("unsafe_path", rel) from exc


def _terrain_paths(server_dir: Path, root: str) -> tuple[str, ...]:
    base = server_dir / root
    return tuple(f"{root}/{name}" for name in (*_TERRAIN_DIRS, *_CHUNK_STATE_FILES) if (base / name).exists())


def _has_terrain(server_dir: Path, root: str) -> bool:
    return (server_dir / root / "region").is_dir()


def _dimension_roots(server_dir: Path, world_root: str) -> list[tuple[str, str]]:
    """
    EN: List (dimension key, relative root) pairs stored under <world>/dimensions.
    JA: <world>/dimensions 配下に保存された（次元キー, 相対パス）の一覧を返す。
    """
    base = server_dir / world_root / "dimensions"
    found: list[tuple[str, str]] = []
    if not base.is_dir() or base.is_symlink():
        return found
    for current, dirs, _files in os.walk(base):
        rel = Path(current).relative_to(base)
        if len(rel.parts) >= 2 and "region" in dirs:
            found.append((f"{rel.parts[0]}:{'/'.join(rel.parts[1:])}", f"{world_root}/dimensions/{rel.as_posix()}"))
            dirs[:] = []
            continue
        dirs[:] = [
            name for name in dirs if len(rel.parts) < _MAX_DIMENSION_DEPTH and not (Path(current) / name).is_symlink()
        ]
    return sorted(found)


def _main_candidates(world_root: str, target_id: str) -> list[str]:
    current = f"dimensions/minecraft/{_VANILLA_KEYS[target_id]}"
    if target_id == OVERWORLD:
        return [f"{world_root}/{current}", world_root]
    suffix, legacy = _LEGACY_DIRS[target_id]
    sibling = f"{world_root}{suffix}"
    return [f"{world_root}/{current}", f"{sibling}/{current}", f"{sibling}/{legacy}", f"{world_root}/{legacy}"]


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError:
        return b""


def _java_seed(server_dir: Path, world_root: str) -> Optional[str]:
    """
    EN: Read the seed of an existing world. 26.1 moved it out of level.dat, and Paper stores it per dimension.
    JA: 既存ワールドのシード値を読む。26.1 で level.dat から分離され、Paper では次元ごとに保存される。
    """
    world = server_dir / world_root
    raw = _read_bytes(world / "level.dat")
    if raw:
        seed = parse_level_dat(raw).get("seed")
        if seed:
            return str(seed)
    for rel in (
        "dimensions/minecraft/overworld/data/minecraft/world_gen_settings.dat",
        "data/minecraft/world_gen_settings.dat",
    ):
        raw = _read_bytes(world / rel)
        if not raw:
            continue
        try:
            root = parse_nbt_bytes(raw)
        except Exception:  # noqa: BLE001
            continue
        data = root.get("data", root)
        if isinstance(data, dict) and data.get("seed") is not None:
            return str(data["seed"])
    return None


def _bedrock_seed(server_dir: Path, world_root: str) -> Optional[str]:
    raw = _read_bytes(server_dir / world_root / "level.dat")
    index = raw.find(_BEDROCK_SEED_TAG)
    end = index + len(_BEDROCK_SEED_TAG)
    if index < 0 or len(raw) < end + 8:
        return None
    return str(struct.unpack("<q", raw[end : end + 8])[0])


def _bedrock_layout(server_dir: Path, level_name: str) -> WorldLayout:
    world_root = f"worlds/{level_name}"
    _reject_symlink(server_dir, world_root)
    targets: tuple[ResetTarget, ...] = ()
    if (server_dir / world_root / "db").is_dir():
        targets = (ResetTarget(OVERWORLD, level_name, world_root, "main", (f"{world_root}/db",)),)
    return WorldLayout(
        server_dir=server_dir,
        edition="bedrock",
        level_name=level_name,
        world_root=world_root,
        level_roots=(world_root,),
        targets=targets,
        seed=_bedrock_seed(server_dir, world_root),
    )


def _additional_worlds(server_dir: Path, main_roots: set[str]) -> list[ResetTarget]:
    """
    EN: Find sibling world folders created by plugins; every one must carry its own level.dat.
    JA: プラグインが作成した隣接ワールドフォルダを探す。固有の level.dat を持つフォルダだけを対象とする。
    """
    found: list[ResetTarget] = []
    for entry in sorted(server_dir.iterdir(), key=lambda item: item.name):
        name = entry.name
        if name in main_roots or name.startswith(".") or entry.is_symlink() or not entry.is_dir():
            continue
        if not (entry / "level.dat").is_file():
            continue
        roots = [root for root in (name, f"{name}/DIM-1", f"{name}/DIM1") if _has_terrain(server_dir, root)]
        paths = tuple(path for root in roots for path in _terrain_paths(server_dir, root))
        if paths:
            found.append(ResetTarget(f"world:{name}", name, name, "world", paths))
    return found


def detect_layout(server: Any) -> WorldLayout:
    """
    EN: Resolve the world storage of a server, raising WorldResetError when it cannot be determined safely.
    JA: サーバーのワールド保存構成を判別する。安全に判別できない場合は WorldResetError を送出する。
    """
    server_type = (getattr(server, "server_type", "") or "").strip().lower()
    if not supports_worlds(server_type):
        raise WorldResetError("unsupported_server_type", server_type)
    raw_dir = getattr(server, "directory", "") or ""
    if not raw_dir or not os.path.isdir(raw_dir):
        raise WorldResetError("server_dir_missing")
    server_dir = Path(raw_dir).resolve()
    is_bedrock = server_type == "bedrock"
    configured = read_properties(server_dir).get("level-name", "")
    level_name = _validate_level_name(configured or ("Bedrock level" if is_bedrock else "world"))
    if is_bedrock:
        return _bedrock_layout(server_dir, level_name)

    _reject_symlink(server_dir, level_name)
    targets: list[ResetTarget] = []
    ambiguous: set[str] = set()
    for target_id in MAIN_TARGETS:
        roots = [root for root in _main_candidates(level_name, target_id) if _has_terrain(server_dir, root)]
        if len(roots) > 1:
            ambiguous.add(target_id)
        if roots:
            paths = _terrain_paths(server_dir, roots[0])
            targets.append(ResetTarget(target_id, target_id, roots[0], "main", paths))

    siblings = [
        f"{level_name}{suffix}"
        for suffix, legacy in _LEGACY_DIRS.values()
        if any((server_dir / f"{level_name}{suffix}" / mark).exists() for mark in ("level.dat", legacy, "dimensions"))
    ]
    main_keys = {f"minecraft:{key}" for key in _VANILLA_KEYS.values()}
    extras = [item for item in _dimension_roots(server_dir, level_name) if item[0] not in main_keys]
    targets += [
        ResetTarget(f"dim:{key}", key, root, "dimension", _terrain_paths(server_dir, root)) for key, root in extras
    ]
    if server_type in _PLUGIN_SERVER_TYPES:
        targets += _additional_worlds(server_dir, {level_name, *siblings})
    return WorldLayout(
        server_dir=server_dir,
        edition="java",
        level_name=level_name,
        world_root=level_name,
        level_roots=(level_name, *siblings),
        targets=tuple(targets),
        ambiguous=frozenset(ambiguous),
        seed=_java_seed(server_dir, level_name),
        # EN: Plugin worlds share the main folder since 26.1 but are independent worlds, unlike mod dimensions.
        # JA: 26.1 以降のプラグイン製ワールドは本体と同じフォルダに入るが、Mod の次元と異なり独立したワールドである。
        preserved_extras=tuple(root for _key, root in extras) if server_type in _PLUGIN_SERVER_TYPES else (),
        modern=(server_dir / level_name / "dimensions" / "minecraft" / "overworld").is_dir(),
    )


def world_exists(layout: WorldLayout) -> bool:
    """
    EN: Return whether the main level folder really is a world, so that recreation never erases another folder.
    JA: メインのフォルダが実際にワールドかを返す。無関係なフォルダを作り直しで消さないために使う。
    """
    return (layout.server_dir / layout.world_root / "level.dat").is_file()


def preserved_paths(layout: WorldLayout, *, player_data: bool, packs: bool) -> tuple[str, ...]:
    """
    EN: List existing paths that recreation must carry over into the new world.
    JA: 作り直しの際に新しいワールドへ引き継ぐ、実在するパスの一覧を返す。
    """
    names: list[str] = []
    if player_data and not layout.is_bedrock:
        names += _PLAYER_DATA
    if packs:
        names += _BEDROCK_PACK_DATA if layout.is_bedrock else _JAVA_PACK_DATA
    paths = [f"{layout.world_root}/{name}" for name in names]
    if packs:
        paths += [f"{root}/paper-world.yml" for root in layout.level_roots[1:]]
    return tuple(rel for rel in (*paths, *layout.preserved_extras) if (layout.server_dir / rel).exists())


def assert_no_symlinks(layout: WorldLayout, paths: tuple[str, ...]) -> None:
    """
    EN: Refuse to touch trees containing symlinks, because their contents would be lost from the backup.
    JA: シンボリックリンクを含むツリーは、リンク先が退避から漏れるため処理を拒否する。
    """
    for rel in paths:
        _reject_symlink(layout.server_dir, rel)
        base = layout.server_dir / rel
        if not base.is_dir():
            continue
        for current, dirs, files in os.walk(base):
            if any((Path(current) / name).is_symlink() for name in (*dirs, *files)):
                raise WorldResetError("symlink_unsupported", rel)
