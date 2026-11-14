"""
EN: Minecraft world and dimension management service supporting Overworld, Nether, and The End resets and imports.
JA: オーバーワールド、ネザー、ジ・エンドの初期化・バックアップ・ワールドZIPインポートを司るワールド管理サービス。
"""

from __future__ import annotations

import io
import os
import shutil
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List

from core.logging import get_logger

from services.nbt_parser import parse_level_dat

logger = get_logger(__name__)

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
    backup_dir = os.path.join("backups", "dimension_resets")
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

    status = getattr(server, "status", "stopped")
    if status == "running":
        raise ValueError("Cannot reset dimension while server is running. Stop the server first.")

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


def import_world_archive(server, archive_bytes: bytes) -> Dict[str, Any]:
    """
    EN: Safely unpack uploaded world zip archive, replacing world directory after backup.
    JA: アップロードされたワールド ZIP をバックアップ退避後に安全に展開・差し替える。
    """
    status = getattr(server, "status", "stopped")
    if status == "running":
        raise ValueError("Cannot import world while server is running. Stop the server first.")

    stype = (getattr(server, "server_type", "") or "").lower()
    if stype in PROXY_TYPES:
        raise ValueError("Proxy servers do not support world import")

    import stat as _stat
    from pathlib import PurePosixPath

    from services.path_safety import UnsafePathError, resolve_within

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

    if os.path.isdir(dest_dir):
        _create_dimension_backup(server.id, f"world_pre_import_{level_name}", dest_dir)
        shutil.rmtree(dest_dir, ignore_errors=True)

    max_uncompressed = 4 * 1024 * 1024 * 1024
    extracted_total = 0

    os.makedirs(dest_dir, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as zf:
        members = zf.infolist()
        # EN: Detect prefix if archive is wrapped in a top-level directory.
        # JA: アーカイブ全体が単一ディレクトリで囲まれている場合のプレフィックスを検出。
        prefix = ""
        level_dat_entry = next(
            (m.filename.replace("\\", "/") for m in members if m.filename.replace("\\", "/").endswith("level.dat")),
            None,
        )
        if level_dat_entry and "/" in level_dat_entry:
            prefix = level_dat_entry.rsplit("level.dat", 1)[0]

        for m in members:
            mode = (int(m.external_attr) >> 16) & 0xFFFF
            ftype = _stat.S_IFMT(mode)
            if _stat.S_ISLNK(mode) or ftype not in (0, _stat.S_IFREG, _stat.S_IFDIR):
                continue
            fname = m.filename.replace("\\", "/")
            if prefix and fname.startswith(prefix):
                fname = fname[len(prefix) :]
            fname = fname.lstrip("/")
            if not fname or "\x00" in fname:
                continue
            parts = PurePosixPath(fname).parts
            if ".." in parts or (parts and ":" in parts[0]):
                continue
            try:
                out_path = str(resolve_within(dest_dir, fname))
            except UnsafePathError:
                continue
            if m.is_dir():
                os.makedirs(out_path, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                with zf.open(m) as src, open(out_path, "wb") as dst:
                    while True:
                        chunk = src.read(65536)
                        if not chunk:
                            break
                        extracted_total += len(chunk)
                        if extracted_total > max_uncompressed:
                            raise ValueError("World archive exceeds maximum allowed uncompressed size")
                        dst.write(chunk)

    return get_world_info(server)
