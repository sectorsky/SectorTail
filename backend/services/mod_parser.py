# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft mod and plugin archive metadata parser extracting IDs, names, and loader specifications.
JA: ID、Mod名、および対応ローダー仕様を抽出する Minecraft Mod / プラグインメタデータ解析パーサー。
"""

import base64
import json
import os
import tomllib
import zipfile
from typing import Any, Dict, Optional, Tuple

import yaml
from core.logging import get_logger

logger = get_logger(__name__)

# インメモリメタデータキャッシュ: (path, mtime, size) -> metadata dict
_METADATA_CACHE: Dict[Tuple[str, float, int], Dict[str, Any]] = {}
_MAX_CACHE_SIZE = 1000
_MAX_ICON_SIZE_BYTES = 256 * 1024  # 256KB


def _read_icon_as_data_url(zf: zipfile.ZipFile, icon_path: str) -> Optional[str]:
    """JAR 内部の画像ファイルを読み込み、Base64 Data URI 文字列として返却する"""
    if not icon_path:
        return None
    # 先頭のスラッシュを除去して正規化
    normalized = icon_path.lstrip("/")
    candidates = [normalized]
    # assets/<modid>/<icon_path> のようなフォールバック
    if not normalized.startswith("assets/"):
        candidates.append(f"assets/{normalized}")

    for target in candidates:
        try:
            info = zf.getinfo(target)
            if info.file_size > _MAX_ICON_SIZE_BYTES:
                continue
            data = zf.read(target)
            ext = os.path.splitext(target)[1].lower().replace(".", "")
            mime = f"image/{ext}" if ext in ("png", "jpeg", "jpg", "webp", "gif") else "image/png"
            b64 = base64.b64encode(data).decode("ascii")
            return f"data:{mime};base64,{b64}"
        except KeyError:
            continue
        except Exception as e:  # noqa: BLE001
            logger.debug(f"Failed to read icon {target} from jar: {e}")
            continue
    return None


def _clean_ids(values: list[Any]) -> list[str]:
    """
    EN: Keep non-empty identifier strings in order without duplicates.
    JA: 空でない識別子の文字列だけを、順序を保って重複なく残す。
    """
    return list(dict.fromkeys(str(value).strip() for value in values if value and str(value).strip()))


def _parse_fabric_json(zf: zipfile.ZipFile) -> Optional[Dict[str, Any]]:
    """fabric.mod.json の解析"""
    try:
        content = zf.read("fabric.mod.json")
        data = json.loads(content.decode("utf-8", errors="replace"))

        name = data.get("name")
        version = data.get("version")
        description = data.get("description")
        provides = data.get("provides")
        ids = _clean_ids([data.get("id"), *(provides if isinstance(provides, list) else [])])

        # authors の抽出
        raw_authors = data.get("authors", [])
        authors = []
        if isinstance(raw_authors, list):
            for a in raw_authors:
                if isinstance(a, str):
                    authors.append(a)
                elif isinstance(a, dict) and "name" in a:
                    authors.append(str(a["name"]))
        elif isinstance(raw_authors, str):
            authors = [raw_authors]

        # icon の抽出
        raw_icon = data.get("icon")
        icon_path = None
        if isinstance(raw_icon, str):
            icon_path = raw_icon
        elif isinstance(raw_icon, dict):
            # 最大解像度または代表サイズを選択
            icon_path = (
                raw_icon.get("128") or raw_icon.get("64") or raw_icon.get("32") or next(iter(raw_icon.values()), None)
            )

        icon_data = _read_icon_as_data_url(zf, icon_path) if icon_path else None

        return {
            "name": name,
            "version": version,
            "description": description,
            "authors": authors,
            "icon": icon_data,
            "ids": ids,
        }
    except KeyError:
        return None
    except Exception as e:  # noqa: BLE001
        logger.debug(f"Error parsing fabric.mod.json: {e}")
        return None


def _parse_mods_toml(zf: zipfile.ZipFile) -> Optional[Dict[str, Any]]:
    """
    EN: Parse NeoForge META-INF/neoforge.mods.toml or Forge META-INF/mods.toml for mod metadata.
    JA: NeoForge の META-INF/neoforge.mods.toml または Forge の META-INF/mods.toml から Mod メタ情報を抽出する。
    """
    try:
        try:
            content = zf.read("META-INF/neoforge.mods.toml")
        except KeyError:
            content = zf.read("META-INF/mods.toml")
        data = tomllib.loads(content.decode("utf-8", errors="replace"))

        mods_list = data.get("mods", [])
        if not mods_list or not isinstance(mods_list, list):
            return None

        primary = mods_list[0]
        name = primary.get("displayName") or primary.get("modId")
        version = primary.get("version")
        description = primary.get("description")
        authors_raw = primary.get("authors") or data.get("authors")
        authors = [a.strip() for a in str(authors_raw).split(",")] if authors_raw else []

        logo_file = primary.get("logoFile") or data.get("logoFile")
        icon_data = _read_icon_as_data_url(zf, logo_file) if logo_file else None

        return {
            "name": name,
            "version": version,
            "description": description,
            "authors": authors,
            "icon": icon_data,
            "ids": _clean_ids([mod.get("modId") for mod in mods_list if isinstance(mod, dict)]),
        }
    except KeyError:
        return None
    except Exception as e:  # noqa: BLE001
        logger.debug(f"Error parsing mods.toml: {e}")
        return None


def _parse_plugin_yml(zf: zipfile.ZipFile) -> Optional[Dict[str, Any]]:
    """
    EN: Parse Bukkit, Spigot, and Paper plugin descriptor YAML files for plugin metadata.
    JA: Bukkit、Spigot、および Paper プラグイン設定 YAML ファイルを解析してメタ情報を抽出する。
    """
    # PaperMC 専用定義 (paper-plugin.yml) を最優先で読み込む
    candidates = ["paper-plugin.yml", "plugin.yml", "bungee.yml"]
    for fname in candidates:
        try:
            content = zf.read(fname)
            data = yaml.safe_load(content.decode("utf-8", errors="replace"))
            if not isinstance(data, dict):
                continue

            name = data.get("name") or data.get("id")
            # name がない場合は main クラス名の末尾をフォールバック
            if not name and data.get("main"):
                name = str(data["main"]).split(".")[-1]

            version = str(data.get("version", "")) if data.get("version") is not None else None
            description = data.get("description")

            authors = []
            if "author" in data and data["author"]:
                authors.append(str(data["author"]))
            if "authors" in data and isinstance(data["authors"], list):
                for a in data["authors"]:
                    if str(a) not in authors:
                        authors.append(str(a))

            # ルートの icon.png があれば取得
            icon_data = _read_icon_as_data_url(zf, "icon.png")

            return {
                "name": name,
                "version": version,
                "description": description,
                "authors": authors,
                "icon": icon_data,
                "ids": _clean_ids([data.get("name"), data.get("id")]),
            }
        except KeyError:
            continue
        except Exception as e:  # noqa: BLE001
            logger.debug(f"Error parsing {fname}: {e}")
            continue

    # velocity-plugin.json
    try:
        content = zf.read("velocity-plugin.json")
        data = json.loads(content.decode("utf-8", errors="replace"))
        return {
            "name": data.get("name") or data.get("id"),
            "version": data.get("version"),
            "description": data.get("description"),
            "authors": data.get("authors", []) if isinstance(data.get("authors"), list) else [],
            "icon": _read_icon_as_data_url(zf, "icon.png"),
            "ids": _clean_ids([data.get("id")]),
        }
    except KeyError:
        pass
    except Exception as e:  # noqa: BLE001
        logger.debug(f"Error parsing velocity-plugin.json: {e}")

    return None


def _parse_mcmod_info(zf: zipfile.ZipFile) -> Optional[Dict[str, Any]]:
    """
    EN: Parse legacy Forge mcmod.info JSON file for mod metadata.
    JA: レガシー Forge の mcmod.info JSON ファイルを解析して Mod メタ情報を抽出する。
    """
    try:
        content = zf.read("mcmod.info")
        data = json.loads(content.decode("utf-8", errors="replace"))
        mod_list = data if isinstance(data, list) else data.get("modList", [])
        if not mod_list or not isinstance(mod_list, list):
            return None

        primary = mod_list[0]
        name = primary.get("name")
        version = primary.get("version")
        description = primary.get("description")
        authors = primary.get("authorList") or primary.get("authors") or []
        if isinstance(authors, str):
            authors = [authors]

        logo_file = primary.get("logoFile")
        icon_data = _read_icon_as_data_url(zf, logo_file) if logo_file else None

        return {
            "name": name,
            "version": version,
            "description": description,
            "authors": authors,
            "icon": icon_data,
            "ids": _clean_ids([mod.get("modid") for mod in mod_list if isinstance(mod, dict)]),
        }
    except KeyError:
        return None
    except Exception as e:  # noqa: BLE001
        logger.debug(f"Error parsing mcmod.info: {e}")
        return None


def parse_mod_jar(file_path: str) -> Dict[str, Any]:
    """
    EN: Parse internal JAR archive metadata returning structured ModInfo descriptor dictionary.
    JA: JAR アーカイブ内部メタデータを解析し、構造化された ModInfo 辞書を返す。
    """
    if not os.path.exists(file_path):
        return {}

    try:
        stat = os.stat(file_path)
        cache_key = (file_path, stat.st_mtime, stat.st_size)
        if cache_key in _METADATA_CACHE:
            return _METADATA_CACHE[cache_key]
    except Exception:  # noqa: BLE001
        cache_key = None

    result: Dict[str, Any] = {
        "name": None,
        "version": None,
        "description": None,
        "authors": [],
        "icon": None,
        "ids": [],
    }

    try:
        with zipfile.ZipFile(file_path, "r") as zf:
            parsed = _parse_fabric_json(zf) or _parse_mods_toml(zf) or _parse_plugin_yml(zf) or _parse_mcmod_info(zf)
            if parsed:
                result.update(parsed)
    except Exception as e:  # noqa: BLE001
        logger.debug(f"Failed to inspect jar zip structure for {file_path}: {e}")

    if cache_key:
        if len(_METADATA_CACHE) >= _MAX_CACHE_SIZE:
            # 最古のエントリを間引く
            _METADATA_CACHE.pop(next(iter(_METADATA_CACHE)))
        _METADATA_CACHE[cache_key] = result

    return result
