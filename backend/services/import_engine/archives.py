"""[今回追加: インポート刷新 Part 04] アーカイブ形式判定と安全性付き展開。

要件 REQ-009 / REQ-010、全体編 §H-3 の確定シグネチャどおりに実装する。

- detect_archive_format: 先頭シグネチャ優先・拡張子フォールバックで 6 形式
  ("zip" / "7z" / "tar" / "tar.gz" / "tar.bz2" / "tar.xz") を判定する。
  判定不能は ValueError (呼び出し側で 400 IMPORT_ARCHIVE_UNSUPPORTED)。
- extract_archive: 危険エントリは safety.classify_member で "skip" と判定した
  もののみ除外し ExtractReport.skipped / warnings に記録する (全体中断しない。
  REQ-009)。ExtractLimits.max_extract_bytes (展開後上限) と max_ratio
  (圧縮率) を強制し、超過時は ExtractTooLarge を送出する。

展開バックエンド:
  - ZIP: 標準 zipfile。メンバー名は _normalize_member_name (Shift_JIS 正規化。
    services/server_import_service から import_engine 側へ移設。旧参照の
    更新は Part 06) を適用する。
  - 7z: Windows/Ubuntu は py7zr、Termux は services/sevenzip 経由の外部
    7z コマンド (OS 分岐は platform_utils.is_termux())。
  - tar 系: 標準 tarfile (展開前にメンバー検証)。

重い処理はすべて asyncio.to_thread で逃がし、イベントループをブロックしない。
"""

from __future__ import annotations

import asyncio
import logging
import os
import stat
import tarfile
import zipfile
from pathlib import Path
from typing import NamedTuple, Optional

from core.config import settings
from core.platform_utils import is_termux

from services import sevenzip
from services.import_engine.safety import classify_member

logger = logging.getLogger(__name__)

# 判定可能なアーカイブ形式 (§H-3 の 6 値)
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
    """ZIP 内のファイル名を正規化する。

    services/server_import_service._normalize_member_name からの移設 (Part 06 で
    旧参照を更新する)。zipfile は UTF-8 フラグが無いエントリ名を CP437 で
    デコードするため、Windows (日本語環境) で作成された ZIP の日本語名が
    文字化けする。raw bytes に戻して UTF-8 → CP932 の順に再デコードを試みる。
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
    max_extract_bytes: int
    max_ratio: float
    chunk_size: int


class ExtractReport(NamedTuple):
    extracted_bytes: int
    skipped: list[dict]
    warnings: list[dict]


class ExtractTooLarge(Exception):
    """展開後上限または圧縮率の上限を超過した (呼び出し側で 413 IMPORT_TOO_LARGE)。"""

    def __init__(self, reason: str, *, extracted: int = 0, limit: int = 0):
        super().__init__(reason)
        self.reason = reason
        self.extracted = extracted
        self.limit = limit


class ArchiveInvalid(Exception):
    """アーカイブが破損している、または形式として読み取り不能 (呼び出し側で IMPORT_ARCHIVE_INVALID)。"""


def default_limits() -> ExtractLimits:
    """設定 (§F-4) から既定の展開上限を組み立てる。"""
    return ExtractLimits(
        max_extract_bytes=int(settings.IMPORT_MAX_EXTRACT_BYTES),
        max_ratio=float(settings.IMPORT_MAX_COMPRESSION_RATIO),
        chunk_size=int(settings.IMPORT_CHUNK_SIZE_BYTES),
    )


def detect_archive_format(path: Path, file_name: str) -> str:
    """アーカイブ形式を判定する (シグネチャ優先・拡張子フォールバック)。

    戻り値は "zip" / "7z" / "tar" / "tar.gz" / "tar.bz2" / "tar.xz" のいずれか。
    判定不能な場合は ValueError を送出する (→ 400 IMPORT_ARCHIVE_UNSUPPORTED)。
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
    lower = (file_name or "").lower()
    for suffix, fmt in _EXTENSION_MAP:
        if lower.endswith(suffix):
            return fmt
    return None


def _check_limits(total_declared: int, compressed_bytes: int, limits: ExtractLimits) -> None:
    """展開後上限と圧縮率を検査する (REQ-008)。"""
    if total_declared > limits.max_extract_bytes:
        raise ExtractTooLarge("max_extract_bytes", extracted=total_declared, limit=limits.max_extract_bytes)
    if compressed_bytes > 0 and total_declared > int(compressed_bytes * limits.max_ratio):
        raise ExtractTooLarge("max_ratio", extracted=total_declared, limit=int(compressed_bytes * limits.max_ratio))


def _dest_for(dest_dir: Path, name: str) -> Optional[Path]:
    """正規化済みメンバー名を展開先配下のパスへ解決する (多層防御)。"""
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".", "..")]
    if not parts:
        return None
    return dest_dir.joinpath(*parts)


def _skip_record(name: str, reason: str) -> dict:
    return {"code": "unsafe_entry", "path": name, "detail": reason}


# ──────────────────────────────────────────────
# ZIP
# ──────────────────────────────────────────────


def _extract_zip_sync(archive_path: Path, dest_dir: Path, limits: ExtractLimits) -> ExtractReport:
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

        total_declared = sum(int(i.file_size) for i in infos)
        compressed = sum(int(i.compress_size) for i in infos)
        _check_limits(total_declared, compressed, limits)

        for info in infos:
            name = _normalize_member_name(info.filename)
            is_dir = info.is_dir()
            mode = (int(info.external_attr) >> 16) & 0xFFFF
            is_link = stat.S_ISLNK(mode)
            # ファイル種別ビット (S_IFMT) が無い場合は通常ファイルとして扱う
            # (zipfile.writestr の既定は 0o600<<16 で種別ビットを含まない)。
            file_type = stat.S_IFMT(mode)
            is_special = file_type not in (0, stat.S_IFREG, stat.S_IFDIR, stat.S_IFLNK)
            verdict = classify_member(
                name,
                is_dir=is_dir,
                is_link=is_link,
                link_target="",
                is_special=is_special,
                size=int(info.file_size),
            )
            dst = _dest_for(dest_dir, name) if verdict == "ok" else None
            if verdict != "ok" or dst is None:
                rec = _skip_record(name, "skipped unsafe zip entry")
                skipped.append(rec)
                warnings.append(rec)
                continue
            if is_dir:
                dst.mkdir(parents=True, exist_ok=True)
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                with zf.open(info) as src, open(dst, "wb") as out:
                    while True:
                        chunk = src.read(limits.chunk_size)
                        if not chunk:
                            break
                        out.write(chunk)
            except (zipfile.BadZipFile, EOFError) as exc:
                raise ArchiveInvalid(f"corrupt member in zip: {name} ({exc})") from exc
            extracted_bytes += int(info.file_size)
            # アーカイブの実行属性を維持する (REQ-024)。無ければ触らない。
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
        try:
            members = tf.getmembers()
        except (tarfile.TarError, EOFError, OSError) as exc:
            raise ArchiveInvalid(f"corrupt tar structure: {exc}") from exc

        total_declared = sum(int(m.size) for m in members if m.isfile())
        _check_limits(total_declared, os.path.getsize(archive_path), limits)

        for member in members:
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
            dst = _dest_for(dest_dir, name) if verdict == "ok" else None
            if verdict != "ok" or dst is None:
                rec = _skip_record(name, "skipped unsafe tar entry")
                skipped.append(rec)
                warnings.append(rec)
                continue
            if is_dir:
                dst.mkdir(parents=True, exist_ok=True)
                continue
            if is_link:
                # ルート内に解決できるリンクのみ作成する (classify_member が保証)。
                # 作成に失敗した場合 (Windows 権限等) は警告して継続する。
                try:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    if dst.exists() or dst.is_symlink():
                        dst.unlink()
                    if member.issym():
                        os.symlink(member.linkname, dst)
                    else:
                        target = _dest_for(dest_dir, member.linkname)
                        if target is not None and target.exists():
                            os.link(target, dst)
                except OSError:
                    rec = _skip_record(name, "link creation failed")
                    warnings.append(rec)
                    logger.warning("リンクの作成に失敗しました: %s", dst, exc_info=True)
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
                        out.write(chunk)
            except (tarfile.TarError, EOFError) as exc:
                raise ArchiveInvalid(f"corrupt member in tar: {name} ({exc})") from exc
            extracted_bytes += int(member.size)
            # アーカイブの実行属性を維持する (REQ-024)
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
    """Windows/Ubuntu 向け 7z 展開 (py7zr)。

    py7zr の FileInfo は UNIX 属性・リンクターゲットを安定して公開しないため、
    シンボリックリンクは保守的にすべてスキップする (REQ-009 のスキップ方式)。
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
    """Termux 向け 7z 展開 (services/sevenzip 経由の外部 7z コマンド)。

    安全メンバーのみを targets として外部コマンドへ渡すことで、危険エントリを
    スキップしつつ展開を継続する (REQ-009)。sevenzip.extract 内部でも
    validate_archive_members による再検証が行われる (多層防御)。
    """
    try:
        entries = sevenzip.list_entries(str(archive_path))
    except Exception as exc:  # noqa: BLE001
        raise ArchiveInvalid(f"cannot list 7z entries: {exc}") from exc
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
            is_link=False,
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
# 公開 API (§H-3 契約)
# ──────────────────────────────────────────────


async def extract_archive(
    archive_path: Path,
    dest_dir: Path,
    *,
    fmt: str,
    limits: ExtractLimits,
    password: None = None,
) -> ExtractReport:
    """アーカイブを安全性チェック付きで展開する (REQ-009 / REQ-010)。

    - 危険エントリはスキップし skipped/warnings に記録する (全体中断しない)。
    - 展開後上限・圧縮率超過は ExtractTooLarge を送出する。
    - 内部は asyncio.to_thread で実行し、イベントループをブロックしない。
    - password は将来拡張用の予約引数 (現状は None のみ許容)。
    """
    if fmt not in ARCHIVE_FORMATS:
        raise ValueError(f"unsupported archive format: {fmt}")
    if password is not None:
        raise ValueError("password-protected archives are not supported")
    archive_path = Path(archive_path)
    dest_dir = Path(dest_dir)
    await asyncio.to_thread(dest_dir.mkdir, parents=True, exist_ok=True)

    if fmt == "zip":
        return await asyncio.to_thread(_extract_zip_sync, archive_path, dest_dir, limits)
    if fmt == "7z":
        if is_termux():
            return await asyncio.to_thread(_extract_7z_termux, archive_path, dest_dir, limits)
        return await asyncio.to_thread(_extract_7z_py7zr, archive_path, dest_dir, limits)
    return await asyncio.to_thread(_extract_tar_sync, archive_path, dest_dir, limits, fmt)
