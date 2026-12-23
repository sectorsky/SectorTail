# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: 7-Zip and RAR CLI wrapper service providing safe archive extraction, creation, and path protection.
JA: パストラバーサル保護を伴うアーカイブ展開および作成を提供する 7-Zip / RAR CLI ラッパーサービス。
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Iterable

from core.config import settings
from core.platform_utils import is_termux

from services.path_safety import (
    PROTECTED_LAUNCH_BASENAMES,
    UnsafePathError,
    ensure_no_symlink_ancestors,
    is_protected_launch_file,
    validate_archive_members,
)

_TIMEOUT_LIST_SEC = 60
_TIMEOUT_EXEC_SEC = 300


class SevenZipUnavailable(RuntimeError):
    """
    EN: Exception raised when the required 7-Zip executable binary or Python backend is unavailable.
    JA: 必要な 7-Zip 実行可能バイナリまたはライブラリが利用できない場合に送出される例外。
    """


class RarExtractorUnavailable(RuntimeError):
    """
    EN: Exception raised when no RAR-capable extraction CLI (`unrar`, `7zz`, or `7z`) is available on host.
    JA: ホストシステム上に RAR 展開に対応した外部コマンド（`unrar` / `7zz` / `7z`）が存在しない場合に送出される例外。
    """

    def __init__(self, message: str = "i18n:files.rar_extractor_unavailable") -> None:
        super().__init__(message)


def _command() -> str:
    """
    EN: Locate an available 7-Zip CLI binary (`7zz` or `7z`) on PATH.
    JA: PATH 上から利用可能な 7-Zip CLI バイナリ（`7zz` または `7z`）を検索する。
    """
    for candidate in ("7zz", "7z"):
        executable = shutil.which(candidate)
        if executable:
            return executable
    raise SevenZipUnavailable("i18n:backup.sevenzip_not_installed")


def _rar_candidates() -> list[tuple[str, str]]:
    """
    EN: Return ordered `(executable_path, kind)` pairs capable of inspecting and extracting RAR archives.
    JA: RAR アーカイブの一覧取得および展開に利用可能な `(実行パス, 種別)` の候補一覧を優先順で返す。
    """
    # EN: Prefer `unrar` when available because distro `7z` packages often omit non-free RAR codecs.
    # JA: ディストリビューションの `7z` は非フリーの RAR コーデックを欠く場合があるため `unrar` を優先する。
    candidates: list[tuple[str, str]] = []
    for name, kind in (("unrar", "unrar"), ("7zz", "7z"), ("7z", "7z")):
        executable = shutil.which(name)
        if executable:
            candidates.append((executable, kind))
    if not candidates:
        raise RarExtractorUnavailable("i18n:files.rar_extractor_unavailable")
    return candidates


def _py7zr():
    try:
        import py7zr  # type: ignore
    except ImportError as exc:
        raise SevenZipUnavailable("i18n:backup.sevenzip_not_installed") from exc
    return py7zr


def _has_py7zr() -> bool:
    try:
        _py7zr()
        return True
    except SevenZipUnavailable:
        return False


def _use_7z_cli() -> bool:
    return is_termux() or not _has_py7zr()


def create(archive_path: str, level: int, items: Iterable[tuple[str, str]]) -> None:
    """
    EN: Create 7-Zip archive from specified item paths with configurable compression level.
    JA: 指定された圧縮レベルで指定対象パス群から 7-Zip アーカイブを作成する。
    """
    entries = list(items)
    if _use_7z_cli():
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
                timeout=_TIMEOUT_EXEC_SEC,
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
    if _use_7z_cli():
        return (
            subprocess.run(
                [_command(), "t", "-p-", "--", archive_path],
                check=False,
                timeout=_TIMEOUT_LIST_SEC,
            ).returncode
            == 0
        )
    with _py7zr().SevenZipFile(archive_path, mode="r") as archive:
        return archive.test() is None


def _parse_7z_slt_entries(stdout: str, archive_path: str) -> list[dict[str, object]]:
    """
    EN: Parse `7z l -slt` / `7zz l -slt` technical listing into normalized member dictionaries.
    JA: `7z l -slt` / `7zz l -slt` の技術詳細出力を正規化済みエントリ辞書一覧へ変換する。
    """
    entries: list[dict[str, object]] = []
    block: dict[str, str] = {}
    lines = stdout.splitlines()
    has_separator = any(line.strip().startswith("----------") for line in lines)
    in_members = not has_separator
    archive_name = Path(archive_path).name
    archive_posix = Path(archive_path).as_posix()

    for line in lines + [""]:
        stripped = line.strip()
        if not in_members:
            if stripped.startswith("----------"):
                in_members = True
                block = {}
            continue
        if not stripped:
            name = block.get("Path", "").replace("\\", "/")
            if name and not (not has_separator and name in {archive_name, archive_posix} and "Type" in block):
                attrs = (block.get("Attributes") or "").lower()
                is_link = (
                    bool(block.get("Symbolic Link"))
                    or bool(block.get("Hard Link"))
                    or attrs.startswith("l")
                )
                is_dir = block.get("Folder") == "+" or name.endswith("/")
                # EN: Keep directory records so their paths go through the same traversal validation as files.
                # JA: ディレクトリもファイルと同じトラバーサル検証を通すため、一覧から除外しない。
                try:
                    size = 0 if is_dir else int(block.get("Size") or "0")
                except ValueError:
                    size = 0
                entries.append({"name": name, "size": size, "is_dir": is_dir, "is_link": is_link})
            block = {}
            continue
        if " = " in line:
            key, value = line.split(" = ", 1)
            block[key.strip()] = value.strip()

    if not has_separator:
        return [entry for entry in entries if entry["name"] not in {archive_name, archive_posix}]
    return entries


def _list_entries_7z_cli(command: str, archive_path: str) -> list[dict[str, object]]:
    result = subprocess.run(
        [command, "l", "-slt", "-p-", "--", archive_path],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=_TIMEOUT_LIST_SEC,
    )
    return _parse_7z_slt_entries(result.stdout, archive_path)


def list_entries(archive_path: str) -> list[dict[str, object]]:
    """
    EN: Return normalized archive file metadata dictionary used for previewing and verifying contents.
    JA: アーカイブ内容のプレビューおよび検証に使用される正規化ファイルメタデータ辞書を返す。
    """
    if not _use_7z_cli():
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

    return _list_entries_7z_cli(_command(), archive_path)


def _parse_unrar_vt_entries(stdout: str) -> list[dict[str, object]]:
    """
    EN: Parse `unrar vt` output into normalized member records with directory and symlink flags.
    JA: `unrar vt` の詳細一覧出力をディレクトリおよびシンボリックリンク判定付きの正規化レコードへ変換する。
    """
    entries: list[dict[str, object]] = []
    block: dict[str, str] = {}
    for line in stdout.splitlines() + [""]:
        if not line.strip():
            name = block.get("Name", "").replace("\\", "/")
            if name:
                type_val = block.get("Type", "").lower()
                attrs = block.get("Attributes", "").lower()
                try:
                    size = int(block.get("Size", "0"))
                except ValueError:
                    size = 0
                is_dir = "directory" in type_val or name.endswith("/")
                is_link = (
                    "link" in type_val
                    or bool(block.get("Target"))
                    or attrs.startswith("l")
                )
                entries.append({"name": name, "size": size, "is_dir": is_dir, "is_link": is_link})
            block = {}
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            key_clean = key.strip()
            if key_clean in {"Name", "Type", "Size", "Attributes", "Target"}:
                block[key_clean] = value.strip()
    return entries


def _enforce_archive_bounds(archive_path: str, entries: list[dict[str, object]]) -> None:
    """
    EN: Validate archive entry count, uncompressed byte sum, and compression ratio against application limits.
    JA: アーカイブのエントリ数、展開後サイズ合計、および圧縮率上限を検証する。
    """
    max_entries = int(settings.IMPORT_MAX_ENTRIES)
    max_bytes = int(settings.IMPORT_MAX_EXTRACT_BYTES)
    max_ratio = int(settings.IMPORT_MAX_COMPRESSION_RATIO)
    if len(entries) > max_entries:
        raise UnsafePathError("Archive entry count limit exceeded")
    total_declared = sum(max(0, int(e.get("size") or 0)) for e in entries)
    if total_declared > max_bytes:
        raise UnsafePathError("Archive decompressed size limit exceeded")
    try:
        compressed = os.path.getsize(archive_path)
    except OSError:
        compressed = 0
    if compressed > 0 and max_ratio > 0 and total_declared > 1_048_576 and total_declared > compressed * max_ratio:
        raise UnsafePathError("Archive compression ratio limit exceeded")


def _list_rar_with_candidate(command: str, kind: str, archive_path: str) -> list[dict[str, object]]:
    if kind == "7z":
        return _list_entries_7z_cli(command, archive_path)

    result = subprocess.run(
        [command, "vt", "-p-", "--", archive_path],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=_TIMEOUT_LIST_SEC,
    )
    entries = _parse_unrar_vt_entries(result.stdout)
    if entries:
        return entries

    # EN: Fail closed if bare listing finds members without verifiable verbose metadata.
    # JA: 詳細メタデータが取得できない状態で簡易一覧にエントリが存在する場合は安全のため展開を拒否する。
    bare = subprocess.run(
        [command, "lb", "-p-", "--", archive_path],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=_TIMEOUT_LIST_SEC,
    )
    if any(line.strip() for line in bare.stdout.splitlines()):
        raise UnsafePathError("Cannot verify RAR member safety metadata")
    return []


def extract(
    archive_path: str,
    destination: str,
    targets: list[str] | None = None,
    *,
    reject_launch_files: bool = False,
    skipped_launch_files: list[str] | None = None,
) -> None:
    """
    EN: Validate archive member paths, bounds, and symlink absence before safely extracting into destination.
        When skipped_launch_files is given, protected launch files are left out and appended to it.
    JA: 展開先ディレクトリ配下への経路安全性・上限・シンボリックリンク不在を検証したうえでアーカイブを安全に展開する。
        skipped_launch_files を渡した場合、保護対象の起動ファイルは展開せず、そのリストへ追加する。
    """
    entries = list_entries(archive_path)
    if any(bool(e.get("is_link")) for e in entries):
        raise UnsafePathError("Unsafe symlink entry inside 7z archive")
    _enforce_archive_bounds(archive_path, entries)
    if targets is not None:
        if any(str(t).startswith("-") or str(t).startswith("@") for t in targets):
            raise UnsafePathError("Unsafe extraction target in 7z archive")
    member_names = [str(t) for t in targets] if targets else [str(e["name"]) for e in entries]
    if reject_launch_files and (
        any(is_protected_launch_file(str(e.get("name") or "")) for e in entries)
        or any(is_protected_launch_file(name) for name in member_names)
    ):
        raise UnsafePathError("i18n:api.files.launch_script_admin_only")
    validate_archive_members(destination, member_names)
    exclusions: list[str] = []
    if skipped_launch_files is not None:
        prefixes = None if not targets else tuple(str(t).replace("\\", "/").strip("/") for t in targets)
        launch_names = [
            str(e["name"])
            for e in entries
            if not e.get("is_dir")
            and is_protected_launch_file(str(e["name"]))
            and (prefixes is None or any(str(e["name"]) == p or str(e["name"]).startswith(f"{p}/") for p in prefixes))
        ]
        if launch_names:
            skipped_launch_files.extend(launch_names)
            skipped = set(launch_names)
            # EN: Names such as "run.bat." only match after OS normalization, which the exclusion switches cannot express.
            # JA: "run.bat." のような名前は OS の正規化後にのみ一致し、除外スイッチでは表現できないため拒否する。
            if any(name.rsplit("/", 1)[-1].lower() not in PROTECTED_LAUNCH_BASENAMES for name in launch_names):
                raise UnsafePathError("i18n:api.files.launch_script_admin_only")
            # EN: The CLI expands directory targets itself, so exclusion switches are needed besides the target list.
            # JA: CLI はディレクトリ指定を自身で展開するため、対象一覧とは別に除外スイッチも渡す。
            exclusions = ["-ssc-", *(f"-xr!{base}" for base in sorted(PROTECTED_LAUNCH_BASENAMES))]
            if not _use_7z_cli():
                source_names = targets if targets else [str(e["name"]) for e in entries]
                targets = [str(name) for name in source_names if str(name) not in skipped]
                if not targets:
                    Path(destination).mkdir(parents=True, exist_ok=True)
                    return
    dest_resolved = Path(destination).resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)
    ensure_no_symlink_ancestors(dest_resolved, dest_resolved)
    if _use_7z_cli():
        args = [_command(), "x", "-y", "-p-", *exclusions, f"-o{destination}", "--", archive_path]
        if targets:
            args.extend(targets)
        subprocess.run(args, check=True, timeout=_TIMEOUT_EXEC_SEC)
        return
    with _py7zr().SevenZipFile(archive_path, mode="r") as archive:
        if targets:
            archive.extract(path=destination, targets=targets)
        else:
            archive.extractall(path=destination)


def extract_rar(archive_path: str, destination: str, *, reject_launch_files: bool = False) -> None:
    """
    EN: Inspect RAR archive members for traversal, bounds, and symlinks before extracting via host CLI.
    JA: 外部コマンドによる展開前に RAR アーカイブの全メンバーに対してトラバーサル・容量上限・シンボリックリンクを検証する。
    """
    candidates = _rar_candidates()
    last_error: Exception | None = None
    selected: tuple[str, str] | None = None
    entries: list[dict[str, object]] = []

    for command, kind in candidates:
        try:
            entries = _list_rar_with_candidate(command, kind, archive_path)
            selected = (command, kind)
            break
        except (subprocess.CalledProcessError, OSError) as exc:
            last_error = exc

    if selected is None:
        raise last_error or RarExtractorUnavailable("i18n:files.rar_extractor_unavailable")

    if any(bool(e.get("is_link")) for e in entries):
        raise UnsafePathError("Unsafe symlink entry inside RAR archive")
    if reject_launch_files and any(is_protected_launch_file(str(e.get("name") or "")) for e in entries):
        raise UnsafePathError("i18n:api.files.launch_script_admin_only")
    _enforce_archive_bounds(archive_path, entries)
    member_names = [str(e["name"]) for e in entries]
    validate_archive_members(destination, member_names)
    dest_resolved = Path(destination).resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)
    ensure_no_symlink_ancestors(dest_resolved, dest_resolved)

    command, kind = selected
    if kind == "7z":
        subprocess.run(
            [command, "x", "-y", "-p-", f"-o{destination}", "--", archive_path],
            check=True,
            timeout=_TIMEOUT_EXEC_SEC,
        )
        return

    dest_with_sep = f"{os.fspath(destination).rstrip(os.sep)}{os.sep}"
    subprocess.run(
        [command, "x", "-y", "-o+", "-ol-", "-p-", "--", archive_path, dest_with_sep],
        check=True,
        timeout=_TIMEOUT_EXEC_SEC,
    )
