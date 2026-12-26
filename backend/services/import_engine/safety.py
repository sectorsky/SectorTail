# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Archive member safety classification and Windows reserved filename sanitization.
JA: アーカイブエントリの安全性分類およびWindows予約ファイル名サニタイズを提供するモジュール。
"""

from __future__ import annotations

import posixpath
import re

# ──────────────────────────────────────────────
# エントリ安全性判定 ()
# ──────────────────────────────────────────────

# Windows デバイス予約名 (拡張子が付いていても予約扱い: CON.txt 等)
_RESERVED_DEVICE_NAMES: frozenset[str] = frozenset(
    {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}
)

# Windows 禁止文字 (<>:"/\|?*) と制御文字 (0x00-0x1F) → "_"
_WINDOWS_FORBIDDEN_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _normalize_member_path(name: str) -> str:
    """
    EN: Normalize archive member path to POSIX relative path removing leading slashes and redundant segments.
    JA: 先頭スラッシュや冗長セグメントを除去し、アーカイブエントリ名をPOSIX相対パス文字列へ正規化する。
    """
    n = (name or "").replace("\\", "/")
    # 先頭の "./" を剥がす (繰り返し)
    while n.startswith("./"):
        n = n[2:]
    # 重複スラッシュを潰す
    n = re.sub(r"/{2,}", "/", n)
    return n


def _is_absolute(name: str) -> bool:
    """
    EN: Check whether a given path is an absolute POSIX path, Windows drive path, or UNC path.
    JA: 指定されたパスがPOSIX絶対パス、Windowsドライブパス、またはUNCパスであるかを判定する。
    """
    if name.startswith("/"):
        return True
    if name.startswith("//"):
        return True
    # ドライブレター (C: / D:/ 等)
    if len(name) >= 2 and name[1] == ":" and name[0].isalpha():
        return True
    return False


def classify_member(
    name: str,
    *,
    is_dir: bool,
    is_link: bool,
    link_target: str,
    is_special: bool,
    size: int,
) -> str:
    """
    EN: Classify archive entry as ok or skip based on directory traversal and file safety rules.
    JA: ディレクトリトラバーサル防止およびファイル安全性基準に基づいてエントリをokまたはskipに分類する。
    """
    if is_special:
        return "skip"

    normalized = _normalize_member_path(name)
    if not normalized:
        return "skip"

    # 絶対パス
    if _is_absolute(normalized):
        return "skip"

    # ".." セグメントによる逸脱 (POSIX 正規化で先頭に ".." が残れば逸脱)
    resolved = posixpath.normpath(normalized)
    if resolved == ".." or resolved.startswith("../"):
        return "skip"

    # EN: Unconditionally reject symlinks and hardlinks from untrusted import archives.
    # JA: 信頼境界外のインポートアーカイブに含まれるシンボリックリンクおよびハードリンクは無条件にスキップする。
    if is_link:
        return "skip"

    return "ok"


def is_safe_link_target(link_target: str, member_name: str) -> bool:
    """
    EN: Verify whether a symlink target resolves safely within extraction destination boundaries.
    JA: シンボリックリンクの参照先が展開先ディレクトリ境界内に安全に収まるかを検証する。
    """
    target = (link_target or "").replace("\\", "/")
    if not target:
        return False
    if _is_absolute(target):
        return False

    # リンク自身の親ディレクトリを基準に解決する
    parent = posixpath.dirname(_normalize_member_path(member_name))
    joined = posixpath.normpath(posixpath.join(parent, target)) if parent else posixpath.normpath(target)
    if joined == ".." or joined.startswith("../"):
        return False
    return True


def sanitize_windows_name(name: str) -> tuple[str, bool]:
    """
    EN: Sanitize filenames for Windows compatibility replacing reserved device names and illegal characters.
    JA: Windows互換性のため予約デバイス名および禁止文字を安全な文字に置換してサニタイズする。
    """
    original = name
    new = _WINDOWS_FORBIDDEN_CHARS.sub("_", name)
    # 末尾の dot / space を除去
    new = new.rstrip(" .")
    # EN: Windows decides by the part before the first dot, so "CON.txt_" would still open the device.
    # JA: Windows は最初のドットより前で判定するため、「CON.txt_」でもデバイスが開かれる。
    stem, dot, rest = new.partition(".")
    if stem.rstrip(" ").upper() in _RESERVED_DEVICE_NAMES:
        new = f"{stem.rstrip(' ')}_{dot}{rest}"
    if not new:
        new = "_"
    return new, (new != original)
