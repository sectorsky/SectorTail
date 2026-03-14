"""
File Service - directory listing, read, write, move, copy, delete
"""
import asyncio
import logging
import os
import shutil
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

    items = []
    for entry in os.scandir(path):
        stat = entry.stat(follow_symlinks=False)
        items.append({
            "name": entry.name,
            "path": os.path.relpath(entry.path, base),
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
