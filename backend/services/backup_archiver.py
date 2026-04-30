"""
バックアップアーカイバ。

不具合②対応 (各タスク内部進捗の取得):
  ``create_archive`` / ``encrypt_file_with_progress`` / ``calculate_hashes``
  に進捗コールバック ``progress_cb(done_bytes, total_bytes)`` を追加し、
  通知センターのサブ進捗バーを駆動できるようにした。
  既存呼び出し (cb=None) は従来動作のまま。

不具合①対応:
  ライブバックアップ (save-off / save-all flush) は呼び出し側 (backup_runtime)
  の責務とする。アーカイバ自体は呼び出された時点で既にサーバー側のディスク書き込みが
  停止されている前提で動く。``_create_zip`` / ``_create_targz`` / ``_create_7z`` は
  従来通りファイルを open するが、ロック解除済みのため PermissionError は起きない。
"""
import hashlib
import os
import tarfile
import zipfile
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Tuple

import py7zr


# 進捗コールバック型: (done_bytes:int, total_bytes:int) -> None
ProgressCb = Optional[Callable[[int, int], None]]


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


def _total_size(items: List[Tuple[str, str]]) -> int:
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
    アーカイブを作成する。

    不具合②: ``progress_cb`` を受け取り、ファイル単位で done_bytes を通知する。
              cb は worker thread から呼ばれる (asyncio.to_thread) 想定で、
              呼び出し側は thread-safe な実装にしておくこと。
    """
    Path(os.path.dirname(archive_path)).mkdir(parents=True, exist_ok=True)
    if fmt == "zip":
        _create_zip(archive_path, level, items, progress_cb)
        return
    if fmt == "tar.gz":
        _create_targz(archive_path, items, progress_cb)
        return
    if fmt == "7z":
        _create_7z(archive_path, level, items, progress_cb)
        return
    raise ValueError(f"Unsupported backup format: {fmt}")


def calculate_hashes(file_path: str, progress_cb: ProgressCb = None) -> dict[str, str]:
    """
    MD5 / SHA256 を計算する。

    不具合②: progress_cb で読み取りバイト数を通知 (検証フェーズの内部進捗用)。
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
        with py7zr.SevenZipFile(archive_path, mode="r") as sz:
            return sz.test() is None
    return False


def _is_excluded(rel_path: str, excludes: List[str]) -> bool:
    norm = rel_path.replace("\\", "/").strip("/")
    return any(norm == item.strip("/") or norm.startswith(item.strip("/") + "/") for item in excludes)


def _emit(progress_cb: ProgressCb, done: int, total: int) -> None:
    if progress_cb is None:
        return
    try:
        progress_cb(done, total)
    except Exception:  # noqa: BLE001
        # 通知系の失敗で本体処理を倒さない
        pass


# ---------------------------------------------------------------------------
# zip / tar.gz / 7z 実装
# 不具合②:
#   いずれもファイル単位で done_bytes を加算し、progress_cb に通知する。
#   ファイル内部の細粒度ストリーミング進捗までは取らない (zip/7z の API では
#   実装が複雑になるため、ファイル境界で十分とする)。
# ---------------------------------------------------------------------------
def _create_zip(
    archive_path: str,
    level: int,
    items: List[Tuple[str, str]],
    progress_cb: ProgressCb,
) -> None:
    compression = zipfile.ZIP_STORED if level == 0 else zipfile.ZIP_DEFLATED
    kwargs = {} if level == 0 else {"compresslevel": level}
    total = _total_size(items)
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
    progress_cb: ProgressCb,
) -> None:
    total = _total_size(items)
    done = 0
    _emit(progress_cb, 0, total)
    with tarfile.open(archive_path, "w:gz") as tf:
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
    filters = [{"id": py7zr.FILTER_LZMA2, "preset": max(0, min(9, level))}]
    total = _total_size(items)
    done = 0
    _emit(progress_cb, 0, total)
    with py7zr.SevenZipFile(archive_path, "w", filters=filters) as sz:
        for file_path, rel in items:
            sz.write(file_path, rel)
            try:
                done += os.path.getsize(file_path)
            except OSError:
                pass
            _emit(progress_cb, done, total)
    _emit(progress_cb, total, total)
