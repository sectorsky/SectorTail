# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server file management service providing secure file operations, reading, writing, and encoding support.
JA: 安全なファイル操作、閲覧、保存、およびエンコーディング変換を提供するサーバーファイル管理サービス。
"""

import asyncio
import logging
import os
import shutil
import stat
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import List

import aiofiles
from core.config import settings

from services import sevenzip
from services.path_safety import (
    UnsafePathError,
    is_work_folder,
    resolve_within,
    safe_extract_tar,
    safe_extract_zip,
)

logger = logging.getLogger(__name__)

# EN: Maximum allowed size (5 MB) for inline text file editing in the web editor.
# JA: Web コードエディタでのテキスト読み込み許可上限サイズ（5 MB）。
MAX_EDITOR_READ_BYTES = 5 * 1024 * 1024


class FileTooLargeError(ValueError):
    """
    EN: Exception raised when a target file exceeds the maximum allowed editor read size.
    JA: エディタ読み込みの上限ファイルサイズを超過した際に送出される例外。
    """


class BinaryFileError(ValueError):
    """
    EN: Exception raised when a target file appears to contain binary content unsuited for text editing.
    JA: テキスト編集に適さないバイナリデータと判定された際に送出される例外。
    """


def safe_path(base: str, rel: str) -> str:
    """
    EN: Resolve relative path safely within base directory delegating to path safety utilities.
    JA: パストラバーサル対策ユーティリティへ委譲し、ベースディレクトリ配下に安全にパスを解決する。
    """
    resolved = resolve_within(base, rel)
    parts = resolved.relative_to(Path(base).resolve()).parts
    if parts and is_work_folder(parts[0]):
        raise UnsafePathError(f"Working folder is not accessible: {rel}")
    return str(resolved)


async def list_directory(base: str, rel_path: str = "") -> List[dict]:
    path = safe_path(base, rel_path)
    if not os.path.exists(path):
        return []
    # EN: A folder can hold hundreds of thousands of files. Reading it must not keep every other request waiting.
    # JA: フォルダには数十万のファイルが入ることがある。読み取りの間、ほかのリクエストをすべて待たせてはならない。
    return await asyncio.to_thread(_list_directory, base, path)


def _list_directory(base: str, path: str) -> List[dict]:
    at_base = Path(path) == Path(base).resolve()
    folder = os.path.relpath(path, base).replace("\\", "/")
    prefix = "" if folder == "." else f"{folder}/"
    items = []
    with os.scandir(path) as entries:
        for entry in entries:
            if at_base and is_work_folder(entry.name):
                continue
            st = entry.stat(follow_symlinks=False)
            is_dir = entry.is_dir(follow_symlinks=False)
            items.append(
                {
                    "name": entry.name,
                    "path": f"{prefix}{entry.name}",
                    "is_dir": is_dir,
                    "size": st.st_size if entry.is_file(follow_symlinks=False) else 0,
                    "modified": st.st_mtime,
                }
            )
    items.sort(key=lambda x: (not x["is_dir"], x["name"].lower()))
    return items


# EN: Allowlist of character encodings supported by editor transcoding helpers via standard-library codecs.
# JA: エディタの文字コード変換で許可するエンコーディング許可リスト（OS 非依存の標準 codecs で正規化検証）。
_ALLOWED_ENCODINGS = {
    "utf-8",
    "utf-8-sig",
    "utf-16",
    "utf-16-le",
    "utf-16-be",
    "shift_jis",
    "cp932",
    "euc_jp",
    "iso2022_jp",
    "latin-1",
    "ascii",
}


def _normalize_encoding(encoding: str) -> str:
    """
    EN: Validate and normalize character encoding name, raising ValueError if unsupported.
    JA: 文字エンコーディング名を検証・正規化し、非対応の場合は ValueError を送出する。
    """
    import codecs

    raw = (encoding or "utf-8").strip().lower().replace("_", "-")
    try:
        canonical = codecs.lookup(raw).name
    except LookupError:
        raise ValueError(f"unsupported encoding: {encoding}") from None
    # エイリアス (cp932 -> cp932, shift-jis -> shift_jis 等) を許可リストで照合
    aliases = {raw, canonical, canonical.replace("_", "-")}
    if aliases & _ALLOWED_ENCODINGS or raw in _ALLOWED_ENCODINGS:
        return canonical
    raise ValueError(f"unsupported encoding: {encoding}")


async def read_file(base: str, rel_path: str, encoding: str = "utf-8") -> str:
    """
    EN: Read a UTF-8 or transcoded text file after checking size limits and rejecting binary payloads.
    JA: 上限サイズ（5 MB）およびバイナリ判定を検証した上でテキストファイル内容をデコードして読み込む。
    """
    path = safe_path(base, rel_path)
    if not os.path.isfile(path):
        raise FileNotFoundError(rel_path)
    file_size = os.path.getsize(path)
    if file_size > MAX_EDITOR_READ_BYTES:
        raise FileTooLargeError(f"File exceeds {MAX_EDITOR_READ_BYTES} bytes limit")
    async with aiofiles.open(path, "rb") as bf:
        sample = await bf.read(8192)
    if b"\x00" in sample:
        raise BinaryFileError("Binary file detected")
    enc = _normalize_encoding(encoding)
    async with aiofiles.open(path, "r", encoding=enc, errors="replace") as f:
        return await f.read()


async def search_files(
    base: str,
    query: str,
    rel_path: str = "",
    *,
    max_results: int = 200,
    max_depth: int = 8,
) -> List[dict]:
    """
    EN: Recursively search filenames within a base directory using bounded depth, result limits, and symlink safety.
    JA: 深さ上限・件数上限・シンボリックリンク境界チェックを伴いながらサーバー配下を再帰検索する。
    """
    needle = (query or "").strip().lower()
    if not needle:
        return []
    start_dir = safe_path(base, rel_path)
    if not os.path.isdir(start_dir):
        return []

    base_real = os.path.realpath(base)
    cap = max(1, min(int(max_results), 500))
    depth_cap = max(1, min(int(max_depth), 16))

    def _walk() -> List[dict]:
        matches: List[dict] = []
        stack: list[tuple[str, int]] = [(start_dir, 0)]
        while stack and len(matches) < cap:
            cur_dir, depth = stack.pop()
            if depth > depth_cap:
                continue
            try:
                with os.scandir(cur_dir) as it:
                    entries = sorted(it, key=lambda e: e.name.lower(), reverse=True)
            except OSError:
                continue
            for entry in entries:
                if cur_dir == base_real and is_work_folder(entry.name):
                    continue
                try:
                    if entry.is_symlink():
                        target_real = os.path.realpath(entry.path)
                        if not (target_real == base_real or target_real.startswith(base_real + os.sep)):
                            continue
                    is_dir = entry.is_dir(follow_symlinks=False)
                    stat = entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                if needle in entry.name.lower():
                    matches.append(
                        {
                            "name": entry.name,
                            "path": os.path.relpath(entry.path, base).replace("\\", "/"),
                            "is_dir": is_dir,
                            "size": 0 if is_dir else stat.st_size,
                            "modified": stat.st_mtime,
                        }
                    )
                    if len(matches) >= cap:
                        break
                if is_dir and depth < depth_cap:
                    stack.append((entry.path, depth + 1))
        matches.sort(key=lambda x: (not x["is_dir"], x["path"].lower()))
        return matches

    return await asyncio.to_thread(_walk)


def _ensure_non_root(base: str, target: str) -> None:
    """
    EN: Raise UnsafePathError if target resolves to the base root directory itself.
    JA: 対象パスがベースルートディレクトリそのものを指す場合、破壊防止のため UnsafePathError を送出する。
    """
    if Path(target).resolve() == Path(base).resolve():
        raise UnsafePathError("Cannot operate directly on base root directory")


def _copy_tree_without_symlinks(src_dir: str, dst_dir: str, src_base: str) -> None:
    """
    EN: Copy directory subtree without following symbolic links or copying special device files.
    JA: シンボリックリンクを追従・コピーせず特殊デバイスも除外しながらディレクトリツリーを安全に複製する。
    """
    src_root_p = Path(src_base).resolve()
    os.makedirs(dst_dir, exist_ok=True)
    for root, dirs, files in os.walk(src_dir, followlinks=False):
        rel_root = os.path.relpath(root, src_dir)
        cur_dst = dst_dir if rel_root == "." else os.path.join(dst_dir, rel_root)
        os.makedirs(cur_dst, exist_ok=True)
        # EN: Prune symlinked subdirectories before recursion.
        # JA: 再帰走査前にシンボリックリンクのサブディレクトリを除外する。
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(root, d))]
        for fname in files:
            sfile = os.path.join(root, fname)
            if os.path.islink(sfile):
                continue
            try:
                st = os.lstat(sfile)
                if not stat.S_ISREG(st.st_mode):
                    continue
                Path(sfile).resolve().relative_to(src_root_p)
            except (OSError, ValueError):
                continue
            shutil.copy2(sfile, os.path.join(cur_dst, fname), follow_symlinks=False)


def _walk_safe_files(base: str, rel_paths: List[str]):
    """
    EN: Yield (file_path, arcname) pairs within base while strictly excluding symlinks and boundary escapes.
    JA: ベースディレクトリ配下からシンボリックリンクや境界外参照を厳格に除外して (実パス, アーカイブ名) を列挙する。
    """
    base_p = Path(base).resolve()
    for rel in rel_paths:
        src = safe_path(base, rel)
        if os.path.islink(src):
            continue
        if os.path.isdir(src):
            for root, dirs, files in os.walk(src, followlinks=False):
                dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(root, d))]
                for file in files:
                    file_path = os.path.join(root, file)
                    if os.path.islink(file_path):
                        continue
                    try:
                        st = os.lstat(file_path)
                        if not stat.S_ISREG(st.st_mode):
                            continue
                        Path(file_path).resolve().relative_to(base_p)
                    except (OSError, ValueError):
                        continue
                    arcname = os.path.relpath(file_path, os.path.dirname(src)).replace("\\", "/")
                    yield file_path, arcname
        elif os.path.isfile(src):
            try:
                st = os.lstat(src)
                if not stat.S_ISREG(st.st_mode):
                    continue
                Path(src).resolve().relative_to(base_p)
            except (OSError, ValueError):
                continue
            yield src, os.path.basename(src)


async def chmod_path(base: str, rel_path: str, mode: int) -> str:
    """
    EN: Update POSIX file permissions (chmod) up to 0o777 on Unix hosts and reject special bits or root mutations.
    JA: POSIX ホスト上のファイル/ディレクトリ権限を 0o777 以下で変更する（特殊ビットやルート自体への適用を拒否）。
    """
    if os.name == "nt":
        raise NotImplementedError("chmod is only supported on POSIX systems")
    if not 0 <= int(mode) <= 0o777:
        raise ValueError("Invalid permission mode")
    target = safe_path(base, rel_path)
    _ensure_non_root(base, target)
    if not os.path.exists(target):
        raise FileNotFoundError(rel_path)
    await asyncio.to_thread(os.chmod, target, int(mode))
    return oct(int(mode) & 0o777)


async def write_file(base: str, rel_path: str, content: str, encoding: str = "utf-8"):
    path = safe_path(base, rel_path)
    _ensure_non_root(base, path)
    # EN: Normalize and validate target character encoding before persisting content.
    # JA: 指定文字コードを検証・正規化した上でファイル内容を書き込む。
    enc = _normalize_encoding(encoding)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    async with aiofiles.open(path, "w", encoding=enc) as f:
        await f.write(content)


async def delete_path(base: str, rel_path: str) -> bool:
    cleaned = str(rel_path or "").strip()
    if not cleaned or "\x00" in cleaned:
        raise UnsafePathError("Refusing to delete empty or NUL path")
    # EN: Inspect raw unresolved candidate first so symlinks inside base are unlinked rather than dereferenced.
    # JA: ベース配下のシンボリックリンクは実体側を再帰削除せずリンク自体を解除するため先にリンク判定を行う。
    raw_candidate = os.path.normpath(os.path.join(base, cleaned))
    base_p = Path(base).resolve()
    raw_parts = [p for p in cleaned.replace("\\", "/").split("/") if p not in ("", ".")]
    if not raw_parts:
        raise UnsafePathError("Cannot delete base root directory")
    if ".." not in raw_parts and os.path.islink(raw_candidate):
        parent_real = Path(os.path.dirname(raw_candidate)).resolve()
        parent_real.relative_to(base_p)
        os.unlink(raw_candidate)
        return True

    path = safe_path(base, cleaned)
    _ensure_non_root(base, path)
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"Delete error: {e}")
        return False


async def move_path(base: str, src_rel: str, dst_rel: str) -> bool:
    src = safe_path(base, src_rel)
    dst = safe_path(base, dst_rel)
    _ensure_non_root(base, src)
    _ensure_non_root(base, dst)
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"Move error: {e}")
        return False


async def copy_path(base: str, src_rel: str, dst_rel: str) -> bool:
    src = safe_path(base, src_rel)
    dst = safe_path(base, dst_rel)
    _ensure_non_root(base, src)
    _ensure_non_root(base, dst)
    if os.path.islink(src):
        return False
    try:
        if os.path.isdir(src):
            await asyncio.to_thread(_copy_tree_without_symlinks, src, dst, base)
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst, follow_symlinks=False)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"Copy error: {e}")
        return False


async def create_directory(base: str, rel_path: str) -> bool:
    path = safe_path(base, rel_path)
    _ensure_non_root(base, path)
    try:
        os.makedirs(path, exist_ok=True)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"Mkdir error: {e}")
        return False


async def transfer_between_servers(
    src_base: str, dst_base: str, src_rel: str, dst_rel: str, operation: str = "copy"
) -> bool:
    """
    EN: Copy or move a validated file or directory tree safely between server directories without following symlinks.
    JA: シンボリックリンクを追従せずにサーバーディレクトリ間でファイル/ディレクトリを安全にコピーまたは移動する。
    """
    src = safe_path(src_base, src_rel)
    dst = safe_path(dst_base, dst_rel)
    _ensure_non_root(src_base, src)
    _ensure_non_root(dst_base, dst)
    if os.path.islink(src):
        return False
    try:
        if os.path.isdir(src):
            if operation == "copy":
                await asyncio.to_thread(_copy_tree_without_symlinks, src, dst, src_base)
            else:
                shutil.move(src, dst)
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if operation == "copy":
                shutil.copy2(src, dst, follow_symlinks=False)
            else:
                shutil.move(src, dst)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"Transfer error: {e}")
        return False


async def rename_path(base: str, old_rel: str, new_name: str) -> bool:
    cleaned_new = str(new_name or "").strip()
    if (
        not cleaned_new
        or cleaned_new in {".", ".."}
        or "/" in cleaned_new
        or "\\" in cleaned_new
        or "\x00" in cleaned_new
    ):
        raise UnsafePathError("Invalid target rename filename")
    old_path = safe_path(base, old_rel)
    _ensure_non_root(base, old_path)
    new_path = safe_path(base, os.path.join(os.path.dirname(old_rel), cleaned_new))
    _ensure_non_root(base, new_path)
    try:
        os.rename(old_path, new_path)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"Rename error: {e}")
        return False


async def compress_paths(
    base: str,
    rel_paths: List[str],
    dest_archive_rel: str,
    archive_format: str = "zip",
) -> bool:
    """
    EN: Compress selected files and directories into either a .zip or .tar.gz archive within base directory.
    JA: 指定されたファイル群およびディレクトリを .zip または .tar.gz 形式でサーバーディレクトリ配下に圧縮する。
    """
    dest_archive = safe_path(base, dest_archive_rel)
    _ensure_non_root(base, dest_archive)
    fmt = (archive_format or "zip").strip().lower()
    if fmt not in {"zip", "tar.gz"}:
        raise ValueError("Unsupported archive format")
    try:

        def _compress():
            os.makedirs(os.path.dirname(dest_archive), exist_ok=True)
            items = list(_walk_safe_files(base, rel_paths))
            if fmt == "tar.gz":
                with tarfile.open(dest_archive, "w:gz") as tf:
                    for file_path, arcname in items:
                        tf.add(file_path, arcname=arcname, recursive=False)
                return
            with zipfile.ZipFile(dest_archive, "w", zipfile.ZIP_DEFLATED) as zf:
                for file_path, arcname in items:
                    zf.write(file_path, arcname)

        await asyncio.to_thread(_compress)
        return True
    except UnsafePathError:
        raise
    except Exception as e:  # noqa: BLE001
        logger.error(f"Compress error: {e}")
        return False


async def extract_archive(
    base: str,
    rel_path: str,
    dest_rel: str = "",
    *,
    reject_launch_files: bool = False,
) -> bool:
    """
    EN: Safely extract `.zip`, `.tar.gz`, `.tgz`, `.7z`, or `.rar` archives inside base directory or explicit destination.
    JA: ベースディレクトリ配下（または指定された展開先ディレクトリ）へアーカイブを安全に展開する。
    """
    src = safe_path(base, rel_path)
    lower_src = src.lower()
    if dest_rel and dest_rel.strip():
        dest_dir = safe_path(base, dest_rel.strip())
    else:
        dest_dir = os.path.splitext(src)[0]
        if lower_src.endswith(".tar.gz") or lower_src.endswith(".tgz"):
            dest_dir = src[:-7] if lower_src.endswith(".tar.gz") else src[:-4]

    max_bytes = int(getattr(settings, "IMPORT_MAX_EXTRACT_BYTES", 214748364800))
    max_ratio = int(getattr(settings, "IMPORT_MAX_COMPRESSION_RATIO", 100))
    max_entries = int(getattr(settings, "IMPORT_MAX_ENTRIES", 1000000))

    try:
        os.makedirs(dest_dir, exist_ok=True)

        def _extract():
            if lower_src.endswith(".zip"):
                safe_extract_zip(
                    src,
                    dest_dir,
                    max_bytes=max_bytes,
                    max_entries=max_entries,
                    max_ratio=max_ratio,
                    reject_symlinks=True,
                    reject_launch_files=reject_launch_files,
                )
            elif lower_src.endswith(".tar.gz") or lower_src.endswith(".tgz"):
                safe_extract_tar(
                    src,
                    dest_dir,
                    max_bytes=max_bytes,
                    max_entries=max_entries,
                    max_ratio=max_ratio,
                    reject_launch_files=reject_launch_files,
                )
            elif lower_src.endswith(".7z"):
                if reject_launch_files:
                    sevenzip.extract(src, dest_dir, reject_launch_files=True)
                else:
                    sevenzip.extract(src, dest_dir)
            elif lower_src.endswith(".rar"):
                if reject_launch_files:
                    sevenzip.extract_rar(src, dest_dir, reject_launch_files=True)
                else:
                    sevenzip.extract_rar(src, dest_dir)
            else:
                raise ValueError("Unsupported archive format")

        await asyncio.to_thread(_extract)
        return True
    except (UnsafePathError, sevenzip.RarExtractorUnavailable, sevenzip.SevenZipUnavailable):
        raise
    except Exception as e:  # noqa: BLE001
        logger.error(f"Extract error: {e}")
        return False


async def create_batch_download_zip(base: str, rel_paths: List[str]) -> str:
    fd, temp_path = tempfile.mkstemp(suffix=".zip")
    os.close(fd)
    try:

        def _zip():
            items = list(_walk_safe_files(base, rel_paths))
            with zipfile.ZipFile(temp_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for file_path, arcname in items:
                    zf.write(file_path, arcname)

        await asyncio.to_thread(_zip)
        return temp_path
    except Exception as e:  # noqa: BLE001
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise e
