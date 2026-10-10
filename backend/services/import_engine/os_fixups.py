"""[今回追加: インポート刷新 Part 04] OS 補正 (Windows 名サニタイズ / Unix 権限)。

要件 REQ-024、全体編 §H-3 の確定シグネチャどおりに実装する。

load_executable_allowlist():
  既定 ``data/config/executable_allowlist.default.json`` (リポジトリ同梱) と
  ユーザー上書き ``Path(settings.DATA_DIR)/"config"/"executable_allowlist.json"``
  を union して返す〔補完 C-15〕。読み込み失敗時は既定のみで継続する。

apply_os_fixups(root, *, server_type):
  - Windows: sanitize_windows_name を再帰適用し、変更一覧を返す (権限操作なし)。
  - Unix/Termux: ``.sh`` と許可リスト一致ファイルのみ 0755、それ以外は
    アーカイブの実行属性を維持する (一般バイナリ一律 0755 は禁止)。
  返り値は ``{"renamed": [{"from","to"}], "chmod": [str]}`` (監査・通知用)。

chown は禁止 (§16)。subprocess は使わない。pathlib 優先。OS 判定は
core.platform_utils.is_windows / is_termux を用いる。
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
    """許可リスト JSON を読み、executables 配列を set で返す (失敗時は空 set)。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    entries = data.get("executables") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return set()
    return {str(e) for e in entries if isinstance(e, str) and e}


def load_executable_allowlist() -> set[str]:
    """実行可能バイナリ許可リストを返す (既定とユーザー上書きの union)〔補完 C-15〕。

    - 既定: ``data/config/executable_allowlist.default.json`` (同梱)
    - ユーザー上書き: ``Path(settings.DATA_DIR)/"config"/"executable_allowlist.json"``
    読み込み失敗時は例外を外へ出さず、読めた分のみで継続する (安全側)。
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
    """配下の全ファイル/ディレクトリ名を sanitize_windows_name で補正する。

    変更があったエントリのみ ``{"from","to"}`` (root からの相対パス) を記録する。
    下位から順に (深い階層から) リネームし、親リネームで子のパスが無効化
    しないようにする。衝突時は ``" (n)"`` サフィックスで一意化する。
    """
    renamed: list[dict[str, str]] = []
    root = Path(root)

    # 深い階層から処理するため os.walk(topdown=False) を使う。
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        current_dir = Path(dirpath)
        # ファイル → ディレクトリの順にリネーム (同一階層内)
        for name in list(filenames) + list(dirnames):
            new_name, changed = sanitize_windows_name(name)
            if not changed:
                continue
            src = current_dir / name
            dst = current_dir / new_name
            # 衝突回避: " (n)" サフィックス〔補完 C-13〕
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
    """.sh と許可リスト一致ファイルのみ 0755 へ設定する。それ以外は変更しない。

    返り値は chmod したファイルの (root からの) 相対パス一覧。
    一般バイナリを一律 0755 化しない (REQ-024: アーカイブ属性を維持)。
    """
    chmodded: list[str] = []
    root = Path(root)
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            is_shell = name.endswith(".sh")
            is_allowed = name in allowlist
            if not (is_shell or is_allowed):
                continue
            path = Path(dirpath) / name
            try:
                os.chmod(path, 0o755)
                chmodded.append(str(path.relative_to(root)))
            except OSError:
                logger.warning("os_fixups: chmod に失敗しました: %s", path, exc_info=True)
    return chmodded


def apply_os_fixups(root: Path, *, server_type: str) -> dict:
    """OS に応じた補正を適用する。

    - Windows: 名前サニタイズのみ (権限操作なし)。
    - Unix/Termux: .sh と許可リスト一致のみ 0755。

    戻り値 ``{"renamed": [{"from","to"}], "chmod": [str]}``。
    ``server_type`` は将来の種別分岐用に受け取る (現状は補正内容に影響しない)。
    """
    root = Path(root)
    if is_windows():
        renamed = _apply_windows_sanitize(root)
        return {"renamed": renamed, "chmod": []}

    allowlist = load_executable_allowlist()
    chmodded = _apply_unix_permissions(root, allowlist)
    return {"renamed": [], "chmod": chmodded}
