"""
i18n router - data/lang/ から言語ファイルを配信する
JSON ファイルを追加するだけで言語を拡張可能
"""
import json
import os
import re
import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

router = APIRouter()
logger = logging.getLogger(__name__)

# ── 言語ファイルのディレクトリ ────────────────────────────────────────
# 【修正】旧実装: os.path.dirname(os.path.dirname(__file__)) = backend/
#          → os.path.join(..., "data", "lang") = backend/data/lang  ← 存在しない
#
# 正しい構成:
#   backend/routers/i18n.py   (__file__)
#   backend/routers/           dirname(__file__)
#   backend/                   dirname(dirname(__file__))
#   <project-root>/            dirname(dirname(dirname(__file__)))
#   <project-root>/data/lang/  ← 実際のファイル置き場
#
# backend/ を cwd として起動するため __file__ は絶対パスで解決する。
_LANG_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "data", "lang")
)

# 安全なファイル名パターン: 言語コード_国コード (例: ja_JP, en_US)
_SAFE_LANG_RE = re.compile(r'^[a-zA-Z]{2,3}_[a-zA-Z]{2,3}$')


def _load_lang_file(lang_code: str) -> dict:
    """lang_code に対応する JSON ファイルを読み込む"""
    if not _SAFE_LANG_RE.match(lang_code):
        raise HTTPException(status_code=400, detail=f"Invalid language code: {lang_code}")

    file_path = os.path.join(_LANG_DIR, f"{lang_code}.json")
    if not os.path.isfile(file_path):
        logger.warning(f"Language file not found: {file_path} (LANG_DIR={_LANG_DIR})")
        raise HTTPException(status_code=404, detail=f"Language '{lang_code}' not found")

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        logger.error(f"Failed to load language file {file_path}: {e}")
        raise HTTPException(status_code=500, detail="Failed to load language file")


@router.get("/languages")
async def list_languages():
    """利用可能な言語コードと表示名の一覧を返す"""
    if not os.path.isdir(_LANG_DIR):
        logger.error(f"Language directory not found: {_LANG_DIR}")
        return {"languages": []}

    languages = []
    for fname in sorted(os.listdir(_LANG_DIR)):
        if fname.endswith(".json") and _SAFE_LANG_RE.match(fname[:-5]):
            lang_code = fname[:-5]
            try:
                data = _load_lang_file(lang_code)
                label = data.get("display_name", lang_code)
                languages.append({"code": lang_code, "label": label})
            except Exception:
                pass

    return {"languages": languages}


@router.get("/{lang_code}")
async def get_language(lang_code: str):
    """指定した言語コードの翻訳データを返す"""
    data = _load_lang_file(lang_code)
    return JSONResponse(content=data)
