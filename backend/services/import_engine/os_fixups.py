# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Platform-specific post-extraction fixups including Windows filename sanitization and Unix executable permissions.
JA: Windowsファイル名サニタイズおよびUnix実行可能権限補正を含むプラットフォーム固有の展開後調整モジュール。
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from core.config import settings
from core.platform_utils import is_windows

from services.import_engine.safety import sanitize_windows_name

logger = logging.getLogger(__name__)

# 既定許可リスト (リポジトリ同梱)。本パートで [ADD] する。
_DEFAULT_ALLOWLIST_PATH = (
    Path(__file__).resolve().parent.parent.parent.parent / "data" / "config" / "executable_allowlist.default.json"
)


def _load_allowlist_file(path: Path) -> set[str]:
    """
    EN: Load executable allowlist JSON file and return configured executable names as a set.
    JA: 実行可能バイナリ許可リストJSONファイルを読み込み、定義された実行ファイル名の集合を返す。
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    entries = data.get("executables") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return set()
    return {str(e) for e in entries if isinstance(e, str) and e}


def load_executable_allowlist() -> set[str]:
    """
    EN: Return aggregated executable filename allowlist combining built-in defaults with user overrides.
    JA: 組み込み既定値とユーザー定義の上書き設定を統合した実行可能バイナリ許可ファイル名一覧を返す。
    """
    allowlist: set[str] = set()
    allowlist |= _load_allowlist_file(_DEFAULT_ALLOWLIST_PATH)
    user_path = Path(settings.DATA_DIR) / "config" / "executable_allowlist.json"
    if user_path.is_file():
        allowlist |= _load_allowlist_file(user_path)
    return allowlist


# ──────────────────────────────────────────────
# Windows 名サニタイズ (再帰)
# ──────────────────────────────────────────────


def _apply_windows_sanitize(root: Path) -> list[dict[str, str]]:
    """
    EN: Sanitize invalid Windows filenames and reserved characters across extracted tree.
    JA: 展開ツリー全体のWindows不正ファイル名および予約文字を安全な名称に置換してサニタイズする。
    """
    renamed: list[dict[str, str]] = []
    root = Path(root)

    # 深い階層から処理するため os.walk(topdown=False) を使う。
    for dirpath, dirnames, filenames in os.walk(root, topdown=False, followlinks=False):
        dirnames[:] = [d for d in dirnames if not os.path.islink(os.path.join(dirpath, d))]
        current_dir = Path(dirpath)
        # ファイル → ディレクトリの順にリネーム (同一階層内)
        for name in list(filenames) + list(dirnames):
            new_name, changed = sanitize_windows_name(name)
            if not changed:
                continue
            src = current_dir / name
            if src.is_symlink():
                continue
            dst = current_dir / new_name
            # 衝突回避: " (n)" サフィックス〔〕
            counter = 2
            while dst.exists():
                stem, dot, suffix = new_name.rpartition(".")
                base = stem if dot else new_name
                ext = ("." + suffix) if dot else ""
                candidate = f"{base} ({counter}){ext}"
                dst = current_dir / candidate
                counter += 1
            try:
                src.rename(dst)
                renamed.append(
                    {
                        "from": str(src.relative_to(root)),
                        "to": str(dst.relative_to(root)),
                    }
                )
            except OSError:
                logger.warning("os_fixups: リネームに失敗しました: %s -> %s", src, dst, exc_info=True)
    return renamed


# ──────────────────────────────────────────────
# Unix 権限補正 (.sh + 許可リストのみ 0755)
# ──────────────────────────────────────────────


def _apply_unix_permissions(root: Path, allowlist: set[str]) -> list[str]:
    """
    EN: Set 0755 execute permissions on shell scripts and allowlisted executable binaries under Unix.
    JA: Unix環境においてシェルスクリプトおよび許可リストに合致するバイナリに0755実行権限を付与する。
    """
    chmodded: list[str] = []
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if not os.path.islink(os.path.join(dirpath, d))]
        for name in filenames:
            is_shell = name.endswith(".sh")
            is_allowed = name in allowlist
            if not (is_shell or is_allowed):
                continue
            path = Path(dirpath) / name
            if path.is_symlink():
                continue
            try:
                os.chmod(path, 0o755)
                chmodded.append(str(path.relative_to(root)))
            except OSError:
                logger.warning("os_fixups: chmod に失敗しました: %s", path, exc_info=True)
    return chmodded


def apply_os_fixups(root: Path, *, server_type: str) -> dict:
    """
    EN: Apply platform-specific filename sanitization and executable permission fixups.
    JA: 実行プラットフォームに応じたファイル名サニタイズおよび実行権限補正を適用する。
    """
    root = Path(root)
    if is_windows():
        renamed = _apply_windows_sanitize(root)
        return {"renamed": renamed, "chmod": []}

    allowlist = load_executable_allowlist()
    chmodded = _apply_unix_permissions(root, allowlist)
    return {"renamed": [], "chmod": chmodded}
