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


class UnsafePathError(ValueError):
    """
    EN: Exception raised when a filesystem or archive path escapes its permitted boundary.
    JA: ファイルシステムまたはアーカイブ内のパスが許可された境界を逸脱した場合に送出される例外。
    """


def resolve_within(base: PathLike, rel: str) -> Path:
    """
    EN: Resolve relative path within base directory, raising UnsafePathError if it escapes boundary.
    JA: ベースディレクトリ配下に相対パスを解決し、境界外に逸脱する場合は UnsafePathError を送出する。
    """
    base_p = Path(base).resolve()
    target = (base_p / str(rel)).resolve()
    try:
        target.relative_to(base_p)
    except ValueError:
        raise UnsafePathError(f"Path traversal detected: {rel}") from None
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
    """
    EN: Prevent Zip Slip by verifying all archive member paths remain inside destination.
    JA: アーカイブ展開の Zip Slip を防ぐため、全メンバーパスが展開先ディレクトリ配下に収まることを検証する。
    """
    dest = Path(destination).resolve()
    for name in names:
        n = str(name).replace("\\", "/")
        if not n:
            continue
        if n.startswith("/") or (len(n) > 1 and n[1] == ":"):
            raise UnsafePathError(f"Unsafe archive member path: {name}")
        try:
            (dest / n).resolve().relative_to(dest)
        except ValueError:
            raise UnsafePathError(f"Unsafe archive member path: {name}") from None
