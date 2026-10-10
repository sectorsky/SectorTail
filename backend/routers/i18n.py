"""言語リソース配信・管理 API。標準辞書を保護し、カスタム辞書を安全に即時反映する。"""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from core.security import require_permission
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from services import i18n_helper

router = APIRouter()
logger = logging.getLogger(__name__)
_LANG_DIR = Path(__file__).resolve().parents[2] / "data" / "lang"
_STANDARD = {"en_US", "ja_JP"}
_CODE_RE = re.compile(r"^[A-Za-z]{2,3}(?:[-_][A-Za-z]{2,4})?$")
_CANONICAL_RE = re.compile(r"^[a-z]{2,3}_[A-Z]{2,4}$")
_MAX_BYTES = 20 * 1024 * 1024


def canonicalize_code(value: str) -> str:
    stem = Path(value).name
    if stem.lower().endswith(".json"):
        stem = stem[:-5]
    if not _CODE_RE.fullmatch(stem):
        raise HTTPException(400, detail="i18n:language.invalid_locale")
    parts = re.split(r"[-_]", stem)
    if len(parts) != 2:
        raise HTTPException(400, detail="i18n:language.region_required")
    code = f"{parts[0].lower()}_{parts[1].upper()}"
    if not _CANONICAL_RE.fullmatch(code):
        raise HTTPException(400, detail="i18n:language.invalid_locale")
    return code


def _path(code: str) -> Path:
    return _LANG_DIR / f"{canonicalize_code(code)}.json"


def _read(code: str) -> dict[str, Any]:
    path = _path(code)
    if not path.is_file():
        raise HTTPException(404, detail="i18n:language.not_found")
    try:
        raw = path.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            raise ValueError("BOM")
        value = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("root")
        return value
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        raise HTTPException(500, detail="i18n:language.corrupt") from None


def _missing_keys(base: Any, value: Any, prefix: str = "") -> list[str]:
    if not isinstance(base, dict):
        return []
    if not isinstance(value, dict):
        return [prefix or "root"]
    missing: list[str] = []
    for key, child in base.items():
        key_path = f"{prefix}.{key}" if prefix else key
        if key not in value:
            missing.append(key_path)
        else:
            missing.extend(_missing_keys(child, value[key], key_path))
    return missing


@router.get("/languages")
async def list_languages():
    _LANG_DIR.mkdir(parents=True, exist_ok=True)
    result = []
    for path in sorted(_LANG_DIR.glob("*.json")):
        try:
            code = canonicalize_code(path.stem)
            data = _read(code)
            result.append({"code": code, "label": data.get("display_name", code), "is_standard": code in _STANDARD})
        except HTTPException:
            logger.warning("Skipping invalid language file: %s", path)
    return {"languages": result}


@router.get("/{lang_code}")
async def get_language(lang_code: str):
    return JSONResponse(content=_read(lang_code))


@router.get("/{lang_code}/download")
async def download_language(lang_code: str):
    code = canonicalize_code(lang_code)
    return FileResponse(_path(code), media_type="application/json", filename=f"{code}.json")


@router.post("/upload")
async def upload_language(file: UploadFile, _: Any = Depends(require_permission("menu.settings.write"))):  # noqa: B008  # noqa: B008
    if not file.filename:
        raise HTTPException(400, detail="i18n:language.filename_required")
    code = canonicalize_code(file.filename)
    if code in _STANDARD:
        raise HTTPException(403, detail="i18n:language.standard_protected")
    data = await file.read(_MAX_BYTES + 1)
    if len(data) > _MAX_BYTES:
        raise HTTPException(413, detail="i18n:language.file_too_large")
    if data.startswith(b"\xef\xbb\xbf"):
        raise HTTPException(400, detail="i18n:language.utf8_bom")
    try:
        parsed = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(400, detail="i18n:language.invalid_json") from None
    if not isinstance(parsed, dict):
        raise HTTPException(400, detail="i18n:language.root_object_required")
    try:
        missing = _missing_keys(_read("en_US"), parsed)
    except HTTPException:
        missing = []
    _LANG_DIR.mkdir(parents=True, exist_ok=True)
    target = _LANG_DIR / f"{code}.json"
    fd, temp_name = tempfile.mkstemp(prefix=f".{code}.", suffix=".tmp", dir=_LANG_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(parsed, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    # [今回修正] カスタム辞書の上書きアップロード時に i18n_helper の
    # lru_cache が残っていると、Discord 通知などバックエンド側の翻訳が
    # 古い辞書内容のままになる片落ちがあったため、保存成功時に破棄する。
    i18n_helper._load.cache_clear()
    return {
        "code": code,
        "missing_count": len(missing),
        "missing_keys": missing,
        "warning": "i18n:language.missing_fallback" if missing else None,
    }


@router.delete("/{lang_code}")
async def delete_language(lang_code: str, _: Any = Depends(require_permission("menu.settings.write"))):  # noqa: B008  # noqa: B008
    code = canonicalize_code(lang_code)
    if code in _STANDARD:
        raise HTTPException(403, detail="i18n:language.standard_protected")
    path = _path(code)
    if not path.exists():
        raise HTTPException(404, detail="i18n:language.not_found")
    path.unlink()
    # [今回修正] 削除後もバックエンド側翻訳 (Discord 通知等) が削除済み
    # 辞書を参照し続けないようキャッシュを破棄する。
    i18n_helper._load.cache_clear()
    return {"code": code, "deleted": True}
