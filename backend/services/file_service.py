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
from services.path_safety import resolve_within, validate_archive_members

logger = logging.getLogger(__name__)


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
    path = safe_path(base, rel_path)
    enc = _normalize_encoding(encoding)
    async with aiofiles.open(path, "r", encoding=enc, errors="replace") as f:
        return await f.read()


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


async def compress_paths(base: str, rel_paths: List[str], dest_zip_rel: str) -> bool:
    dest_zip = safe_path(base, dest_zip_rel)
    try:

        def _zip():
            with zipfile.ZipFile(dest_zip, "w", zipfile.ZIP_DEFLATED) as zf:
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
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"Compress error: {e}")
        return False


async def extract_archive(base: str, rel_path: str) -> bool:
    """
    EN: Safely extract `.zip`, `.tar.gz`, `.tgz`, `.7z`, or `.rar` archives inside base directory.
    JA: ベースディレクトリ配下へ `.zip` / `.tar.gz` / `.tgz` / `.7z` / `.rar` アーカイブを安全に展開する。
    """
    src = safe_path(base, rel_path)
    lower_src = src.lower()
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
