# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Public read-only third-party licenses router delivering summary, metadata, and detail endpoints.
JA: サマリー、更新検知用メタデータ、および詳細情報を提供する公開読み取り専用のサードパーティライセンスルーター。
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Annotated, Any

from core.config import get_live_app_info
from fastapi import APIRouter, HTTPException, Query, Response

router = APIRouter()
logger = logging.getLogger(__name__)

# EN: Resolve repository root relative to router module location.
# JA: ルーターモジュールの配置位置からリポジトリルートを相対解決する。
_LICENSE_DIR = Path(__file__).resolve().parents[2] / "data" / "license"
_APP_INFO_PATH = Path(__file__).resolve().parents[2] / "data" / "app-info.json"
_FRONTEND_PACKAGE_JSON = Path(__file__).resolve().parents[2] / "frontend" / "package.json"
_NODE_FILE = "node-licenses.json"
_PYTHON_FILE = "python-licenses.json"

# EN: Large license body fields excluded from summary payloads to optimize payload size.
# JA: ペイロードサイズを最適化するため、サマリーレスポンスから除外するライセンス本文系フィールド名。
_EXCLUDED_SUMMARY_KEYS = {"licensetext", "noticetext"}

# EN: In-memory cache holding (mtime_ns, size, parsed_object) keyed by filename.
# JA: ファイル名をキーとして (mtime_ns, size, 解析済みオブジェクト) を保持するインメモリキャッシュ。
_cache: dict[str, tuple[int, int, Any]] = {}

# EN: O(1) lookup index for Python packages mapping Name@Version to parsed package dict.
# JA: Name@Version から解析済み辞書への O(1) 参照を可能にする Python パッケージインデックス。
_python_index: dict[str, dict[str, Any]] = {}


def _stat_key(path: Path) -> tuple[int, int]:
    """
    EN: Obtain cache validation key (mtime_ns, size) in a single filesystem stat call.
    JA: 単一の stat 呼び出しからキャッシュ検証用キー (mtime_ns, size) を取得する。
    """
    st = path.stat()
    return (st.st_mtime_ns, st.st_size)


def _load(filename: str) -> Any:
    """
    EN: Load and parse license JSON file with mtime/size cache validation.
    JA: mtime/size に基づくキャッシュ検証を行いながらライセンス JSON ファイルを読み込む。
    """
    path = _LICENSE_DIR / filename
    if not path.is_file():
        raise HTTPException(404, detail="licenses:api.file_not_found")
    key = _stat_key(path)
    cached = _cache.get(filename)
    if cached is not None and (cached[0], cached[1]) == key:
        return cached[2]
    try:
        raw = path.read_bytes()
        # EN: Strip optional UTF-8 byte order mark (BOM) before JSON parsing.
        # JA: JSON パース前に UTF-8 BOM（存在する場合）を除去する。
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[len(b"\xef\xbb\xbf") :]
        value = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
        logger.error("License data file is corrupted: %s", path)
        raise HTTPException(500, detail="licenses:api.corrupt") from None
    _cache[filename] = (key[0], key[1], value)
    if filename == _PYTHON_FILE:
        _rebuild_python_index(value)
    return value


def _python_id(entry: dict[str, Any]) -> str:
    """
    EN: Generate unique Python package identifier in Name@Version format.
    JA: Name@Version 形式で Python パッケージの一意識別子を生成する。
    """
    return f"{entry.get('Name', '')}@{entry.get('Version', '')}"


def _rebuild_python_index(data: Any) -> None:
    """
    EN: Rebuild in-memory lookup index for Python license package entries.
    JA: Python ライセンスパッケージ項目のインメモリ高速参照インデックスを再構築する。
    """
    _python_index.clear()
    if not isinstance(data, list):
        return
    for entry in data:
        if not isinstance(entry, dict):
            continue
        entry_id = _python_id(entry)
        if entry_id in _python_index:
            logger.warning("Duplicate python license id detected (first wins): %s", entry_id)
            continue
        _python_index[entry_id] = entry


def _current_etag() -> str:
    """
    EN: Compute short etag digest from license file modification timestamps and sizes.
    JA: ライセンスファイルの更新時刻およびサイズから軽量な etag ダイジェストを生成する。
    """
    parts: list[str] = []
    for filename in (_NODE_FILE, _PYTHON_FILE):
        path = _LICENSE_DIR / filename
        try:
            key = _stat_key(path)
        except OSError:
            return "missing"
        parts.append(f"{key[0]}:{key[1]}")
    try:
        app_key = _stat_key(_APP_INFO_PATH)
        parts.append(f"{app_key[0]}:{app_key[1]}")
    except OSError:
        pass
    digest = hashlib.sha256(":".join(parts).encode("utf-8")).hexdigest()
    return digest[:16]


def _strip_summary(entry: Any) -> Any:
    """
    EN: Return shallow copy of package dictionary excluding full license body texts.
    JA: 全文ライセンス本文を除去したサマリー表示用パッケージ辞書の複製を返す。
    """
    if not isinstance(entry, dict):
        return entry
    summary: dict[str, Any] = {}
    for key, value in entry.items():
        if key.lower() in _EXCLUDED_SUMMARY_KEYS:
            continue
        if key == "bundledLicenses" and isinstance(value, list):
            summary[key] = [
                {k: v for k, v in item.items() if k.lower() not in _EXCLUDED_SUMMARY_KEYS}
                if isinstance(item, dict)
                else item
                for item in value
            ]
            continue
        summary[key] = value
    text_missing = not (entry.get("licenseText") or entry.get("LicenseText"))
    summary["licenseTextMissing"] = bool(entry.get("licenseTextMissing") or text_missing)
    return summary


def _node_packages(data: Any) -> dict[str, Any]:
    """
    EN: Extract package mapping dictionary from parsed Node.js license data.
    JA: 解析済み Node.js ライセンスデータからパッケージ辞書マップを取得する。
    """
    if isinstance(data, dict):
        return data
    return {}


def _python_packages(data: Any) -> list[Any]:
    """
    EN: Extract package list from parsed Python license data.
    JA: 解析済み Python ライセンスデータからパッケージ一覧リストを取得する。
    """
    if isinstance(data, list):
        return data
    return []


def _package_name_from_id(pkg_id: str) -> str:
    """
    EN: Strip trailing version suffix from a Name@Version or @scope/name@Version identifier.
    JA: Name@Version または @scope/name@Version 形式の識別子から末尾バージョン表記を除去する。
    """
    idx = pkg_id.rfind("@")
    return pkg_id[:idx] if idx > 0 else pkg_id


def _direct_node_dependencies() -> frozenset[str]:
    """
    EN: Load direct runtime dependency names from frontend package.json so primary libraries sort first.
    JA: 主要ライブラリを先頭に整列するため frontend/package.json の直接依存パッケージ名集合を取得する。
    """
    try:
        raw = json.loads(_FRONTEND_PACKAGE_JSON.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError):
        return frozenset()
    deps = raw.get("dependencies") if isinstance(raw, dict) else None
    if not isinstance(deps, dict):
        return frozenset()
    return frozenset(str(name) for name in deps)


@router.get("/summary")
async def get_summary(response: Response):
    """
    EN: Return application metadata, package summaries, and freshness etag.
    JA: アプリケーション情報、各エコシステムのライセンスサマリー、および鮮度判定用 etag を返す。
    """
    response.headers["Cache-Control"] = "no-store"
    node_pkgs = _node_packages(_load(_NODE_FILE))
    python_pkgs = _python_packages(_load(_PYTHON_FILE))

    direct_deps = _direct_node_dependencies()
    node_summary = [{"id": pkg_id, **_strip_summary(entry)} for pkg_id, entry in node_pkgs.items()]
    node_summary.sort(
        key=lambda item: (
            0 if _package_name_from_id(str(item["id"])) in direct_deps else 1,
            1 if str(item["id"]).startswith("@") else 0,
            str(item["id"]).lower(),
        )
    )
    python_summary = []
    for entry in python_pkgs:
        if not isinstance(entry, dict):
            continue
        item = _strip_summary(entry)
        # EN: Attach composite identifier while preserving original fields.
        # JA: 元フィールド（Name / Version）を保持したまま複合識別子 id を付与する。
        item["id"] = _python_id(entry)
        python_summary.append(item)

    return {
        "app": dict(get_live_app_info()),
        "generated": {"node": len(node_summary), "python": len(python_summary)},
        "node": node_summary,
        "python": python_summary,
        # EN: Short etag hash derived from modification times and file sizes for update detection.
        # JA: 更新検知用の更新時刻およびファイルサイズ由来の etag ハッシュ値。
        "etag": _current_etag(),
    }


@router.get("/meta")
async def get_meta(response: Response):
    """
    EN: Return lightweight metadata containing current etag for polling license updates.
    JA: ライセンス更新検知の定期ポーリング向けに現在の etag のみを返す軽量エンドポイント。
    """
    response.headers["Cache-Control"] = "no-store"
    return {"etag": _current_etag()}


@router.get("/node/detail")
async def get_node_detail(*, id: Annotated[str, Query(min_length=1)] = ...):
    """
    EN: Return complete Node package details including license body and notice text.
    JA: ライセンス本文および NOTICE を含む Node パッケージの完全な詳細情報を返す。
    """
    pkgs = _node_packages(_load(_NODE_FILE))
    entry = pkgs.get(id)
    if not isinstance(entry, dict):
        raise HTTPException(404, detail="licenses:api.package_not_found")
    return {"id": id, **entry}


@router.get("/python/detail")
async def get_python_detail(*, id: Annotated[str, Query(min_length=1)] = ...):
    """
    EN: Return complete Python package details looked up by Name@Version identifier.
    JA: Name@Version 形式の識別子で検索された Python パッケージの完全な詳細情報を返す。
    """
    _load(_PYTHON_FILE)
    entry = _python_index.get(id)
    if entry is None:
        raise HTTPException(404, detail="licenses:api.package_not_found")
    return {"id": id, **entry}
