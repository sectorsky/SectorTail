# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft world and dimension management service supporting Overworld, Nether, and The End resets and imports.
JA: オーバーワールド、ネザー、ジ・エンドの初期化・バックアップ・ワールドZIPインポートを司るワールド管理サービス。
"""

from __future__ import annotations

import io
import os
import re
import shutil
import stat
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Tuple

from core.config import settings
from core.logging import get_logger

from services.nbt_parser import parse_level_dat
from services.path_safety import UnsafePathError, ensure_no_symlink_ancestors, resolve_within

logger = get_logger(__name__)

_DEFAULT_RESET_BACKUP_DIR = os.path.join("backups", "dimension_resets")
_RESET_BACKUP_DIR = _DEFAULT_RESET_BACKUP_DIR
_MAX_WORLD_EXTRACT_BYTES = 4 * 1024 * 1024 * 1024


def _get_reset_backup_dir() -> str:
    """
    EN: Resolve dimension reset backup directory from settings.BACKUP_DIR unless overridden in tests.
    JA: テスト用の上書きがない限り settings.BACKUP_DIR からディメンション初期化バックアップ先を動的解決する。
    """
    if _RESET_BACKUP_DIR != _DEFAULT_RESET_BACKUP_DIR:
        return _RESET_BACKUP_DIR
    return os.path.join(settings.BACKUP_DIR, "dimension_resets")


def _ensure_server_stopped(server: Any) -> None:
    """
    EN: Verify server is stopped in both DB status and live MinecraftManager process state.
    JA: DB ステータスおよび MinecraftManager 実行中プロセス状態の双方でサーバー停止を確認する。
    """
    from services.minecraft import MinecraftManager

    db_status = (getattr(server, "status", "stopped") or "stopped").lower()
    if db_status in ("running", "starting", "stopping"):
        raise ValueError("Cannot perform world operation while server is running. Stop the server first.")
    proc = MinecraftManager.get(getattr(server, "id", ""))
    if proc is not None and (getattr(proc, "status", "") or "").lower() in ("running", "starting", "stopping"):
        raise ValueError("Cannot perform world operation while server is running. Stop the server first.")

PROXY_TYPES = frozenset(
    {
        "velocity",
        "bungeecord",
        "waterdogpe",
        "viaproxy",
        "geyser_standalone",
        "bedrock_connect",
        "mc_xbox_broadcast",
    }
)


def _dir_size_bytes(path: str) -> int:
    """
    EN: Calculate total size in bytes of all files in a directory safely.
    JA: ディレクトリ配下の全ファイル合計サイズを安全に算出する。
    """
    total = 0
    if not os.path.isdir(path):
        return 0
    for root, _, files in os.walk(path):
        for f in files:
            fp = os.path.join(root, f)
            try:
                total += os.path.getsize(fp)
            except (OSError, FileNotFoundError):
                pass
    return total


def _create_dimension_backup(server_id: str, dimension_name: str, source_path: str) -> str:
    """
    EN: Create a safety backup zip archive of a dimension before deletion or reset.
    JA: ディメンション削除・初期化前に安全用バックアップ ZIP アーカイブを作成する。
    """
    backup_dir = _get_reset_backup_dir()
    os.makedirs(backup_dir, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    zip_path = os.path.join(backup_dir, f"{server_id}_{dimension_name}_{ts}.zip")

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        if os.path.isdir(source_path):
            for root, _, files in os.walk(source_path):
                for f in files:
                    fp = os.path.join(root, f)
                    arcname = os.path.relpath(fp, source_path)
                    zf.write(fp, arcname)
        elif os.path.isfile(source_path):
            zf.write(source_path, os.path.basename(source_path))

    return zip_path


def get_world_info(server) -> Dict[str, Any]:
    """
    EN: Inspect server directory and resolve dimensions, sizes, and seed information.
    JA: サーバーディレクトリを調査し、ディメンション構成、容量、シード値情報を解決する。
    """
    stype = (getattr(server, "server_type", "") or "").lower()
    if stype in PROXY_TYPES:
        return {
            "has_worlds": False,
            "is_proxy": True,
            "level_name": "",
            "seed": None,
            "level_seed": None,
            "dimensions": [],
            "total_size_mb": 0.0,
        }

    server_dir = getattr(server, "directory", "") or ""
    is_bedrock = stype == "bedrock"

    level_name = "world"
    props_path = os.path.join(server_dir, "server.properties")
    props_seed = None
    if os.path.isfile(props_path):
        try:
            with open(props_path, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("level-name="):
                        level_name = line.partition("=")[2].strip() or level_name
                    elif line.startswith("level-seed="):
                        props_seed = line.partition("=")[2].strip() or None
        except Exception:  # noqa: BLE001
            pass

    from services.path_safety import UnsafePathError, resolve_within

    clean_level = level_name.replace("\\", "/").strip()
    if (
        not clean_level
        or clean_level in (".", "..")
        or "/" in clean_level
        or "\x00" in clean_level
        or ".." in clean_level
    ):
        raise ValueError(f"Unsafe level-name in server.properties: {level_name!r}")
    level_name = clean_level

    dimensions: List[Dict[str, Any]] = []
    seed = props_seed

    if is_bedrock:
        try:
            world_dir = str(resolve_within(server_dir, f"worlds/{level_name}"))
        except UnsafePathError as exc:
            raise ValueError(f"Unsafe world directory: {level_name!r}") from exc
        db_dir = os.path.join(world_dir, "db")
        size_bytes = _dir_size_bytes(world_dir)
        dimensions.append(
            {
                "id": "overworld",
                "name": "Bedrock World",
                "path": world_dir,
                "exists": os.path.isdir(world_dir),
                "size_bytes": size_bytes,
                "size_mb": round(size_bytes / (1024 * 1024), 2),
                "resettable": os.path.isdir(db_dir),
            }
        )
    else:
        # Java edition
        try:
            world_dir = str(resolve_within(server_dir, level_name))
            nether_paper = str(resolve_within(server_dir, f"{level_name}_nether"))
            end_paper = str(resolve_within(server_dir, f"{level_name}_the_end"))
        except UnsafePathError as exc:
            raise ValueError(f"Unsafe world directory: {level_name!r}") from exc
        nether_vanilla = os.path.join(world_dir, "DIM-1")
        end_vanilla = os.path.join(world_dir, "DIM1")

        level_dat_path = os.path.join(world_dir, "level.dat")
        if os.path.isfile(level_dat_path):
            try:
                with open(level_dat_path, "rb") as f:
                    dat = parse_level_dat(f.read())
                    if dat.get("seed"):
                        seed = dat["seed"]
            except Exception:  # noqa: BLE001
                pass

        # 1. Overworld
        overworld_size = _dir_size_bytes(world_dir)
        dimensions.append(
            {
                "id": "overworld",
                "name": "Overworld",
                "path": world_dir,
                "exists": os.path.isdir(world_dir),
                "size_bytes": overworld_size,
                "size_mb": round(overworld_size / (1024 * 1024), 2),
                "resettable": os.path.isdir(world_dir),
            }
        )

        # 2. Nether
        nether_path = nether_paper if os.path.isdir(nether_paper) else nether_vanilla
        nether_size = _dir_size_bytes(nether_path)
        dimensions.append(
            {
                "id": "nether",
                "name": "Nether",
                "path": nether_path,
                "exists": os.path.isdir(nether_path),
                "size_bytes": nether_size,
                "size_mb": round(nether_size / (1024 * 1024), 2),
                "resettable": os.path.isdir(nether_path),
            }
        )

        # 3. The End
        end_path = end_paper if os.path.isdir(end_paper) else end_vanilla
        end_size = _dir_size_bytes(end_path)
        dimensions.append(
            {
                "id": "the_end",
                "name": "The End",
                "path": end_path,
                "exists": os.path.isdir(end_path),
                "size_bytes": end_size,
                "size_mb": round(end_size / (1024 * 1024), 2),
                "resettable": os.path.isdir(end_path),
            }
        )

    total_bytes = sum(d["size_bytes"] for d in dimensions)
    return {
        "has_worlds": True,
        "is_proxy": False,
        "level_name": level_name,
        "seed": seed,
        "level_seed": seed,
        "dimensions": dimensions,
        "total_size_mb": round(total_bytes / (1024 * 1024), 2),
    }


def reset_dimension(server, dimension_id: str) -> Dict[str, Any]:
    """
    EN: Reset specified world dimension (Overworld, Nether, or The End), backing up prior to wipe.
    JA: 対象ディメンション（オーバーワールド、ネザー、エンド）を初期化し、削除前にバックアップを作成する。
    """
    stype = (getattr(server, "server_type", "") or "").lower()
    if stype in PROXY_TYPES:
        raise ValueError("Proxy servers do not have dimensions to reset")

    status_check_err = _ensure_server_stopped(server)
    _ = status_check_err

    info = get_world_info(server)
    target_dim = next((d for d in info["dimensions"] if d["id"] == dimension_id), None)
    if not target_dim or not target_dim["exists"]:
        raise ValueError(f"Dimension '{dimension_id}' not found or does not exist")

    target_path = target_dim["path"]
    backup_file = _create_dimension_backup(server.id, dimension_id, target_path)

    # EN: Execute clean dimension wipe based on target.
    # JA: ディメンション種別に応じて安全な消去と再生成準備を実行。
    if dimension_id == "overworld":
        if stype == "bedrock":
            db_dir = os.path.join(target_path, "db")
            if os.path.isdir(db_dir):
                shutil.rmtree(db_dir, ignore_errors=True)
                os.makedirs(db_dir, exist_ok=True)
        else:
            # Overworld: delete region, entities, and poi to regenerate chunks with same seed
            for sub in ("region", "poi", "entities"):
                p = os.path.join(target_path, sub)
                if os.path.isdir(p):
                    shutil.rmtree(p, ignore_errors=True)
    else:
        # Nether or The End: wipe entire dimension folder
        shutil.rmtree(target_path, ignore_errors=True)

    logger.info("Reset dimension %s on server %s (backup: %s)", dimension_id, server.id, backup_file)
    return {
        "dimension_id": dimension_id,
        "backup_archive": backup_file,
        "status": "success",
    }


def import_world_archive(server, archive_source: bytes | str | Path) -> Dict[str, Any]:
    """
    EN: Safely unpack uploaded world zip archive in a staging directory before replacing the live world.
    JA: アップロードされたワールド ZIP を一時ステージング先で安全に検証・展開した後に既存ワールドを差し替える。
    """
    _ensure_server_stopped(server)

    stype = (getattr(server, "server_type", "") or "").lower()
    if stype in PROXY_TYPES:
        raise ValueError("Proxy servers do not support world import")

    info = get_world_info(server)
    level_name = info["level_name"] or "world"
    server_dir = getattr(server, "directory", "") or ""

    try:
        if stype == "bedrock":
            dest_dir = str(resolve_within(server_dir, f"worlds/{level_name}"))
        else:
            dest_dir = str(resolve_within(server_dir, level_name))
    except UnsafePathError as exc:
        raise ValueError(f"Unsafe world destination: {level_name!r}") from exc

    parent_dir = os.path.dirname(dest_dir)
    os.makedirs(parent_dir, exist_ok=True)
    staging_dir = tempfile.mkdtemp(prefix=".world_import_", dir=parent_dir)
    try:
        _safe_extract_world_zip(archive_source, staging_dir, skip_session_lock=False)
        if os.path.isdir(dest_dir):
            _create_dimension_backup(server.id, f"world_pre_import_{level_name}", dest_dir)
            shutil.rmtree(dest_dir, ignore_errors=True)
        shutil.move(staging_dir, dest_dir)
    except Exception:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise
    return get_world_info(server)


def _safe_extract_world_zip(archive_source: bytes | str | Path, dest_dir: str, *, skip_session_lock: bool) -> None:
    """
    EN: Safely unpack world ZIP from bytes or file path with symlink, zip-slip, entry count, and ratio bounds.
    JA: シンボリックリンク・ZipSlip・エントリ数・圧縮率および展開容量制限を検証しながらワールド ZIP を安全に展開する。
    """
    max_uncompressed = _MAX_WORLD_EXTRACT_BYTES
    max_entries = int(settings.IMPORT_MAX_ENTRIES)
    max_ratio = int(settings.IMPORT_MAX_COMPRESSION_RATIO)
    extracted_total = 0

    if isinstance(archive_source, (bytes, bytearray)):
        compressed_total = len(archive_source)
        zf_input: Any = io.BytesIO(archive_source)
    else:
        src_p = Path(archive_source)
        compressed_total = src_p.stat().st_size if src_p.is_file() else 0
        zf_input = src_p

    dest_resolved = Path(dest_dir).resolve()
    os.makedirs(dest_resolved, exist_ok=True)
    with zipfile.ZipFile(zf_input) as zf:
        members = zf.infolist()
        if len(members) > max_entries:
            raise ValueError("World archive exceeds maximum allowed entry count")
        prefix = ""
        level_dat_entry = next(
            (m.filename.replace("\\", "/") for m in members if m.filename.replace("\\", "/").endswith("level.dat")),
            None,
        )
        if level_dat_entry and "/" in level_dat_entry:
            prefix = level_dat_entry.rsplit("level.dat", 1)[0]

        for m in members:
            mode = (int(m.external_attr) >> 16) & 0xFFFF
            ftype = stat.S_IFMT(mode)
            if stat.S_ISLNK(mode) or ftype not in (0, stat.S_IFREG, stat.S_IFDIR):
                continue
            fname = m.filename.replace("\\", "/")
            if prefix and fname.startswith(prefix):
                fname = fname[len(prefix) :]
            fname = fname.lstrip("/")
            if not fname or "\x00" in fname:
                continue
            if skip_session_lock and os.path.basename(fname.rstrip("/")) == "session.lock":
                continue
            parts = PurePosixPath(fname).parts
            if ".." in parts or (parts and ":" in parts[0]):
                continue
            try:
                out_p = resolve_within(dest_resolved, fname)
                ensure_no_symlink_ancestors(dest_resolved, out_p if m.is_dir() else out_p.parent)
            except UnsafePathError:
                continue
            if m.is_dir():
                os.makedirs(out_p, exist_ok=True)
            else:
                os.makedirs(out_p.parent, exist_ok=True)
                if out_p.is_symlink():
                    continue
                with zf.open(m) as src, open(out_p, "wb") as dst:
                    while True:
                        chunk = src.read(65536)
                        if not chunk:
                            break
                        extracted_total += len(chunk)
                        if extracted_total > max_uncompressed:
                            raise ValueError("World archive exceeds maximum allowed uncompressed size")
                        if (
                            max_ratio > 0
                            and compressed_total > 0
                            and extracted_total > 1_048_576
                            and extracted_total > compressed_total * max_ratio
                        ):
                            raise ValueError("World archive exceeds maximum compression ratio")
                        dst.write(chunk)


def export_world_zip(server) -> Tuple[str, str]:
    """
    EN: Package server world directories into a temporary ZIP archive excluding session.lock.
    JA: session.lock を除外してサーバーのワールドディレクトリ一式を一時 ZIP アーカイブへまとめる。
    """
    info = get_world_info(server)
    if info.get("is_proxy") or not info.get("has_worlds"):
        raise ValueError("Proxy servers do not have worlds to export")

    level_name = info["level_name"] or "world"
    server_dir = getattr(server, "directory", "") or ""
    stype = (getattr(server, "server_type", "") or "").lower()

    export_roots: List[Tuple[str, str]] = []
    if stype == "bedrock":
        world_dir = str(resolve_within(server_dir, f"worlds/{level_name}"))
        if os.path.isdir(world_dir):
            export_roots.append((level_name, world_dir))
    else:
        overworld = str(resolve_within(server_dir, level_name))
        if os.path.isdir(overworld):
            export_roots.append((level_name, overworld))
        for suffix in ("_nether", "_the_end"):
            dim_dir = str(resolve_within(server_dir, f"{level_name}{suffix}"))
            if os.path.isdir(dim_dir):
                export_roots.append((f"{level_name}{suffix}", dim_dir))

    if not export_roots:
        raise ValueError("No world directory found to export")

    fd, tmp_path = tempfile.mkstemp(prefix="st_world_export_", suffix=".zip")
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for arc_prefix, root_dir in export_roots:
                for cur_root, dirs, files in os.walk(root_dir):
                    dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(cur_root, d))]
                    for fname in files:
                        if fname == "session.lock":
                            continue
                        fp = os.path.join(cur_root, fname)
                        if os.path.islink(fp):
                            continue
                        rel = os.path.relpath(fp, root_dir).replace("\\", "/")
                        zf.write(fp, f"{arc_prefix}/{rel}")
    except Exception:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise

    safe_srv = re.sub(r"[^\w.-]+", "_", getattr(server, "name", "") or "server").strip("_") or "server"
    return tmp_path, f"{safe_srv}_{level_name}_world.zip"


def list_dimension_backups(server_id: str) -> List[Dict[str, Any]]:
    """
    EN: List stored pre-reset dimension backup ZIP archives for a server sorted newest first.
    JA: 指定サーバーのディメンション初期化前バックアップ ZIP 一覧を作成日時の降順で返す。
    """
    if not server_id or "/" in server_id or "\\" in server_id or ".." in server_id:
        raise ValueError("Invalid server identifier")
    backup_dir = _get_reset_backup_dir()
    if not os.path.isdir(backup_dir):
        return []

    prefix = f"{server_id}_"
    items: List[Dict[str, Any]] = []
    for entry in os.scandir(backup_dir):
        if not entry.is_file():
            continue
        name = entry.name
        if not (name.startswith(prefix) and name.endswith(".zip")):
            continue
        stem = name[len(prefix) : -4]
        dim_match = re.match(r"^(.+)_\d{8}_\d{6}$", stem)
        dim_label = dim_match.group(1) if dim_match else stem
        try:
            st_info = entry.stat()
        except OSError:
            continue
        created_iso = datetime.fromtimestamp(st_info.st_mtime, tz=timezone.utc).isoformat()
        items.append(
            {
                "filename": name,
                "dimension": dim_label,
                "size_bytes": int(st_info.st_size),
                "size_mb": round(st_info.st_size / (1024 * 1024), 2),
                "created_at": created_iso,
            }
        )
    items.sort(key=lambda x: x["created_at"], reverse=True)
    return items


def restore_dimension_backup(server, filename: str) -> Dict[str, Any]:
    """
    EN: Restore a previously created reset backup ZIP archive back into its server dimension directory.
    JA: ディメンション初期化前バックアップ ZIP を対象サーバーの該当ディメンションへ復元する。
    """
    _ensure_server_stopped(server)

    stype = (getattr(server, "server_type", "") or "").lower()
    if stype in PROXY_TYPES:
        raise ValueError("Proxy servers do not support world restore")

    base_name = os.path.basename(filename or "")
    if not base_name or base_name != filename or not base_name.startswith(f"{server.id}_") or not base_name.endswith(".zip"):
        raise ValueError("Invalid backup filename")

    try:
        backup_path = str(resolve_within(_get_reset_backup_dir(), base_name))
    except UnsafePathError as exc:
        raise ValueError("Invalid backup archive path") from exc
    if not os.path.isfile(backup_path):
        raise ValueError("Backup archive not found")

    stem = base_name[len(f"{server.id}_") : -4]
    dim_match = re.match(r"^(.+)_\d{8}_\d{6}$", stem)
    dim_token = dim_match.group(1) if dim_match else stem

    info = get_world_info(server)
    level_name = info["level_name"] or "world"
    server_dir = getattr(server, "directory", "") or ""
    target_dim_id = "overworld" if dim_token.startswith("world_pre_import") else dim_token
    dim_entry = next((d for d in info["dimensions"] if d["id"] == target_dim_id), None)

    if dim_entry is not None:
        dest_dir = dim_entry["path"]
    elif stype == "bedrock":
        dest_dir = str(resolve_within(server_dir, f"worlds/{level_name}"))
    else:
        dest_dir = str(resolve_within(server_dir, level_name))

    parent_dir = os.path.dirname(dest_dir)
    os.makedirs(parent_dir, exist_ok=True)
    staging_dir = tempfile.mkdtemp(prefix=".world_restore_", dir=parent_dir)
    try:
        _safe_extract_world_zip(backup_path, staging_dir, skip_session_lock=True)
        if os.path.isdir(dest_dir):
            _create_dimension_backup(server.id, f"pre_restore_{target_dim_id}", dest_dir)
            shutil.rmtree(dest_dir, ignore_errors=True)
        shutil.move(staging_dir, dest_dir)
    except Exception:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise
    updated = get_world_info(server)
    return {
        **updated,
        "restored_dimension": target_dim_id,
        "filename": base_name,
    }
