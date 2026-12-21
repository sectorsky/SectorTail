# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: System update archive management service creating snapshots, verifying hashes, and applying updates.
JA: スナップショット退避、ハッシュ検証、および更新適用を行うシステム更新アーカイブ管理サービス。
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from core.config import AppInfoConfig, settings
from core.logging import get_logger

logger = get_logger(__name__)

# ── A. プログラムファイル・ホワイトリスト定義 ───────────────────────────

APP_CODE_DIRS: tuple[str, ...] = (
    "backend",
    "frontend/src",
    "frontend/public",
    "frontend/scripts",
    "data/lang",
    "data/license",
    "scripts",
    "deploy",
    "docs",
)

APP_CODE_FILES: tuple[str, ...] = (
    # Frontend 設定ファイル (tsconfig.tsbuildinfo は除外)
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/next.config.js",
    "frontend/tsconfig.json",
    "frontend/postcss.config.js",
    "frontend/eslint.config.mjs",
    "frontend/next-env.d.ts",
    # Data 定数・デフォルト設定 (data/ 全体は絶対に対象外)
    "data/app-info.json",
    "data/support.json",
    "data/contributors.json",
    "data/config/executable_allowlist.default.json",
    # ルート直下のスクリプト・設定・ドキュメント・コンテナ定義
    "pyproject.toml",
    "README.md",
    "README.ja.md",
    "LICENSE",
    "NOTICE",
    "CONTRIBUTING.md",
    "CONTRIBUTING.ja.md",
    "SECURITY.md",
    "SECURITY.ja.md",
    "CODE_OF_CONDUCT.md",
    "CODE_OF_CONDUCT.ja.md",
    "CHANGELOG.md",
    "CHANGELOG.ja.md",
    ".env.example",
    "Dockerfile",
    "docker-compose.yml",
    ".dockerignore",
    ".gitattributes",
    "setup-ubuntu.sh",
    "install-ubuntu-service.sh",
    "setup-termux.sh",
    "setup-windows.ps1",
    "start-ubuntu-dev.sh",
    "start-ubuntu-dev-concurrently.sh",
    "start-ubuntu-prod.sh",
    "start-termux.sh",
    "start-termux-dev.sh",
    "start-termux-prod.sh",
    "start-windows-dev.bat",
    "start-windows-prod.bat",
    "rollback.sh",
    "rollback.bat",
    "recover-admin.sh",
    "recover-admin.bat",
)

APP_CODE_TARGETS: tuple[str, ...] = APP_CODE_DIRS + APP_CODE_FILES

# EN: Universal VCS, build, cache, and virtualenv directory names excluded at any depth.
#     Runtime data dirs (servers, backups, java_runtimes, logs, env) are anchored to root/backend/ only
#     so nested frontend source folders such as frontend/src/app/servers/ and logs/ are never pruned.
# JA: 全階層で除外する VCS・ビルド・キャッシュ・仮想環境ディレクトリ名。
#     実行時ディレクトリ (servers, backups, java_runtimes, logs, env) はルートおよび backend/ 直下限定で除外し、
#     frontend/src/app/servers/ や logs/ 等のソースディレクトリが誤除外されないようにする。
EXCLUDED_DIR_NAMES: frozenset[str] = frozenset(
    {
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".venv",
        "venv",
        "node_modules",
        ".next",
        ".git",
    }
)

EXCLUDED_BACKEND_TOP_DIRS: frozenset[str] = frozenset(
    {
        "data",
        "servers",
        "backups",
        "java_runtimes",
        "logs",
        ".venv",
        "venv",
        "env",
    }
)

EXCLUDED_FILE_PATTERNS: tuple[str, ...] = (
    "*.pyc",
    "*.pyo",
    "*.pyd",
    "*.db",
    "*.db-wal",
    "*.db-shm",
    "*.sqlite",
    "*.sqlite3",
    "*.sqlite-wal",
    "*.sqlite-shm",
    "tsconfig.tsbuildinfo",
    "*.pid",
    "*.log",
)

# ── B. クリーン同期対象ディレクトリ ─────────────────────────────────────

CLEAN_SYNC_DIRS: tuple[str, ...] = (
    "frontend/src",
    "frontend/public",
    "frontend/scripts",
    "backend/core",
    "backend/routers",
    "backend/services",
    "data/lang",
    "data/license",
    "deploy",
)

CLEAN_SYNC_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".pyc",
        ".ts",
        ".tsx",
        ".js",
        ".mjs",
        ".cjs",
        ".json",
        ".css",
        ".svg",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".md",
        ".txt",
        ".html",
        ".service",
    }
)

# EN: Core Next.js App Router entry pages required in every valid update package and pre-build tree.
# JA: すべての有効な更新パッケージおよびビルド前ツリーに必須となる主要 Next.js ページファイル群。
REQUIRED_FRONTEND_ROUTE_FILES: tuple[str, ...] = (
    "frontend/src/app/page.tsx",
    "frontend/src/app/dashboard/page.tsx",
    "frontend/src/app/servers/page.tsx",
    "frontend/src/app/admin/logs/page.tsx",
    "frontend/src/app/admin/update/page.tsx",
)

# EN: Built route paths expected inside frontend/.next/app-path-routes-manifest.json after next build.
# JA: next build 後に frontend/.next/app-path-routes-manifest.json に含まれるべき必須ルート一覧。
REQUIRED_BUILT_APP_ROUTES: tuple[str, ...] = (
    "/",
    "/dashboard",
    "/servers",
    "/admin/logs",
    "/admin/update",
)

# 更新アーカイブの正当性判定に必須のコアファイル
REQUIRED_ARCHIVE_FILES: tuple[str, ...] = (
    "backend/main.py",
    "frontend/package.json",
    "data/app-info.json",
    "LICENSE",
    "NOTICE",
    "README.md",
    "data/license/node-licenses.json",
    "data/license/python-licenses.json",
) + REQUIRED_FRONTEND_ROUTE_FILES

# EN: Built-in language packs updated with releases; all other data/lang/*.json packs are custom user assets.
# JA: リリースと共に更新される標準言語パック一覧（これ以外の data/lang/*.json はユーザーカスタム資産として保護）。
BUILTIN_LANG_FILES: frozenset[str] = frozenset(
    {
        "data/lang/en_US.json",
        "data/lang/ja_JP.json",
    }
)

# EN: Paths and prefixes excluded from production release archives and clean sync targets.
# JA: 本番リリースアーカイブおよびクリーン同期対象から除外する開発・ガイドライン・生成物パス群。
RELEASE_EXCLUDED_REL_PREFIXES: tuple[str, ...] = (
    "backend/tests/",
    "frontend/src/__tests__/",
    "frontend/e2e/",
    "docs/release/",
    "docs/assets/screenshots/",
)

RELEASE_EXCLUDED_REL_PATHS: frozenset[str] = frozenset(
    {
        "AGENTS.md",
        "AGENTS.ja.md",
        "DESIGN.md",
        "DESIGN.ja.md",
        "frontend/public/sw.js",
        "frontend/public/sw.js.map",
    }
)

# 絶対保護対象プレフィックス (クリーン同期・上書き対象から除外する安全弁)
PROTECTED_REL_PATHS: frozenset[str] = frozenset(
    {
        ".env",
        ".env.local",
        ".env.production",
        "data/config/executable_allowlist.json",
        "data/initial_admin_password.txt",
        "data/admin_recovery_password.txt",
        "data/RESET_ADMIN_REQUEST",
        "data/sftp_host_key",
        "frontend/tsconfig.tsbuildinfo",
    }
)

PROTECTED_REL_PREFIXES: tuple[str, ...] = (
    "data/java/",
    "data/tunnels/",
    "java_runtimes/",
    "data/update_backups/",
    "data/update_staging/",
    "servers/",
    "backups/",
    ".venv/",
    "venv/",
    "env/",
    "backend/.venv/",
    "backend/venv/",
    "backend/env/",
    "frontend/node_modules/",
    "frontend/.next/",
    "logs/",
)

MAX_UNCOMPRESSED_ARCHIVE_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB (ZIP爆弾防御)
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")


class UpdateValidationError(ValueError):
    """
    EN: Exception indicating validation failure of update archive package structure or parameters.
    JA: 更新アーカイブパッケージの構造または入力パラメータの検証失敗を表す例外。
    """


def is_custom_lang_file(rel_posix: str) -> bool:
    """
    EN: Return True when the relative path is a user-installed custom language JSON file under data/lang/.
    JA: 相対パスが data/lang/ 配下のユーザー追加カスタム言語 JSON ファイルである場合 True を返す。
    """
    cleaned = rel_posix.strip("/")
    return cleaned.startswith("data/lang/") and cleaned.endswith(".json") and cleaned not in BUILTIN_LANG_FILES


def is_generated_sw_artifact(rel_posix: str) -> bool:
    """
    EN: Return True when the relative path is a build-generated Service Worker script or sourcemap.
    JA: 相対パスがフロントエンドビルドで自動生成された Service Worker スクリプト／ソースマップである場合 True を返す。
    """
    cleaned = rel_posix.strip("/")
    if not cleaned.startswith("frontend/public/"):
        return False
    basename = cleaned.rsplit("/", 1)[-1]
    return fnmatch.fnmatch(basename, "sw*.js*") or fnmatch.fnmatch(basename, "swe-worker-*.js*")


def is_release_excluded_rel_path(rel_posix: str) -> bool:
    """
    EN: Return True when a relative POSIX path belongs to dev-only assets excluded from release packages.
    JA: 相対パスがリリース配布物から除外すべき開発専用・自動生成アセットである場合 True を返す。
    """
    cleaned = rel_posix.strip("/")
    if not cleaned:
        return False
    if cleaned in RELEASE_EXCLUDED_REL_PATHS:
        return True
    for prefix in RELEASE_EXCLUDED_REL_PREFIXES:
        if cleaned == prefix.rstrip("/") or cleaned.startswith(prefix):
            return True
    basename = cleaned.rsplit("/", 1)[-1]
    if fnmatch.fnmatch(basename, "AGENTS*.md") or fnmatch.fnmatch(basename, "DESIGN*.md"):
        return True
    return is_generated_sw_artifact(cleaned)


def is_protected_rel_path(rel_posix: str) -> bool:
    """
    EN: Check whether relative POSIX path matches user data paths strictly protected from modification.
    JA: 指定された相対パスがユーザーデータやカスタム言語ファイル等の絶対保護対象パスに合致するか判定する。
    """
    cleaned = rel_posix.strip("/")
    if cleaned in PROTECTED_REL_PATHS:
        return True
    if is_custom_lang_file(cleaned) or is_generated_sw_artifact(cleaned):
        return True
    for prefix in PROTECTED_REL_PREFIXES:
        if cleaned == prefix.rstrip("/") or cleaned.startswith(prefix):
            return True
    basename = cleaned.rsplit("/", 1)[-1]
    if any(
        fnmatch.fnmatch(basename, pat)
        for pat in (
            "*.db",
            "*.db-wal",
            "*.db-shm",
            "*.sqlite",
            "*.sqlite-wal",
            "*.sqlite-shm",
            "*.sqlite3",
            "*.sqlite3-wal",
            "*.sqlite3-shm",
        )
    ):
        return True
    return False


def _is_excluded_file(filename: str) -> bool:
    return any(fnmatch.fnmatch(filename, pat) for pat in EXCLUDED_FILE_PATTERNS)


def iter_whitelisted_files(base_root: Path, *, include_dev_files: bool = False) -> Iterator[tuple[str, Path]]:
    """
    EN: Enumerate whitelisted update files under root directory as (relative_posix_path, absolute_path).
    JA: 指定ルート配下のホワイトリスト対象ファイルを (相対POSIXパス, 絶対パス) タプルで列挙する。
    """
    seen: set[str] = set()

    # 1. 単一ファイルの走査
    for rel_file in APP_CODE_FILES:
        if is_protected_rel_path(rel_file):
            continue
        if not include_dev_files and is_release_excluded_rel_path(rel_file):
            continue
        abs_file = base_root / rel_file
        if abs_file.is_file() and not abs_file.is_symlink():
            if not _is_excluded_file(abs_file.name):
                seen.add(rel_file)
                yield rel_file, abs_file

    # 2. ホワイトリスト対象ディレクトリの走査
    for rel_dir in APP_CODE_DIRS:
        if not include_dev_files and is_release_excluded_rel_path(rel_dir):
            continue
        abs_dir = base_root / rel_dir
        if not abs_dir.is_dir() or abs_dir.is_symlink():
            continue

        for current_root, dirnames, filenames in os.walk(abs_dir, topdown=True, followlinks=False):
            curr_path = Path(current_root)
            rel_curr = curr_path.relative_to(base_root).as_posix()

            # サブディレクトリのインプレース枝刈り (除外対象へ一切潜らない)
            filtered_dirs: list[str] = []
            for d in sorted(dirnames):
                if d in EXCLUDED_DIR_NAMES:
                    continue
                if rel_curr == "backend" and d in EXCLUDED_BACKEND_TOP_DIRS:
                    continue
                child_abs = curr_path / d
                if child_abs.is_symlink():
                    continue
                child_rel = f"{rel_curr}/{d}"
                if is_protected_rel_path(child_rel):
                    continue
                if not include_dev_files and is_release_excluded_rel_path(child_rel):
                    continue
                filtered_dirs.append(d)
            dirnames[:] = filtered_dirs

            for fname in sorted(filenames):
                if _is_excluded_file(fname):
                    continue
                file_abs = curr_path / fname
                if file_abs.is_symlink() or not file_abs.is_file():
                    continue
                rel_posix = f"{rel_curr}/{fname}"
                if is_protected_rel_path(rel_posix) or rel_posix in seen:
                    continue
                if not include_dev_files and is_release_excluded_rel_path(rel_posix):
                    continue
                seen.add(rel_posix)
                yield rel_posix, file_abs


def iter_release_archive_files(project_root: Path) -> Iterator[tuple[str, Path]]:
    """
    EN: Enumerate production-safe release archive files from project_root using the shared allowlist.
    JA: 共通ホワイトリスト定義に従ってリリースアーカイブに含める安全なプログラム・ライセンスファイル群を列挙する。
    """
    yield from iter_whitelisted_files(project_root, include_dev_files=False)


def build_release_archive(project_root: Path, output_zip: Path, version: str) -> tuple[int, str]:
    """
    EN: Build a redistributable SectorTail release ZIP archive and return (file_count, sha256_hex).
    JA: 配布可能な SectorTail リリース ZIP アーカイブを生成し、(収録ファイル数, SHA-256 ダイジェスト) を返す。
    """
    clean_version = (version or "").strip().lstrip("vV")
    if not clean_version:
        raise UpdateValidationError("Release archive version must not be empty.")
    top_prefix = f"SectorTail-v{clean_version}"

    entries = sorted(iter_release_archive_files(project_root), key=lambda item: item[0])
    present_rels = {rel for rel, _ in entries}
    missing_req = [req for req in REQUIRED_ARCHIVE_FILES if req not in present_rels]
    if missing_req:
        raise UpdateValidationError(
            f"Cannot build release archive; missing required files: {', '.join(missing_req)}"
        )

    output_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel_posix, abs_path in entries:
            zf.write(abs_path, arcname=f"{top_prefix}/{rel_posix}")

    digest = compute_file_sha256(output_zip)
    if not digest:
        raise UpdateValidationError("Failed to compute SHA-256 digest of generated release archive.")
    return len(entries), digest


def compute_file_sha256(path: Path) -> Optional[str]:
    """
    EN: Compute SHA-256 hash digest of file, returning None if file does not exist.
    JA: ファイルの SHA-256 ハッシュダイジェストを計算し、存在しない場合は None を返す。
    """
    if not path.is_file():
        return None
    hasher = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def compute_manifest_text_sha256(path: Path) -> Optional[str]:
    """
    EN: Compute SHA-256 hash of a text dependency manifest after normalizing CRLF/CR line endings to LF.
    JA: CRLF/CR 改行を LF へ正規化した上で依存関係テキストマニフェストの SHA-256 ハッシュを計算する。
    """
    if not path.is_file():
        return None
    normalized = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(normalized).hexdigest()


_NODE_PKG_DEP_KEYS: tuple[str, ...] = (
    "dependencies",
    "devDependencies",
    "optionalDependencies",
    "peerDependencies",
    "peerDependenciesMeta",
    "overrides",
    "engines",
    "bundleDependencies",
    "bundledDependencies",
    "workspaces",
)


def compute_node_manifest_deps_sha256(path: Path) -> Optional[str]:
    """
    EN: Hash dependency-affecting sections of package.json / package-lock.json, ignoring app version bumps.
    JA: package.json / package-lock.json からアプリ自身の version 変更を除外した依存定義のみの SHA-256 を算出する。
    """
    if not path.is_file():
        return None
    try:
        parsed = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError):
        return compute_manifest_text_sha256(path)
    if not isinstance(parsed, dict):
        return compute_manifest_text_sha256(path)

    if path.name == "package.json":
        canonical: dict[str, Any] = {key: parsed[key] for key in _NODE_PKG_DEP_KEYS if key in parsed}
    elif path.name == "package-lock.json" or "packages" in parsed or "lockfileVersion" in parsed:
        canonical = dict(parsed)
        canonical.pop("version", None)
        packages = canonical.get("packages")
        if isinstance(packages, dict) and isinstance(packages.get(""), dict):
            pkgs_copy = dict(packages)
            root_pkg = dict(pkgs_copy[""])
            root_pkg.pop("version", None)
            pkgs_copy[""] = root_pkg
            canonical["packages"] = pkgs_copy
    else:
        return compute_manifest_text_sha256(path)

    serialized = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _normalize_zip_entry_name(raw_name: str) -> str:
    """
    EN: Validate and normalize ZIP archive entry name into safe relative POSIX path.
    JA: ZIP アーカイブエントリ名を検証し、安全な相対 POSIX パスへ正規化する。
    """
    if "\x00" in raw_name:
        raise UpdateValidationError("Invalid null byte in archive entry name.")
    normalized = raw_name.replace("\\", "/")
    if normalized.startswith("/") or _WINDOWS_DRIVE_RE.match(normalized):
        raise UpdateValidationError(f"Unsafe absolute path in archive: {raw_name}")
    parts = [p for p in normalized.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise UpdateValidationError(f"Path traversal ('..') detected in archive: {raw_name}")
    return "/".join(parts)


def _is_zip_symlink(info: zipfile.ZipInfo) -> bool:
    mode = (info.external_attr >> 16) & 0o170000
    return mode == stat.S_IFLNK


def _is_ignorable_archive_noise(norm_path: str) -> bool:
    return norm_path.startswith("__MACOSX/") or norm_path.endswith("/.DS_Store") or norm_path == ".DS_Store"


def inspect_archive_file(zip_path: Path) -> dict[str, Any]:
    """ZIP ファイルの破損・Zip Slip・構造・`data/app-info.json` を検証しメタ情報を返す。"""
    if not zip_path.is_file():
        raise UpdateValidationError("Archive file does not exist.")
    if not zipfile.is_zipfile(zip_path):
        raise UpdateValidationError("Uploaded file is not a valid ZIP archive.")

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            infolist = zf.infolist()
            if not infolist:
                raise UpdateValidationError("ZIP archive is empty.")

            total_uncompressed = 0
            file_entries: dict[str, zipfile.ZipInfo] = {}

            for info in infolist:
                norm = _normalize_zip_entry_name(info.filename)
                if not norm:
                    continue
                if _is_zip_symlink(info):
                    raise UpdateValidationError(f"Symbolic links are not permitted in update archive: {norm}")
                total_uncompressed += max(0, info.file_size)
                if total_uncompressed > MAX_UNCOMPRESSED_ARCHIVE_BYTES:
                    raise UpdateValidationError("Uncompressed archive size exceeds safety limit.")
                if not info.is_dir() and not _is_ignorable_archive_noise(norm):
                    file_entries[norm] = info

            bad_file = zf.testzip()
            if bad_file is not None:
                raise UpdateValidationError(f"Corrupted entry detected in ZIP archive: {bad_file}")

            if not file_entries:
                raise UpdateValidationError("ZIP archive contains no valid files.")

            # ルート直下または単一トップレベルフォルダのアンラップ判定
            root_prefix = ""
            if all(req in file_entries for req in REQUIRED_ARCHIVE_FILES):
                root_prefix = ""
            else:
                top_dirs = {p.split("/", 1)[0] for p in file_entries if "/" in p}
                root_level_files = [p for p in file_entries if "/" not in p]
                if len(top_dirs) == 1 and not root_level_files:
                    candidate = next(iter(top_dirs)) + "/"
                    if all((candidate + req) in file_entries for req in REQUIRED_ARCHIVE_FILES):
                        root_prefix = candidate
                    else:
                        raise UpdateValidationError(
                            "Archive is not a valid SectorTail update package (missing required files)."
                        )
                else:
                    raise UpdateValidationError(
                        "Archive is not a valid SectorTail update package (missing required files)."
                    )

            app_info_entry = file_entries[f"{root_prefix}data/app-info.json"]
            raw_app_info = zf.read(app_info_entry).decode("utf-8-sig")
            try:
                parsed_app_info = json.loads(raw_app_info)
            except json.JSONDecodeError as exc:
                raise UpdateValidationError(f"Invalid JSON in data/app-info.json: {exc.msg}") from exc

            try:
                validated_info = AppInfoConfig.model_validate(parsed_app_info)
                target_version = validated_info.version.strip()
                app_name = validated_info.name.strip()
            except Exception:  # noqa: BLE001
                if not isinstance(parsed_app_info, dict):
                    raise UpdateValidationError("Invalid data/app-info.json structure.") from None
                target_version = str(parsed_app_info.get("version") or "").strip()
                app_name = str(parsed_app_info.get("name") or "").strip()
                if not target_version or not app_name:
                    raise UpdateValidationError("Missing version or name in data/app-info.json.") from None

            return {
                "target_version": target_version,
                "app_name": app_name,
                "root_prefix": root_prefix,
                "entries_count": len(file_entries),
                "uncompressed_bytes": total_uncompressed,
            }
    except zipfile.BadZipFile as exc:
        raise UpdateValidationError(f"Invalid or corrupted ZIP archive: {exc}") from exc


def safe_extract_archive(zip_path: Path, extract_dir: Path) -> Path:
    """
    EN: Extract verified ZIP update archive safely into destination directory with path protection.
    JA: パストラバーサル保護を施して検証済み ZIP 更新アーカイブを展開先ディレクトリへ安全展開する。
    """
    meta = inspect_archive_file(zip_path)
    root_prefix: str = meta["root_prefix"]

    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    extract_dir.mkdir(parents=True, exist_ok=True)
    extract_root_resolved = extract_dir.resolve()

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            norm = _normalize_zip_entry_name(info.filename)
            if not norm or _is_ignorable_archive_noise(norm) or info.is_dir():
                continue
            if _is_zip_symlink(info):
                raise UpdateValidationError(f"Symbolic link rejected during extraction: {norm}")

            if root_prefix:
                if not norm.startswith(root_prefix):
                    continue
                rel_norm = norm[len(root_prefix) :]
                if not rel_norm:
                    continue
            else:
                rel_norm = norm

            dest_path = (extract_dir / rel_norm).resolve()
            if not dest_path.is_relative_to(extract_root_resolved):
                raise UpdateValidationError(f"Path escaped extraction root: {rel_norm}")

            dest_path.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src_f, dest_path.open("wb") as dst_f:
                shutil.copyfileobj(src_f, dst_f, length=65536)

    for req in REQUIRED_ARCHIVE_FILES:
        if not (extract_dir / req).is_file():
            raise UpdateValidationError(f"Required file missing after extraction: {req}")

    return extract_dir


def _ensure_executable_if_script(path: Path) -> None:
    """
    EN: Grant executable POSIX permissions (0o755) to shell scripts on POSIX platforms.
    JA: POSIX 環境においてシェルスクリプトファイルへ実行権限 (0o755) を付与する。
    """
    if os.name != "nt" and path.suffix == ".sh" and path.is_file():
        try:
            current_mode = path.stat().st_mode
            path.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        except OSError:
            pass


def apply_clean_sync(source_root: Path, project_root: Path) -> dict[str, int]:
    """
    EN: Cleanly synchronize whitelisted files from update source tree into project root.
    JA: 更新ソースツリーのホワイトリスト対象ファイルをプロジェクトルートへクリーン同期適用する。
    """
    incoming_files = dict(iter_whitelisted_files(source_root))
    incoming_rel_set = set(incoming_files.keys())

    removed_count = 0
    copied_count = 0
    project_root_resolved = project_root.resolve()

    # 1. CLEAN_SYNC_DIRS の不要旧ファイル削除
    for sync_dir in CLEAN_SYNC_DIRS:
        target_dir = project_root / sync_dir
        if not target_dir.is_dir() or target_dir.is_symlink():
            continue

        for curr_root, dirnames, filenames in os.walk(target_dir, topdown=False, followlinks=False):
            curr_path = Path(curr_root)
            rel_curr = curr_path.relative_to(project_root).as_posix()
            if is_protected_rel_path(rel_curr):
                continue

            # __pycache__ 内の古いバイトコードも掃除して旧コード参照を防ぐ
            if curr_path.name == "__pycache__":
                shutil.rmtree(curr_path, ignore_errors=True)
                continue

            for fname in filenames:
                file_abs = curr_path / fname
                rel_posix = f"{rel_curr}/{fname}"
                if is_protected_rel_path(rel_posix):
                    continue
                if rel_posix not in incoming_rel_set and file_abs.suffix.lower() in CLEAN_SYNC_EXTENSIONS:
                    try:
                        file_abs.unlink()
                        removed_count += 1
                    except OSError as exc:
                        logger.warning("Failed to remove obsolete file %s: %s", rel_posix, exc)

            # 空になったサブディレクトリを掃除 (トップの sync_dir 自体は残す)
            for d in dirnames:
                sub_dir = curr_path / d
                if sub_dir.is_dir() and not sub_dir.is_symlink():
                    try:
                        if not any(sub_dir.iterdir()):
                            sub_dir.rmdir()
                    except OSError:
                        pass

    # 2. 新ファイルの配置
    for rel_posix, src_abs in incoming_files.items():
        if is_protected_rel_path(rel_posix):
            continue
        dst_abs = (project_root / rel_posix).resolve()
        if not dst_abs.is_relative_to(project_root_resolved):
            raise UpdateValidationError(f"Refusing to write outside project root: {rel_posix}")
        dst_abs.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_abs, dst_abs)
        _ensure_executable_if_script(dst_abs)
        copied_count += 1

    return {"copied": copied_count, "removed": removed_count}


# ── SQLite バックアップ / 復元 & スナップショット世代管理 ───────────────


def resolve_sqlite_db_path(project_root: Path, database_url: Optional[str] = None) -> Optional[Path]:
    """
    EN: Resolve physical filesystem path to SQLite database from DATABASE_URL configuration.
    JA: DATABASE_URL 設定から管理用 SQLite データベースファイルの実ファイルパスを解決する。
    """
    url = (database_url or settings.DATABASE_URL or "").strip()
    prefixes = ("sqlite+aiosqlite:///", "sqlite+pysqlite:///", "sqlite:///")
    raw_path_str: Optional[str] = None
    for p in prefixes:
        if url.startswith(p):
            raw_path_str = url[len(p) :]
            break
    if not raw_path_str or raw_path_str == ":memory:" or raw_path_str.startswith("file::memory:"):
        return None

    # クエリパラメータ除去
    raw_path_str = raw_path_str.split("?", 1)[0]
    candidate = Path(raw_path_str)
    if candidate.is_absolute():
        return candidate.resolve()
    return (project_root / candidate).resolve()


def backup_sqlite_database(src_db_path: Path, dst_backup_path: Path) -> bool:
    """
    EN: Create online snapshot of SQLite database using sqlite3 online backup API under WAL mode.
    JA: WAL モード下で sqlite3 オンラインバックアップ API を用いて稼働中 DB を安全にスナップショット退避する。
    """
    if not src_db_path.is_file():
        return False
    dst_backup_path.parent.mkdir(parents=True, exist_ok=True)
    if dst_backup_path.exists():
        dst_backup_path.unlink()

    src_conn = sqlite3.connect(str(src_db_path), timeout=30.0)
    dst_conn = sqlite3.connect(str(dst_backup_path), timeout=30.0)
    try:
        with dst_conn:
            src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    return True


def restore_sqlite_database(src_backup_path: Path, dst_db_path: Path) -> bool:
    """
    EN: Restore SQLite database from snapshot file using sqlite3 online backup API.
    JA: sqlite3 オンラインバックアップ API を用いて退避済みスナップショットから DB を安全に復元する。
    """
    if not src_backup_path.is_file():
        return False
    dst_db_path.parent.mkdir(parents=True, exist_ok=True)

    src_conn = sqlite3.connect(str(src_backup_path), timeout=30.0)
    dst_conn = sqlite3.connect(str(dst_db_path), timeout=30.0)
    try:
        with dst_conn:
            src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    return True


def prune_old_backups(backups_root: Path, keep_generations: int = 2) -> int:
    """
    EN: Prune older rollback backups in staging directory retaining only recent generations.
    JA: 退避ディレクトリ内の古いロールバックバックアップを削除し、直近世代のみを保持する。
    """
    if not backups_root.is_dir():
        return 0

    entries: list[tuple[float, Path]] = []
    for child in backups_root.iterdir():
        if not child.is_dir() or not child.name.startswith("backup_"):
            continue
        manifest_file = child / "manifest.json"
        sort_ts = child.stat().st_mtime
        if manifest_file.is_file():
            try:
                mdata = json.loads(manifest_file.read_text(encoding="utf-8"))
                created_str = mdata.get("created_at")
                if created_str:
                    sort_ts = datetime.fromisoformat(created_str).timestamp()
            except Exception:  # noqa: BLE001
                pass
        entries.append((sort_ts, child))

    entries.sort(key=lambda item: (item[0], item[1].name), reverse=True)
    deleted = 0
    for _, old_dir in entries[keep_generations:]:
        shutil.rmtree(old_dir, ignore_errors=True)
        deleted += 1
        logger.info("Removed old update backup generation: %s", old_dir.name)
    return deleted


def create_lightweight_snapshot(
    project_root: Path,
    current_version: str,
    *,
    db_path: Optional[Path] = None,
    keep_generations: int = 2,
) -> dict[str, Any]:
    """
    EN: Create lightweight snapshot of whitelisted application code and database prior to updating.
    JA: 更新適用前にホワイトリスト対象コードおよびデータベースの軽量スナップショットを作成退避する。
    """
    backups_root = project_root / "data" / "update_backups"
    backups_root.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    safe_ver = re.sub(r"[^0-9A-Za-z._-]", "_", current_version or "unknown")
    ts_label = now.strftime("%Y%m%d_%H%M%S_%f")
    backup_id = f"backup_{safe_ver}_{ts_label}"
    backup_dir = backups_root / backup_id
    backup_dir.mkdir(parents=True, exist_ok=True)

    app_code_zip = backup_dir / "app_code.zip"
    files_count = 0
    with zipfile.ZipFile(app_code_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel_posix, abs_path in iter_whitelisted_files(project_root):
            zf.write(abs_path, arcname=rel_posix)
            files_count += 1

    resolved_db = db_path if db_path is not None else resolve_sqlite_db_path(project_root)
    db_backed_up = False
    db_rel_or_abs = ""
    db_bak_name = "sectortail.db.bak"
    if resolved_db is not None and resolved_db.is_file():
        db_backed_up = backup_sqlite_database(resolved_db, backup_dir / db_bak_name)
        try:
            db_rel_or_abs = resolved_db.relative_to(project_root).as_posix()
        except ValueError:
            db_rel_or_abs = str(resolved_db)

    code_zip_size = app_code_zip.stat().st_size if app_code_zip.is_file() else 0
    db_bak_size = (backup_dir / db_bak_name).stat().st_size if db_backed_up else 0

    manifest: dict[str, Any] = {
        "backup_id": backup_id,
        "version": current_version,
        "created_at": now.isoformat(),
        "backup_dir": backup_id,
        "app_code_zip": "app_code.zip",
        "db_backup_file": db_bak_name if db_backed_up else None,
        "db_original_path": db_rel_or_abs or None,
        "files_count": files_count,
        "size_bytes": code_zip_size + db_bak_size,
    }

    manifest_path = backup_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    latest_tmp = backups_root / "latest_backup.json.tmp"
    latest_file = backups_root / "latest_backup.json"
    latest_tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(latest_tmp, latest_file)

    prune_old_backups(backups_root, keep_generations=keep_generations)
    logger.info(
        "Created lightweight update snapshot %s (version=%s, files=%d, total_bytes=%d)",
        backup_id,
        current_version,
        files_count,
        manifest["size_bytes"],
    )
    return manifest


def load_latest_backup_manifest(project_root: Path) -> Optional[dict[str, Any]]:
    """
    EN: Load manifest dictionary of latest valid update snapshot, returning None if absent.
    JA: 直近の有効な更新スナップショットマニフェスト辞書を読み込み、未存在時は None を返す。
    """
    backups_root = project_root / "data" / "update_backups"
    if not backups_root.is_dir():
        return None

    latest_file = backups_root / "latest_backup.json"
    candidates: list[Path] = []
    if latest_file.is_file():
        candidates.append(latest_file)

    # フォールバック: backup_* ディレクトリ内の manifest.json を新しい順に探索
    backup_dirs = sorted(
        (d for d in backups_root.iterdir() if d.is_dir() and d.name.startswith("backup_")),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for d in backup_dirs:
        m = d / "manifest.json"
        if m.is_file():
            candidates.append(m)

    for mpath in candidates:
        try:
            data = json.loads(mpath.read_text(encoding="utf-8"))
            bdir_name = data.get("backup_dir") or data.get("backup_id")
            if not bdir_name:
                continue
            bdir = backups_root / bdir_name
            code_zip = bdir / (data.get("app_code_zip") or "app_code.zip")
            if bdir.is_dir() and code_zip.is_file():
                return data
        except Exception:  # noqa: BLE001
            continue
    return None


def restore_from_snapshot(
    project_root: Path,
    manifest: dict[str, Any],
    *,
    restore_db: bool = True,
    override_db_path: Optional[Path] = None,
) -> dict[str, Any]:
    """
    EN: Restore application files and database from specified lightweight update snapshot.
    JA: 指定された軽量更新スナップショットからアプリケーションファイルおよびデータベースを復元する。
    """
    backups_root = project_root / "data" / "update_backups"
    bdir_name = manifest.get("backup_dir") or manifest.get("backup_id")
    if not bdir_name:
        raise UpdateValidationError("Invalid backup manifest: missing backup_dir.")

    backup_dir = (backups_root / bdir_name).resolve()
    if not backup_dir.is_relative_to(backups_root.resolve()) or not backup_dir.is_dir():
        raise UpdateValidationError(f"Backup directory not found: {bdir_name}")

    app_code_zip = backup_dir / (manifest.get("app_code_zip") or "app_code.zip")
    if not app_code_zip.is_file():
        raise UpdateValidationError("Snapshot app_code.zip is missing.")

    staging_restore_dir = project_root / "data" / "update_staging" / "_restore_extracted"
    try:
        if staging_restore_dir.exists():
            shutil.rmtree(staging_restore_dir)
        staging_restore_dir.mkdir(parents=True, exist_ok=True)
        restore_root_resolved = staging_restore_dir.resolve()

        with zipfile.ZipFile(app_code_zip, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise UpdateValidationError(f"Corrupted file in snapshot app_code.zip: {bad}")
            for info in zf.infolist():
                norm = _normalize_zip_entry_name(info.filename)
                if not norm or info.is_dir() or _is_zip_symlink(info):
                    continue
                dest = (staging_restore_dir / norm).resolve()
                if not dest.is_relative_to(restore_root_resolved):
                    raise UpdateValidationError(f"Unsafe path in snapshot zip: {norm}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src_f, dest.open("wb") as dst_f:
                    shutil.copyfileobj(src_f, dst_f, length=65536)

        sync_stats = apply_clean_sync(staging_restore_dir, project_root)
    finally:
        shutil.rmtree(staging_restore_dir, ignore_errors=True)

    db_restored = False
    db_bak_name = manifest.get("db_backup_file")
    if restore_db and db_bak_name:
        bak_path = backup_dir / db_bak_name
        if bak_path.is_file():
            target_db = override_db_path
            if target_db is None:
                orig_str = manifest.get("db_original_path")
                if orig_str:
                    p = Path(orig_str)
                    target_db = p if p.is_absolute() else (project_root / p).resolve()
                else:
                    target_db = resolve_sqlite_db_path(project_root)
            if target_db is not None:
                db_restored = restore_sqlite_database(bak_path, target_db)

    return {
        "restored_version": manifest.get("version"),
        "backup_id": manifest.get("backup_id"),
        "db_restored": db_restored,
        **sync_stats,
    }
