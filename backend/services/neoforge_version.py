"""
NeoForge バージョン文字列ハンドリングの専用ヘルパー。

NeoForge のバージョン体系は 2026 年の Minecraft 26.1 リリースを境に二系統に分かれた。
NeoForged 公式の versioning ドキュメント
(https://docs.neoforged.net/docs/gettingstarted/versioning/) に基づき、本モジュールでは
両系列を NeoForge 領域に閉じた形で取り扱う。

旧系列 (Minecraft 1.x.y 対応, NeoForge major < 26)
-----------------------------------------------------
NeoForge version format::

    <MC_MINOR>.<MC_PATCH>.<BUILD>(-prerelease)?

例:
    21.1.95         -> Minecraft 1.21.1
    20.4.237        -> Minecraft 1.20.4
    21.4.123-beta   -> Minecraft 1.21.4

MC patch (= parts[1]) が 0 の場合は "1.<MC_MINOR>" とする。

新系列 (Minecraft calver, NeoForge major >= 26)
------------------------------------------------
Minecraft 26.1 以降は calver-inspired な ``<year>.<release>.<patch>`` に変わり、
NeoForge も MC バージョン番号をフルに埋め込む形に変更されている。
NeoForge version format::

    <MC_YEAR>.<MC_RELEASE>.<MC_PATCH>.<NF_BUILD>(-prerelease)?

例 (NeoForged Maven 上の実在バージョン):
    26.1.0.5-beta   -> Minecraft 26.1
    26.1.1.5-beta   -> Minecraft 26.1.1 (1st hotfix)
    26.1.2.71       -> Minecraft 26.1.2 (2nd hotfix)
    26.2.0.6-beta   -> Minecraft 26.2

MC patch (= parts[2]) が 0 の場合は "<MC_YEAR>.<MC_RELEASE>" とする
(MC 自体が patch 番号を省略するため)。

判定境界
---------
NeoForge major (= parts[0]) が **26 以上** を新系列とみなす。
NeoForge プロジェクトは 26.0 系列を発行せず、calver は 26.1 から始まるが、
将来 26 系で別の patch 体系が登場しても、major>=26 で安全に新系列へ倒せるよう
"26 以上" を境界に採用している。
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
    Minecraft バージョン文字列を NeoForge ドリルダウン上で並べるためのソートキー。

    新系列 ("26.1", "26.1.2", "26.2" など) と
    旧系列 ("1.21.1", "1.20.4" など) を同じ基準で扱う:
        - 旧系列は先頭の "1." を落として比較する (1.21.1 -> (21, 1))
        - 新系列はそのままタプル化する          (26.1.2 -> (26, 1, 2))

    こうすると数値タプル比較で新系列 (>= 26) が旧系列 (<= 25) より大きくなり、
    降順ソート時に「新系列が上、旧系列が下」という直感的な並びになる。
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
