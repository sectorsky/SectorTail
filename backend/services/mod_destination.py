# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Artifact destination directory resolver for single-loader and hybrid (Youer) Minecraft servers.
JA: 単一ローダーおよびハイブリッド型 (Youer) Minecraft サーバー向けの Mod / プラグイン配置先ディレクトリ解決サービス。
"""

from __future__ import annotations

import io
import os
import zipfile
from typing import Iterable, Optional, Union

from core.logging import get_logger

from services.path_safety import safe_join

logger = get_logger(__name__)

_MOD_SERVER_TOKENS = ("fabric", "forge", "neoforge", "quilt")
_MOD_LOADER_IDS = frozenset({"forge", "neoforge", "fabric", "quilt"})
_PLUGIN_LOADER_IDS = frozenset(
    {"paper", "bukkit", "spigot", "purpur", "folia", "velocity", "bungeecord", "waterfall"}
)

_MOD_JAR_MARKERS = frozenset(
    {
        "meta-inf/neoforge.mods.toml",
        "meta-inf/mods.toml",
        "fabric.mod.json",
    }
)
_PLUGIN_JAR_MARKERS = frozenset(
    {
        "paper-plugin.yml",
        "plugin.yml",
        "bungee.yml",
        "velocity-plugin.json",
    }
)


def _normalize_jar_member_name(name: str) -> str:
    return name.replace("\\", "/").lstrip("./").lower()


def inspect_jar_artifact_kind(
    jar_path_or_bytes: Optional[Union[str, bytes, os.PathLike[str]]],
) -> Optional[str]:
    """
    EN: Inspect JAR ZIP entries to classify an artifact as 'mods', 'plugins', or None if indeterminate.
    JA: JAR (ZIP) 内の定義ファイルを検査し、配置先を 'mods' / 'plugins' / None (判別不能) に分類する。
    """
    if jar_path_or_bytes is None:
        return None

    try:
        zf_ctx = (
            zipfile.ZipFile(io.BytesIO(jar_path_or_bytes), "r")
            if isinstance(jar_path_or_bytes, (bytes, bytearray))
            else zipfile.ZipFile(os.fspath(jar_path_or_bytes), "r")
        )
        with zf_ctx as zf:
            names = {_normalize_jar_member_name(n) for n in zf.namelist()}
    except (zipfile.BadZipFile, OSError, ValueError):
        return None

    has_mod_marker = bool(names & _MOD_JAR_MARKERS)
    has_plugin_marker = bool(names & _PLUGIN_JAR_MARKERS)

    # EN: Prefer 'mods' when NeoForge/Forge/Fabric metadata is present so hybrid loaders resolve mods reliably.
    # JA: ハイブリッドローダーで両定義を併せ持つ JAR は Mod として扱うため mods マーカーを優先判定する。
    if has_mod_marker:
        return "mods"
    if has_plugin_marker:
        return "plugins"
    return None


def classify_artifact_subdir(
    server_type: str,
    *,
    project_type: Optional[str] = None,
    loaders: Optional[Iterable[str]] = None,
    jar_path_or_bytes: Optional[Union[str, bytes, os.PathLike[str]]] = None,
    explicit_target: Optional[str] = None,
) -> str:
    """
    EN: Determine the relative target folder ('mods' or 'plugins') for an artifact on the given server type.
    JA: サーバー種別、検索メタデータ、JAR 内定義、および明示指定から配置先相対ディレクトリ ('mods' または 'plugins') を解決する。
    """
    st = (server_type or "").strip().lower()
    if st != "youer":
        if any(tok in st for tok in _MOD_SERVER_TOKENS):
            return "mods"
        return "plugins"

    # EN: For hybrid Youer servers, classify via upstream project_type/loaders, JAR descriptors, then explicit fallback.
    # JA: ハイブリッド型 Youer では検索メタデータ、JAR メタデータ、明示指定フォールバックの順で配置先を解決する。
    ptype = (project_type or "").strip().lower()
    if ptype == "plugin":
        return "plugins"

    if loaders is not None:
        norm_loaders = {str(item).strip().lower() for item in loaders if str(item).strip()}
        if norm_loaders:
            if norm_loaders & _MOD_LOADER_IDS:
                return "mods"
            if norm_loaders.issubset(_PLUGIN_LOADER_IDS):
                return "plugins"

    jar_kind = inspect_jar_artifact_kind(jar_path_or_bytes)
    if jar_kind in ("mods", "plugins"):
        return jar_kind

    if explicit_target:
        cleaned = explicit_target.strip().lower()
        if cleaned in ("mods", "plugins"):
            return cleaned

    return "mods"


def resolve_artifact_dir(
    server: object,
    *,
    project_type: Optional[str] = None,
    loaders: Optional[Iterable[str]] = None,
    jar_path_or_bytes: Optional[Union[str, bytes, os.PathLike[str]]] = None,
    explicit_target: Optional[str] = None,
) -> str:
    """
    EN: Resolve the absolute destination directory path within server.directory for a mod or plugin artifact.
    JA: server.directory 配下における Mod またはプラグインの絶対配置先ディレクトリパスを返す。
    """
    subdir = classify_artifact_subdir(
        getattr(server, "server_type", "") or "",
        project_type=project_type,
        loaders=loaders,
        jar_path_or_bytes=jar_path_or_bytes,
        explicit_target=explicit_target,
    )
    server_dir = getattr(server, "directory", "")
    return str(safe_join(server_dir, subdir))


def get_artifact_search_dirs(server: object) -> list[str]:
    """
    EN: Return all directories containing installed mods or plugins for listing, locating, and updates.
    JA: 一覧表示・検索・更新対象となるインストール済み Mod / プラグインディレクトリのリストを返す。
    """
    st = (getattr(server, "server_type", "") or "").strip().lower()
    server_dir = getattr(server, "directory", "")
    if st == "youer":
        return [
            str(safe_join(server_dir, "mods")),
            str(safe_join(server_dir, "plugins")),
        ]
    if any(tok in st for tok in _MOD_SERVER_TOKENS):
        return [str(safe_join(server_dir, "mods"))]
    return [str(safe_join(server_dir, "plugins"))]


def find_existing_artifact(server: object, filename: str) -> tuple[Optional[str], Optional[str]]:
    """
    EN: Locate an existing mod/plugin file across the server's artifact directories and return (dir_path, file_path).
    JA: サーバーの配置先候補ディレクトリ群から既存ファイルを探索し、(ディレクトリパス, ファイルパス) を返す。
    """
    for d in get_artifact_search_dirs(server):
        try:
            candidate = str(safe_join(d, filename))
            if os.path.exists(candidate):
                return d, candidate
        except Exception:  # noqa: BLE001
            continue
    return None, None
