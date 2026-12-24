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
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Tuple

from core.config import settings
from core.logging import get_logger

from services.path_safety import UnsafePathError, ensure_no_symlink_ancestors, resolve_within
from services.world_reset.engine import (
    MANIFEST_NAME,
    MODE_TERRAIN,
    ResetPlan,
    build_plan,
    create_backup,
    execute_reset,
    read_manifest,
    recover_interrupted,
    replace_paths,
)
from services.world_reset.errors import WorldResetError
from services.world_reset.layout import (
    NETHER,
    OVERWORLD,
    THE_END,
    WorldLayout,
    detect_layout,
    read_properties,
    supports_worlds,
)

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


def _folder_backup(server: Any, label: str, rel: str) -> None:
    """
    EN: Archive one existing folder, with verification, before it is replaced.
    JA: 差し替え対象の既存フォルダ 1 件を、検証つきで退避する。
    """
    plan = ResetPlan(detect_layout(server), MODE_TERRAIN, (label,), (rel,))
    create_backup(plan, server.id, label, _get_reset_backup_dir())


def _empty_world_info(*, is_proxy: bool) -> Dict[str, Any]:
    return {
        "has_worlds": not is_proxy,
        "is_proxy": is_proxy,
        "level_name": "",
        "seed": None,
        "level_seed": None,
        "dimensions": [],
        "total_size_mb": 0.0,
    }


def get_world_info(server) -> Dict[str, Any]:
    """
    EN: Inspect server directory and resolve dimensions, sizes, and seed information.
    JA: サーバーディレクトリを調査し、ディメンション構成、容量、シード値情報を解決する。
    """
    if not supports_worlds(getattr(server, "server_type", "")):
        return _empty_world_info(is_proxy=True)
    if not os.path.isdir(getattr(server, "directory", "") or ""):
        return _empty_world_info(is_proxy=False)

    layout = detect_layout(server)
    seed = layout.seed or read_properties(layout.server_dir).get("level-seed") or None
    names = {OVERWORLD: "Overworld", NETHER: "Nether", THE_END: "The End"}
    if layout.is_bedrock:
        names = {OVERWORLD: "Bedrock World"}
    dimensions: List[Dict[str, Any]] = []
    for dimension_id, name in names.items():
        target = layout.target(dimension_id)
        root = target.root if target else ""
        if not root and dimension_id == OVERWORLD:
            root = f"{layout.world_root}/dimensions/minecraft/overworld" if layout.modern else layout.world_root
        path = str(layout.server_dir / root) if root else ""
        size_bytes = _dir_size_bytes(path) if path else 0
        dimensions.append(
            {
                "id": dimension_id,
                "name": name,
                "path": path,
                "exists": bool(path) and os.path.isdir(path),
                "size_bytes": size_bytes,
                "size_mb": round(size_bytes / (1024 * 1024), 2),
                "resettable": target is not None and bool(target.paths) and dimension_id not in layout.ambiguous,
            }
        )
    total_bytes = sum(_dir_size_bytes(str(layout.server_dir / root)) for root in layout.level_roots)
    return {
        "has_worlds": True,
        "is_proxy": False,
        "level_name": layout.level_name,
        "seed": seed,
        "level_seed": seed,
        "dimensions": dimensions,
        "total_size_mb": round(total_bytes / (1024 * 1024), 2),
    }


def reset_dimension(server, dimension_id: str) -> Dict[str, Any]:
    """
    EN: Erase the terrain of one dimension after a verified backup; the seed and player data stay in place.
    JA: 検証済みの退避を作成してから、1 つの次元の地形を消去する。シード値とプレイヤーデータは維持する。
    """
    if not supports_worlds(getattr(server, "server_type", "")):
        raise ValueError("Proxy servers do not have dimensions to reset")
    _ensure_server_stopped(server)
    recover_interrupted(server.directory)
    plan = build_plan(server, mode=MODE_TERRAIN, targets=(dimension_id,))
    result = execute_reset(
        plan, server_id=server.id, job_id=uuid.uuid4().hex, label=dimension_id, backup_dir=_get_reset_backup_dir()
    )
    logger.info("Reset dimension %s on server %s (backup: %s)", dimension_id, server.id, result.backup_path)
    return {
        "dimension_id": dimension_id,
        "backup_archive": result.backup_path,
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
        rel = Path(dest_dir).relative_to(Path(server_dir).resolve()).as_posix()
        if os.path.isdir(dest_dir):
            _folder_backup(server, "world_pre_import", rel)
        replace_paths(server_dir, uuid.uuid4().hex, [(Path(staging_dir), rel)])
    except Exception:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise
    return get_world_info(server)


def _safe_extract_world_zip(
    archive_source: bytes | str | Path, dest_dir: str, *, skip_session_lock: bool, strip_prefix: bool = True
) -> None:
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
        if strip_prefix and level_dat_entry and "/" in level_dat_entry:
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
            if not fname or "\x00" in fname or fname == MANIFEST_NAME:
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

    recover_interrupted(server.directory)
    layout = detect_layout(server)
    manifest = read_manifest(backup_path)
    if manifest is not None:
        restored = _restore_manifest(server, layout, backup_path, manifest)
    else:
        restored = _restore_single_folder(server, layout, backup_path, base_name)
    return {
        **get_world_info(server),
        "restored_dimension": restored,
        "filename": base_name,
    }


def _backup_label(server_id: str, base_name: str) -> str:
    stem = base_name[len(f"{server_id}_") : -4]
    match = re.match(r"^(.+)_\d{8}_\d{6}$", stem)
    return match.group(1) if match else stem


def _restore_manifest(server: Any, layout: WorldLayout, backup_path: str, manifest: Dict[str, Any]) -> str:
    """
    EN: Put back every path recorded in the manifest, keeping a backup of what is there now.
    JA: マニフェストに記録された全パスを元に戻す。現在の内容は先に退避する。
    """
    paths = [str(rel) for rel in manifest["paths"]]
    same_format = True
    if manifest.get("mode") == MODE_TERRAIN and not layout.is_bedrock:
        saved_modern = any(rel.startswith(f"{layout.world_root}/dimensions/minecraft/") for rel in paths)
        legacy_folders = any((layout.server_dir / layout.world_root / name).is_dir() for name in ("region", "playerdata"))
        same_format = not legacy_folders if saved_modern else not layout.modern
    if (manifest.get("edition"), manifest.get("level_name")) != (layout.edition, layout.level_name) or not same_format:
        raise WorldResetError("backup_layout_mismatch")

    existing = tuple(rel for rel in paths if (layout.server_dir / rel).exists())
    level_seed = manifest.get("level_seed")
    label = _backup_label(server.id, os.path.basename(backup_path)).removeprefix("pre_restore_")
    staging = Path(tempfile.mkdtemp(prefix=".world_restore_", dir=layout.server_dir))
    try:
        _safe_extract_world_zip(backup_path, str(staging), skip_session_lock=True, strip_prefix=False)
        if existing:
            plan = ResetPlan(layout, str(manifest["mode"]), (label,), existing, level_seed=level_seed)
            create_backup(plan, server.id, f"pre_restore_{label}", _get_reset_backup_dir())
        replace_paths(
            server.directory, uuid.uuid4().hex, [(staging / rel, rel) for rel in paths], level_seed=level_seed
        )
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return label


def _restore_single_folder(server: Any, layout: WorldLayout, backup_path: str, base_name: str) -> str:
    """
    EN: Restore an archive that holds one folder without a manifest, choosing its place from its contents.
    JA: マニフェストを持たない単一フォルダ形式の ZIP を、内容から復元先を判断して復元する。
    """
    label = _backup_label(server.id, base_name).removeprefix("pre_restore_")
    target_id = OVERWORLD if label.startswith("world_pre_import") else label
    if target_id == OVERWORLD:
        rel = layout.world_root
    elif target_id in (NETHER, THE_END) and not layout.is_bedrock:
        suffix, folder = ("_nether", "DIM-1") if target_id == NETHER else ("_the_end", "DIM1")
        with zipfile.ZipFile(backup_path) as archive:
            is_sibling = any(name.replace("\\", "/").startswith(f"{folder}/") for name in archive.namelist())
        if layout.modern:
            raise WorldResetError("backup_layout_mismatch")
        rel = f"{layout.world_root}{suffix}" if is_sibling else f"{layout.world_root}/{folder}"
    else:
        raise WorldResetError("backup_layout_mismatch")

    dest = layout.server_dir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = tempfile.mkdtemp(prefix=".world_restore_", dir=dest.parent)
    try:
        _safe_extract_world_zip(
            backup_path, staging, skip_session_lock=True, strip_prefix=target_id == OVERWORLD
        )
        if dest.is_dir():
            _folder_backup(server, f"pre_restore_{target_id}", rel)
        replace_paths(server.directory, uuid.uuid4().hex, [(Path(staging), rel)])
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return target_id
