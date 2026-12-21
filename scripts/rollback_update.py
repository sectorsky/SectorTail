#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: SectorTail offline emergency rollback CLI script (`scripts/rollback_update.py`).
JA: SectorTail 緊急復旧ロールバック CLI (`scripts/rollback_update.py`)。

Features / 特徴:
  - Operates using Python standard library only (functional even if virtualenv packages are broken).
    (Python 標準ライブラリのみで動作し、万一 .venv の外部パッケージが破損していても実行可能)
  - Independent of Git commands and fully offline-capable.
    (Git コマンド非依存・完全オフライン対応)
  - Restores allowlisted program code archive (`app_code.zip`) and SQLite DB (`sectortail.db.bak`)
    from `data/update_backups/latest_backup.json` (or chosen `backup_*` directory).
    (`data/update_backups/latest_backup.json` 等からホワイトリストコードと DB を安全に復元)
  - Re-executes `node frontend/scripts/sync-app-info.js` and `npm run build` after restoration.
    (復元後に SSOT 同期と本番ビルドを再実行して復旧を完遂)
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any, Optional

# EN: Directory targets subjected to clean synchronization upon restoring snapshot code.
# JA: スナップショット復元時にクリーン同期（不要差分削除）の対象となるディレクトリ一覧。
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

# EN: File extensions allowed to be cleaned up if obsolete during snapshot restoration.
# JA: スナップショット復元時に旧版ファイルとして削除が許可される拡張子一覧。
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

# EN: Explicit relative paths protected from deletion or modification during rollback.
# JA: ロールバック復元時に削除・上書きから厳格に保護される相対パス一覧。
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

BUILTIN_LANG_FILES: frozenset[str] = frozenset(
    {
        "data/lang/en_US.json",
        "data/lang/ja_JP.json",
    }
)

# EN: Path prefixes protected from deletion or overwrite to prevent data loss.
# JA: ユーザーデータやランタイムの消失を防ぐため復元対象から保護されるディレクトリ接頭辞。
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

_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")


def _is_protected(rel_posix: str) -> bool:
    """
    EN: Determine whether a given POSIX relative path is protected from deletion or modification.
    JA: 指定されたPOSIX相対パスが削除や変更から保護されるべき対象かを判定する。
    """
    cleaned = rel_posix.strip("/")
    if cleaned in PROTECTED_REL_PATHS:
        return True
    # EN: Preserve custom user language packs under data/lang/ and generated Service Worker outputs.
    # JA: ユーザー追加のカスタム言語パックやビルド生成 Service Worker 成果物を削除・上書きから保護する。
    if cleaned.startswith("data/lang/") and cleaned.endswith(".json") and cleaned not in BUILTIN_LANG_FILES:
        return True
    basename = cleaned.rsplit("/", 1)[-1]
    if cleaned.startswith("frontend/public/") and (
        fnmatch.fnmatch(basename, "sw*.js*") or fnmatch.fnmatch(basename, "swe-worker-*.js*")
    ):
        return True
    for prefix in PROTECTED_REL_PREFIXES:
        if cleaned == prefix.rstrip("/") or cleaned.startswith(prefix):
            return True
    # EN: Protect any live database files from accidental cleanup during code extraction.
    # JA: コード展開中にアクティブなデータベースファイルが誤削除されるのを防止する。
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


def _normalize_zip_entry(raw_name: str) -> str:
    """
    EN: Validate and normalize an entry name from a ZIP archive against ZipSlip attacks.
    JA: ZipSlip攻撃（ディレクトリトラバーサル）を防ぐためZIPエントリ名を正規化・検証する。
    """
    if "\x00" in raw_name:
        raise ValueError("Invalid null byte in archive entry.")
    norm = raw_name.replace("\\", "/")
    if norm.startswith("/") or _WINDOWS_DRIVE_RE.match(norm):
        raise ValueError(f"Unsafe absolute path in snapshot archive: {raw_name}")
    parts = [p for p in norm.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise ValueError(f"Path traversal detected in snapshot archive: {raw_name}")
    return "/".join(parts)


def _read_database_url_from_env_file(project_root: Path) -> str:
    """
    EN: Resolve DATABASE_URL from environment variables or root .env file without external dependencies.
    JA: 外部パッケージに依存せず、環境変数またはルートの .env ファイルから DATABASE_URL を解決する。
    """
    env_val = os.environ.get("DATABASE_URL", "").strip()
    if env_val:
        return env_val
    env_file = project_root / ".env"
    if env_file.is_file():
        for raw_line in env_file.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            if key.strip() == "DATABASE_URL":
                return val.strip().strip('"').strip("'")
    return "sqlite+aiosqlite:///./data/sector_tail.db"


def _resolve_db_path(project_root: Path, manifest: dict[str, Any]) -> Optional[Path]:
    """
    EN: Resolve the absolute filesystem path for the target SQLite database file.
    JA: 復元先となる対象 SQLite データベースファイルの絶対パスを解決する。
    """
    orig = manifest.get("db_original_path")
    if orig:
        p = Path(str(orig))
        return p.resolve() if p.is_absolute() else (project_root / p).resolve()

    url = _read_database_url_from_env_file(project_root)
    for prefix in ("sqlite+aiosqlite:///", "sqlite+pysqlite:///", "sqlite:///"):
        if url.startswith(prefix):
            rel = url[len(prefix) :].split("?", 1)[0]
            if not rel or rel == ":memory:" or rel.startswith("file::memory:"):
                return None
            p = Path(rel)
            return p.resolve() if p.is_absolute() else (project_root / p).resolve()
    return None


def _list_available_manifests(backups_root: Path) -> list[dict[str, Any]]:
    """
    EN: Discover and list valid backup manifests sorted by modification timestamp descending.
    JA: 有効なバックアップマニフェストを更新時刻の降順で走査・取得する。
    """
    results: list[dict[str, Any]] = []
    if not backups_root.is_dir():
        return results
    dirs = sorted(
        (d for d in backups_root.iterdir() if d.is_dir() and d.name.startswith("backup_")),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for d in dirs:
        mfile = d / "manifest.json"
        if not mfile.is_file():
            continue
        try:
            data = json.loads(mfile.read_text(encoding="utf-8"))
            if (d / (data.get("app_code_zip") or "app_code.zip")).is_file():
                results.append(data)
        except Exception:  # noqa: BLE001
            continue
    return results


def _safe_snapshot_dir(backups_root: Path, raw_id: str) -> Optional[Path]:
    """
    EN: Validate backup identifier and resolve snapshot directory strictly inside backups_root without following symlinks.
    JA: バックアップ識別子を検証し、シンボリックリンクを追跡せず backups_root 配下に厳格解決する。
    """
    cleaned = (raw_id or "").strip()
    if (
        not cleaned
        or cleaned in (".", "..")
        or "/" in cleaned
        or "\\" in cleaned
        or ".." in cleaned
        or "\x00" in cleaned
    ):
        return None
    raw_dir = backups_root / cleaned
    if raw_dir.is_symlink():
        return None
    try:
        resolved = raw_dir.resolve()
        resolved.relative_to(backups_root.resolve())
    except ValueError:
        return None
    return resolved


def _select_manifest(backups_root: Path, backup_id: Optional[str]) -> Optional[dict[str, Any]]:
    """
    EN: Select the target rollback manifest based on specified ID or fallback to latest backup.
    JA: 指定されたIDに基づき、または最新のバックアップ記録から対象ロールバックマニフェストを選択する。
    """
    if not backups_root.is_dir():
        return None
    if backup_id is not None:
        bdir = _safe_snapshot_dir(backups_root, backup_id)
        if bdir is None:
            return None
        mfile = bdir / "manifest.json"
        if mfile.is_file() and not mfile.is_symlink():
            return json.loads(mfile.read_text(encoding="utf-8"))
        return None

    latest_file = backups_root / "latest_backup.json"
    if latest_file.is_file() and not latest_file.is_symlink():
        try:
            data = json.loads(latest_file.read_text(encoding="utf-8"))
            bdir = _safe_snapshot_dir(backups_root, str(data.get("backup_dir") or data.get("backup_id") or ""))
            if bdir is not None:
                zip_name = str(data.get("app_code_zip") or "app_code.zip")
                zip_cand = bdir / zip_name
                if zip_cand.is_file() and not zip_cand.is_symlink() and zip_cand.resolve().is_relative_to(bdir):
                    return data
        except Exception:  # noqa: BLE001
            pass

    manifests = _list_available_manifests(backups_root)
    return manifests[0] if manifests else None


def _restore_code_archive(project_root: Path, app_code_zip: Path) -> tuple[int, int]:
    """
    EN: Safely extract code archive into staging directory, sync to project, and prune obsolete files.
    JA: コードアーカイブをステージング領域へ安全に展開し、プロジェクトへ同期した上で不要ファイルを削除する。

    Returns:
        tuple[int, int]: (copied_files_count, removed_files_count)
    """
    staging_dir = project_root / "data" / "update_staging" / "_cli_restore"
    project_resolved = project_root.resolve()

    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)
    staging_resolved = staging_dir.resolve()

    incoming_rels: list[str] = []
    try:
        with zipfile.ZipFile(app_code_zip, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise RuntimeError(f"Corrupted entry in snapshot app_code.zip: {bad}")
            for info in zf.infolist():
                norm = _normalize_zip_entry(info.filename)
                if not norm or info.is_dir():
                    continue
                mode = (info.external_attr >> 16) & 0o170000
                if mode == stat.S_IFLNK:
                    continue
                if _is_protected(norm):
                    continue
                dest = (staging_dir / norm).resolve()
                if not dest.is_relative_to(staging_resolved):
                    raise RuntimeError(f"Unsafe path in snapshot archive: {norm}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src_f, dest.open("wb") as dst_f:
                    shutil.copyfileobj(src_f, dst_f, length=65536)
                incoming_rels.append(norm)

        incoming_set = set(incoming_rels)
        removed = 0
        for sync_dir in CLEAN_SYNC_DIRS:
            target = project_root / sync_dir
            if not target.is_dir() or target.is_symlink():
                continue
            for curr_root, dirnames, filenames in os.walk(target, topdown=False, followlinks=False):
                curr_p = Path(curr_root)
                rel_curr = curr_p.relative_to(project_root).as_posix()
                if _is_protected(rel_curr):
                    continue
                if curr_p.name == "__pycache__":
                    shutil.rmtree(curr_p, ignore_errors=True)
                    continue
                for fname in filenames:
                    rel_f = f"{rel_curr}/{fname}"
                    f_abs = curr_p / fname
                    if _is_protected(rel_f):
                        continue
                    if rel_f not in incoming_set and f_abs.suffix.lower() in CLEAN_SYNC_EXTENSIONS:
                        try:
                            f_abs.unlink()
                            removed += 1
                        except OSError:
                            pass
                for d in dirnames:
                    sub = curr_p / d
                    if sub.is_dir() and not sub.is_symlink():
                        try:
                            if not any(sub.iterdir()):
                                sub.rmdir()
                        except OSError:
                            pass

        copied = 0
        for rel_f in incoming_rels:
            if _is_protected(rel_f):
                continue
            src_file = staging_dir / rel_f
            if src_file.is_symlink():
                continue
            dst_raw = project_root / rel_f
            if dst_raw.is_symlink():
                raise RuntimeError(f"Refusing to overwrite symlink outside policy: {rel_f}")
            dst_file = dst_raw.resolve()
            if not dst_file.is_relative_to(project_resolved):
                raise RuntimeError(f"Refusing to write outside project root: {rel_f}")
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, dst_file)
            if os.name != "nt" and dst_file.suffix == ".sh":
                try:
                    dst_file.chmod(dst_file.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                except OSError:
                    pass
            copied += 1

        return copied, removed
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)


def _restore_sqlite_db(bak_path: Path, dst_db_path: Path) -> None:
    """
    EN: Restore SQLite database file using online backup API to ensure transaction consistency.
    JA: トランザクション整合性を保証するため、SQLiteオンラインバックアップAPIを用いてDBファイルを復元する。
    """
    dst_db_path.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(str(bak_path), timeout=30.0)
    dst_conn = sqlite3.connect(str(dst_db_path), timeout=30.0)
    try:
        with dst_conn:
            src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()


_FRONTEND_REQUIRED_BUILD_PACKAGES: tuple[str, ...] = (
    "next",
    "@tailwindcss/postcss",
    "tailwindcss",
    "postcss",
    "typescript",
    "serwist",
)


def _find_missing_frontend_build_packages(project_root: Path) -> list[str]:
    """
    EN: Detect missing required frontend build dependencies (e.g. devDependencies pruned under NODE_ENV=production).
    JA: NODE_ENV=production 等で削除されやすい必須フロントエンドビルド依存パッケージの欠損を検出する。
    """
    nm_dir = project_root / "frontend" / "node_modules"
    if not nm_dir.is_dir():
        return ["node_modules"]

    pkg_json_path = project_root / "frontend" / "package.json"
    declared: set[str] = set()
    if pkg_json_path.is_file():
        try:
            parsed = json.loads(pkg_json_path.read_text(encoding="utf-8-sig"))
            if isinstance(parsed, dict):
                for section in ("dependencies", "devDependencies"):
                    deps = parsed.get(section)
                    if isinstance(deps, dict):
                        declared.update(str(k) for k in deps.keys())
        except (OSError, UnicodeDecodeError, ValueError):
            pass

    missing: list[str] = []
    for pkg in _FRONTEND_REQUIRED_BUILD_PACKAGES:
        if pkg not in declared:
            continue
        pkg_dir = nm_dir.joinpath(*pkg.split("/"))
        if not (pkg_dir / "package.json").is_file():
            missing.append(pkg)
    return missing


def run_cli_rollback(
    project_root: Path,
    *,
    backup_id: Optional[str] = None,
    restore_db: bool = True,
    skip_build: bool = False,
) -> int:
    """
    EN: Execute full emergency rollback workflow including code restore, DB copy, and rebuild.
    JA: コード復元、DBコピー、フロントエンド再ビルドを含む緊急ロールバックワークフローを実行する。
    """
    backups_root = project_root / "data" / "update_backups"
    manifest = _select_manifest(backups_root, backup_id)
    if manifest is None:
        sys.stderr.write(f"[ERROR] No valid rollback snapshot found in {backups_root}.\n")
        return 1

    bdir_name = str(manifest.get("backup_dir") or manifest.get("backup_id") or "")
    backup_dir = _safe_snapshot_dir(backups_root, bdir_name)
    if backup_dir is None or not backup_dir.is_dir():
        sys.stderr.write(f"[ERROR] Snapshot directory missing or invalid: {bdir_name}\n")
        return 1

    app_code_zip = (backup_dir / str(manifest.get("app_code_zip") or "app_code.zip")).resolve()
    if (
        not app_code_zip.is_relative_to(backup_dir)
        or (backup_dir / str(manifest.get("app_code_zip") or "app_code.zip")).is_symlink()
        or not app_code_zip.is_file()
    ):
        sys.stderr.write(f"[ERROR] Snapshot archive missing or invalid: {app_code_zip}\n")
        return 1

    target_ver = manifest.get("version", "unknown")
    sys.stdout.write(f"[SectorTail Rollback] Restoring snapshot '{bdir_name}' (v{target_ver})...\n")

    copied, removed = _restore_code_archive(project_root, app_code_zip)
    sys.stdout.write(f"  - Restored {copied} program file(s) (cleaned {removed} obsolete file(s)).\n")

    db_bak_name = manifest.get("db_backup_file")
    if restore_db and db_bak_name:
        bak_raw = backup_dir / str(db_bak_name)
        bak_path = bak_raw.resolve()
        target_db = _resolve_db_path(project_root, manifest)
        if (
            not bak_raw.is_symlink()
            and bak_path.is_relative_to(backup_dir)
            and bak_path.is_file()
            and target_db is not None
        ):
            _restore_sqlite_db(bak_path, target_db)
            sys.stdout.write(f"  - Restored SQLite database to {target_db}.\n")
        else:
            sys.stdout.write("  - SQLite backup file not present; skipped DB restore.\n")
    elif not restore_db:
        sys.stdout.write("  - Skipped SQLite DB restore (--no-db specified).\n")

    if not skip_build:
        node_bin = shutil.which("node")
        npm_bin = shutil.which("npm")
        if not node_bin or not npm_bin:
            sys.stderr.write("[ERROR] 'node' or 'npm' was not found in PATH; could not rebuild frontend.\n")
            return 2

        sync_script = project_root / "frontend" / "scripts" / "sync-app-info.js"
        if sync_script.is_file():
            sys.stdout.write("  - Synchronizing data/app-info.json to frontend...\n")
            res_sync = subprocess.run([node_bin, str(sync_script)], cwd=str(project_root), check=False)
            if res_sync.returncode != 0:
                sys.stderr.write("[ERROR] sync-app-info.js failed.\n")
                return res_sync.returncode

        missing_pkgs = _find_missing_frontend_build_packages(project_root)
        if missing_pkgs:
            sys.stdout.write(
                "  - Repairing missing frontend build dependencies "
                f"({', '.join(missing_pkgs)}) with devDependencies...\n"
            )
            repair_env = os.environ.copy()
            for k in [k for k in repair_env if k.lower() in {"node_env", "npm_config_production", "npm_config_omit"}]:
                del repair_env[k]
            if (project_root / "frontend" / "package-lock.json").is_file():
                repair_cmd = [npm_bin, "ci"]
                if os.name == "nt":
                    repair_cmd.append("--maxsockets=4")
                repair_cmd.extend(["--include=dev", "--prefer-offline", "--no-audit", "--no-fund"])
            else:
                repair_cmd = [npm_bin, "install", "--include=dev", "--prefer-offline", "--no-audit", "--no-fund"]
            res_repair = subprocess.run(
                repair_cmd,
                cwd=str(project_root / "frontend"),
                env=repair_env,
                check=False,
            )
            if res_repair.returncode != 0:
                sys.stderr.write(
                    "[ERROR] Frontend dependency repair failed. Try restoring manually with:\n"
                    "  env -u NODE_ENV -u NPM_CONFIG_PRODUCTION -u NPM_CONFIG_OMIT npm ci --include=dev\n"
                )
                return res_repair.returncode

        sys.stdout.write("  - Rebuilding Next.js production bundle (offline-safe)...\n")
        env = os.environ.copy()
        env["NEXT_TELEMETRY_DISABLED"] = "1"
        env["NODE_ENV"] = "production"
        res_build = subprocess.run(
            [npm_bin, "run", "build"],
            cwd=str(project_root / "frontend"),
            env=env,
            check=False,
        )
        if res_build.returncode != 0:
            sys.stderr.write("[ERROR] 'npm run build' failed during rollback.\n")
            return res_build.returncode

    sys.stdout.write(f"[OK] Rollback to SectorTail v{target_ver} completed successfully.\n")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    """
    EN: Parse CLI arguments and dispatch rollback workflow.
    JA: CLI引数を解析しロールバックワークフローを実行する。
    """
    parser = argparse.ArgumentParser(description="SectorTail Offline Emergency Rollback Tool")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to SectorTail project root",
    )
    parser.add_argument("--backup-id", type=str, default=None, help="Specific backup_* directory name to restore")
    parser.add_argument("--no-db", action="store_true", help="Restore program code only without overwriting SQLite DB")
    parser.add_argument("--skip-build", action="store_true", help="Skip running 'npm run build' after restoring files")
    parser.add_argument("--list", action="store_true", help="List available backup snapshots and exit")
    args = parser.parse_args(argv)

    project_root = args.project_root.resolve()
    if args.list:
        manifests = _list_available_manifests(project_root / "data" / "update_backups")
        if not manifests:
            sys.stdout.write("No rollback snapshots found.\n")
            return 0
        for m in manifests:
            sys.stdout.write(f"{m.get('backup_id')}  version={m.get('version')}  created_at={m.get('created_at')}\n")
        return 0

    return run_cli_rollback(
        project_root,
        backup_id=args.backup_id,
        restore_db=not args.no_db,
        skip_build=args.skip_build,
    )


if __name__ == "__main__":
    sys.exit(main())
