"""
EN: 7-Zip CLI wrapper service providing safe archive extraction, creation, and path protection.
JA: パストラバーサル保護を伴うアーカイブ展開および作成を提供する 7-Zip CLI ラッパーサービス。
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Iterable

from core.platform_utils import is_termux

from services.path_safety import UnsafePathError, validate_archive_members


class SevenZipUnavailable(RuntimeError):
    """
    EN: Exception raised when the required 7-Zip executable binary is unavailable on host system.
    JA: ホストシステム上に必要な 7-Zip 実行可能バイナリが存在しない場合に送出される例外。
    """


def _command() -> str:
    for candidate in ("7zz", "7z"):
        executable = shutil.which(candidate)
        if executable:
            return executable
    raise SevenZipUnavailable("i18n:backup.sevenzip_not_installed")


def _py7zr():
    try:
        import py7zr  # type: ignore
    except ImportError as exc:
        raise SevenZipUnavailable("i18n:backup.sevenzip_not_installed") from exc
    return py7zr


def create(archive_path: str, level: int, items: Iterable[tuple[str, str]]) -> None:
    """
    EN: Create 7-Zip archive from specified item paths with configurable compression level.
    JA: 指定された圧縮レベルで指定対象パス群から 7-Zip アーカイブを作成する。
    """
    entries = list(items)
    if is_termux():
        command = _command()
        archive = str(Path(archive_path).resolve())
        # -spf2 retains each explicitly supplied relative archive name.  The
        # temporary working directory keeps absolute host paths out of archives.
        staging = Path(archive_path).with_name(f".{Path(archive_path).name}.7z-stage")
        if staging.exists():
            shutil.rmtree(staging)
        try:
            for source, relative in entries:
                destination = staging / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
            subprocess.run(
                [command, "a", "-t7z", f"-mx={max(0, min(9, level))}", "--", archive, "."],
                cwd=staging,
                check=True,
            )
        finally:
            shutil.rmtree(staging, ignore_errors=True)
        return

    py7zr = _py7zr()
    filters = [{"id": py7zr.FILTER_LZMA2, "preset": max(0, min(9, level))}]
    with py7zr.SevenZipFile(archive_path, "w", filters=filters) as archive:
        for source, relative in entries:
            archive.write(source, relative)


def test(archive_path: str) -> bool:
    if is_termux():
        return subprocess.run([_command(), "t", "--", archive_path], check=False).returncode == 0
    with _py7zr().SevenZipFile(archive_path, mode="r") as archive:
        return archive.test() is None


def list_entries(archive_path: str) -> list[dict[str, object]]:
    """
    EN: Return normalized archive file metadata dictionary used for previewing and verifying contents.
    JA: アーカイブ内容のプレビューおよび検証に使用される正規化ファイルメタデータ辞書を返す。
    """
    if not is_termux():
        with _py7zr().SevenZipFile(archive_path, mode="r") as archive:
            results: list[dict[str, object]] = []
            for info in archive.list():
                name = (getattr(info, "filename", "") or "").replace("\\", "/")
                if not name:
                    continue
                results.append(
                    {
                        "name": name,
                        "size": int(getattr(info, "uncompressed", 0) or 0),
                        "is_dir": bool(getattr(info, "is_directory", False)) or name.endswith("/"),
                        "is_link": bool(getattr(info, "is_symlink", False)),
                    }
                )
            return results

    result = subprocess.run(
        [_command(), "l", "-slt", "--", archive_path],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    entries: list[dict[str, object]] = []
    block: dict[str, str] = {}
    for line in result.stdout.splitlines() + [""]:
        if not line.strip():
            name = block.get("Path", "").replace("\\", "/")
            if name and block.get("Folder") != "+":
                try:
                    size = int(block.get("Size", "0"))
                except ValueError:
                    size = 0
                attrs = (block.get("Attributes") or "").lower()
                is_link = bool(block.get("Symbolic Link")) or attrs.startswith("l")
                entries.append({"name": name, "size": size, "is_dir": False, "is_link": is_link})
            block = {}
            continue
        if " = " in line:
            key, value = line.split(" = ", 1)
            block[key] = value
    # The first technical block describes the archive itself, not a member.
    archive_name = Path(archive_path).name
    return [entry for entry in entries if entry["name"] != archive_name]


def extract(archive_path: str, destination: str, targets: list[str] | None = None) -> None:
    """
    EN: Validate archive member paths and symlink absence before safely extracting into destination.
    JA: 展開先ディレクトリ配下への経路安全性およびシンボリックリンク不在を検証したうえでアーカイブを安全に展開する。
    """
    entries = list_entries(archive_path)
    if targets is None and any(bool(e.get("is_link")) for e in entries):
        raise UnsafePathError("Unsafe symlink entry inside 7z archive")
    if targets is not None:
        link_names = {str(e["name"]) for e in entries if e.get("is_link")}
        if any(t in link_names or t.startswith("-") or t.startswith("@") for t in targets):
            raise UnsafePathError("Unsafe extraction target in 7z archive")
    member_names = [str(t) for t in targets] if targets else [str(e["name"]) for e in entries]
    validate_archive_members(destination, member_names)
    if is_termux():
        args = [_command(), "x", "-y", f"-o{destination}", "--", archive_path]
        if targets:
            args.extend(targets)
        subprocess.run(args, check=True)
        return
    with _py7zr().SevenZipFile(archive_path, mode="r") as archive:
        kwargs = {"targets": targets} if targets else {}
        archive.extractall(path=destination, **kwargs)
