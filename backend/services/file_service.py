"""
EN: Server file management service providing secure file operations, reading, writing, and encoding support.
JA: 安全なファイル操作、閲覧、保存、およびエンコーディング変換を提供するサーバーファイル管理サービス。
"""

import asyncio
import logging
import os
import shutil
import tarfile
import tempfile
import zipfile
from typing import List

import aiofiles

from services import sevenzip
from services.path_safety import UnsafePathError, resolve_within, validate_archive_members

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
    return str(resolve_within(base, rel))


async def list_directory(base: str, rel_path: str = "") -> List[dict]:
    path = safe_path(base, rel_path)
    if not os.path.exists(path):
        return []

    items = []
    for entry in os.scandir(path):
        stat = entry.stat(follow_symlinks=False)
        items.append(
            {
                "name": entry.name,
                "path": os.path.relpath(entry.path, base).replace("\\", "/"),
                "is_dir": entry.is_dir(),
                "size": stat.st_size if entry.is_file() else 0,
                "modified": stat.st_mtime,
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


async def chmod_path(base: str, rel_path: str, mode: int) -> str:
    """
    EN: Update POSIX file permissions (chmod) on Unix hosts and reject unsupported Windows filesystems.
    JA: POSIX ホスト上のファイル/ディレクトリ権限を変更する（Windows 環境では非対応例外を送出）。
    """
    if os.name == "nt":
        raise NotImplementedError("chmod is only supported on POSIX systems")
    if not 0 <= int(mode) <= 0o7777:
        raise ValueError("Invalid permission mode")
    target = safe_path(base, rel_path)
    if not os.path.exists(target):
        raise FileNotFoundError(rel_path)
    await asyncio.to_thread(os.chmod, target, int(mode))
    return oct(int(mode) & 0o7777)


async def write_file(base: str, rel_path: str, content: str, encoding: str = "utf-8"):
    path = safe_path(base, rel_path)
    # EN: Normalize and validate target character encoding before persisting content.
    # JA: 指定文字コードを検証・正規化した上でファイル内容を書き込む。
    enc = _normalize_encoding(encoding)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    async with aiofiles.open(path, "w", encoding=enc) as f:
        await f.write(content)


async def delete_path(base: str, rel_path: str) -> bool:
    path = safe_path(base, rel_path)
    try:
        if os.path.isdir(path):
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
    try:
        shutil.move(src, dst)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"Move error: {e}")
        return False


async def copy_path(base: str, src_rel: str, dst_rel: str) -> bool:
    src = safe_path(base, src_rel)
    dst = safe_path(base, dst_rel)
    try:
        if os.path.isdir(src):
            shutil.copytree(src, dst)
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"Copy error: {e}")
        return False


async def create_directory(base: str, rel_path: str) -> bool:
    path = safe_path(base, rel_path)
    try:
        os.makedirs(path, exist_ok=True)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"Mkdir error: {e}")
        return False


async def transfer_between_servers(
    src_base: str, dst_base: str, src_rel: str, dst_rel: str, operation: str = "copy"
) -> bool:
    """サーバー間ファイル転送"""
    src = safe_path(src_base, src_rel)
    dst = safe_path(dst_base, dst_rel)
    try:
        if os.path.isdir(src):
            if operation == "copy":
                shutil.copytree(src, dst)
            else:
                shutil.move(src, dst)
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if operation == "copy":
                shutil.copy2(src, dst)
            else:
                shutil.move(src, dst)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"Transfer error: {e}")
        return False


async def rename_path(base: str, old_rel: str, new_name: str) -> bool:
    old_path = safe_path(base, old_rel)
    new_path = safe_path(base, os.path.join(os.path.dirname(old_rel), new_name))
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
    fmt = (archive_format or "zip").strip().lower()
    if fmt not in {"zip", "tar.gz"}:
        raise ValueError("Unsupported archive format")
    try:

        def _compress():
            os.makedirs(os.path.dirname(dest_archive), exist_ok=True)
            if fmt == "tar.gz":
                with tarfile.open(dest_archive, "w:gz") as tf:
                    for rel in rel_paths:
                        src = safe_path(base, rel)
                        tf.add(src, arcname=os.path.basename(src))
                return
            with zipfile.ZipFile(dest_archive, "w", zipfile.ZIP_DEFLATED) as zf:
                for rel in rel_paths:
                    src = safe_path(base, rel)
                    if os.path.isdir(src):
                        for root, _, files in os.walk(src):
                            for file in files:
                                file_path = os.path.join(root, file)
                                arcname = os.path.relpath(file_path, os.path.dirname(src))
                                zf.write(file_path, arcname)
                    else:
                        zf.write(src, os.path.basename(src))

        await asyncio.to_thread(_compress)
        return True
    except UnsafePathError:
        raise
    except Exception as e:  # noqa: BLE001
        logger.error(f"Compress error: {e}")
        return False


async def extract_archive(base: str, rel_path: str, dest_rel: str = "") -> bool:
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

    try:
        os.makedirs(dest_dir, exist_ok=True)

        def _extract():
            if lower_src.endswith(".zip"):
                with zipfile.ZipFile(src, "r") as zf:
                    validate_archive_members(dest_dir, (info.filename for info in zf.infolist()))
                    zf.extractall(dest_dir)
            elif lower_src.endswith(".tar.gz") or lower_src.endswith(".tgz"):
                with tarfile.open(src, "r:gz") as tf:
                    members = tf.getmembers()
                    validate_archive_members(dest_dir, (member.name for member in members))
                    if any(member.issym() or member.islnk() for member in members):
                        raise ValueError("Archive links are not allowed")
                    tf.extractall(dest_dir, members=members, filter="data")
            elif lower_src.endswith(".7z"):
                sevenzip.extract(src, dest_dir)
            elif lower_src.endswith(".rar"):
                sevenzip.extract_rar(src, dest_dir)
            else:
                raise ValueError("Unsupported archive format")

        await asyncio.to_thread(_extract)
        return True
    except (sevenzip.RarExtractorUnavailable, sevenzip.SevenZipUnavailable):
        raise
    except Exception as e:  # noqa: BLE001
        logger.error(f"Extract error: {e}")
        return False


async def create_batch_download_zip(base: str, rel_paths: List[str]) -> str:
    fd, temp_path = tempfile.mkstemp(suffix=".zip")
    os.close(fd)
    try:

        def _zip():
            with zipfile.ZipFile(temp_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for rel in rel_paths:
                    src = safe_path(base, rel)
                    if os.path.isdir(src):
                        for root, _, files in os.walk(src):
                            for file in files:
                                file_path = os.path.join(root, file)
                                arcname = os.path.relpath(file_path, os.path.dirname(src))
                                zf.write(file_path, arcname)
                    else:
                        zf.write(src, os.path.basename(src))

        await asyncio.to_thread(_zip)
        return temp_path
    except Exception as e:  # noqa: BLE001
        os.remove(temp_path)
        raise e
