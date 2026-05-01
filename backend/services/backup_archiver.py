"""
バックアップアーカイバ。

不具合②対応 (各タスク内部進捗の取得):
  ``create_archive`` / ``encrypt_file_with_progress`` / ``calculate_hashes``
  に進捗コールバック ``progress_cb(done_bytes, total_bytes)`` を追加し、
  通知センターのサブ進捗バーを駆動できるようにした。
  既存呼び出し (cb=None) は従来動作のまま。

不具合①対応:
  ライブバックアップは ``backup_runtime`` 側で
  「ステージングコピー → そのコピーを source としてアーカイブ作成」
  という形に切り替わった。本モジュール自体は staging_dir をそのまま
  ``server_dir`` 引数として渡される前提で動く (後方互換のため
  実サーバーディレクトリを直接渡されても従来通り動作する)。

不具合④対応:
  ``verify_archive_contents(archive_path, fmt, expected_rels)`` を新設し、
  「事前確定した対象ファイル一覧」と「実際のアーカイブ内容」を突き合わせる。
  欠損 / サイズ不一致を検出して呼び出し側に返し、これを根拠に
  「対象ファイル欠損のバックアップを success にしない」を実現する。

今回 (不具合 ① / ②) の追加修正:
  Minecraft の ``session.lock`` は **常に** バックアップ対象から除外する。
  (Minecraft は world ディレクトリを持つ各レベルで session.lock を排他制御に
  使用しており、稼働中のサーバーが書き込みハンドルを掴み続けているため、
  そもそもコピーしてはいけない。リストア時にも有害。)
  - ``collect_backup_items`` で物理ファイル名 ``session.lock`` を絶対に
    収集しない (ユーザー指定の include / exclude より優先)。
  - ``verify_archive_contents`` も「期待リスト = collect_backup_items 由来」 に
    なっており、session.lock は最初から含まれないため、整合性チェックでも
    必須扱いされない (= UI に「欠損」として通知されない)。
"""
import hashlib
import os
import tarfile
import zipfile
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Tuple

import py7zr


# 進捗コールバック型: (done_bytes:int, total_bytes:int) -> None
ProgressCb = Optional[Callable[[int, int], None]]


# ---------------------------------------------------------------------------
# 不具合 ① / ②: バックアップ対象として **常に除外する** ファイル名集合。
#
# - Minecraft の `session.lock` は world / world_nether / world_the_end など
#   各レベルディレクトリ直下に存在する排他ロックファイル。
# - サーバー起動中は OS レベルで掴まれており、コピーすると Permission/共有違反を
#   起こす上、リストア時に他プロセスのセッションロックを巻き込む形になり有害。
# - そのため UI / 実バックアップ / 整合性チェックのすべてで一貫して
#   「対象に含めない」扱いにする。
#
# 注意: 「`session.lock` という名前のファイル」だけを除外する (ディレクトリは
#        対象外)。他のファイル / ディレクトリは巻き込まないこと。
# ---------------------------------------------------------------------------
ALWAYS_SKIPPED_BASENAMES: frozenset[str] = frozenset({"session.lock"})


def _is_always_skipped_basename(name: str) -> bool:
    """``session.lock`` 等、**実体ファイル名**で常にスキップすべきか判定する。"""
    return name in ALWAYS_SKIPPED_BASENAMES


def preset_to_level(preset: str) -> int:
    mapping = {
        "none": 0,
        "store": 0,
        "low": 2,
        "medium": 5,
        "high": 7,
        "max": 9,
    }
    return mapping.get(preset or "medium", 5)


def resolve_level(mode: str, preset: str, custom_level: int) -> int:
    if mode == "custom":
        return max(0, min(9, int(custom_level)))
    return preset_to_level(preset)


def collect_backup_items(server_dir: str, includes: List[str], excludes: List[str]) -> List[Tuple[str, str]]:
    """
    バックアップ対象ファイルを収集する。

    不具合 ① / ②:
      ``session.lock`` (= ``ALWAYS_SKIPPED_BASENAMES``) は、ユーザーが
      include / exclude 何も指定していなくても、また include で明示的に
      ファイルパスを指定していても、必ず除外する。
    """
    roots: Iterable[str]
    if includes:
        roots = [os.path.join(server_dir, item) for item in includes]
    else:
        roots = [server_dir]
    items: list[tuple[str, str]] = []
    seen: set[str] = set()
    for root in roots:
        if not os.path.exists(root):
            continue
        if os.path.isfile(root):
            base = os.path.basename(root)
            # 不具合 ① / ②: include で session.lock 自体を直接指定しても収集しない。
            if _is_always_skipped_basename(base):
                continue
            rel = os.path.relpath(root, server_dir).replace("\\", "/")
            if _is_excluded(rel, excludes) or rel in seen:
                continue
            items.append((root, rel))
            seen.add(rel)
            continue
        for current_root, dirs, files in os.walk(root):
            rel_root = os.path.relpath(current_root, server_dir).replace("\\", "/")
            dirs[:] = [d for d in dirs if d != "backups"]
            dirs[:] = [d for d in dirs if not _is_excluded(f"{rel_root}/{d}".strip("./"), excludes)]
            for file_name in files:
                # 不具合 ① / ②: session.lock は常時除外。
                if _is_always_skipped_basename(file_name):
                    continue
                full = os.path.join(current_root, file_name)
                rel = os.path.relpath(full, server_dir).replace("\\", "/")
                if _is_excluded(rel, excludes) or rel in seen:
                    continue
                items.append((full, rel))
                seen.add(rel)
    items.sort(key=lambda item: item[1])
    return items


def _total_size(items: List[Tuple[str, str]]) -> int:
    total = 0
    for path, _ in items:
        try:
            total += os.path.getsize(path)
        except OSError:
            pass
    return max(total, 1)  # 0 除算回避


def create_archive(
    server_dir: str,
    archive_path: str,
    fmt: str,
    level: int,
    items: List[Tuple[str, str]],
    progress_cb: ProgressCb = None,
) -> None:
    """
    アーカイブを作成する。

    不具合②: ``progress_cb`` を受け取り、ファイル単位で done_bytes を通知する。
              cb は worker thread から呼ばれる (asyncio.to_thread) 想定で、
              呼び出し側は thread-safe な実装にしておくこと。
    不具合①: 本関数は呼ばれた時点で ``server_dir`` 配下のファイルが
              「コピー済みの安全な静止点」 になっている前提 (staging copy)。
              呼び出し側 (backup_runtime) がその責任を持つ。
    """
    Path(os.path.dirname(archive_path)).mkdir(parents=True, exist_ok=True)
    if fmt == "zip":
        _create_zip(archive_path, level, items, progress_cb)
        return
    if fmt == "tar.gz":
        _create_targz(archive_path, items, progress_cb)
        return
    if fmt == "7z":
        _create_7z(archive_path, level, items, progress_cb)
        return
    raise ValueError(f"Unsupported backup format: {fmt}")


def calculate_hashes(file_path: str, progress_cb: ProgressCb = None) -> dict[str, str]:
    """
    MD5 / SHA256 を計算する。

    不具合②: progress_cb で読み取りバイト数を通知 (検証フェーズの内部進捗用)。
    """
    md5_hash = hashlib.md5()
    sha256_hash = hashlib.sha256()
    total = 0
    try:
        total = os.path.getsize(file_path)
    except OSError:
        total = 0
    total = max(total, 1)
    done = 0
    with open(file_path, "rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            md5_hash.update(block)
            sha256_hash.update(block)
            done += len(block)
            if progress_cb:
                try:
                    progress_cb(done, total)
                except Exception:  # noqa: BLE001
                    pass
    return {"md5": md5_hash.hexdigest(), "sha256": sha256_hash.hexdigest()}


def verify_archive_integrity(archive_path: str, fmt: str) -> bool:
    if fmt == "zip":
        with zipfile.ZipFile(archive_path, "r") as zf:
            return zf.testzip() is None
    if fmt == "tar.gz":
        with tarfile.open(archive_path, "r:gz") as tf:
            tf.getmembers()
            return True
    if fmt == "7z":
        with py7zr.SevenZipFile(archive_path, mode="r") as sz:
            return sz.test() is None
    return False


# ---------------------------------------------------------------------------
# 不具合④対応: 対象ファイル一覧 vs アーカイブ内容の照合
# ---------------------------------------------------------------------------
def _list_archive_entries(archive_path: str, fmt: str) -> dict[str, int]:
    """
    アーカイブ内のファイル一覧を ``{normalized_rel: size}`` で返す。
    ディレクトリエントリは除外し、size が取れない場合は -1 を入れる。
    """
    entries: dict[str, int] = {}
    if fmt == "zip":
        with zipfile.ZipFile(archive_path, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                key = info.filename.replace("\\", "/").lstrip("/")
                entries[key] = int(info.file_size)
        return entries
    if fmt == "tar.gz":
        with tarfile.open(archive_path, "r:gz") as tf:
            for member in tf.getmembers():
                if not member.isfile():
                    continue
                key = member.name.replace("\\", "/").lstrip("/")
                entries[key] = int(member.size)
        return entries
    if fmt == "7z":
        with py7zr.SevenZipFile(archive_path, mode="r") as sz:
            try:
                for info in sz.list():
                    name = getattr(info, "filename", None) or ""
                    if not name:
                        continue
                    is_dir = bool(getattr(info, "is_directory", False))
                    if is_dir or name.endswith("/"):
                        continue
                    key = name.replace("\\", "/").lstrip("/")
                    size = getattr(info, "uncompressed", None)
                    entries[key] = int(size) if isinstance(size, int) else -1
            except Exception:  # noqa: BLE001
                for name in sz.getnames():
                    if not name or name.endswith("/"):
                        continue
                    key = name.replace("\\", "/").lstrip("/")
                    entries.setdefault(key, -1)
        return entries
    return entries


def verify_archive_contents(
    archive_path: str,
    fmt: str,
    expected: List[Tuple[str, int]],
) -> dict:
    """
    事前確定した対象ファイル一覧 (rel, size) と、実アーカイブ内容を突き合わせる。

    不具合 ① / ②:
      ``expected`` リストは ``collect_backup_items`` / staging manifest 由来であり、
      その時点で ``session.lock`` は既に取り除かれている。よってここでは
      session.lock を「欠損」として扱うことはない。

    Returns:
        dict::
            {
              "ok": bool,
              "missing": [rel, ...],            # アーカイブに含まれていない
              "size_mismatch": [(rel, exp, got), ...],
              "expected_count": int,
              "found_count": int,
            }
    """
    actual = _list_archive_entries(archive_path, fmt)
    actual_norm = {k.replace("\\", "/").lstrip("/"): v for k, v in actual.items()}

    missing: list[str] = []
    size_mismatch: list[tuple[str, int, int]] = []
    found = 0

    for rel, exp_size in expected:
        # 不具合 ① / ②: 念のため session.lock が混入しても欠損扱いにしない。
        if _is_always_skipped_basename(os.path.basename(rel)):
            continue
        key = rel.replace("\\", "/").lstrip("/")
        if key not in actual_norm:
            missing.append(rel)
            continue
        found += 1
        got_size = actual_norm[key]
        if exp_size > 0 and got_size >= 0 and got_size != exp_size:
            size_mismatch.append((rel, int(exp_size), int(got_size)))

    return {
        "ok": (not missing) and (not size_mismatch),
        "missing": missing,
        "size_mismatch": size_mismatch,
        "expected_count": len(expected),
        "found_count": found,
    }


def _is_excluded(rel_path: str, excludes: List[str]) -> bool:
    norm = rel_path.replace("\\", "/").strip("/")
    return any(norm == item.strip("/") or norm.startswith(item.strip("/") + "/") for item in excludes)


def _emit(progress_cb: ProgressCb, done: int, total: int) -> None:
    if progress_cb is None:
        return
    try:
        progress_cb(done, total)
    except Exception:  # noqa: BLE001
        # 通知系の失敗で本体処理を倒さない
        pass


# ---------------------------------------------------------------------------
# zip / tar.gz / 7z 実装
# 不具合②:
#   いずれもファイル単位で done_bytes を加算し、progress_cb に通知する。
#   ファイル内部の細粒度ストリーミング進捗までは取らない (zip/7z の API では
#   実装が複雑になるため、ファイル境界で十分とする)。
# ---------------------------------------------------------------------------
def _create_zip(
    archive_path: str,
    level: int,
    items: List[Tuple[str, str]],
    progress_cb: ProgressCb,
) -> None:
    compression = zipfile.ZIP_STORED if level == 0 else zipfile.ZIP_DEFLATED
    kwargs = {} if level == 0 else {"compresslevel": level}
    total = _total_size(items)
    done = 0
    _emit(progress_cb, 0, total)
    with zipfile.ZipFile(archive_path, "w", compression=compression, **kwargs) as zf:
        for file_path, rel in items:
            zf.write(file_path, rel)
            try:
                done += os.path.getsize(file_path)
            except OSError:
                pass
            _emit(progress_cb, done, total)
    _emit(progress_cb, total, total)


def _create_targz(
    archive_path: str,
    items: List[Tuple[str, str]],
    progress_cb: ProgressCb,
) -> None:
    total = _total_size(items)
    done = 0
    _emit(progress_cb, 0, total)
    with tarfile.open(archive_path, "w:gz") as tf:
        for file_path, rel in items:
            tf.add(file_path, arcname=rel)
            try:
                done += os.path.getsize(file_path)
            except OSError:
                pass
            _emit(progress_cb, done, total)
    _emit(progress_cb, total, total)


def _create_7z(
    archive_path: str,
    level: int,
    items: List[Tuple[str, str]],
    progress_cb: ProgressCb,
) -> None:
    filters = [{"id": py7zr.FILTER_LZMA2, "preset": max(0, min(9, level))}]
    total = _total_size(items)
    done = 0
    _emit(progress_cb, 0, total)
    with py7zr.SevenZipFile(archive_path, "w", filters=filters) as sz:
        for file_path, rel in items:
            sz.write(file_path, rel)
            try:
                done += os.path.getsize(file_path)
            except OSError:
                pass
            _emit(progress_cb, done, total)
    _emit(progress_cb, total, total)


__all__ = [
    "ProgressCb",
    "ALWAYS_SKIPPED_BASENAMES",
    "preset_to_level",
    "resolve_level",
    "collect_backup_items",
    "create_archive",
    "calculate_hashes",
    "verify_archive_integrity",
    "verify_archive_contents",
]
