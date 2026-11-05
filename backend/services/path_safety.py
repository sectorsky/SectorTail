"""
EN: Path traversal protection utilities ensuring filesystem paths remain strictly within bounds.
JA: ファイルシステムパスが指定ベース境界内に留まることを保証する共通パストラバーサル対策ユーティリティ。
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Union

from fastapi import HTTPException

PathLike = Union[str, Path]

I18N_PATH_TRAVERSAL = "i18n:api.files.path_traversal"


def resolve_within(base: PathLike, rel: str) -> Path:
    """
    EN: Resolve relative path within base directory, raising ValueError if it escapes boundary.
    JA: ベースディレクトリ配下に相対パスを解決し、境界外に逸脱する場合は ValueError を送出する。
    """
    base_p = Path(base).resolve()
    target = (base_p / str(rel)).resolve()
    try:
        target.relative_to(base_p)
    except ValueError:
        raise ValueError(f"Path traversal detected: {rel}") from None
    return target


def safe_join(base: PathLike, rel: str) -> Path:
    """
    EN: Resolve path for API routers, raising HTTPException(400) if it escapes base boundary.
    JA: API ルーター向けにパスを解決し、ベース境界外に逸脱した場合は 400 エラーを送出する。
    """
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
