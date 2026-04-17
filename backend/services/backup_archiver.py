import hashlib
import os
import tarfile
import zipfile
from pathlib import Path
from typing import Iterable, List, Tuple

import py7zr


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
    roots: Iterable[str]
    if includes:
        roots = [os.path.join(server_dir, item) for item in includes]
    else:
        roots = [server_dir]
    items: list[tuple[str, str]] = []
    seen: set[str] = set()
    for root in roots:
        if not os.path.exists(root):
            continue
        if os.path.isfile(root):
            rel = os.path.relpath(root, server_dir).replace("\\", "/")
            if _is_excluded(rel, excludes) or rel in seen:
                continue
            items.append((root, rel))
            seen.add(rel)
            continue
        for current_root, dirs, files in os.walk(root):
            rel_root = os.path.relpath(current_root, server_dir).replace("\\", "/")
            dirs[:] = [d for d in dirs if d != "backups"]
            dirs[:] = [d for d in dirs if not _is_excluded(f"{rel_root}/{d}".strip("./"), excludes)]
            for file_name in files:
                full = os.path.join(current_root, file_name)
                rel = os.path.relpath(full, server_dir).replace("\\", "/")
                if _is_excluded(rel, excludes) or rel in seen:
                    continue
                items.append((full, rel))
                seen.add(rel)
    items.sort(key=lambda item: item[1])
    return items


def create_archive(server_dir: str, archive_path: str, fmt: str, level: int, items: List[Tuple[str, str]]) -> None:
    Path(os.path.dirname(archive_path)).mkdir(parents=True, exist_ok=True)
    if fmt == "zip":
        _create_zip(archive_path, level, items)
        return
    if fmt == "tar.gz":
        _create_targz(archive_path, items)
        return
    if fmt == "7z":
        _create_7z(archive_path, level, items)
        return
    raise ValueError(f"Unsupported backup format: {fmt}")


def calculate_hashes(file_path: str) -> dict[str, str]:
    md5_hash = hashlib.md5()
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            md5_hash.update(block)
            sha256_hash.update(block)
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
        with py7zr.SevenZipFile(archive_path, mode="r") as sz:
            return sz.test() is None
    return False


def _is_excluded(rel_path: str, excludes: List[str]) -> bool:
    norm = rel_path.replace("\\", "/").strip("/")
    return any(norm == item.strip("/") or norm.startswith(item.strip("/") + "/") for item in excludes)


def _create_zip(archive_path: str, level: int, items: List[Tuple[str, str]]) -> None:
    compression = zipfile.ZIP_STORED if level == 0 else zipfile.ZIP_DEFLATED
    kwargs = {} if level == 0 else {"compresslevel": level}
    with zipfile.ZipFile(archive_path, "w", compression=compression, **kwargs) as zf:
        for file_path, rel in items:
            zf.write(file_path, rel)


def _create_targz(archive_path: str, items: List[Tuple[str, str]]) -> None:
    with tarfile.open(archive_path, "w:gz") as tf:
        for file_path, rel in items:
            tf.add(file_path, arcname=rel)


def _create_7z(archive_path: str, level: int, items: List[Tuple[str, str]]) -> None:
    filters = [{"id": py7zr.FILTER_LZMA2, "preset": max(0, min(9, level))}]
    with py7zr.SevenZipFile(archive_path, "w", filters=filters) as sz:
        for file_path, rel in items:
            sz.write(file_path, rel)
