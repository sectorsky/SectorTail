"""サードパーティライセンス配信 API (公開・読み取り専用)。

[今回追加: ライセンス画面「アプリについて」TSK-01]
  data/license/node-licenses.json (オブジェクト形式) と
  data/license/python-licenses.json (配列形式) をフロントエンドへ配信する。

  ・GET /summary        ... ライセンス本文を除いた軽量一覧 (初回描画の高速化)
  ・GET /node/detail    ... Node パッケージの全フィールド (本文・NOTICE・内包ライブラリ含む)
  ・GET /python/detail  ... Python パッケージの全フィールド

  設計パターンは routers/i18n.py に準拠する:
    - pathlib によるリポジトリルート相対解決 (起動スクリプトの cwd 差異に非依存。
      Windows bat / Ubuntu sh / Termux sh のいずれから起動しても同一パスを参照する)
    - ファイル読み込みは encoding="utf-8" 明示 (BOM 付き UTF-8 は除去して受理)
    - エラーレスポンスは detail="licenses:api.<キー>" 形式で返し、
      フロント側の extractErrorMessage() で翻訳解決可能にする

  ログイン前閲覧要件のため、認証依存 (require_permission / get_current_user) は
  一切付与しない公開 API とする。OSS ライセンス情報は公開義務情報であり機密を含まず、
  レスポンスにサーバー内部パスを新たに載せることもない (生成スクリプト側で保証済み)。
  読み取り専用の公開情報のため、既存の共有 limiter による個別レート制限は適用せず、
  グローバル例外ハンドラ / CORS 設定の枠組み内で動作させる。
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from core.config import APP_VERSION, settings

router = APIRouter()
logger = logging.getLogger(__name__)

# routers/i18n.py の _LANG_DIR と同一パターン:
# backend/routers/ から見て 2 階層上 = リポジトリルート。
# pathlib のみ使用し、文字列結合やセパレータのハードコードを含まない。
_LICENSE_DIR = Path(__file__).resolve().parents[2] / "data" / "license"
_NODE_FILE = "node-licenses.json"
_PYTHON_FILE = "python-licenses.json"

# サマリーから除外する大容量フィールド (本文は詳細エンドポイントで返す)。
# Node 側 (camelCase) / Python 側 (PascalCase) 双方に対応するため小文字正規化で判定する。
_EXCLUDED_SUMMARY_KEYS = {"licensetext", "noticetext"}

# mtime ベースの軽量キャッシュ: {filename: (mtime, 解析済みオブジェクト)}。
# services/i18n_helper の lru_cache と同等の意図。本データは生成スクリプト以外から
# 更新される経路がなく、ファイル更新は mtime 変化で自動検出されるため
# cache_clear 連携は不要。
_cache: dict[str, tuple[float, Any]] = {}


def _load(filename: str) -> Any:
    """ライセンス JSON を mtime キャッシュ付きで読み込む。

    ファイル不在時は 404、JSON 破損時は 500 を返す。
    例外でプロセスを落とさない設計 (初回セットアップ直後の未生成環境でも
    バックエンド全体は正常稼働し続ける)。
    """
    path = _LICENSE_DIR / filename
    if not path.is_file():
        raise HTTPException(404, detail="licenses:api.file_not_found")
    mtime = path.stat().st_mtime
    cached = _cache.get(filename)
    if cached is not None and cached[0] == mtime:
        return cached[1]
    try:
        raw = path.read_bytes()
        # BOM 付き UTF-8 は先頭 3 バイトを除去してからパースする
        # (i18n.py は BOM を拒否するが、本 API は生成物を寛容に受理する方針)。
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[len(b"\xef\xbb\xbf"):]
        value = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
        logger.error("License data file is corrupted: %s", path)
        raise HTTPException(500, detail="licenses:api.corrupt")
    _cache[filename] = (mtime, value)
    return value


def _strip_summary(entry: Any) -> Any:
    """サマリー用にライセンス本文系フィールドを除去したコピーを返す。

    除外対象: licenseText / noticeText / bundledLicenses[].licenseText
    (PascalCase も小文字正規化で同時に除外)。
    licenseTextMissing フラグは生成元で未定義のパッケージにも正規化して付与する。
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
    """node-licenses.json のパッケージマップを返す (トップレベルがそのままマップ)。"""
    if isinstance(data, dict):
        return data
    return {}


def _python_packages(data: Any) -> list[Any]:
    """python-licenses.json のパッケージ配列を返す。"""
    if isinstance(data, list):
        return data
    return []


def _python_id(entry: dict[str, Any]) -> str:
    """Python パッケージの識別子を `Name@Version` 形式で生成する。"""
    return f"{entry.get('Name', '')}@{entry.get('Version', '')}"


@router.get("/summary")
async def get_summary():
    """アプリ情報 + 両エコシステムのパッケージ一覧 (ライセンス本文を除く軽量版)。

    app.version は main.py の FastAPI version= と同一の共通定数
    core.config.APP_VERSION を参照し、表示不整合を構造的に防止する。
    """
    node_pkgs = _node_packages(_load(_NODE_FILE))
    python_pkgs = _python_packages(_load(_PYTHON_FILE))

    node_summary = [
        {"id": pkg_id, **_strip_summary(entry)}
        for pkg_id, entry in node_pkgs.items()
    ]
    python_summary = []
    for entry in python_pkgs:
        if not isinstance(entry, dict):
            continue
        item = _strip_summary(entry)
        # 元フィールド (Name / Version) は保持したまま id を付与する。
        item["id"] = _python_id(entry)
        python_summary.append(item)

    return {
        "app": {"name": settings.APP_NAME, "version": APP_VERSION},
        "generated": {"node": len(node_summary), "python": len(python_summary)},
        "node": node_summary,
        "python": python_summary,
    }


@router.get("/node/detail")
async def get_node_detail(id: str = Query(..., min_length=1)):
    """Node パッケージの詳細 (ライセンス本文・NOTICE・内包ライブラリを含む全フィールド)。

    id は `@scope/name@version` のようにスラッシュを含みうるため、
    パスパラメータではなく URL エンコード済みクエリパラメータで受ける。
    """
    pkgs = _node_packages(_load(_NODE_FILE))
    entry = pkgs.get(id)
    if not isinstance(entry, dict):
        raise HTTPException(404, detail="licenses:api.package_not_found")
    return {"id": id, **entry}


@router.get("/python/detail")
async def get_python_detail(id: str = Query(..., min_length=1)):
    """Python パッケージの詳細 (Name@Version 形式の id で指定)。"""
    pkgs = _python_packages(_load(_PYTHON_FILE))
    for entry in pkgs:
        if isinstance(entry, dict) and _python_id(entry) == id:
            return {"id": id, **entry}
    raise HTTPException(404, detail="licenses:api.package_not_found")
