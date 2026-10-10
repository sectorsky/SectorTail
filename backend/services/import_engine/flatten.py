"""[今回追加: インポート刷新 Part 04] ルート平坦化。

要件 REQ-011、全体編 §H-3 の確定シグネチャどおりに実装する。

maybe_flatten(root):
  展開結果の直下が「ディレクトリ 1 個のみ」かつ「その配下にサーバーマーカー
  (server.properties / *.jar / bedrock_server[.exe]) が存在する」場合のみ、
  その一段を除去する (直下へ内容を移動する)〔補完 C-12〕。
  複数独立ディレクトリやマーカー不在では除去しない (False を返す)。

既存のフォルダ import の単一ディレクトリアンラップ (services/server_import_service)
の考え方を拡張し、マーカー存在を必須条件として誤平坦化を防ぐ。
OS 依存処理なし (pathlib のみ。shutil.move で同一 FS 内の移動を行う)。
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

# サーバー本体が直下にあることを示すマーカー (REQ-011 / §F-5-②)
_SERVER_MARKERS_FILE = ("server.properties", "bedrock_server", "bedrock_server.exe")


def _has_server_marker(directory: Path) -> bool:
    """直下に server.properties / *.jar / bedrock_server[.exe] のいずれかがあるか。"""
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
    """直下が単一ディレクトリかつ配下にサーバーマーカーがある場合のみ一段除去する。

    返り値は平坦化を実施したかどうか (True=除去した)。
    直下に複数エントリ、または唯一のディレクトリの配下にマーカーが無い場合は
    何もせず False を返す (REQ-011: 複数独立ディレクトリでは平坦化しない)。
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
