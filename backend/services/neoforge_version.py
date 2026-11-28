# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: NeoForge version sorting and compatibility helper functions for version selection menus.
JA: バージョン選択メニュー用の NeoForge バージョンソートおよび互換性判定ヘルパー関数群。
"""

from __future__ import annotations

from typing import Optional, Tuple

# calver 切替境界となる NeoForge major (= MC year)。
# Minecraft 26.1 (NeoForge 26.x.x.x) 以降が calver 新系列。
NEW_SCHEME_MAJOR_THRESHOLD = 26


def _split_head(neoforge_version: str) -> Optional[list[str]]:
    """
    NeoForge version 文字列から prerelease サフィックスを落とし、"."区切りの数値部品リストを返す。
    フォーマットが想定外なら None。
    """
    if not neoforge_version:
        return None
    # "26.1.0.0-alpha.1+snapshot-1" のような snapshot 系の "+" 以降も除去
    head = neoforge_version.split("+", 1)[0]
    head = head.split("-", 1)[0]
    parts = head.split(".")
    if len(parts) < 2:
        return None
    return parts


def _parse_int(s: str) -> Optional[int]:
    try:
        return int(s)
    except (ValueError, TypeError):
        return None


def is_new_scheme(neoforge_version: str) -> bool:
    """
    NeoForge version が calver 新系列 (Minecraft 26.1 以降向け) かどうかを返す。

    parts[0] (= NeoForge major / MC year) が NEW_SCHEME_MAJOR_THRESHOLD 以上であれば新系列。
    """
    parts = _split_head(neoforge_version)
    if not parts:
        return False
    major = _parse_int(parts[0])
    if major is None:
        return False
    return major >= NEW_SCHEME_MAJOR_THRESHOLD


def derive_mc_version(neoforge_version: str) -> Optional[str]:
    """
    NeoForge version 文字列から、対応する Minecraft バージョン文字列を導出する。

    旧系列 (major < 26):
        21.1.95       -> "1.21.1"
        20.4.237      -> "1.20.4"
        21.4.123-beta -> "1.21.4"
        21.0.143      -> "1.21"           (MC patch == 0 は省略)

    新系列 (major >= 26, calver):
        26.1.0.5-beta -> "26.1"           (MC patch == 0 は省略)
        26.1.1.5-beta -> "26.1.1"
        26.1.2.71     -> "26.1.2"
        26.2.0.0-beta -> "26.2"

    判定不能なら None。
    """
    parts = _split_head(neoforge_version)
    if not parts:
        return None

    major = _parse_int(parts[0])
    minor = _parse_int(parts[1]) if len(parts) >= 2 else None
    if major is None or minor is None:
        return None

    if major >= NEW_SCHEME_MAJOR_THRESHOLD:
        # 新系列: parts = [year, release, patch, build, ...]
        # MC 表示は year.release[.patch] (patch == 0 は省略)
        patch = _parse_int(parts[2]) if len(parts) >= 3 else 0
        if patch is None:
            patch = 0
        if patch == 0:
            return f"{major}.{minor}"
        return f"{major}.{minor}.{patch}"

    # 旧系列: parts = [mc_minor, mc_patch, build, ...]
    # MC 表示は 1.<mc_minor>[.<mc_patch>] (mc_patch == 0 は省略)
    if minor == 0:
        return f"1.{major}"
    return f"1.{major}.{minor}"


def mc_version_sort_key(mc_version: str) -> Tuple[int, ...]:
    """
    EN: Calculate semantic version sort key for Minecraft version strings in NeoForge compatibility lists.
    JA: NeoForge 互換性リストにおいて Minecraft バージョン文字列を正しく並べるためのソートキーを算出する。
    """
    if not mc_version:
        return (0,)
    nums = mc_version.split(".")
    # 旧系列は "1.<minor>[.<patch>]" なので先頭の "1" を捨てる
    if len(nums) >= 2 and nums[0] == "1":
        nums = nums[1:]
    out: list[int] = []
    for p in nums:
        v = _parse_int(p)
        if v is None:
            return (0,)
        out.append(v)
    return tuple(out)
