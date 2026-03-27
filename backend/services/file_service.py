"""
File Service - directory listing, read, write, move, copy, delete, compress, extract
"""
import asyncio
import logging
import os
import shutil
import zipfile
import tarfile
import tempfile
from pathlib import Path
from typing import List, Optional
import aiofiles

logger = logging.getLogger(__name__)


def safe_path(base: str, rel: str) -> str:
    """パストラバーサル対策"""
    base_path = Path(base).resolve()
    target = (base_path / rel).resolve()
    if not str(target).startswith(str(base_path)):
        raise ValueError(f"Path traversal detected: {rel}")
    return str(target)


async def list_directory(base: str, rel_path: str = "") -> List[dict]:
    path = safe_path(base, rel_path)
    if not os.path.exists(path):
        return []

    items =[]
    for entry in os.scandir(path):
        stat = entry.stat(follow_symlinks=False)
        items.append({
            "name": entry.name,
            "path": os.path.relpath(entry.path, base).replace('\\', '/'),
            "is_dir": entry.is_dir(),
            "size": stat.st_size if entry.is_file() else 0,
            "modified": stat.st_mtime,
        })
    items.sort(key=lambda x: (not x["is_dir"], x["name"].lower()))
    return items


async def read_file(base: str, rel_path: str, encoding: str = "utf-8") -> str:
    path = safe_path(base, rel_path)
    async with aiofiles.open(path, "r", encoding=encoding, errors="replace") as f:
        return await f.read()


async def write_file(base: str, rel_path: str, content: str, encoding: str = "utf-8"):
    path = safe_path(base, rel_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    async with aiofiles.open(path, "w", encoding=encoding) as f:
        await f.write(content)


async def delete_path(base: str, rel_path: str) -> bool:
    path = safe_path(base, rel_path)
    try:
        if os.path.isdir(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
        return True
    except Exception as e:
        logger.error(f"Delete error: {e}")
        return False


async def move_path(base: str, src_rel: str, dst_rel: str) -> bool:
    src = safe_path(base, src_rel)
    dst = safe_path(base, dst_rel)
    try:
        shutil.move(src, dst)
        return True
    except Exception as e:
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
    except Exception as e:
        logger.error(f"Copy error: {e}")
        return False


async def create_directory(base: str, rel_path: str) -> bool:
    path = safe_path(base, rel_path)
    try:
        os.makedirs(path, exist_ok=True)
        return True
    except Exception as e:
        logger.error(f"Mkdir error: {e}")
        return False


async def transfer_between_servers(
    src_base: str, dst_base: str,
    src_rel: str, dst_rel: str,
    operation: str = "copy"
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
    except Exception as e:
        logger.error(f"Transfer error: {e}")
        return False


async def rename_path(base: str, old_rel: str, new_name: str) -> bool:
    old_path = safe_path(base, old_rel)
    new_path = safe_path(base, os.path.join(os.path.dirname(old_rel), new_name))
    try:
        os.rename(old_path, new_path)
        return True
    except Exception as e:
        logger.error(f"Rename error: {e}")
        return False


async def compress_paths(base: str, rel_paths: List[str], dest_zip_rel: str) -> bool:
    dest_zip = safe_path(base, dest_zip_rel)
    try:
        def _zip():
            with zipfile.ZipFile(dest_zip, 'w', zipfile.ZIP_DEFLATED) as zf:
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
    except Exception as e:
        logger.error(f"Compress error: {e}")
        return False


async def extract_archive(base: str, rel_path: str) -> bool:
    src = safe_path(base, rel_path)
    dest_dir = os.path.splitext(src)[0]
    if src.endswith('.tar.gz') or src.endswith('.tgz'):
        dest_dir = src[:-7] if src.endswith('.tar.gz') else src[:-4]
    
    try:
        os.makedirs(dest_dir, exist_ok=True)
        def _extract():
            if src.endswith('.zip'):
                with zipfile.ZipFile(src, 'r') as zf:
                    zf.extractall(dest_dir)
            elif src.endswith('.tar.gz') or src.endswith('.tgz'):
                with tarfile.open(src, 'r:gz') as tf:
                    tf.extractall(dest_dir)
            else:
                raise ValueError("Unsupported archive format")
        await asyncio.to_thread(_extract)
        return True
    except Exception as e:
        logger.error(f"Extract error: {e}")
        return False


async def create_batch_download_zip(base: str, rel_paths: List[str]) -> str:
    fd, temp_path = tempfile.mkstemp(suffix='.zip')
    os.close(fd)
    try:
        def _zip():
            with zipfile.ZipFile(temp_path, 'w', zipfile.ZIP_DEFLATED) as zf:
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
    except Exception as e:
        os.remove(temp_path)
        raise e
