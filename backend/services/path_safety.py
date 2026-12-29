# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Path traversal protection, local backup boundary enforcement, and hardened archive extraction utilities.
JA: パストラバーサル防止、ローカルバックアップ境界強制、および安全なアーカイブ展開機能を提供するセキュリティ基盤。
"""

from __future__ import annotations

import io
import os
import posixpath
import stat
import tarfile
import zipfile
from pathlib import Path
from typing import Any, Iterable, Iterator, Union

from fastapi import HTTPException

PathLike = Union[str, Path]

I18N_PATH_TRAVERSAL = "i18n:api.files.path_traversal"

# EN: Files controlling Java/server startup arguments restricted to administrators.
# JA: サーバー起動コマンドや JVM 引数を制御するため管理者のみ編集・置換を許可する保護対象ファイル名。
PROTECTED_LAUNCH_BASENAMES: frozenset[str] = frozenset(
    {
        "run.sh",
        "run.bat",
        "start.sh",
        "start.bat",
        "user_jvm_args.txt",
        "unix_args.txt",
        "win_args.txt",
    }
)


# EN: Folder under SERVERS_DIR that holds files being received. Staying on the same volume as the servers lets a
#     finished import be put in place by renaming, including when only SERVERS_DIR is mounted into a container.
# JA: 受信中のファイルを置く、SERVERS_DIR 配下のフォルダ。サーバーと同じボリュームに置くことで、コンテナに
#     SERVERS_DIR だけをマウントしている場合も、完了時の配置が名前の変更だけで済む。
STAGING_ROOT_NAME = ".import-staging"


def is_staging_name(name: str) -> bool:
    """
    EN: Return whether a folder directly under SERVERS_DIR is the working area of imports rather than a server.
        Windows ignores trailing dots and spaces, so "name." would open the same folder.
    JA: SERVERS_DIR 直下のフォルダが、サーバーではなく取り込み用の作業領域かどうかを返す。
        Windows は末尾のドットと空白を無視するため、「name.」でも同じフォルダが開かれる。
    """
    return name.rstrip(" .").casefold() == STAGING_ROOT_NAME


# EN: Working folder of uploads inside a server that is stored on another volume than SERVERS_DIR, where files could
#     not be placed by renaming otherwise.
# JA: SERVERS_DIR とは別のボリュームにあるサーバーの中に作る、アップロード用の作業フォルダ。同じボリュームでなければ、
#     名前の変更だけで配置することができないため。
UPLOAD_ROOT_NAME = ".sectortail-upload"


def is_work_folder(name: str) -> bool:
    """
    EN: Return whether a top-level name belongs to SectorTail's own working folders, which users never see or change.
    JA: 最上位の名前が、利用者には見せず変更もさせない、SectorTail 自身の作業フォルダかどうかを返す。
    """
    return is_staging_name(name) or name.rstrip(" .").casefold() == UPLOAD_ROOT_NAME


class UnsafePathError(ValueError):
    """
    EN: Exception raised when a filesystem or archive path escapes its permitted boundary.
    JA: ファイルシステムまたはアーカイブ内のパスが許可された境界を逸脱した場合に送出される例外。
    """


def resolve_within(base: PathLike, rel: str) -> Path:
    """
    EN: Resolve relative path within base directory, raising UnsafePathError if it escapes boundary.
    JA: ベースディレクトリ配下に相対パスを解決し、境界外に逸脱する場合は UnsafePathError を送出する。
    """
    raw_rel = str(rel)
    if "\x00" in raw_rel:
        raise UnsafePathError("NUL byte in path")
    base_p = Path(base).resolve()
    target = (base_p / raw_rel).resolve()
    try:
        target.relative_to(base_p)
    except ValueError:
        raise UnsafePathError(f"Path traversal detected: {rel}") from None
    return target


def safe_join(base: PathLike, rel: str) -> Path:
    """
    EN: Resolve path for API routers, raising HTTPException(400) if it escapes base boundary.
    JA: API ルーター向けにパスを解決し、ベース境界外に逸脱した場合は 400 エラーを送出する。
    """
    try:
        return resolve_within(base, rel)
    except ValueError:
        raise HTTPException(status_code=400, detail=I18N_PATH_TRAVERSAL) from None


def is_protected_launch_file(rel_path: str) -> bool:
    """
    EN: Return True if normalized path refers to a protected server launch script or argfile.
    JA: 正規化後のパスまたはファイル名がサーバー起動制御ファイル（run.sh / argfile 等）に該当する場合 True を返す。
    """
    raw = str(rel_path or "").replace("\\", "/").strip()
    if not raw:
        return False
    # EN: Collapse "." and ".." first because the filesystem opens "run.sh/." and "run.sh/x/.." as run.sh.
    # JA: ファイルシステムは "run.sh/." や "run.sh/x/.." を run.sh として開くため、先に "." と ".." を畳み込む。
    basename = posixpath.normpath(raw).rsplit("/", 1)[-1]
    # EN: Win32 ignores trailing dots/spaces and treats ":" as an alternate data stream of the same file.
    # JA: Win32 は末尾のドットと空白を無視し、":" 以降を同じファイルの代替データストリームとして扱う。
    basename = basename.split(":", 1)[0].rstrip(" .").lower()
    return basename in PROTECTED_LAUNCH_BASENAMES


def iter_protected_launch_files(root: PathLike) -> Iterator[Path]:
    """
    EN: Yield protected launch files at or below root without following symbolic links.
    JA: root 自身または配下にある保護対象の起動ファイルを、シンボリックリンクを辿らずに列挙する。
    """
    root_p = Path(root)
    if root_p.is_symlink():
        return
    if root_p.is_file():
        if is_protected_launch_file(root_p.name):
            yield root_p
        return
    for current, _dirs, files in os.walk(root_p, followlinks=False):
        for name in files:
            if is_protected_launch_file(name):
                yield Path(current) / name


def ensure_no_symlink_ancestors(base_resolved: Path, target_path: Path) -> None:
    """
    EN: Verify neither target_path nor any intermediate component below base_resolved is a symbolic link.
    JA: 対象パスおよび base_resolved 配下の全中間ディレクトリにシンボリックリンクが含まれないことを検証する。
    """
    rel = target_path.relative_to(base_resolved)
    cur = base_resolved
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise UnsafePathError(f"Symlink component rejected: {cur}")


def allowed_local_backup_roots() -> list[Path]:
    """
    EN: Return deduplicated resolved directory roots permitted for local backup operations.
    JA: ローカルバックアップ処理および宛先として許可される正規化済みルートディレクトリ一覧を返す。
    """
    from core.config import settings

    roots: list[Path] = []
    primary = str(getattr(settings, "BACKUP_DIR", "") or "./backups").strip()
    if primary:
        roots.append(Path(primary).resolve())
    extra_raw = str(getattr(settings, "BACKUP_ALLOWED_LOCAL_ROOTS", "") or "").strip()
    for item in extra_raw.split(","):
        cleaned = item.strip()
        if cleaned:
            roots.append(Path(cleaned).resolve())

    unique: list[Path] = []
    seen: set[Path] = set()
    for root in roots:
        if root not in seen:
            seen.add(root)
            unique.append(root)
    return unique


def validate_local_backup_path(raw_path: str) -> Path:
    """
    EN: Validate that raw_path resolves within BACKUP_DIR or configured BACKUP_ALLOWED_LOCAL_ROOTS.
    JA: 指定されたローカルパスが BACKUP_DIR または BACKUP_ALLOWED_LOCAL_ROOTS 配下に収まることを検証する。
    """
    cleaned = str(raw_path or "").strip()
    if not cleaned or "\x00" in cleaned:
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")

    norm = cleaned.replace("\\", "/")
    parts = [p for p in norm.split("/") if p]
    if ".." in parts:
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")

    candidate = Path(cleaned).resolve()
    roots = allowed_local_backup_roots()
    if not any(candidate.is_relative_to(root) for root in roots):
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
    return candidate


def validate_archive_members(destination: PathLike, names: Iterable[str]) -> None:
    """
    EN: Prevent Zip Slip by verifying all archive member paths remain inside destination.
    JA: アーカイブ展開の Zip Slip を防ぐため、全メンバーパスが展開先ディレクトリ配下に収まることを検証する。
    """
    dest = Path(destination).resolve()
    for name in names:
        raw_name = str(name)
        if "\x00" in raw_name:
            raise UnsafePathError(f"Unsafe archive member path: {name}")
        n = raw_name.replace("\\", "/")
        if not n:
            continue
        if n.startswith("/") or (len(n) > 1 and n[1] == ":"):
            raise UnsafePathError(f"Unsafe archive member path: {name}")
        parts = [p for p in n.split("/") if p not in ("", ".")]
        if ".." in parts:
            raise UnsafePathError(f"Unsafe archive member path: {name}")
        try:
            (dest / n).resolve().relative_to(dest)
        except ValueError:
            raise UnsafePathError(f"Unsafe archive member path: {name}") from None


def _normalize_archive_rel_path(dest_resolved: Path, raw_name: str) -> tuple[str, Path] | None:
    if "\x00" in raw_name:
        raise UnsafePathError(f"Unsafe archive member path: {raw_name}")
    n = raw_name.replace("\\", "/")
    if not n or n in (".", "./"):
        return None
    if n.startswith("/") or (len(n) > 1 and n[1] == ":"):
        raise UnsafePathError(f"Unsafe archive member path: {raw_name}")
    parts = [p for p in n.split("/") if p not in ("", ".")]
    if ".." in parts:
        raise UnsafePathError(f"Unsafe archive member path: {raw_name}")
    if not parts:
        return None
    clean_rel = "/".join(parts)
    target = resolve_within(dest_resolved, clean_rel)
    if target == dest_resolved:
        return None
    return clean_rel, target


def _normalize_include_prefixes(include_prefixes: Iterable[str] | None) -> tuple[str, ...] | None:
    """
    EN: Normalize optional archive member path prefixes for selective extraction filtering.
    JA: 部分展開フィルタ用の任意アーカイブメンバーパスのプレフィックス群を正規化する。
    """
    if include_prefixes is None:
        return None
    normalized: list[str] = []
    for raw in include_prefixes:
        clean = str(raw or "").replace("\\", "/").strip("/")
        if "\x00" in clean:
            raise UnsafePathError("NUL byte in include prefix")
        parts = [p for p in clean.split("/") if p not in ("", ".")]
        if ".." in parts:
            raise UnsafePathError(f"Unsafe include prefix: {raw}")
        if parts:
            normalized.append("/".join(parts))
    return tuple(normalized)


def _matches_include_prefixes(clean_rel: str, prefixes: tuple[str, ...] | None) -> bool:
    if prefixes is None:
        return True
    return any(clean_rel == prefix or clean_rel.startswith(f"{prefix}/") for prefix in prefixes)


# EN: Below this size, a high compression ratio is harmless and common, for example with small text files.
# JA: この大きさまでは、小さなテキストなどで圧縮率が高くなるのは普通で、害もない。
RATIO_THRESHOLD_BYTES = 1_048_576


def safe_extract_zip(
    zip_source: PathLike | bytes | io.IOBase,
    dest_dir: PathLike,
    *,
    max_bytes: int,
    max_entries: int,
    max_ratio: int,
    reject_symlinks: bool = True,
    reject_launch_files: bool = False,
    skipped_launch_files: list[str] | None = None,
    include_prefixes: Iterable[str] | None = None,
    ratio_threshold_bytes: int = RATIO_THRESHOLD_BYTES,
    chunk_size: int = 65536,
) -> tuple[int, int]:
    """
    EN: Safely extract a ZIP archive with symlink rejection, Zip Slip validation, entry caps, and real streamed byte limits.
        When skipped_launch_files is given, protected launch files are left out and appended to it instead of extracted.
    JA: シンボリックリンク拒否・Zip Slip 検証・エントリ数上限・実展開バイト数・圧縮率検証付きで ZIP を安全に展開する。
        skipped_launch_files を渡した場合、保護対象の起動ファイルは展開せず、そのリストへ追加する。
    """
    dest_resolved = Path(dest_dir).resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)
    norm_prefixes = _normalize_include_prefixes(include_prefixes)

    compressed_total = 0
    if isinstance(zip_source, (str, Path)):
        src_path = Path(zip_source)
        if src_path.is_file():
            compressed_total = src_path.stat().st_size
        zf_input: Union[PathLike, io.IOBase] = src_path
    elif isinstance(zip_source, bytes):
        compressed_total = len(zip_source)
        zf_input = io.BytesIO(zip_source)
    else:
        zf_input = zip_source
        try:
            pos = zf_input.tell()
            zf_input.seek(0, os.SEEK_END)
            compressed_total = zf_input.tell()
            zf_input.seek(pos, os.SEEK_SET)
        except Exception:  # noqa: BLE001
            compressed_total = 0

    total_bytes = 0
    entry_count = 0

    with zipfile.ZipFile(zf_input, "r") as zf:
        infos = zf.infolist()
        if len(infos) > max_entries:
            raise UnsafePathError("Archive entry count limit exceeded")

        if compressed_total <= 0:
            compressed_total = sum(max(0, int(i.compress_size)) for i in infos)

        for info in infos:
            entry_count += 1
            mode = (int(info.external_attr) >> 16) & 0xFFFF
            if reject_symlinks and stat.S_ISLNK(mode):
                raise UnsafePathError(f"Symlink entry rejected: {info.filename}")
            file_type = stat.S_IFMT(mode)
            if file_type not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise UnsafePathError(f"Special file entry rejected: {info.filename}")

            normalized = _normalize_archive_rel_path(dest_resolved, info.filename)
            if normalized is None:
                continue
            clean_rel, target = normalized

            if not _matches_include_prefixes(clean_rel, norm_prefixes):
                continue

            if reject_launch_files and is_protected_launch_file(clean_rel):
                raise UnsafePathError("i18n:api.files.launch_script_admin_only")
            if skipped_launch_files is not None and is_protected_launch_file(clean_rel):
                skipped_launch_files.append(clean_rel)
                continue

            if info.is_dir():
                ensure_no_symlink_ancestors(dest_resolved, target)
                target.mkdir(parents=True, exist_ok=True)
                continue

            ensure_no_symlink_ancestors(dest_resolved, target.parent)
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_symlink():
                raise UnsafePathError(f"Symlink destination rejected: {clean_rel}")

            with zf.open(info, "r") as src, open(target, "wb") as out:
                while True:
                    chunk = src.read(chunk_size)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        raise UnsafePathError("Archive decompressed size limit exceeded")
                    if (
                        max_ratio > 0
                        and compressed_total > 0
                        and total_bytes > ratio_threshold_bytes
                        and total_bytes > compressed_total * max_ratio
                    ):
                        raise UnsafePathError("Archive compression ratio limit exceeded")
                    out.write(chunk)

    return total_bytes, entry_count


def safe_extract_tar(
    tar_source: PathLike | io.IOBase,
    dest_dir: PathLike,
    *,
    max_bytes: int,
    max_entries: int,
    max_ratio: int,
    reject_launch_files: bool = False,
    skipped_launch_files: list[str] | None = None,
    include_prefixes: Iterable[str] | None = None,
    ratio_threshold_bytes: int = RATIO_THRESHOLD_BYTES,
    chunk_size: int = 65536,
) -> tuple[int, int]:
    """
    EN: Incrementally extract TAR/compressed TAR archives enforcing symlink/hardlink rejection, entry caps, and real streamed byte limits.
        When skipped_launch_files is given, protected launch files are left out and appended to it instead of extracted.
    JA: TAR 系アーカイブを逐次走査で展開し、シンボリック/ハードリンク拒否・エントリ数上限・実展開バイト数上限を強制する。
        skipped_launch_files を渡した場合、保護対象の起動ファイルは展開せず、そのリストへ追加する。
    """
    dest_resolved = Path(dest_dir).resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)
    norm_prefixes = _normalize_include_prefixes(include_prefixes)
    source: dict[str, Any]
    if isinstance(tar_source, io.IOBase):
        compressed_total = tar_source.seek(0, os.SEEK_END)
        tar_source.seek(0)
        source = {"fileobj": tar_source}
    else:
        src_path = Path(tar_source)
        compressed_total = src_path.stat().st_size if src_path.is_file() else 0
        source = {"name": src_path}

    total_bytes = 0
    entry_count = 0

    with tarfile.open(mode="r:*", **source) as tf:
        while True:
            member = tf.next()
            if member is None:
                break
            entry_count += 1
            if entry_count > max_entries:
                raise UnsafePathError("Archive entry count limit exceeded")

            if member.issym() or member.islnk() or not (member.isdir() or member.isreg()):
                raise UnsafePathError(f"Unsafe TAR link or special entry rejected: {member.name}")

            normalized = _normalize_archive_rel_path(dest_resolved, member.name)
            if normalized is None:
                continue
            clean_rel, target = normalized

            if not _matches_include_prefixes(clean_rel, norm_prefixes):
                continue

            if reject_launch_files and is_protected_launch_file(clean_rel):
                raise UnsafePathError("i18n:api.files.launch_script_admin_only")
            if skipped_launch_files is not None and is_protected_launch_file(clean_rel):
                skipped_launch_files.append(clean_rel)
                continue

            if member.isdir():
                ensure_no_symlink_ancestors(dest_resolved, target)
                target.mkdir(parents=True, exist_ok=True)
                continue

            ensure_no_symlink_ancestors(dest_resolved, target.parent)
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_symlink():
                raise UnsafePathError(f"Symlink destination rejected: {clean_rel}")

            fileobj = tf.extractfile(member)
            if fileobj is None:
                continue
            with fileobj, open(target, "wb") as out:
                while True:
                    chunk = fileobj.read(chunk_size)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        raise UnsafePathError("Archive decompressed size limit exceeded")
                    if (
                        max_ratio > 0
                        and compressed_total > 0
                        and total_bytes > ratio_threshold_bytes
                        and total_bytes > compressed_total * max_ratio
                    ):
                        raise UnsafePathError("Archive compression ratio limit exceeded")
                    out.write(chunk)

    return total_bytes, entry_count
