"""
EN: Minecraft item asset indexer, multi-language localization engine, and texture resolution service.
JA: Minecraft アイテムアセット目次、多言語ローカライズエンジン、およびテクスチャ解決サービス。
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sqlite3
import threading
import zipfile
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.logging import get_logger

from services.item_assets.model_resolver import ModelResolver, resolve_java_item_alias
from services.item_assets.types import ModelResolutionResult
from services.item_assets.vanilla_lang import get_vanilla_fallback_translation
from services.player_files_service import format_item_display_name, normalize_item_id

logger = get_logger(__name__)

_CACHE_BASE_DIR = os.path.join("data", "cache", "item_assets")
_ARCHIVE_CACHE_MAX = 16
_ARCHIVE_CACHE_LOCK = threading.Lock()
# EN: Cache entries store [read_lock, ZipFile, in_flight_count, pending_close].
# JA: キャッシュエントリは [読み取りロック, ZipFile, 使用中カウンタ, クローズ予約] を保持する。
_ARCHIVE_CACHE: "OrderedDict[Tuple[str, int, int, int], List[Any]]" = OrderedDict()

_ROMAN_NUMERALS = {
    1: "I",
    2: "II",
    3: "III",
    4: "IV",
    5: "V",
    6: "VI",
    7: "VII",
    8: "VIII",
    9: "IX",
    10: "X",
}


class ItemAssetService:
    """
    EN: Central service providing zero-external local asset indexing and multi-language item resolution.
    JA: 外部通信ゼロでローカルアセット目次作成および多言語アイテム名称解決を提供する中核サービス。
    """

    @classmethod
    def get_db_path(cls, server_id: str) -> str:
        """
        EN: Return SQLite database file path for the server asset index, ensuring directory exists.
        JA: サーバーアセット目次用の SQLite DB パスを返却し、親ディレクトリを自動生成する。
        """
        from services.path_safety import UnsafePathError, resolve_within

        clean_sid = str(server_id or "").strip()
        if (
            not clean_sid
            or clean_sid in (".", "..")
            or "/" in clean_sid
            or "\\" in clean_sid
            or ".." in clean_sid
            or "\x00" in clean_sid
        ):
            raise UnsafePathError(f"Unsafe server_id for asset index: {server_id!r}")
        cache_dir = str(resolve_within(_CACHE_BASE_DIR, clean_sid))
        os.makedirs(cache_dir, exist_ok=True)
        return str(resolve_within(cache_dir, "index.db"))

    @classmethod
    def init_db(cls, db_path: str) -> None:
        """
        EN: Initialize SQLite schema for archive metadata, translations, and asset indices.
        JA: アーカイブメタデータ、翻訳辞書、およびアセット目次用の SQLite スキーマを初期化する。
        """
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS archive_meta (
                    path TEXT PRIMARY KEY,
                    mtime REAL,
                    size INTEGER,
                    scanned_at REAL
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS translations (
                    locale TEXT,
                    translation_key TEXT,
                    value TEXT,
                    source_archive TEXT,
                    PRIMARY KEY(locale, translation_key)
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS asset_index (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    namespace TEXT,
                    category TEXT,
                    asset_name TEXT,
                    archive_path TEXT,
                    member_path TEXT
                )
            """)
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_translations_loc_key ON translations(locale, translation_key)"
            )
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_translations_src ON translations(source_archive)")
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_asset_lookup ON asset_index(namespace, category, asset_name)"
            )
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_asset_member ON asset_index(member_path)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_asset_archive ON asset_index(archive_path)")
            conn.commit()

    @classmethod
    def ensure_server_indexed(cls, server_dir: str, server_id: str, force: bool = False) -> Dict[str, int]:
        """
        EN: Scan server archives (mods, plugins, server.jar, resource packs) and update differential index.
        JA: サーバー内アーカイブ（MOD、プラグイン、server.jar、リソースパック等）を走査し差分目次を更新する。
        """
        empty_stats = {"scanned_archives": 0, "total_translations": 0, "total_assets": 0}
        if not os.path.isdir(server_dir):
            return empty_stats

        db_path = cls.get_db_path(server_id)
        cls.init_db(db_path)

        archives_to_scan = cls._discover_server_archives(server_dir, server_id=server_id)
        scanned_count = 0
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            # Prune obsolete or deleted archives
            cursor.execute("SELECT path FROM archive_meta")
            for (old_path,) in cursor.fetchall():
                if old_path not in archives_to_scan or not os.path.exists(old_path):
                    cursor.execute("DELETE FROM archive_meta WHERE path = ?", (old_path,))
                    cursor.execute("DELETE FROM translations WHERE source_archive = ?", (old_path,))
                    cursor.execute("DELETE FROM asset_index WHERE archive_path = ?", (old_path,))
            conn.commit()

            for arch_path in archives_to_scan:
                try:
                    stat = os.stat(arch_path)
                    if not force:
                        cursor.execute("SELECT mtime, size FROM archive_meta WHERE path = ?", (arch_path,))
                        row = cursor.fetchone()
                        if row and abs(row[0] - stat.st_mtime) < 0.01 and row[1] == stat.st_size:
                            # Unchanged archive, skip re-index
                            continue

                    # Scan changed or new archive
                    cls._index_single_archive(conn, arch_path)
                    cursor.execute(
                        "INSERT OR REPLACE INTO archive_meta (path, mtime, size, scanned_at) VALUES (?, ?, ?, strftime('%s', 'now'))",
                        (arch_path, stat.st_mtime, stat.st_size),
                    )
                    scanned_count += 1
                except (OSError, zipfile.BadZipFile) as exc:
                    logger.debug("Skipping unreadable archive %s: %s", arch_path, exc)

            conn.commit()

            cursor.execute("SELECT COUNT(*) FROM translations")
            total_trans = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM asset_index")
            total_assets = cursor.fetchone()[0]

        return {
            "scanned_archives": scanned_count,
            "total_translations": total_trans,
            "total_assets": total_assets,
        }

    @classmethod
    def scan_server_assets(cls, server_dir: str, server_id: str, force: bool = False) -> Dict[str, int]:
        """
        EN: Trigger incremental or forced scan of all Minecraft archives for a server.
        JA: サーバー内の全 Minecraft アーカイブに対する差分または強制スキャンを実行する。
        """
        return cls.ensure_server_indexed(server_dir, server_id, force=force)

    @classmethod
    def _discover_server_archives(cls, server_dir: str, server_id: Optional[str] = None) -> List[str]:
        """
        EN: Enumerate potential Minecraft asset archives in server folder without descending unbounded.
        JA: サーバーフォルダ配下の Minecraft アセットアーカイブ群を境界走査して列挙する。
        """
        discovered: List[str] = []
        target_subdirs = [
            "mods",
            "plugins",
            "versions",
            "cache",
            "libraries",
            "resource_packs",
            "behavior_packs",
            "development_resource_packs",
            "locales",
        ]

        # Root jar files (server.jar, paper-*.jar, etc.)
        try:
            for fname in os.listdir(server_dir):
                if fname.endswith((".jar", ".zip", ".mcpack", ".mcaddon")):
                    discovered.append(os.path.join(server_dir, fname))
        except OSError:
            pass

        # Subdirectories
        for sub in target_subdirs:
            full_sub = os.path.join(server_dir, sub)
            if not os.path.isdir(full_sub):
                continue
            for root, _dirs, files in os.walk(full_sub):
                for f in files:
                    if f.endswith((".jar", ".zip", ".mcpack", ".mcaddon")):
                        discovered.append(os.path.join(root, f))
                    elif f.endswith((".json", ".lang")) and any(
                        k in root.lower() for k in ("locales", "lang", "texts")
                    ):
                        discovered.append(os.path.join(root, f))

        # EN: Discover official vanilla client assets and Bedrock resource packs across all editions
        # JA: 全エディション対応の公式バニラクライアントアセットおよび Bedrock リソースパックを発見
        from services.item_assets.vanilla_downloader import (
            detect_server_version,
            discover_bedrock_assets,
            ensure_vanilla_client_jar,
        )

        mc_ver = detect_server_version(server_dir, server_id=server_id)
        if mc_ver:
            client_jar = ensure_vanilla_client_jar(mc_ver)
            if client_jar and client_jar not in discovered and os.path.isfile(client_jar):
                discovered.append(client_jar)

        for bp in discover_bedrock_assets(server_dir):
            if bp not in discovered:
                discovered.append(bp)

        return discovered

    @classmethod
    def _index_single_archive(cls, conn: sqlite3.Connection, archive_path: str) -> None:
        """
        EN: Parse zip central directory or standalone lang file, extracting translations and asset paths.
        JA: ZIP セントラルディレクトリまたは単体言語ファイルを解析し、翻訳辞書とアセットパスを目次登録する。
        """
        cursor = conn.cursor()
        cursor.execute("DELETE FROM translations WHERE source_archive = ?", (archive_path,))
        cursor.execute("DELETE FROM asset_index WHERE archive_path = ?", (archive_path,))

        # EN: Handle standalone loose translation files (.json / .lang)
        # JA: 単体配置された翻訳ファイル (.json / .lang) を直接処理
        if not zipfile.is_zipfile(archive_path):
            lower_arch = archive_path.replace("\\", "/").lower()
            is_lang_json = archive_path.endswith(".json") and any(
                seg in lower_arch for seg in ("/locales/", "/lang/", "/texts/")
            )
            if archive_path.endswith(".lang") or is_lang_json:
                try:
                    with open(archive_path, "rb") as f:
                        raw_bytes = f.read()
                    locale_code = Path(archive_path).stem.lower().replace("-", "_")
                    if archive_path.endswith(".lang") and not archive_path.endswith(".json"):
                        cls._store_bedrock_lang_bytes(cursor, locale_code, raw_bytes, archive_path)
                    else:
                        cls._store_lang_bytes(cursor, locale_code, raw_bytes, archive_path)
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Failed to parse standalone lang file %s: %s", archive_path, exc)
            return

        with zipfile.ZipFile(archive_path, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue

                member = info.filename
                lower_member = member.lower()

                # 1) Language files
                if "/lang/" in lower_member and (lower_member.endswith(".json") or lower_member.endswith(".lang")):
                    try:
                        raw_bytes = zf.read(member)
                        locale_code = Path(member).stem.lower().replace("-", "_")
                        cls._store_lang_bytes(cursor, locale_code, raw_bytes, archive_path)
                    except Exception as exc:  # noqa: BLE001
                        logger.debug("Failed to parse lang member %s: %s", member, exc)
                    continue

                if lower_member.startswith("texts/") and lower_member.endswith(".lang"):
                    try:
                        raw_bytes = zf.read(member)
                        locale_code = Path(member).stem.lower().replace("-", "_")
                        cls._store_bedrock_lang_bytes(cursor, locale_code, raw_bytes, archive_path)
                    except Exception as exc:  # noqa: BLE001
                        logger.debug("Failed to parse bedrock lang %s: %s", member, exc)
                    continue

                # 2) Textures, Models, Geometries, and Classes
                category = ""
                if lower_member.endswith(".png"):
                    category = "texture"
                elif lower_member.endswith(".geo.json"):
                    category = "geo"
                elif lower_member.endswith(".json") and ("/models/" in lower_member or "/items/" in lower_member):
                    category = "model"
                elif lower_member.endswith(".obj"):
                    category = "obj"
                elif lower_member.endswith(".class"):
                    category = "class"

                if category:
                    ns = "minecraft"
                    parts = member.split("/")
                    if len(parts) >= 2 and parts[0] == "assets":
                        ns = parts[1].lower()
                    asset_name = parts[-1]
                    cursor.execute(
                        "INSERT INTO asset_index (namespace, category, asset_name, archive_path, member_path) VALUES (?, ?, ?, ?, ?)",
                        (ns, category, asset_name, archive_path, member),
                    )

    @classmethod
    def _store_lang_bytes(cls, cursor: sqlite3.Cursor, locale: str, raw: bytes, archive_path: str) -> None:
        """
        EN: Store parsed JSON or legacy .lang translation key-value mappings.
        JA: パースされた JSON または旧形式 .lang の翻訳キーと値のマッピングを保存する。
        """
        text = raw.decode("utf-8", errors="replace").strip()
        if text.startswith("{"):
            try:
                data = json.loads(text)
                if isinstance(data, dict):
                    entries = [
                        (locale, str(k), str(v), archive_path)
                        for k, v in data.items()
                        if isinstance(v, (str, int, float))
                    ]
                    cursor.executemany(
                        "INSERT OR REPLACE INTO translations (locale, translation_key, value, source_archive) VALUES (?, ?, ?, ?)",
                        entries,
                    )
                    return
            except Exception:  # noqa: BLE001
                pass

        # Legacy .lang format (key=value)
        entries_lang: List[tuple[str, str, str, str]] = []
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            entries_lang.append((locale, k.strip(), v.strip(), archive_path))

        if entries_lang:
            cursor.executemany(
                "INSERT OR REPLACE INTO translations (locale, translation_key, value, source_archive) VALUES (?, ?, ?, ?)",
                entries_lang,
            )

    @classmethod
    def _store_bedrock_lang_bytes(cls, cursor: sqlite3.Cursor, locale: str, raw: bytes, archive_path: str) -> None:
        """
        EN: Store Bedrock texts/*.lang format translations supporting tab delimiters.
        JA: タブ区切りに対応した統合版 texts/*.lang 形式の翻訳エントリを保存する。
        """
        text = raw.decode("utf-8", errors="replace").strip()
        entries: List[tuple[str, str, str, str]] = []
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("##"):
                continue
            sep = "=" if "=" in line else ("\t" if "\t" in line else "")
            if not sep:
                continue
            k, v = line.split(sep, 1)
            # Bedrock entries may include trailing comment like '	# comment'
            clean_val = v.split("	#")[0].split("##")[0].strip()
            entries.append((locale, k.strip(), clean_val, archive_path))

        if entries:
            cursor.executemany(
                "INSERT OR REPLACE INTO translations (locale, translation_key, value, source_archive) VALUES (?, ?, ?, ?)",
                entries,
            )

    @classmethod
    def translate_key(
        cls, server_dir: str, server_id: str, key: str, locale: str = "ja_jp", fallback_to_en: bool = True
    ) -> Optional[str]:
        """
        EN: Translate a Minecraft translation key following the multi-stage priority fallback.
        JA: 多段階の優先順位フォールバックに従って Minecraft 翻訳キーの値を解決する。
        """
        cls.ensure_server_indexed(server_dir, server_id)
        db_path = cls.get_db_path(server_id)
        clean_locale = (locale or "ja_jp").lower().replace("-", "_")

        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            # 1) Target locale in SQLite index
            cursor.execute(
                "SELECT value FROM translations WHERE locale = ? AND translation_key = ?",
                (clean_locale, key),
            )
            row = cursor.fetchone()
            if row:
                return row[0]

        # 2) Bundled vanilla fallback dictionary for target locale
        fallback = get_vanilla_fallback_translation(key, clean_locale)
        if fallback:
            return fallback

        # EN: If fallback to English is disabled, stop here so candidate keys are tested in target locale first
        # JA: 英語フォールバックが無効化されている場合はここで終了し、指定言語で全候補キーを優先試行させる
        if not fallback_to_en:
            return None

        # 3) en_us in SQLite index
        if clean_locale != "en_us":
            with sqlite3.connect(db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT value FROM translations WHERE locale = 'en_us' AND translation_key = ?",
                    (key,),
                )
                row = cursor.fetchone()
                if row:
                    return row[0]

            # 4) Bundled vanilla fallback dictionary for en_us
            fallback_en = get_vanilla_fallback_translation(key, "en_us")
            if fallback_en:
                return fallback_en

        return None

    @classmethod
    def clear_archive_cache(cls) -> None:
        """
        EN: Close and clear cached archive file handles cleanly without interrupting active reads.
        JA: 進行中の読み取りを妨げずにキャッシュされたアーカイブハンドルを安全にクローズ・解放する。
        """
        to_close: List[zipfile.ZipFile] = []
        with _ARCHIVE_CACHE_LOCK:
            for entry in _ARCHIVE_CACHE.values():
                entry[3] = True
                if entry[2] == 0:
                    to_close.append(entry[1])
            _ARCHIVE_CACHE.clear()
        for zf in to_close:
            try:
                zf.close()
            except Exception:  # noqa: BLE001
                pass

    @classmethod
    def _read_archive_member(cls, arch_path: str, member_path: str) -> Optional[bytes]:
        """
        EN: Read a member from a JAR/ZIP archive using a bounded LRU handle cache, or read loose files directly.
        JA: 上限付き LRU ハンドルキャッシュを用いて JAR/ZIP 内エントリを読み取る（非アーカイブ時は直接ファイル読取）。
        """
        if not arch_path or not member_path:
            return None
        try:
            st = os.stat(arch_path)
        except OSError:
            return None

        clean_member = member_path.replace("\\", "/").lstrip("/")
        if os.path.isdir(arch_path):
            root_path = Path(arch_path).resolve()
            candidate = (root_path / clean_member).resolve()
            try:
                if candidate.is_relative_to(root_path) and candidate.is_file():
                    return candidate.read_bytes()
            except OSError:
                return None
            return None

        if not zipfile.is_zipfile(arch_path):
            try:
                if os.path.isfile(arch_path) and clean_member in (
                    arch_path.replace("\\", "/"),
                    os.path.basename(arch_path),
                ):
                    return Path(arch_path).read_bytes()
            except OSError:
                return None
            return None

        cache_key = (arch_path, st.st_mtime_ns, st.st_size, st.st_ino)
        entry: Optional[List[Any]] = None
        evicted_to_close: List[zipfile.ZipFile] = []

        with _ARCHIVE_CACHE_LOCK:
            entry = _ARCHIVE_CACHE.get(cache_key)
            if entry is not None:
                _ARCHIVE_CACHE.move_to_end(cache_key)
                entry[2] += 1

        if entry is None:
            try:
                new_zf = zipfile.ZipFile(arch_path, "r")
            except Exception:  # noqa: BLE001
                return None

            duplicate_zf: Optional[zipfile.ZipFile] = None
            with _ARCHIVE_CACHE_LOCK:
                existing = _ARCHIVE_CACHE.get(cache_key)
                if existing is not None:
                    _ARCHIVE_CACHE.move_to_end(cache_key)
                    existing[2] += 1
                    entry = existing
                    duplicate_zf = new_zf
                else:
                    entry = [threading.Lock(), new_zf, 1, False]
                    _ARCHIVE_CACHE[cache_key] = entry
                    while len(_ARCHIVE_CACHE) > _ARCHIVE_CACHE_MAX:
                        _, old_entry = _ARCHIVE_CACHE.popitem(last=False)
                        old_entry[3] = True
                        if old_entry[2] == 0:
                            evicted_to_close.append(old_entry[1])

            if duplicate_zf is not None:
                try:
                    duplicate_zf.close()
                except Exception:  # noqa: BLE001
                    pass
            for old_zf in evicted_to_close:
                try:
                    old_zf.close()
                except Exception:  # noqa: BLE001
                    pass

        assert entry is not None
        try:
            with entry[0]:
                return entry[1].read(clean_member)
        except KeyError:
            return None
        except Exception:  # noqa: BLE001
            return None
        finally:
            close_now = False
            with _ARCHIVE_CACHE_LOCK:
                entry[2] -= 1
                if entry[2] == 0 and entry[3]:
                    close_now = True
            if close_now:
                try:
                    entry[1].close()
                except Exception:  # noqa: BLE001
                    pass

    @classmethod
    def resolve_item_model(cls, server_dir: str, server_id: str, namespace: str, item_id: str) -> ModelResolutionResult:
        """
        EN: Execute 4-stage model and texture resolution for specified item.
        JA: 指定されたアイテムに対して4段階のモデルおよびテクスチャ解決を実行する。
        """
        cls.ensure_server_indexed(server_dir, server_id)
        db_path = cls.get_db_path(server_id)

        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()

            def _read_bytes(arch_path: str, member_path: str) -> Optional[bytes]:
                return cls._read_archive_member(arch_path, member_path)

            def _find_assets(ns: str, cat: str, search_name: Optional[str]) -> List[Dict[str, str]]:
                if search_name:
                    cursor.execute(
                        "SELECT archive_path, member_path FROM asset_index WHERE namespace = ? AND category = ? AND (asset_name = ? OR member_path LIKE ?)",
                        (ns, cat, search_name, f"%{search_name}%"),
                    )
                else:
                    cursor.execute(
                        "SELECT archive_path, member_path FROM asset_index WHERE namespace = ? AND category = ?",
                        (ns, cat),
                    )
                rows = cursor.fetchall()
                return [{"archive_path": r[0], "member_path": r[1]} for r in rows if os.path.exists(r[0])]

            resolver = ModelResolver(_read_bytes, _find_assets)
            return resolver.resolve_item(namespace, item_id)

    @classmethod
    def get_texture_bytes_by_ref(
        cls, server_dir: str, server_id: str, tex_ref: str, default_ns: str = "minecraft"
    ) -> Optional[bytes]:
        """
        EN: Read PNG bytes directly by resource texture reference (e.g. 'minecraft:block/glass') without full model resolution.
        JA: モデル再探索を行わず、テクスチャ参照（例: 'minecraft:block/glass'）から直接 PNG バイナリを取得する。
        """
        if not tex_ref:
            return None
        raw_ref = tex_ref.strip().replace("\\", "/")
        if raw_ref.startswith("#"):
            return None

        cls.ensure_server_indexed(server_dir, server_id)
        db_path = cls.get_db_path(server_id)

        ns = (default_ns or "minecraft").lower()
        rel = raw_ref
        if raw_ref.lower().startswith("assets/"):
            parts = raw_ref.split("/", 3)
            if len(parts) >= 4:
                ns = parts[1].lower()
                rel = parts[3]
        elif ":" in raw_ref:
            ns_part, rel_part = raw_ref.split(":", 1)
            if ns_part:
                ns = ns_part.lower()
            rel = rel_part

        rel_lower = rel.lower().lstrip("/")
        if rel_lower.startswith("textures/"):
            rel_lower = rel_lower[len("textures/") :]
        if rel_lower.endswith(".png"):
            rel_lower = rel_lower[:-4]
        if not rel_lower:
            return None

        basename_png = f"{rel_lower.rsplit('/', 1)[-1]}.png"
        has_subdir = "/" in rel_lower

        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            namespaces_to_try = [ns] if ns == "minecraft" else [ns, "minecraft"]
            for q_ns in namespaces_to_try:
                cursor.execute(
                    "SELECT archive_path, member_path FROM asset_index WHERE namespace = ? AND category = 'texture' AND asset_name = ? ORDER BY id ASC",
                    (q_ns, basename_png),
                )
                rows = cursor.fetchall()
                if not rows:
                    continue

                exact_java = f"assets/{q_ns}/textures/{rel_lower}.png"
                exact_bedrock = f"textures/{rel_lower}.png"
                suffix_tex = f"/textures/{rel_lower}.png"
                suffix_rel = f"/{rel_lower}.png"
                item_suffix = f"/textures/item/{rel_lower}.png"
                block_suffix = f"/textures/block/{rel_lower}.png"

                scored: List[Tuple[int, int, int, str, str]] = []
                for idx, (arch_path, member_path) in enumerate(rows):
                    if not os.path.exists(arch_path):
                        continue
                    lm = member_path.replace("\\", "/").lower()
                    if lm == exact_java:
                        rank = 0
                    elif lm == exact_bedrock:
                        rank = 1
                    elif lm.endswith(suffix_tex) or lm.endswith(suffix_rel):
                        rank = 2
                    elif not has_subdir and (lm.endswith(item_suffix) or lm.endswith(block_suffix)):
                        rank = 3
                    elif not has_subdir or rel_lower.split("/")[0] in lm:
                        rank = 4
                    else:
                        continue
                    # EN: Prefer server/mod/resource-pack overrides over cached vanilla assets on equal rank.
                    # JA: 同順位の候補ではバニラキャッシュよりサーバー/MOD/パック由来アセットを優先する。
                    is_vanilla = 1 if "vanilla_assets" in arch_path.replace("\\", "/") else 0
                    scored.append((rank, is_vanilla, idx, arch_path, member_path))

                scored.sort(key=lambda r: (r[0], r[1], r[2]))
                for _, _, _, arch_path, member_path in scored:
                    data = cls._read_archive_member(arch_path, member_path)
                    if data:
                        return data

        return None

    @classmethod
    def get_item_texture_bytes(cls, server_dir: str, server_id: str, namespace: str, item_id: str) -> Optional[bytes]:
        """
        EN: Read and return raw PNG texture bytes directly from indexed archive.
        JA: 目次化されたアーカイブから生の PNG テクスチャバイナリを直接読み取って返却する。
        """
        res = cls.resolve_item_model(server_dir, server_id, namespace, item_id)
        if not res.primary_texture or not res.primary_texture.archive_path or not res.primary_texture.member_path:
            return None
        return cls._read_archive_member(res.primary_texture.archive_path, res.primary_texture.member_path)

    @classmethod
    def localize_item_summary(
        cls, server_dir: str, server_id: str, item: Dict[str, Any], locale: str = "ja_jp"
    ) -> Dict[str, Any]:
        """
        EN: Resolve multi-language display name and enchantments for single item summary.
        JA: 単一アイテム要約の多言語表示名およびエンチャント名称を解決する。
        """
        item_id = normalize_item_id(str(item.get("item_id") or item.get("id") or "minecraft:air"))
        ns, name = item_id.split(":", 1) if ":" in item_id else ("minecraft", item_id)
        clean_locale = (locale or "ja_jp").lower().replace("-", "_")

        # 1) If custom_name is already a user-given plain name, preserve it
        custom_name = item.get("custom_name")
        if custom_name:
            item["display_name"] = custom_name
        else:
            # 2) Potion composite lookup if sub_type_key exists
            sub_type = item.get("sub_type_key")
            resolved_name: Optional[str] = None

            if sub_type and "potion" in name:
                effect_sub = sub_type.split(":")[-1]
                potion_key = f"item.minecraft.potion.effect.{effect_sub}"
                resolved_potion = cls.translate_key(
                    server_dir, server_id, potion_key, clean_locale, fallback_to_en=False
                )
                if not resolved_potion and clean_locale != "en_us":
                    resolved_potion = cls.translate_key(server_dir, server_id, potion_key, "en_us", fallback_to_en=True)
                if resolved_potion:
                    resolved_name = resolved_potion

            if not resolved_name:
                # 3) Standard item / block translation keys (with Bedrock-to-Java alias fallback)
                candidate_keys = [
                    f"item.{ns}.{name}",
                    f"block.{ns}.{name}",
                    f"item.{name}.name",
                    f"tile.{name}.name",
                    f"item.{ns}.{name}.name",
                ]
                alias_name = resolve_java_item_alias(name) if ns == "minecraft" else None
                if alias_name and alias_name != name:
                    candidate_keys.extend(
                        [
                            f"item.minecraft.{alias_name}",
                            f"block.minecraft.{alias_name}",
                        ]
                    )
                # EN: Try target locale across all candidate keys first without premature English fallback
                # JA: 英語への早期フォールバックを防止し、全候補キーを指定言語で優先解決
                for ck in candidate_keys:
                    val = cls.translate_key(server_dir, server_id, ck, clean_locale, fallback_to_en=False)
                    if val:
                        resolved_name = val
                        break

                # EN: Fallback to en_us across candidate keys only if target locale returned no match
                # JA: 指定言語で解決できなかった場合のみ en_us フォールバックを試行
                if not resolved_name and clean_locale != "en_us":
                    for ck in candidate_keys:
                        val = cls.translate_key(server_dir, server_id, ck, "en_us", fallback_to_en=True)
                        if val:
                            resolved_name = val
                            break

            # 4) Fallback to formatted title
            item["display_name"] = resolved_name if resolved_name else format_item_display_name(item_id)

        # Localize enchantments
        enchantments = item.get("enchantments", [])
        if isinstance(enchantments, list):
            for ench in enchantments:
                if not isinstance(ench, dict):
                    continue
                eid = ench.get("id", "")
                ens, ename = eid.split(":", 1) if ":" in eid else ("minecraft", eid)
                lvl = int(ench.get("level", 1))
                lvl_str = _ROMAN_NUMERALS.get(lvl, str(lvl))

                ench_key = f"enchantment.{ens}.{ename}"
                t_ench = cls.translate_key(server_dir, server_id, ench_key, clean_locale, fallback_to_en=False)
                if not t_ench and clean_locale != "en_us":
                    t_ench = cls.translate_key(server_dir, server_id, ench_key, "en_us", fallback_to_en=True)
                base_ench_name = t_ench if t_ench else format_item_display_name(eid)
                ench["display_name"] = f"{base_ench_name} {lvl_str}"

        # Compute deterministic render hash
        tint = item.get("tint_color")
        sub_type = item.get("sub_type_key")
        raw_hash_src = f"v2|{ns}:{name}:{tint or ''}:{sub_type or ''}"
        render_hash = hashlib.sha256(raw_hash_src.encode("utf-8")).hexdigest()[:16]
        item["render_hash"] = render_hash

        # Rich synthesized icon endpoint URL
        item["icon_url"] = f"/api/servers/{server_id}/players/item-icon/{ns}/{name}?hash={render_hash}"

        # EN: Report whether synthesized icon PNG already exists on disk and enqueue background synthesis only when missing.
        # JA: 合成済みアイコン PNG がディスクキャッシュに存在するかを設定し、未キャッシュ時のみバックグラウンド描画を登録する。
        from services.item_icon_queue import ItemIconQueue

        is_cached = ItemIconQueue.is_cached(server_id, render_hash)
        item["icon_cached"] = is_cached
        if not is_cached:
            ItemIconQueue.enqueue(server_dir, server_id, ns, name, render_hash, tint)
        return item

    @classmethod
    def get_item_render_spec(cls, server_dir: str, server_id: str, namespace: str, item_id: str) -> Dict[str, Any]:
        """
        EN: Assemble high-precision 3D model specification with embedded Base64 textures for client WebGL.
        JA: クライアント WebGL 向けに Base64 テクスチャを埋め込んだ高精度 3D モデル定義を構築する。
        """
        model_res = cls.resolve_item_model(server_dir, server_id, namespace, item_id)
        encoded_textures: Dict[str, str] = {}

        for tex_key, tex_ref in model_res.textures.items():
            resolved_ref = tex_ref
            seen_vars = set()
            while isinstance(resolved_ref, str) and resolved_ref.startswith("#"):
                var_name = resolved_ref[1:]
                if var_name in seen_vars or var_name not in model_res.textures:
                    break
                seen_vars.add(var_name)
                resolved_ref = model_res.textures[var_name]
            if not resolved_ref or str(resolved_ref).startswith("#"):
                continue
            raw = cls.get_texture_bytes_by_ref(server_dir, server_id, str(resolved_ref), default_ns=namespace)
            if raw:
                encoded_textures[tex_key] = f"data:image/png;base64,{base64.b64encode(raw).decode('ascii')}"

        if not encoded_textures and model_res.primary_texture:
            raw_pt: Optional[bytes] = None
            if model_res.primary_texture.archive_path and model_res.primary_texture.member_path:
                raw_pt = cls._read_archive_member(
                    model_res.primary_texture.archive_path, model_res.primary_texture.member_path
                )
            if not raw_pt and model_res.primary_texture.texture_path:
                raw_pt = cls.get_texture_bytes_by_ref(
                    server_dir,
                    server_id,
                    f"{model_res.primary_texture.namespace}:{model_res.primary_texture.texture_path}",
                    default_ns=namespace,
                )
            if raw_pt:
                encoded_textures["primary"] = f"data:image/png;base64,{base64.b64encode(raw_pt).decode('ascii')}"

        return {
            "namespace": namespace,
            "item_name": item_id,
            "model_type": model_res.model_type,
            "resolution_stage": model_res.resolution_stage,
            "elements": [elem.to_dict() for elem in model_res.elements],
            "display": model_res.display,
            "textures": encoded_textures,
            "layer_tints": model_res.layer_tints,
        }

    @classmethod
    def localize_player_detail(
        cls, detail: Dict[str, Any], server_dir: str, server_id: str, locale: str = "ja_jp"
    ) -> Dict[str, Any]:
        """
        EN: Recursively localize all inventory slots, armor, offhand, and ender chest items in player detail.
        JA: プレイヤー詳細内のインベントリ、防具、オフハンド、エンダーチェストの全アイテムを多言語展開する。
        """
        inv = detail.get("inventory", {})
        if isinstance(inv, dict):
            for key in ("hotbar", "main", "extended_slots"):
                slot_list = inv.get(key, [])
                if isinstance(slot_list, list):
                    for it in slot_list:
                        if isinstance(it, dict):
                            cls.localize_item_summary(server_dir, server_id, it, locale)

            armor = inv.get("armor", {})
            if isinstance(armor, dict):
                for arm_it in armor.values():
                    if isinstance(arm_it, dict):
                        cls.localize_item_summary(server_dir, server_id, arm_it, locale)

            offhand = inv.get("offhand")
            if isinstance(offhand, dict):
                cls.localize_item_summary(server_dir, server_id, offhand, locale)

        ender = detail.get("ender_chest", [])
        if isinstance(ender, list):
            for it in ender:
                if isinstance(it, dict):
                    cls.localize_item_summary(server_dir, server_id, it, locale)

        return detail
