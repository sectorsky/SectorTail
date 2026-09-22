"""[今回追加: インポート刷新 Part 04] アーカイブ安全性判定と Windows 名サニタイズ。

要件 REQ-009 / REQ-024、全体編 §H-3 の確定シグネチャどおりに実装する。

- classify_member:       エントリ単位で "ok" / "skip" を判定する (全体中断しない)。
                         絶対パス / ".." 逸脱 / 外部リンク / 特殊ファイルは "skip"。
- is_safe_link_target:   リンクターゲットが展開ルート内に解決できる場合のみ True。
- sanitize_windows_name: 禁止文字・制御文字→"_"、予約デバイス名は末尾 "_"、
                         末尾 dot/space 除去。〔補完 C-13〕

パス判定は PurePosixPath ベースの文字列処理のみで行い、実ファイルシステムには
触れない (アーカイブメンバー名は常に POSIX 形式として正規化済みの前提)。
Windows / Ubuntu / Termux 共通。
"""
from __future__ import annotations

import posixpath
import re

# ──────────────────────────────────────────────
# エントリ安全性判定 (REQ-009)
# ──────────────────────────────────────────────

# Windows デバイス予約名 (拡張子が付いていても予約扱い: CON.txt 等)
_RESERVED_DEVICE_NAMES: frozenset[str] = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)

# Windows 禁止文字 (<>:"/\|?*) と制御文字 (0x00-0x1F) → "_"
_WINDOWS_FORBIDDEN_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _normalize_member_path(name: str) -> str:
    """メンバー名を POSIX 形式の相対パス文字列へ正規化する。

    バックスラッシュ→スラッシュ、先頭 "./" 除去、重複スラッシュ除去。
    絶対パス ("  /..." / "C:/..." / "C:\\...") の判定材料として使う。
    """
    n = (name or "").replace("\\", "/")
    # 先頭の "./" を剥がす (繰り返し)
    while n.startswith("./"):
        n = n[2:]
    # 重複スラッシュを潰す
    n = re.sub(r"/{2,}", "/", n)
    return n


def _is_absolute(name: str) -> bool:
    """POSIX 絶対パス / Windows ドライブレター / UNC のいずれかなら True。"""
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
    """エントリを "ok" / "skip" に分類する (REQ-009)。

    全体中断せず危険エントリのみ除外するための判定。次を "skip" とする:
      - 特殊ファイル (fifo/デバイス/ソケット等。is_special=True)
      - 絶対パス ("/..." / "C:/..." / UNC) による逸脱
      - ".." セグメントによる上位ディレクトリへの逸脱 (Zip/Tar Slip)
      - 展開ルート外を指すシンボリックリンク/ハードリンク
      - 空名 (正規化後に空)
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

    # リンク (symlink / hardlink) はターゲットがルート内に解決できる場合のみ許可
    if is_link:
        if not is_safe_link_target(link_target, normalized):
            return "skip"

    return "ok"


def is_safe_link_target(link_target: str, member_name: str) -> bool:
    """リンクターゲットが展開ルート内に解決できる場合のみ True を返す。

    - 絶対パスのターゲットは常に外部とみなし False。
    - 相対ターゲットは、リンク自身の親ディレクトリ基準で正規化し、
      ".." でルート外に出るなら False。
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
    """Windows 向けにファイル/ディレクトリ名をサニタイズする〔補完 C-13〕。

    返り値は ``(新しい名前, 変更有無)``。
      - 禁止文字 ``<>:"/\\|?*`` と制御文字 (0x00-0x1F) を ``_`` へ置換
      - 予約デバイス名 (CON/PRN/AUX/NUL/COM1-9/LPT1-9) は末尾に ``_`` を付与
      - 末尾の dot/space を除去
    変更後に空になった場合は ``"_"`` を返す (空名はファイルシステム上不正)。
    """
    original = name
    new = _WINDOWS_FORBIDDEN_CHARS.sub("_", name)
    # 末尾の dot / space を除去
    new = new.rstrip(" .")
    # 予約デバイス名 (拡張子の有無に関わらず、ステムが予約名なら末尾に _)
    stem = new.split(".")[0].upper() if new else ""
    if stem in _RESERVED_DEVICE_NAMES:
        new = new + "_"
    if not new:
        new = "_"
    return new, (new != original)
