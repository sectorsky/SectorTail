"""[F-023] 共通パストラバーサル対策ユーティリティ。

ファイル管理 / Mod インストール / バックアップ復元 / 7z 展開など、
ユーザー由来の相対パスをファイルシステム上の実パスへ解決する全経路で
共通利用する境界検証ヘルパー。

- resolve_within: サービス層向け。base 外への逸脱時は ValueError。
- safe_join:      ルーター層向け。逸脱時は HTTPException(400) + i18n キー。
- validate_archive_members: Zip Slip 対策。アーカイブ内メンバー名の一覧を
  展開先ディレクトリに対して一括検証する (逸脱があれば ValueError)。

pathlib のみ使用するため Windows / Ubuntu / Termux で同一に動作する。
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Union

from fastapi import HTTPException

PathLike = Union[str, Path]

I18N_PATH_TRAVERSAL = "i18n:api.files.path_traversal"


def resolve_within(base: PathLike, rel: str) -> Path:
    """base 配下に rel を解決する。base 外に逸脱する場合は ValueError。

    旧来の str.startswith による判定は ``/base2`` が ``/base`` に前方一致
    してしまう欠陥があったため、Path.relative_to による厳密な親子検証に統一。
    """
    base_p = Path(base).resolve()
    target = (base_p / str(rel)).resolve()
    try:
        target.relative_to(base_p)
    except ValueError:
        raise ValueError(f"Path traversal detected: {rel}") from None
    return target


def safe_join(base: PathLike, rel: str) -> Path:
    """resolve_within のルーター向け版。逸脱時は 400 + i18n キーを送出する。"""
    try:
        return resolve_within(base, rel)
    except ValueError:
        raise HTTPException(status_code=400, detail=I18N_PATH_TRAVERSAL) from None


def validate_archive_members(destination: PathLike, names: Iterable[str]) -> None:
    """アーカイブ展開の Zip Slip 対策。

    全メンバー名が展開先ディレクトリ配下に収まることを事前検証する。
    絶対パス / ドライブレター付きパス / ".." による逸脱を拒否する。
    逸脱が 1 件でもあれば ValueError を送出し、展開自体を中止させる。
    """
    dest = Path(destination).resolve()
    for name in names:
        n = str(name).replace("\\", "/")
        if not n:
            continue
        if n.startswith("/") or (len(n) > 1 and n[1] == ":"):
            raise ValueError(f"Unsafe archive member path: {name}")
        try:
            (dest / n).resolve().relative_to(dest)
        except ValueError:
            raise ValueError(f"Unsafe archive member path: {name}") from None
