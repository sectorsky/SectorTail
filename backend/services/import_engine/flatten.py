# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Finds the server inside received files, which often sit in one extra folder.
JA: 余分なフォルダ 1 つに包まれていることが多い受信ファイルから、サーバー本体のフォルダを見つける。
"""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# サーバー本体が直下にあることを示すマーカー ( / -②)
_SERVER_MARKERS_FILE = ("server.properties", "bedrock_server", "bedrock_server.exe")


def _has_server_marker(directory: Path) -> bool:
    """
    EN: Check whether candidate directory directly contains Minecraft server indicator files.
    JA: 判定対象ディレクトリの直下にMinecraftサーバーの標識ファイルが存在するか確認する。
    """
    try:
        names = {entry.name for entry in directory.iterdir()}
    except OSError:
        return False
    for marker in _SERVER_MARKERS_FILE:
        if marker in names:
            return True
    # *.jar (installer を含むものも一旦候補とする。判定精度は minecraft_detect に委譲)
    return any(name.endswith(".jar") for name in names)


def server_root(root: Path) -> Path:
    """
    EN: Return the folder that holds the server: the only subfolder of root when it contains server files, and root
        otherwise. Nothing is moved, so an import that stopped halfway finds the same folder again.
    JA: サーバー本体のフォルダを返す。root の中身がサーバーのファイルを含むフォルダ 1 つだけならそのフォルダ、
        それ以外は root とする。何も移動しないため、途中で止まった取り込みをやり直しても同じフォルダになる。
    """
    try:
        entries = list(root.iterdir())
    except OSError:
        logger.warning("Import: could not list %s", root, exc_info=True)
        return root
    if len(entries) == 1 and not entries[0].is_symlink() and entries[0].is_dir() and _has_server_marker(entries[0]):
        return entries[0]
    return root
