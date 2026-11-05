"""
EN: Archive root directory flattening utility removing redundant single top-level folders.
JA: 冗長な単一トップレベルディレクトリを検出し解除するアーカイブ平坦化ユーティリティ。
"""

from __future__ import annotations

import logging
import shutil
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


def maybe_flatten(root: Path) -> bool:
    """
    EN: Flatten root directory by one level if root contains only a single subfolder enclosing server markers.
    JA: 直下が単一サブディレクトリのみで構成され配下にサーバー標識が存在する場合に一段階平坦化する。
    """
    root = Path(root)
    if not root.is_dir():
        return False

    try:
        entries = list(root.iterdir())
    except OSError:
        logger.warning("flatten: ルートの走査に失敗しました: %s", root, exc_info=True)
        return False

    # 直下が「ディレクトリ 1 個のみ」の場合のみ候補
    if len(entries) != 1 or not entries[0].is_dir():
        return False

    single = entries[0]
    if not _has_server_marker(single):
        return False

    # 一段除去: single 配下の各エントリを root 直下へ移動し、single を削除する。
    # 同名衝突は「直下が single 1 個のみ」なので発生しない (root 直下は single のみ)。
    moved = 0
    try:
        for child in single.iterdir():
            shutil.move(str(child), str(root / child.name))
            moved += 1
        single.rmdir()
    except OSError:
        logger.warning("flatten: 一段除去に失敗しました (root=%s)", root, exc_info=True)
        return False

    if moved:
        logger.info("flatten: 単一ルートフォルダ %s を一段除去しました (%d エントリ)", single.name, moved)
    return True
