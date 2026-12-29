# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Backup archiver collecting server files, filtering patterns, computing hashes, and building archives.
JA: サーバーファイルの収集、パターン除外、ハッシュ計算、およびアーカイブ作成を行うバックアップアーカイバ。
"""

import glob
import hashlib
import os
import tarfile
import zipfile
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from services import sevenzip
from services.path_safety import UPLOAD_ROOT_NAME, UnsafePathError, resolve_within

# EN: Progress callback signature: (done_bytes: int, total_bytes: int) -> None.
# JA: 進捗コールバック型: (done_bytes: int, total_bytes: int) -> None。
ProgressCb = Optional[Callable[[int, int], None]]

# EN: Basenames always excluded from backup collection, staging, and archive verification.
#     Minecraft session.lock is exclusively locked by a running server process and harmful to restore.
# JA: バックアップ収集・ステージング・アーカイブ検証のすべてで常に除外するファイル名集合。
#     Minecraft の session.lock は稼働中に OS レベルで排他ロックされ、リストア時にも有害なため対象外とする。
ALWAYS_SKIPPED_BASENAMES: frozenset[str] = frozenset({"session.lock"})

# EN: Known standard Minecraft server configuration/directory names considered for recommended profiles.
# JA: 推奨バックアッププロファイル作成時に実在確認を行う標準的なサーバー設定・ディレクトリ名一覧。
RECOMMENDED_STATIC_NAMES: frozenset[str] = frozenset(
    {
        "server.properties",
        "ops.json",
        "whitelist.json",
        "allowlist.json",
        "permissions.json",
        "banned-players.json",
        "banned-ips.json",
        "plugins",
        "mods",
        "config",
    }
)


def _is_always_skipped_basename(name: str) -> bool:
    """
    EN: Determine whether physical file basename must always be excluded from archives (e.g. session.lock).
    JA: session.lock 等、実体ファイル名でアーカイブから常に除外すべきかを判定する。
    """
    return name in ALWAYS_SKIPPED_BASENAMES


def _read_level_name(server_dir: str) -> Optional[str]:
    """
    EN: Read configured custom world name (level-name) from server.properties when safe and valid.
    JA: server.properties が存在する場合に安全な level-name 設定値を読み取る。
    """
    try:
        props_path = resolve_within(server_dir, "server.properties")
    except UnsafePathError:
        return None
    if not props_path.is_file():
        return None
    try:
        content = props_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("#", "!")):
            continue
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        if key.strip() != "level-name":
            continue
        level_name = val.strip()
        if (
            not level_name
            or level_name in {".", "..", "backups"}
            or "/" in level_name
            or "\\" in level_name
            or ".." in level_name
            or "\x00" in level_name
            or glob.has_magic(level_name)
        ):
            return None
        return level_name
    return None


def resolve_recommended_backup_targets(server_dir: str) -> List[str]:
    """
    EN: Resolve concrete existing top-level files and world directories for recommended backup profiles.
    JA: 推奨バックアッププロファイル向けにサーバーディレクトリ直下の実在ワールド・設定パス一覧を解決する。
    """
    if not server_dir or not os.path.isdir(server_dir):
        return []

    base_path = Path(server_dir).resolve()
    level_name = _read_level_name(str(base_path))
    world_exact_names = (
        {level_name, f"{level_name}_nether", f"{level_name}_the_end"}
        if level_name
        else set()
    )

    matches: list[tuple[bool, str]] = []
    try:
        with os.scandir(base_path) as it:
            for entry in it:
                name = entry.name
                if name in ("backups", UPLOAD_ROOT_NAME) or _is_always_skipped_basename(name):
                    continue
                try:
                    # EN: Ensure top-level symlinks do not resolve outside the server root directory.
                    # JA: 直下のシンボリックリンクがサーバールート外を指していないことを検証する。
                    resolve_within(base_path, name)
                except UnsafePathError:
                    continue
                try:
                    is_dir = entry.is_dir()
                    is_file = entry.is_file()
                except OSError:
                    continue
                if is_dir and (
                    name.startswith("world")
                    or name in world_exact_names
                    or name in RECOMMENDED_STATIC_NAMES
                ):
                    matches.append((True, name))
                elif is_file and name in RECOMMENDED_STATIC_NAMES:
                    matches.append((False, name))
    except OSError:
        return []

    matches.sort(key=lambda item: (not item[0], item[1].lower()))
    return [name for _, name in matches]


def _resolve_include_roots(base_path: Path, includes: List[str]) -> List[str]:
    """
    EN: Resolve include rules (concrete paths or globs) into safe existing root paths within base_path.
    JA: 対象パス指定（具体パスまたはグロブ）をサーバーディレクトリ配下の安全な実在ルートパス一覧へ展開する。
    """
    if not includes:
        return [str(base_path)]

    roots: list[str] = []
    seen_roots: set[str] = set()
    for raw_item in includes:
        norm = str(raw_item or "").replace("\\", "/").strip().strip("/")
        if not norm or "\x00" in norm or ".." in norm.split("/"):
            continue
        if norm == "backups" or norm.startswith("backups/"):
            continue

        if glob.has_magic(norm):
            matched_rels = sorted(
                glob.glob(norm, root_dir=str(base_path), recursive=False)
            )
            for rel_match in matched_rels:
                try:
                    cand = resolve_within(base_path, rel_match)
                    rel_parts = cand.relative_to(base_path).parts
                except (UnsafePathError, ValueError):
                    continue
                if not rel_parts or rel_parts[0] == "backups":
                    continue
                cand_str = str(cand)
                if cand_str not in seen_roots and cand.exists():
                    roots.append(cand_str)
                    seen_roots.add(cand_str)
            continue

        try:
            cand = resolve_within(base_path, norm)
        except UnsafePathError:
            continue
        cand_str = str(cand)
        if cand_str not in seen_roots and cand.exists():
            roots.append(cand_str)
            seen_roots.add(cand_str)

    return roots


def preset_to_level(preset: str) -> int:
    mapping = {
        "none": 0,
        "store": 0,
        "low": 2,
        "medium": 5,
        "high": 7,
        "max": 9,
    }
    return mapping.get(preset or "medium", 5)


def resolve_level(mode: str, preset: str, custom_level: int) -> int:
    if mode == "custom":
        return max(0, min(9, int(custom_level)))
    return preset_to_level(preset)


def collect_backup_items(server_dir: str, includes: List[str], excludes: List[str]) -> List[Tuple[str, str]]:
    """
    EN: Collect eligible server backup files returning list of (absolute_path, relative_path) tuples.
    JA: 対象サーバーファイルを収集し、(絶対パス, 相対パス) タプルのリストを返す。
    """
    base_path = Path(server_dir).resolve()
    base_dir = str(base_path)
    roots = _resolve_include_roots(base_path, includes)
    items: list[tuple[str, str]] = []
    seen: set[str] = set()
    for root in roots:
        if not os.path.exists(root):
            continue
        if os.path.isfile(root):
            base = os.path.basename(root)
            # EN: Skip locked session files even when specified directly in include paths.
            # JA: session.lock 自体が直接指定された場合でも安全のため収集対象から除外する。
            if _is_always_skipped_basename(base):
                continue
            rel = os.path.relpath(root, base_dir).replace("\\", "/")
            if _is_excluded(rel, excludes) or rel in seen:
                continue
            items.append((root, rel))
            seen.add(rel)
            continue
        for current_root, dirs, files in os.walk(root):
            rel_root = os.path.relpath(current_root, base_dir).replace("\\", "/")
            dirs[:] = [d for d in dirs if d not in ("backups", UPLOAD_ROOT_NAME)]
            dirs[:] = [d for d in dirs if not _is_excluded(f"{rel_root}/{d}".strip("./"), excludes)]
            for file_name in files:
                if _is_always_skipped_basename(file_name):
                    continue
                full = os.path.join(current_root, file_name)
                rel = os.path.relpath(full, base_dir).replace("\\", "/")
                if _is_excluded(rel, excludes) or rel in seen:
                    continue
                items.append((full, rel))
                seen.add(rel)
    items.sort(key=lambda item: item[1])
    return items


def total_size(items: List[Tuple[str, str]]) -> int:
    total = 0
    for path, _ in items:
        try:
            total += os.path.getsize(path)
        except OSError:
            pass
    return max(total, 1)  # 0 除算回避


def create_archive(
    server_dir: str,
    archive_path: str,
    fmt: str,
    level: int,
    items: List[Tuple[str, str]],
    progress_cb: ProgressCb = None,
) -> None:
    """
    EN: Build a backup archive from pre-staged snapshot items while reporting byte-level progress.
    JA: ステージング済みの静止点ファイル群からアーカイブを作成し、ファイル単位で進捗を通知する。
    """
    Path(os.path.dirname(archive_path)).mkdir(parents=True, exist_ok=True)
    if fmt == "zip":
        _create_zip(archive_path, level, items, progress_cb)
        return
    if fmt == "tar.gz":
        _create_targz(archive_path, items, progress_cb, level=level)
        return
    if fmt == "7z":
        _create_7z(archive_path, level, items, progress_cb)
        return
    raise ValueError(f"Unsupported backup format: {fmt}")


def calculate_hashes(file_path: str, progress_cb: ProgressCb = None) -> dict[str, str]:
    """
    EN: Compute MD5 and SHA-256 hexadecimal digests for archive integrity verification.
    JA: アーカイブ整合性検証用に MD5 および SHA-256 16進ダイジェストを計算する。
    """
    md5_hash = hashlib.md5()
    sha256_hash = hashlib.sha256()
    total = 0
    try:
        total = os.path.getsize(file_path)
    except OSError:
        total = 0
    total = max(total, 1)
    done = 0
    with open(file_path, "rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            md5_hash.update(block)
            sha256_hash.update(block)
            done += len(block)
            if progress_cb:
                try:
                    progress_cb(done, total)
                except Exception:  # noqa: BLE001
                    pass
    return {"md5": md5_hash.hexdigest(), "sha256": sha256_hash.hexdigest()}


def verify_archive_integrity(archive_path: str, fmt: str) -> bool:
    if fmt == "zip":
        with zipfile.ZipFile(archive_path, "r") as zf:
            return zf.testzip() is None
    if fmt == "tar.gz":
        with tarfile.open(archive_path, "r:gz") as tf:
            tf.getmembers()
            return True
    if fmt == "7z":
        return sevenzip.test(archive_path)
    return False


# EN: Archive content inspection and manifest cross-verification helpers.
# JA: 対象ファイル一覧と実アーカイブ内容を照合するための検証ヘルパー。
def _list_archive_entries(archive_path: str, fmt: str) -> dict[str, int]:
    """
    EN: Inspect archive contents returning dictionary of normalized relative paths and uncompressed sizes.
    JA: アーカイブ内部エントリを検査し、正規化相対パスと非圧縮バイトサイズの辞書を返す。
    """
    entries: dict[str, int] = {}
    if fmt == "zip":
        with zipfile.ZipFile(archive_path, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                key = info.filename.replace("\\", "/").lstrip("/")
                entries[key] = int(info.file_size)
        return entries
    if fmt == "tar.gz":
        with tarfile.open(archive_path, "r:gz") as tf:
            for member in tf.getmembers():
                if not member.isfile():
                    continue
                key = member.name.replace("\\", "/").lstrip("/")
                entries[key] = int(member.size)
        return entries
    if fmt == "7z":
        for info in sevenzip.list_entries(archive_path):
            name = str(info.get("name", ""))
            if not name or bool(info.get("is_dir", False)) or name.endswith("/"):
                continue
            key = name.replace("\\", "/").lstrip("/")
            entries[key] = int(info.get("size", -1))
        return entries
    return entries


def verify_archive_contents(
    archive_path: str,
    fmt: str,
    expected: List[Tuple[str, int]],
) -> dict:
    """
    EN: Compare staged target manifest (rel, size) entries against written archive contents.
    JA: 事前確定した対象ファイル一覧 (rel, size) と実アーカイブ内容を突き合わせて欠損・サイズ不一致を検証する。
    """
    actual = _list_archive_entries(archive_path, fmt)
    actual_norm = {k.replace("\\", "/").lstrip("/"): v for k, v in actual.items()}

    missing: list[str] = []
    size_mismatch: list[tuple[str, int, int]] = []
    found = 0

    for rel, exp_size in expected:
        # EN: Always ignore excluded lock files so they are never reported as missing archive entries.
        # JA: 常時除外対象のファイルが万一入力に含まれても欠損扱いにはしない。
        if _is_always_skipped_basename(os.path.basename(rel)):
            continue
        key = rel.replace("\\", "/").lstrip("/")
        if key not in actual_norm:
            missing.append(rel)
            continue
        found += 1
        got_size = actual_norm[key]
        if exp_size > 0 and got_size >= 0 and got_size != exp_size:
            size_mismatch.append((rel, int(exp_size), int(got_size)))

    return {
        "ok": (not missing) and (not size_mismatch),
        "missing": missing,
        "size_mismatch": size_mismatch,
        "expected_count": len(expected),
        "found_count": found,
    }


def _is_excluded(rel_path: str, excludes: List[str]) -> bool:
    norm = rel_path.replace("\\", "/").strip("/")
    return any(norm == item.strip("/") or norm.startswith(item.strip("/") + "/") for item in excludes)


def _emit(progress_cb: ProgressCb, done: int, total: int) -> None:
    if progress_cb is None:
        return
    try:
        progress_cb(done, total)
    except Exception:  # noqa: BLE001
        # EN: Never abort archiving when a progress UI listener throws.
        # JA: 進捗通知コールバックの例外でアーカイブ作成本体を中断しない。
        pass


# EN: Archive format writers reporting cumulative byte progress on each completed file boundary.
# JA: ファイル境界ごとに累積バイト数の進捗を通知しながら各形式のアーカイブを作成する実装群。
def _create_zip(
    archive_path: str,
    level: int,
    items: List[Tuple[str, str]],
    progress_cb: ProgressCb,
) -> None:
    compression = zipfile.ZIP_STORED if level == 0 else zipfile.ZIP_DEFLATED
    kwargs = {} if level == 0 else {"compresslevel": level}
    total = total_size(items)
    done = 0
    _emit(progress_cb, 0, total)
    with zipfile.ZipFile(archive_path, "w", compression=compression, **kwargs) as zf:
        for file_path, rel in items:
            zf.write(file_path, rel)
            try:
                done += os.path.getsize(file_path)
            except OSError:
                pass
            _emit(progress_cb, done, total)
    _emit(progress_cb, total, total)


def _create_targz(
    archive_path: str,
    items: List[Tuple[str, str]],
    progress_cb: ProgressCb = None,
    *,
    level: int = 6,
) -> None:
    comp_level = max(0, min(9, int(level)))
    total = total_size(items)
    done = 0
    _emit(progress_cb, 0, total)
    with tarfile.open(archive_path, "w:gz", compresslevel=comp_level) as tf:
        for file_path, rel in items:
            tf.add(file_path, arcname=rel)
            try:
                done += os.path.getsize(file_path)
            except OSError:
                pass
            _emit(progress_cb, done, total)
    _emit(progress_cb, total, total)


def _create_7z(
    archive_path: str,
    level: int,
    items: List[Tuple[str, str]],
    progress_cb: ProgressCb,
) -> None:
    total = total_size(items)
    _emit(progress_cb, 0, total)
    sevenzip.create(archive_path, level, items)
    # Both py7zr and the Termux 7zip CLI report only archive-level completion.
    _emit(progress_cb, total, total)


__all__ = [
    "ProgressCb",
    "ALWAYS_SKIPPED_BASENAMES",
    "RECOMMENDED_STATIC_NAMES",
    "preset_to_level",
    "resolve_level",
    "resolve_recommended_backup_targets",
    "collect_backup_items",
    "create_archive",
    "calculate_hashes",
    "total_size",
    "verify_archive_integrity",
    "verify_archive_contents",
]
