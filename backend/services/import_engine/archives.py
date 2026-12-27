# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Archive format detection and safe extraction engine supporting zip, 7z, and tar archives with resource limits.
JA: リソース上限検査を備えたzip、7z、tarアーカイブの形式判定および安全展開エンジン。
"""

from __future__ import annotations

import asyncio
import logging
import lzma
import os
import stat
import tarfile
import zipfile
import zlib
from pathlib import Path
from typing import NamedTuple, Optional

from core.config import settings
from core.platform_utils import is_termux, is_windows

from services import sevenzip
from services.import_engine.safety import classify_member, sanitize_windows_name
from services.path_safety import UnsafePathError, ensure_no_symlink_ancestors

logger = logging.getLogger(__name__)

# 判定可能なアーカイブ形式 ( の 6 値)
ARCHIVE_FORMATS: frozenset[str] = frozenset({"zip", "7z", "tar", "tar.gz", "tar.bz2", "tar.xz"})

# 先頭シグネチャ → 圧縮形式 (tar かどうかは別途 ustar で確認する)
_SIGNATURE_RULES: tuple[tuple[bytes, str], ...] = (
    (b"PK\x03\x04", "zip"),
    (b"7z\xbc\xaf\x27\x1c", "7z"),
    (b"\x1f\x8b", "gzip"),
    (b"BZh", "bzip2"),
    (b"\xfd7zXZ\x00", "xz"),
)

# 拡張子フォールバック (長い複合拡張子を先に評価する)
_EXTENSION_MAP: tuple[tuple[str, str], ...] = (
    (".tar.gz", "tar.gz"),
    (".tar.bz2", "tar.bz2"),
    (".tar.xz", "tar.xz"),
    (".tgz", "tar.gz"),
    (".tbz2", "tar.bz2"),
    (".txz", "tar.xz"),
    (".zip", "zip"),
    (".7z", "7z"),
    (".tar", "tar"),
)

# tar 形式判定: オフセット 257 の "ustar" マジック
_TAR_MAGIC_OFFSET = 257
_TAR_MAGIC = b"ustar"
_HEAD_READ_BYTES = 512

# tarfile のオープンモード
_TAR_MODES = {"tar": "r:", "tar.gz": "r:gz", "tar.bz2": "r:bz2", "tar.xz": "r:xz"}


def _normalize_member_name(name: str) -> str:
    """
    EN: Normalize archive member path and decode encoding artifacts across UTF-8, CP437, and CP932.
    JA: アーカイブエントリ名を正規化し、UTF-8、CP437、CP932にわたる文字コード化けを再デコードする。
    """
    try:
        raw = name.encode("cp437")
    except UnicodeEncodeError:
        return name
    for enc in ("utf-8", "cp932"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return name


class ExtractLimits(NamedTuple):
    """
    EN: Resource extraction limit configuration for uncompressed byte size, entry counts, and compression ratio.
    JA: 展開後バイトサイズ、エントリ数、および圧縮率に関するリソース展開上限設定。
    """

    max_extract_bytes: int
    max_ratio: float
    chunk_size: int
    max_entries: int = 1_000_000


class ExtractReport(NamedTuple):
    """
    EN: Extraction summary report recording total members, skipped unsafe entries, and output directory.
    JA: 総エントリ数、スキップされた危険エントリ、および出力先ディレクトリを記録する展開概要レポート。
    """

    extracted_bytes: int
    skipped: list[dict]
    warnings: list[dict]


class ExtractTooLarge(Exception):
    """
    EN: Exception raised when uncompressed size or compression ratio exceeds configured safety limits.
    JA: 展開後サイズまたは圧縮率が設定された安全上限を超過した場合に送出される例外。
    """

    def __init__(self, reason: str, *, extracted: int = 0, limit: int = 0):
        super().__init__(reason)
        self.reason = reason
        self.extracted = extracted
        self.limit = limit


class ArchiveInvalid(Exception):
    """
    EN: Exception raised when archive file is corrupted or unreadable under supported formats.
    JA: アーカイブファイルが破損しているかサポート形式として読み取り不能な場合に送出される例外。
    """


def default_limits() -> ExtractLimits:
    """
    EN: Assemble default extraction limits from application configuration.
    JA: アプリケーション設定から既定の展開上限を組み立てる。
    """
    return ExtractLimits(
        max_extract_bytes=int(settings.IMPORT_MAX_EXTRACT_BYTES),
        max_ratio=float(settings.IMPORT_MAX_COMPRESSION_RATIO),
        chunk_size=int(settings.IMPORT_CHUNK_SIZE_BYTES),
        max_entries=int(settings.IMPORT_MAX_ENTRIES),
    )


def detect_archive_format(path: Path, file_name: str) -> str:
    """
    EN: Detect archive format by inspecting magic bytes signature with extension fallback.
    JA: マジックバイトシグネチャを検査し、拡張子フォールバックを用いてアーカイブ形式を判定する。
    """
    head = b""
    try:
        with open(path, "rb") as fh:
            head = fh.read(_HEAD_READ_BYTES)
    except OSError:
        # 読めない場合は拡張子判定へフォールバック (最終的に展開時に失敗する)
        head = b""

    if head:
        for magic, kind in _SIGNATURE_RULES:
            if head.startswith(magic):
                if kind == "zip":
                    return "zip"
                if kind == "7z":
                    return "7z"
                # 圧縮形式: tar 複合かどうかを拡張子で補助判定する
                # (gzip/bzip2/xz 単体ファイルは本基盤の対象外だが、
                #  tar 複合であれば対応する tar.* を返す)
                ext_fmt = _format_from_extension(file_name)
                if ext_fmt in ("tar.gz", "tar.bz2", "tar.xz"):
                    return ext_fmt
                # 圧縮シグネチャを持つが拡張子が tar 複合でない場合:
                # 圧縮種別に対応する tar 形式とみなす (展開時に tar でなければ失敗)
                return {"gzip": "tar.gz", "bzip2": "tar.bz2", "xz": "tar.xz"}[kind]
        # 無圧縮 tar (ustar マジック)
        if (
            len(head) >= _TAR_MAGIC_OFFSET + len(_TAR_MAGIC)
            and head[_TAR_MAGIC_OFFSET : _TAR_MAGIC_OFFSET + 5] == _TAR_MAGIC
        ):
            return "tar"

    ext_fmt = _format_from_extension(file_name)
    if ext_fmt:
        return ext_fmt
    raise ValueError(f"unsupported archive format: {file_name}")


def _format_from_extension(file_name: str) -> Optional[str]:
    """
    EN: Fallback archive format detector based on file extension.
    JA: ファイル拡張子に基づいてアーカイブ形式をフォールバック判定する。
    """
    lower = (file_name or "").lower()
    for suffix, fmt in _EXTENSION_MAP:
        if lower.endswith(suffix):
            return fmt
    return None


def _check_limits(total_declared: int, compressed_bytes: int, limits: ExtractLimits) -> None:
    """
    EN: Validate cumulative uncompressed size and compression ratio against extraction safety limits.
    JA: 累積展開後サイズおよび圧縮率を展開安全上限に照らして検証する。
    """
    if total_declared > limits.max_extract_bytes:
        raise ExtractTooLarge("max_extract_bytes", extracted=total_declared, limit=limits.max_extract_bytes)
    if compressed_bytes > 0 and total_declared > int(compressed_bytes * limits.max_ratio):
        raise ExtractTooLarge("max_ratio", extracted=total_declared, limit=int(compressed_bytes * limits.max_ratio))


def _dest_for(dest_dir: Path, name: str) -> Optional[Path]:
    """
    EN: Resolve normalized member path safely within target root directory, sanitizing Windows-incompatible names on Windows.
    JA: ディレクトリトラバーサルを防止しつつ正規化済みエントリ名を解決し、Windows環境では予約名や禁止文字をサニタイズする。
    """
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".", "..")]
    if not parts:
        return None
    if is_windows():
        # EN: Prevent Win32 reserved devices (CON, NUL, etc.) and NTFS ADS colons during archive writes.
        # JA: アーカイブ展開時の Win32 予約デバイス誤書込および NTFS 代替データストリーム生成を防止する。
        parts = [sanitize_windows_name(p)[0] for p in parts]
    return dest_dir.joinpath(*parts)


def _skip_record(name: str, reason: str) -> dict:
    """
    EN: Helper to build a skipped entry record dictionary.
    JA: スキップされた危険エントリの記録用辞書を生成するヘルパー。
    """
    return {"code": "unsafe_entry", "path": name, "detail": reason}


# ──────────────────────────────────────────────
# ZIP
# ──────────────────────────────────────────────


def _extract_zip_sync(archive_path: Path, dest_dir: Path, limits: ExtractLimits) -> ExtractReport:
    """
    EN: Synchronously extract zip archive members applying safety checks and limits.
    JA: 安全性検査および展開上限を適用しながらzipアーカイブエントリを同期展開する。
    """
    skipped: list[dict] = []
    warnings: list[dict] = []
    extracted_bytes = 0
    try:
        zf = zipfile.ZipFile(archive_path)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError) as exc:
        raise ArchiveInvalid(f"invalid zip archive: {exc}") from exc
    except OSError as exc:
        raise ArchiveInvalid(f"cannot read archive file: {exc}") from exc

    with zf:
        try:
            infos = zf.infolist()
        except (zipfile.BadZipFile, EOFError, OSError) as exc:
            raise ArchiveInvalid(f"corrupt zip structure: {exc}") from exc

        if len(infos) > limits.max_entries:
            raise ExtractTooLarge("max_entries", extracted=len(infos), limit=limits.max_entries)

        total_declared = sum(int(i.file_size) for i in infos)
        compressed = sum(int(i.compress_size) for i in infos) or os.path.getsize(archive_path)
        _check_limits(total_declared, compressed, limits)

        dest_resolved = dest_dir.resolve()
        for info in infos:
            name = _normalize_member_name(info.filename)
            is_dir = info.is_dir()
            mode = (int(info.external_attr) >> 16) & 0xFFFF
            is_link = stat.S_ISLNK(mode)
            file_type = stat.S_IFMT(mode)
            is_special = file_type not in (0, stat.S_IFREG, stat.S_IFDIR)
            verdict = classify_member(
                name,
                is_dir=is_dir,
                is_link=is_link,
                link_target="",
                is_special=is_special,
                size=int(info.file_size),
            )
            dst = _dest_for(dest_resolved, name) if verdict == "ok" else None
            if verdict != "ok" or dst is None:
                rec = _skip_record(name, "skipped unsafe zip entry")
                skipped.append(rec)
                warnings.append(rec)
                continue
            try:
                ensure_no_symlink_ancestors(dest_resolved, dst if is_dir else dst.parent)
            except UnsafePathError:
                rec = _skip_record(name, "symlink ancestor rejected")
                skipped.append(rec)
                warnings.append(rec)
                continue
            if is_dir:
                dst.mkdir(parents=True, exist_ok=True)
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.is_symlink():
                rec = _skip_record(name, "symlink destination rejected")
                skipped.append(rec)
                warnings.append(rec)
                continue
            try:
                with zf.open(info) as src, open(dst, "wb") as out:
                    while True:
                        chunk = src.read(limits.chunk_size)
                        if not chunk:
                            break
                        extracted_bytes += len(chunk)
                        _check_limits(extracted_bytes, compressed, limits)
                        out.write(chunk)
            except (zipfile.BadZipFile, EOFError) as exc:
                raise ArchiveInvalid(f"corrupt member in zip: {name} ({exc})") from exc
            perm = (int(info.external_attr) >> 16) & 0o777
            if perm:
                try:
                    os.chmod(dst, perm)
                except OSError:
                    logger.warning("展開ファイルへの属性反映に失敗しました: %s", dst, exc_info=True)
    return ExtractReport(extracted_bytes, skipped, warnings)


# ──────────────────────────────────────────────
# tar 系
# ──────────────────────────────────────────────


def _extract_tar_sync(archive_path: Path, dest_dir: Path, limits: ExtractLimits, fmt: str) -> ExtractReport:
    """
    EN: Synchronously extract tar archive members applying safety checks and limits.
    JA: 安全性検査および展開上限を適用しながらtarアーカイブエントリを同期展開する。
    """
    skipped: list[dict] = []
    warnings: list[dict] = []
    extracted_bytes = 0
    mode = _TAR_MODES[fmt]
    try:
        tf = tarfile.open(archive_path, mode=mode)
    except (tarfile.TarError, EOFError) as exc:
        raise ArchiveInvalid(f"invalid tar archive: {exc}") from exc
    except OSError as exc:
        raise ArchiveInvalid(f"cannot read tar file: {exc}") from exc

    with tf:  # noqa: SIM115 (filter= は使わず独自検証)
        compressed = os.path.getsize(archive_path)
        dest_resolved = dest_dir.resolve()
        entry_count = 0

        while True:
            try:
                member = tf.next()
            except (tarfile.TarError, EOFError, OSError) as exc:
                raise ArchiveInvalid(f"corrupt tar structure: {exc}") from exc
            if member is None:
                break

            entry_count += 1
            if entry_count > limits.max_entries:
                raise ExtractTooLarge("max_entries", extracted=entry_count, limit=limits.max_entries)

            name = member.name
            is_dir = member.isdir()
            is_link = member.issym() or member.islnk()
            is_special = not (member.isfile() or is_dir or is_link)
            verdict = classify_member(
                name,
                is_dir=is_dir,
                is_link=is_link,
                link_target=member.linkname or "",
                is_special=is_special,
                size=int(member.size),
            )
            dst = _dest_for(dest_resolved, name) if verdict == "ok" else None
            if verdict != "ok" or dst is None:
                rec = _skip_record(name, "skipped unsafe tar entry")
                skipped.append(rec)
                warnings.append(rec)
                continue
            try:
                ensure_no_symlink_ancestors(dest_resolved, dst if is_dir else dst.parent)
            except UnsafePathError:
                rec = _skip_record(name, "symlink ancestor rejected")
                skipped.append(rec)
                warnings.append(rec)
                continue
            if is_dir:
                dst.mkdir(parents=True, exist_ok=True)
                continue
            if dst.is_symlink():
                rec = _skip_record(name, "symlink destination rejected")
                skipped.append(rec)
                warnings.append(rec)
                continue
            try:
                src = tf.extractfile(member)
            except (tarfile.TarError, EOFError) as exc:
                raise ArchiveInvalid(f"cannot extract tar member {name}: {exc}") from exc
            if src is None:
                rec = _skip_record(name, "unreadable tar entry")
                skipped.append(rec)
                warnings.append(rec)
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                with src, open(dst, "wb") as out:
                    while True:
                        chunk = src.read(limits.chunk_size)
                        if not chunk:
                            break
                        extracted_bytes += len(chunk)
                        _check_limits(extracted_bytes, compressed, limits)
                        out.write(chunk)
            except (tarfile.TarError, EOFError) as exc:
                raise ArchiveInvalid(f"corrupt member in tar: {name} ({exc})") from exc
            if member.mode:
                try:
                    os.chmod(dst, int(member.mode) & 0o777)
                except OSError:
                    logger.warning("展開ファイルへの属性反映に失敗しました: %s", dst, exc_info=True)
    return ExtractReport(extracted_bytes, skipped, warnings)


# ──────────────────────────────────────────────
# 7z
# ──────────────────────────────────────────────


def _extract_7z_py7zr(archive_path: Path, dest_dir: Path, limits: ExtractLimits) -> ExtractReport:
    """
    EN: Extract 7z archive using py7zr library on Windows and Ubuntu environments.
    JA: WindowsおよびUbuntu環境においてpy7zrライブラリを用いて7zアーカイブを展開する。
    """
    import py7zr  # Termux ではインストールされないため遅延 import

    skipped: list[dict] = []
    warnings: list[dict] = []
    extracted_bytes = 0
    try:
        with py7zr.SevenZipFile(str(archive_path), mode="r") as zf:
            infos = zf.list()
    except Exception as exc:  # noqa: BLE001
        if exc.__class__.__name__ in ("Bad7zFile", "ArchiveError", "CrcError", "PasswordRequired"):
            raise ArchiveInvalid(f"invalid 7z archive: {exc}") from exc
        if isinstance(exc, (OSError, EOFError)):
            raise ArchiveInvalid(f"cannot read 7z file: {exc}") from exc
        raise

    if len(infos) > limits.max_entries:
        raise ExtractTooLarge("max_entries", extracted=len(infos), limit=limits.max_entries)

    total_declared = sum(int(getattr(i, "uncompressed", 0) or 0) for i in infos)
    compressed = sum(int(getattr(i, "compressed", 0) or 0) for i in infos) or os.path.getsize(archive_path)
    _check_limits(total_declared, compressed, limits)

    safe_targets: list[str] = []
    for info in infos:
        raw_name = getattr(info, "filename", "") or ""
        name = raw_name.replace("\\", "/")
        is_dir = bool(getattr(info, "is_directory", False)) or name.endswith("/")
        is_link = bool(getattr(info, "is_symlink", False))
        verdict = classify_member(
            name,
            is_dir=is_dir,
            is_link=is_link,
            link_target="",
            is_special=False,
            size=int(getattr(info, "uncompressed", 0) or 0),
        )
        if verdict != "ok":
            rec = _skip_record(name, "skipped unsafe 7z entry")
            skipped.append(rec)
            warnings.append(rec)
            continue
        safe_targets.append(raw_name)
        extracted_bytes += int(getattr(info, "uncompressed", 0) or 0)

    if safe_targets:
        try:
            with py7zr.SevenZipFile(str(archive_path), mode="r") as zf:
                zf.extract(path=str(dest_dir), targets=safe_targets)
        except Exception as exc:  # noqa: BLE001
            if exc.__class__.__name__ in ("Bad7zFile", "ArchiveError", "CrcError", "PasswordRequired"):
                raise ArchiveInvalid(f"invalid 7z archive extraction: {exc}") from exc
            if isinstance(exc, (OSError, EOFError)):
                raise ArchiveInvalid(f"cannot extract 7z file: {exc}") from exc
            raise
    return ExtractReport(extracted_bytes, skipped, warnings)


def _extract_7z_termux(archive_path: Path, dest_dir: Path, limits: ExtractLimits) -> ExtractReport:
    """
    EN: Extract 7z archive using external 7z command in Termux environment.
    JA: Termux環境において外部7zコマンドを呼び出して7zアーカイブを展開する。
    """
    try:
        entries = sevenzip.list_entries(str(archive_path))
    except Exception as exc:  # noqa: BLE001
        raise ArchiveInvalid(f"cannot list 7z entries: {exc}") from exc
    if len(entries) > limits.max_entries:
        raise ExtractTooLarge("max_entries", extracted=len(entries), limit=limits.max_entries)
    total_declared = sum(int(e["size"]) for e in entries if not e["is_dir"])
    _check_limits(total_declared, os.path.getsize(archive_path), limits)

    skipped: list[dict] = []
    warnings: list[dict] = []
    extracted_bytes = 0
    safe_targets: list[str] = []
    for entry in entries:
        name = str(entry["name"])
        verdict = classify_member(
            name,
            is_dir=bool(entry["is_dir"]),
            is_link=bool(entry.get("is_link", False)),
            link_target="",
            is_special=False,
            size=int(entry["size"]),
        )
        if verdict != "ok":
            rec = _skip_record(name, "skipped unsafe 7z entry")
            skipped.append(rec)
            warnings.append(rec)
            continue
        if not entry["is_dir"]:
            safe_targets.append(name)
            extracted_bytes += int(entry["size"])

    if safe_targets:
        try:
            if len(safe_targets) == len([e for e in entries if not e["is_dir"]]) and not skipped:
                sevenzip.extract(str(archive_path), str(dest_dir))
            else:
                sevenzip.extract(str(archive_path), str(dest_dir), targets=safe_targets)
        except Exception as exc:  # noqa: BLE001
            raise ArchiveInvalid(f"7z extraction failed: {exc}") from exc
    return ExtractReport(extracted_bytes, skipped, warnings)


# ──────────────────────────────────────────────
# 公開 API ( 契約)
# ──────────────────────────────────────────────


async def extract_archive(
    archive_path: Path,
    dest_dir: Path,
    *,
    fmt: str,
    limits: ExtractLimits,
    password: None = None,
) -> ExtractReport:
    """
    EN: Asynchronously extract archive to destination directory with entry safety checks and resource bounds.
    JA: エントリ安全性検査およびリソース境界を適用しながら展開先ディレクトリへアーカイブを非同期展開する。
    """
    if fmt not in ARCHIVE_FORMATS:
        raise ValueError(f"unsupported archive format: {fmt}")
    if password is not None:
        raise ValueError("password-protected archives are not supported")
    archive_path = Path(archive_path)
    dest_dir = Path(dest_dir)
    return await asyncio.to_thread(_extract, archive_path, dest_dir, limits, fmt)


# EN: Raised by the decompressors and by zipfile for damaged, encrypted, or unsupported contents.
# JA: 壊れた内容、暗号化された内容、対応していない形式に対して、展開ライブラリと zipfile が送出する例外。
_DAMAGED_CONTENT = (zlib.error, lzma.LZMAError, RuntimeError)


def _extract(archive_path: Path, dest_dir: Path, limits: ExtractLimits, fmt: str) -> ExtractReport:
    """
    EN: Extract, and tell a damaged archive (ArchiveInvalid) from trouble with the storage (OSError), because only the
        latter is worth trying again.
    JA: 展開し、圧縮ファイルの破損（ArchiveInvalid）と保存先の問題（OSError）を区別する。やり直す意味があるのは
        後者だけであるため。
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    try:
        if fmt == "zip":
            return _extract_zip_sync(archive_path, dest_dir, limits)
        if fmt == "7z":
            extract_7z = _extract_7z_termux if is_termux() else _extract_7z_py7zr
            return extract_7z(archive_path, dest_dir, limits)
        return _extract_tar_sync(archive_path, dest_dir, limits, fmt)
    except ArchiveInvalid as exc:
        # EN: Decompressors report damaged data as an OSError without a number. Numbered ones come from the system.
        # JA: 展開ライブラリは、壊れたデータを番号のない OSError で報告する。番号付きのものは OS によるもの。
        if isinstance(exc.__cause__, OSError) and exc.__cause__.errno is not None:
            raise exc.__cause__ from None
        raise
    except OSError as exc:
        if exc.errno is not None:
            raise
        raise ArchiveInvalid(f"damaged archive data: {exc}") from exc
    except _DAMAGED_CONTENT as exc:
        raise ArchiveInvalid(f"damaged archive data: {exc}") from exc
