# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Multi-edition Minecraft version resolver and official vanilla asset caching engine.
JA: 全エディション対応の Minecraft バージョン判定および公式バニラアセットキャッシュエンジン。
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import urllib.request
from pathlib import Path
from typing import List, Optional

from core.config import settings
from core.logging import get_logger

logger = get_logger(__name__)

_DEFAULT_CACHE_DIR = os.path.join("data", "cache", "vanilla_assets")
_CACHE_DIR = os.path.join(settings.DATA_DIR, "cache", "vanilla_assets")
_MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
_ASSET_RESOURCE_BASE_URL = "https://resources.download.minecraft.net"
_VERSION_REGEX = re.compile(r"^\d+(\.\d+)+$")
_LOCALE_REGEX = re.compile(r"^[a-z]{2,3}_[a-z]{2,4}$")
_SHA1_HEX_REGEX = re.compile(r"^[0-9a-f]{40}$")


def _get_cache_dir() -> str:
    """
    EN: Resolve vanilla asset cache directory from configuration while allowing test overrides.
    JA: 設定に基づきバニラアセットキャッシュディレクトリを解決する（テスト用オーバーライドも尊重）。
    """
    configured = os.path.join(settings.DATA_DIR, "cache", "vanilla_assets")
    if _CACHE_DIR != configured and _CACHE_DIR != _DEFAULT_CACHE_DIR:
        return _CACHE_DIR
    return configured
_PROXY_TYPES = {
    "velocity",
    "bungeecord",
    "waterdogpe",
    "viaproxy",
    "geyser_standalone",
    "bedrock_connect",
    "mc_xbox_broadcast",
}
_EDITION_REGEXES = [
    re.compile(r"(?:paper|purpur|folia)-(\d+(?:\.\d+)+)", re.IGNORECASE),
    re.compile(r"(?:forge|neoforge)-(\d+(?:\.\d+)+)", re.IGNORECASE),
    re.compile(r"youer-(\d+(?:\.\d+)+)", re.IGNORECASE),
    re.compile(r"minecraft_server[._-](\d+(?:\.\d+)+)", re.IGNORECASE),
    re.compile(r"mojang_(\d+(?:\.\d+)+)", re.IGNORECASE),
]


def _read_fabric_version(server_path: Path) -> Optional[str]:
    """
    EN: Read Minecraft version from Fabric environment metadata file.
    JA: Fabric 環境メタデータファイルから Minecraft バージョンを読み取る。
    """
    meta_path = server_path / ".fabric_versions"
    if meta_path.is_file():
        try:
            content = meta_path.read_text(encoding="utf-8").strip()
            first = content.split(",")[0].strip()
            if _VERSION_REGEX.match(first):
                return first
        except OSError:
            pass
    return None


def _find_cache_mojang_version(server_path: Path) -> Optional[str]:
    """
    EN: Extract version from Paper/Purpur/Folia cache mojang jar archive.
    JA: Paper/Purpur/Folia の cache フォルダ内 mojang jar からバージョンを抽出する。
    """
    cache_dir = server_path / "cache"
    if cache_dir.is_dir():
        try:
            for item in cache_dir.iterdir():
                m = re.search(r"mojang_(\d+(?:\.\d+)+)", item.name, re.IGNORECASE)
                if m:
                    return m.group(1)
        except OSError:
            pass
    return None


def _find_root_jar_version(server_path: Path) -> Optional[str]:
    """
    EN: Inspect filenames of server root JAR files to infer game version.
    JA: サーバー直下の JAR ファイル名からゲームバージョンを推測する。
    """
    try:
        for entry in server_path.iterdir():
            if not entry.is_file() or not entry.name.endswith(".jar"):
                continue
            for pattern in _EDITION_REGEXES:
                m = pattern.search(entry.name)
                if m:
                    raw_ver = m.group(1)
                    parts = raw_ver.split(".")
                    return ".".join(parts[:2]) if len(parts) >= 4 else raw_ver
    except OSError:
        pass
    return None


def _query_db_version(server_id: str) -> Optional[str]:
    """
    EN: Lookup registered server edition and version directly from database.
    JA: データベースから直接登録済みサーバーのエディションとバージョンを照会する。
    """
    db_file = os.path.join("data", "sector_tail.db")
    if not os.path.isfile(db_file):
        return None
    try:
        with sqlite3.connect(db_file) as conn:
            cur = conn.cursor()
            row = cur.execute(
                "SELECT server_type, mc_version FROM minecraft_servers WHERE id = ?",
                (server_id,),
            ).fetchone()
            if not row:
                return None
            stype, sversion = str(row[0] or ""), str(row[1] or "")
            if stype.lower() == "bedrock":
                return None
            if stype.lower() not in _PROXY_TYPES and _VERSION_REGEX.match(sversion):
                return sversion
    except sqlite3.Error:
        pass
    return None


def detect_server_version(server_dir: str | Path, server_id: Optional[str] = None) -> str:
    """
    EN: Universally detect Minecraft version across all 16 server editions.
    JA: 全16種の実装サーバーエディションに対応して Minecraft バージョンを網羅判定する。
    """
    path = Path(server_dir)

    # 1) Direct DB lookup if server_id is provided
    if server_id:
        db_ver = _query_db_version(server_id)
        if db_ver:
            return db_ver

    # 2) Fabric metadata
    fab_ver = _read_fabric_version(path)
    if fab_ver:
        return fab_ver

    # 3) Paper / Purpur / Folia unpacked cache
    cache_ver = _find_cache_mojang_version(path)
    if cache_ver:
        return cache_ver

    # 4) Root jar filenames (Paper, Purpur, Folia, Forge, NeoForge, Youer, Vanilla)
    jar_ver = _find_root_jar_version(path)
    if jar_ver:
        return jar_ver

    # 5) Version subdirectory inspection
    versions_dir = path / "versions"
    if versions_dir.is_dir():
        try:
            for sub in sorted(versions_dir.iterdir(), reverse=True):
                if sub.is_dir() and _VERSION_REGEX.match(sub.name):
                    return sub.name
        except OSError:
            pass

    # 6) Fallback default version
    return "26.3"


def _check_host_client_jar(mc_version: str) -> Optional[str]:
    """
    EN: Locate host machine standard Minecraft client installation archive.
    JA: ホストマシン上の標準 Minecraft クライアント保存アーカイブを探索する。
    """
    home = os.path.expanduser("~")
    host_jar = os.path.join(home, ".minecraft", "versions", mc_version, f"{mc_version}.jar")
    if os.path.isfile(host_jar) and os.path.getsize(host_jar) > 10 * 1024 * 1024:
        return host_jar
    return None


def _download_mojang_client(mc_version: str, target_jar: str) -> Optional[str]:
    """
    EN: Safely query Mojang version manifest and download client.jar to cache.
    JA: Mojang バージョンマニフェストを安全に照会し client.jar をキャッシュへ取得する。
    """
    req = urllib.request.Request(_MANIFEST_URL, headers={"User-Agent": "SectorTail-ItemAsset/1.0"})
    with urllib.request.urlopen(req, timeout=5.0) as resp:
        manifest = json.loads(resp.read().decode("utf-8"))

    version_entry = next((v for v in manifest.get("versions", []) if v.get("id") == mc_version), None)
    if not version_entry or "url" not in version_entry:
        logger.debug("Version %s not indexed in Mojang manifest", mc_version)
        return None

    v_req = urllib.request.Request(version_entry["url"], headers={"User-Agent": "SectorTail-ItemAsset/1.0"})
    with urllib.request.urlopen(v_req, timeout=5.0) as v_resp:
        v_data = json.loads(v_resp.read().decode("utf-8"))

    client_url = v_data.get("downloads", {}).get("client", {}).get("url")
    if not isinstance(client_url, str) or not client_url.startswith("https://"):
        return None

    tmp_jar = f"{target_jar}.tmp.{os.getpid()}"
    d_req = urllib.request.Request(client_url, headers={"User-Agent": "SectorTail-ItemAsset/1.0"})
    try:
        with urllib.request.urlopen(d_req, timeout=30.0) as d_resp, open(tmp_jar, "wb") as out_f:
            while chunk := d_resp.read(65536):
                out_f.write(chunk)
        os.replace(tmp_jar, target_jar)
    finally:
        if os.path.exists(tmp_jar):
            os.remove(tmp_jar)
    return target_jar


def ensure_vanilla_client_jar(mc_version: str) -> Optional[str]:
    """
    EN: Guarantee availability of vanilla client.jar in local cache or host paths.
    JA: ローカルキャッシュまたはホスト環境パスからバニラ client.jar を確保する。
    """
    clean_ver = mc_version.strip()
    target_dir = os.path.join(_get_cache_dir(), clean_ver)
    target_jar = os.path.join(target_dir, "client.jar")

    # 1) Existing local cache
    if os.path.isfile(target_jar) and os.path.getsize(target_jar) > 5 * 1024 * 1024:
        return target_jar

    # 2) Host Minecraft installation
    host_jar = _check_host_client_jar(clean_ver)
    if host_jar:
        return host_jar

    # 3) Download from official Mojang manifest
    os.makedirs(target_dir, exist_ok=True)
    try:
        return _download_mojang_client(clean_ver, target_jar)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Client jar acquisition skipped for %s: %s", clean_ver, exc)
        return None


def _check_host_asset_lang(mc_version: str, clean_locale: str) -> Optional[str]:
    """
    EN: Locate localization JSON inside host Minecraft launcher assets index and object store.
    JA: ホストマシン上の Minecraft アセットインデックスおよびオブジェクトストアから言語 JSON を探索する。
    """
    home = Path(os.path.expanduser("~"))
    indexes_dir = home / ".minecraft" / "assets" / "indexes"
    objects_dir = home / ".minecraft" / "assets" / "objects"
    if not indexes_dir.is_dir() or not objects_dir.is_dir():
        return None

    parts = mc_version.split(".")
    candidate_names: list[str] = [f"{mc_version}.json"]
    if len(parts) >= 2:
        candidate_names.append(f"{parts[0]}.{parts[1]}.json")

    candidates = [indexes_dir / name for name in candidate_names if (indexes_dir / name).is_file()]
    if not candidates:
        candidates = sorted(
            (p for p in indexes_dir.glob("*.json") if p.is_file()),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )[:3]

    asset_key = f"minecraft/lang/{clean_locale}.json"
    for index_path in candidates:
        try:
            index_data = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        obj_meta = index_data.get("objects", {}).get(asset_key)
        if not isinstance(obj_meta, dict):
            continue
        obj_hash = str(obj_meta.get("hash") or "").strip().lower()
        if not _SHA1_HEX_REGEX.match(obj_hash):
            continue
        obj_file = objects_dir / obj_hash[:2] / obj_hash
        if obj_file.is_file() and obj_file.stat().st_size > 100:
            return str(obj_file)
    return None


def _download_mojang_lang_json(mc_version: str, clean_locale: str, target_path: str) -> Optional[str]:
    """
    EN: Resolve Mojang assetIndex for mc_version and download minecraft/lang/<locale>.json to runtime cache.
    JA: Mojang assetIndex を照会し minecraft/lang/<locale>.json を実行時キャッシュへ取得する。
    """
    req = urllib.request.Request(_MANIFEST_URL, headers={"User-Agent": "SectorTail-ItemAsset/1.0"})
    with urllib.request.urlopen(req, timeout=5.0) as resp:
        manifest = json.loads(resp.read().decode("utf-8"))

    version_entry = next((v for v in manifest.get("versions", []) if v.get("id") == mc_version), None)
    version_url = version_entry.get("url") if isinstance(version_entry, dict) else None
    if not isinstance(version_url, str) or not version_url.startswith("https://"):
        logger.debug("Version %s not indexed in Mojang manifest for lang %s", mc_version, clean_locale)
        return None

    v_req = urllib.request.Request(version_url, headers={"User-Agent": "SectorTail-ItemAsset/1.0"})
    with urllib.request.urlopen(v_req, timeout=5.0) as v_resp:
        v_data = json.loads(v_resp.read().decode("utf-8"))

    asset_index_url = v_data.get("assetIndex", {}).get("url")
    if not isinstance(asset_index_url, str) or not asset_index_url.startswith("https://"):
        return None

    idx_req = urllib.request.Request(asset_index_url, headers={"User-Agent": "SectorTail-ItemAsset/1.0"})
    with urllib.request.urlopen(idx_req, timeout=10.0) as idx_resp:
        index_data = json.loads(idx_resp.read().decode("utf-8"))

    asset_key = f"minecraft/lang/{clean_locale}.json"
    obj_meta = index_data.get("objects", {}).get(asset_key)
    if not isinstance(obj_meta, dict):
        return None
    obj_hash = str(obj_meta.get("hash") or "").strip().lower()
    if not _SHA1_HEX_REGEX.match(obj_hash):
        return None

    lang_url = f"{_ASSET_RESOURCE_BASE_URL}/{obj_hash[:2]}/{obj_hash}"
    tmp_path = f"{target_path}.tmp.{os.getpid()}"
    d_req = urllib.request.Request(lang_url, headers={"User-Agent": "SectorTail-ItemAsset/1.0"})
    try:
        with urllib.request.urlopen(d_req, timeout=15.0) as d_resp:
            raw_bytes = d_resp.read(16 * 1024 * 1024)
        parsed = json.loads(raw_bytes.decode("utf-8"))
        if not isinstance(parsed, dict):
            return None
        with open(tmp_path, "wb") as out_f:
            out_f.write(raw_bytes)
        os.replace(tmp_path, target_path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    return target_path


def ensure_vanilla_lang_json(mc_version: str, locale: str = "ja_jp") -> Optional[str]:
    """
    EN: Guarantee runtime availability of Mojang vanilla localization JSON in local cache or host store.
    JA: 公式バニラ言語 JSON をローカルキャッシュまたはホスト資産から実行時確保する（失敗時は None）。
    """
    clean_ver = (mc_version or "").strip()
    clean_locale = (locale or "").strip().lower().replace("-", "_")
    if not _VERSION_REGEX.match(clean_ver) or not _LOCALE_REGEX.match(clean_locale):
        return None

    target_dir = os.path.join(_get_cache_dir(), clean_ver, "lang")
    target_path = os.path.join(target_dir, f"{clean_locale}.json")

    if os.path.isfile(target_path) and os.path.getsize(target_path) > 100:
        return target_path

    host_lang = _check_host_asset_lang(clean_ver, clean_locale)
    if host_lang:
        try:
            os.makedirs(target_dir, exist_ok=True)
            with open(host_lang, "rb") as src, open(target_path, "wb") as dst:
                dst.write(src.read())
            return target_path
        except OSError:
            return host_lang

    os.makedirs(target_dir, exist_ok=True)
    try:
        return _download_mojang_lang_json(clean_ver, clean_locale, target_path)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Language JSON acquisition skipped for %s (%s): %s", clean_ver, clean_locale, exc)
        return None


def discover_bedrock_assets(server_dir: str | Path) -> List[str]:
    """
    EN: Enumerate Bedrock Dedicated Server resource packs (archives and unpacked folders) and definition archives.
    JA: Bedrock Dedicated Server のリソースパック（アーカイブおよび展開済みフォルダ）と定義ファイル群を列挙する。
    """
    discovered: List[str] = []
    path = Path(server_dir)
    target_subdirs = ["resource_packs", "development_resource_packs", "definitions", "behavior_packs", "packs"]
    for sub in target_subdirs:
        sub_path = path / sub
        if not sub_path.is_dir():
            continue
        try:
            for child in sorted(sub_path.iterdir()):
                if child.is_dir() and any(
                    (child / marker).exists()
                    for marker in ("manifest.json", "pack_manifest.json", "textures", "texts", "pack.mcmeta")
                ):
                    discovered.append(str(child))
            for root, _dirs, files in os.walk(str(sub_path)):
                for f in files:
                    if (
                        f.endswith((".zip", ".mcpack", ".mcaddon"))
                        or f in ("manifest.json", "pack_manifest.json")
                        or (
                            f.endswith((".json", ".lang"))
                            and any(seg in root.lower() for seg in ("lang", "texts", "definitions"))
                        )
                    ):
                        discovered.append(os.path.join(root, f))
        except OSError:
            pass
    return discovered
