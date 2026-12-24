# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Transactional file engine shared by manual and automated world resets and by reset-backup restores.
JA: 手動・自動のワールドリセットと、退避データの復元で共用する、取り消し可能なファイル処理エンジン。

EN: Nothing is deleted before the new state is confirmed. Files are first renamed into a quarantine folder on the
    same filesystem, and a journal written beforehand lets any failure, including a killed process, be undone.
JA: 新しい状態を確認するまで何も削除しない。ファイルは同じファイルシステム上の隔離フォルダへ名前を変えて移し、
    事前に書いた作業記録により、プロセスの強制終了を含むどの失敗からも元に戻せる。
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import psutil
from core.logging import get_logger

from services.path_safety import UnsafePathError, resolve_within
from services.world_reset.errors import WorldResetError
from services.world_reset.layout import (
    QUARANTINE_DIR,
    WorldLayout,
    assert_no_symlinks,
    detect_layout,
    preserved_paths,
    read_properties,
    world_exists,
)

logger = get_logger("app.world_reset")

MODE_TERRAIN = "terrain"
MODE_RECREATE = "recreate"
SEED_RANDOM = "random"
SEED_CURRENT = "current"
SEED_FIXED = "fixed"

MANIFEST_NAME = "sectortail-world-reset.json"
_JOURNAL = "journal.json"
_PHASE_MOVING = "moving"
_PHASE_COMMITTED = "committed"
_BACKUP_MARGIN_BYTES = 64 * 1024 * 1024
# EN: Chunk files are already compressed, so deflating them again costs time without saving space.
# JA: チャンクファイルは圧縮済みのため、再圧縮しても時間がかかるだけで容量は減らない。
_STORED_SUFFIXES = frozenset({".mca", ".mcc", ".ldb"})
SEED_PATTERN = re.compile(r"^[A-Za-z0-9 _+.\-]{1,64}$")


@dataclass(frozen=True)
class ResetPlan:
    """
    EN: Fully resolved reset: what is erased, what is carried over, and the seed to write.
    JA: 対象を確定したリセット内容。消去するパス、引き継ぐパス、書き込むシード値を保持する。
    """

    layout: WorldLayout
    mode: str
    targets: tuple[str, ...]
    remove: tuple[str, ...]
    keep: tuple[str, ...] = ()
    level_seed: Optional[str] = None


@dataclass
class ResetResult:
    """
    EN: Outcome of a completed reset.
    JA: 完了したリセットの結果。
    """

    targets: tuple[str, ...]
    backup_path: Optional[str] = None
    removed: tuple[str, ...] = field(default_factory=tuple)


# ---------------------------------------------------------------------------
# EN: Planning
# JA: 計画
# ---------------------------------------------------------------------------


def build_plan(
    server: Any,
    *,
    mode: str = MODE_TERRAIN,
    targets: tuple[str, ...] = (),
    seed_mode: str = SEED_RANDOM,
    seed: str = "",
    keep_player_data: bool = True,
    keep_packs: bool = True,
) -> ResetPlan:
    """
    EN: Inspect the server and resolve exactly which paths a reset would change, without modifying anything.
    JA: サーバーを調べ、リセットで変更するパスを確定する。この段階では何も変更しない。
    """
    layout = detect_layout(server)
    if not world_exists(layout):
        raise WorldResetError("world_not_found", layout.world_root)
    if mode == MODE_RECREATE:
        return _plan_recreate(layout, seed_mode, seed, keep_player_data, keep_packs)

    selected: list[str] = []
    remove: list[str] = []
    for target_id in dict.fromkeys(targets):
        if target_id in layout.ambiguous:
            raise WorldResetError("layout_ambiguous", target_id)
        target = layout.target(target_id)
        if target is None:
            # EN: A main dimension nobody has visited has no files yet; a missing additional world is a stale setting.
            # JA: 未訪問の標準次元にはまだファイルがない。一方、追加ワールドが無い場合は設定が古くなっている。
            if target_id.startswith(("dim:", "world:")):
                raise WorldResetError("target_missing", target_id)
            continue
        selected.append(target_id)
        remove += target.paths
    if not remove:
        raise WorldResetError("nothing_to_reset")
    assert_no_symlinks(layout, tuple(remove))
    return ResetPlan(layout, MODE_TERRAIN, tuple(selected), tuple(remove))


def _plan_recreate(
    layout: WorldLayout, seed_mode: str, seed: str, keep_player_data: bool, keep_packs: bool
) -> ResetPlan:
    if not (layout.server_dir / "server.properties").is_file():
        raise WorldResetError("properties_unreadable")
    level_seed = ""
    if seed_mode == SEED_CURRENT:
        if not layout.seed:
            raise WorldResetError("seed_unknown")
        level_seed = layout.seed
    elif seed_mode == SEED_FIXED:
        if not SEED_PATTERN.match(seed or "") or seed != seed.strip():
            raise WorldResetError("seed_invalid")
        level_seed = seed
    assert_no_symlinks(layout, layout.level_roots)
    keep = preserved_paths(layout, player_data=keep_player_data, packs=keep_packs)
    return ResetPlan(layout, MODE_RECREATE, layout.level_roots, layout.level_roots, keep, level_seed)


def tree_size(layout: WorldLayout, paths: tuple[str, ...]) -> int:
    """
    EN: Total bytes of all files under the given relative paths.
    JA: 指定した相対パス配下にある全ファイルの合計バイト数を返す。
    """
    return sum(path.stat().st_size for _rel, path in _iter_files(layout.server_dir, paths))


def _iter_files(server_dir: Path, paths: tuple[str, ...]):
    for rel in paths:
        base = server_dir / rel
        if base.is_file():
            yield rel, base
            continue
        for current, _dirs, files in os.walk(base):
            for name in sorted(files):
                path = Path(current) / name
                yield path.relative_to(server_dir).as_posix(), path


def ensure_backup_space(plan: ResetPlan, backup_dir: str) -> None:
    """
    EN: Fail before touching the server when the backup volume cannot hold an uncompressed copy.
    JA: 退避先に非圧縮のコピーが収まらない場合、サーバーに触れる前に失敗させる。
    """
    volume = Path(backup_dir).absolute()
    while not volume.exists():
        volume = volume.parent
    needed = tree_size(plan.layout, plan.remove) + _BACKUP_MARGIN_BYTES
    free = shutil.disk_usage(volume).free
    if free < needed:
        raise WorldResetError("insufficient_space", f"needed={needed} free={free}")


# ---------------------------------------------------------------------------
# EN: Backup
# JA: 退避
# ---------------------------------------------------------------------------


def create_backup(plan: ResetPlan, server_id: str, label: str, backup_dir: str) -> str:
    """
    EN: Archive everything the plan removes and verify the archive before anything is changed.
    JA: 計画で消去する全ファイルを ZIP に退避し、変更を始める前に内容を検証する。
    """
    ensure_backup_space(plan, backup_dir)
    try:
        os.makedirs(backup_dir, exist_ok=True)
    except OSError as exc:
        raise WorldResetError("backup_failed", str(exc)) from exc
    layout = plan.layout
    manifest = {
        "version": 1,
        "mode": plan.mode,
        "edition": layout.edition,
        "level_name": layout.level_name,
        "paths": list(plan.remove),
        "level_seed": _current_level_seed(layout) if plan.level_seed is not None else None,
    }
    path, archive = _open_new_archive(server_id, label, backup_dir)
    expected: dict[str, int] = {}
    try:
        with archive:
            for rel, source in _iter_files(layout.server_dir, plan.remove):
                if source.name == "session.lock":
                    continue
                stored = source.suffix.lower() in _STORED_SUFFIXES
                archive.write(source, rel, zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED, compresslevel=1)
                expected[rel] = source.stat().st_size
            archive.writestr(MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False))
        with zipfile.ZipFile(path) as check:
            sizes = {info.filename: info.file_size for info in check.infolist() if info.filename != MANIFEST_NAME}
            if sizes != expected or check.testzip() is not None:
                raise WorldResetError("backup_failed", "verification mismatch")
    except WorldResetError:
        path.unlink(missing_ok=True)
        raise
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        path.unlink(missing_ok=True)
        raise WorldResetError("backup_failed", str(exc)) from exc
    return str(path)


def _open_new_archive(server_id: str, label: str, backup_dir: str) -> tuple[Path, zipfile.ZipFile]:
    # EN: Names have one-second resolution, so exclusive creation prevents overwriting an earlier backup.
    # JA: ファイル名は 1 秒単位のため、排他作成により既存の退避データの上書きを防ぐ。
    for _attempt in range(5):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        path = Path(backup_dir) / f"{server_id}_{label}_{stamp}.zip"
        try:
            return path, zipfile.ZipFile(path, "x", allowZip64=True, strict_timestamps=False)
        except FileExistsError:
            time.sleep(1)
        except OSError as exc:
            raise WorldResetError("backup_failed", str(exc)) from exc
    raise WorldResetError("backup_failed", "could not allocate a file name")


def read_manifest(archive_path: str) -> Optional[dict[str, Any]]:
    """
    EN: Return the manifest of a multi-path reset backup, or None for a single-folder archive.
    JA: 複数パスを含む退避 ZIP のマニフェストを返す。単一フォルダ形式の ZIP では None を返す。
    """
    try:
        with zipfile.ZipFile(archive_path) as archive:
            data = json.loads(archive.read(MANIFEST_NAME).decode("utf-8"))
    except KeyError:
        return None
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        raise WorldResetError("backup_unreadable", str(exc)) from exc
    paths = data.get("paths") if isinstance(data, dict) else None
    if data.get("version") != 1 or not isinstance(paths, list) or not all(isinstance(p, str) and p for p in paths):
        raise WorldResetError("backup_unreadable", "unsupported manifest")
    return data


# ---------------------------------------------------------------------------
# EN: Journaled moves
# JA: 作業記録つきの移動
# ---------------------------------------------------------------------------


class _Transaction:
    """
    EN: Ordered renames and folder creations that can be undone from the journal on disk.
    JA: ディスク上の作業記録から取り消せる、順序つきの名前変更とフォルダ作成。
    """

    def __init__(self, server_dir: Path, job_id: str) -> None:
        self.server_dir = server_dir
        self.base = server_dir / QUARANTINE_DIR / job_id
        self.ops: list[dict[str, str]] = []
        self.properties: Optional[bytes] = None

    def rel(self, path: Path) -> str:
        return path.relative_to(self.server_dir).as_posix()

    def held(self, rel: str) -> str:
        return f"{self.rel(self.base)}/files/{rel}"

    def plan_mkdirs(self, rel: str, *, after_removal: tuple[str, ...] = ()) -> None:
        """
        EN: Plan creation of a folder and its parents that will not exist once the removals are done.
        JA: 移動が終わった時点で存在しない親フォルダと対象フォルダの作成を計画する。
        """
        planned = {op["dst"] for op in self.ops if op["op"] == "mkdir"}
        parts = Path(rel).parts
        for index in range(1, len(parts) + 1):
            current = "/".join(parts[:index])
            gone = next((item for item in after_removal if f"{current}/".startswith(f"{item}/")), "")
            if current not in planned and (gone or not (self.server_dir / current).exists()):
                self._add("mkdir", "", current, gone)

    def plan_move(self, src: str, dst: str, *, replaces: str = "") -> None:
        """
        EN: Plan a rename. replaces names the removed path whose original still sits at dst until it is moved away.
        JA: 名前の変更を計画する。replaces には、移動が済むまで dst の位置に元のファイルが残る対象を指定する。
        """
        self._add("move", src, dst, replaces)

    def _add(self, op: str, src: str, dst: str, replaces: str) -> None:
        self.ops.append({"op": op, "src": src, "dst": dst, "needs": self.held(replaces) if replaces else ""})

    def write(self, phase: str) -> None:
        payload = {
            "phase": phase,
            "ops": self.ops,
            "properties": base64.b64encode(self.properties).decode("ascii") if self.properties is not None else None,
        }
        self.base.mkdir(parents=True, exist_ok=True)
        temp = self.base / f"{_JOURNAL}.tmp"
        with open(temp, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, self.base / _JOURNAL)

    def apply(self) -> None:
        for op in self.ops:
            dst = self.server_dir / op["dst"]
            if op["op"] == "mkdir":
                dst.mkdir()
                continue
            if dst.exists():
                raise OSError(f"destination already exists: {op['dst']}")
            if op["dst"].startswith(f"{QUARANTINE_DIR}/"):
                dst.parent.mkdir(parents=True, exist_ok=True)
            os.replace(self.server_dir / op["src"], dst)


def _load_transaction(server_dir: Path, base: Path) -> tuple[Optional[str], _Transaction]:
    transaction = _Transaction(server_dir, base.name)
    try:
        data = json.loads((base / _JOURNAL).read_text(encoding="utf-8"))
    except FileNotFoundError:
        # EN: The journal is written before the first move, so its absence means nothing was moved.
        # JA: 作業記録は最初の移動より前に書かれるため、存在しなければ何も移動していない。
        return None, transaction
    transaction.ops = list(data["ops"])
    if data.get("properties") is not None:
        transaction.properties = base64.b64decode(data["properties"])
    return str(data["phase"]), transaction


def _rollback(transaction: _Transaction) -> None:
    """
    EN: Undo applied operations in reverse order. Each step is skipped when it was never applied.
    JA: 適用済みの操作を逆順に取り消す。適用されていない操作は飛ばす。
    """
    root = transaction.server_dir
    for op in reversed(transaction.ops):
        # EN: Until the original was moved to quarantine, whatever sits at dst is that original and must stay.
        # JA: 元のファイルを隔離するまでは、dst の位置にあるのは元のファイルそのものなので、動かしてはならない。
        if op["needs"] and not (root / op["needs"]).exists():
            continue
        dst = root / op["dst"]
        if op["op"] == "mkdir":
            if dst.is_dir():
                dst.rmdir()
            continue
        src = root / op["src"]
        if dst.exists() and src.exists():
            raise OSError(f"both copies exist: {op['src']}")
        if dst.exists():
            os.replace(dst, src)
        elif not src.exists():
            raise OSError(f"cannot restore {op['src']}")
    if transaction.properties is not None:
        _write_atomic(root / "server.properties", transaction.properties)


def _discard(base: Path) -> None:
    """
    EN: Delete a finished quarantine folder. Leftovers are harmless and retried on the next start.
    JA: 役目を終えた隔離フォルダを削除する。残っても害はなく、次回の起動時に再び削除を試みる。
    """
    try:
        shutil.rmtree(base)
        parent = base.parent
        if not any(parent.iterdir()):
            parent.rmdir()
    except OSError as exc:
        logger.warning("World reset leftovers could not be removed at %s: %s", base, str(exc))


def acknowledge(server_dir: Path, job_id: str) -> None:
    """
    EN: Drop the completion marker once the caller has recorded the result durably.
    JA: 呼び出し元が結果を永続化した後に、完了の目印を削除する。
    """
    _discard(server_dir / QUARANTINE_DIR / job_id)


def recover_interrupted(server_dir: str) -> dict[str, bool]:
    """
    EN: Finish or undo resets cut short by a crash. Maps each job ID to whether its reset had completed, and raises
        WorldResetError with world_intact=False when the original files cannot be put back.
    JA: 異常終了で中断したリセットを完了または取り消す。ジョブ ID ごとにリセットが完了していたかを返し、
        元のファイルへ戻せない場合は world_intact=False の WorldResetError を送出する。
    """
    root = Path(server_dir).resolve()
    quarantine = root / QUARANTINE_DIR
    if quarantine.is_symlink() or not quarantine.is_dir():
        return {}
    completed: dict[str, bool] = {}
    for base in sorted(quarantine.iterdir()):
        if not base.is_dir():
            continue
        try:
            phase, transaction = _load_transaction(root, base)
            if phase == _PHASE_MOVING:
                _rollback(transaction)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            logger.error("Interrupted world reset at %s could not be undone: %s", base, str(exc))
            raise WorldResetError("rollback_failed", str(exc), world_intact=False) from exc
        completed[base.name] = phase == _PHASE_COMMITTED
        _discard(base)
    return completed


def _run_transaction(transaction: _Transaction, finish: Callable[[], None], *, keep_marker: bool = False) -> None:
    """
    EN: Journal, apply, verify, and commit; any failure before the commit restores the original files.
        With keep_marker the committed journal stays until acknowledge(), so a crash cannot repeat the reset.
    JA: 記録・適用・検証・確定の順に行う。確定前に失敗した場合は元のファイルへ戻す。
        keep_marker を指定すると確定済みの記録を acknowledge() まで残し、異常終了による再実行を防ぐ。
    """
    try:
        transaction.write(_PHASE_MOVING)
        transaction.apply()
        finish()
        transaction.write(_PHASE_COMMITTED)
    except Exception as exc:
        try:
            _rollback(transaction)
        except OSError as rollback_exc:
            logger.error("World reset rollback failed at %s: %s", transaction.base, str(rollback_exc))
            raise WorldResetError("rollback_failed", str(rollback_exc), world_intact=False) from exc
        _discard(transaction.base)
        if isinstance(exc, WorldResetError):
            raise
        raise WorldResetError("move_failed", str(exc)) from exc
    if keep_marker:
        shutil.rmtree(transaction.base / "files", ignore_errors=True)
    else:
        _discard(transaction.base)


# ---------------------------------------------------------------------------
# EN: server.properties
# JA: server.properties
# ---------------------------------------------------------------------------


def _current_level_seed(layout: WorldLayout) -> str:
    return read_properties(layout.server_dir).get("level-seed", "")


def _write_atomic(path: Path, content: bytes) -> None:
    temp = path.with_name(f"{path.name}.sectortail-tmp")
    mode = path.stat().st_mode if path.exists() else None
    with open(temp, "wb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    if mode is not None:
        os.chmod(temp, mode & 0o777)
    os.replace(temp, path)


def _with_level_seed(content: bytes, seed: str) -> bytes:
    """
    EN: Replace only the level-seed line so that every other byte of the file stays as the user left it.
    JA: level-seed の行だけを置き換え、それ以外の内容は利用者が書いたまま変えない。
    """
    pattern = re.compile(rb"\s*level-seed\s*[=:\s]")
    lines = content.splitlines(keepends=True)
    newline = b"\r\n" if any(raw.endswith(b"\r\n") for raw in lines) else b"\n"
    line = b"level-seed=" + seed.encode("ascii") + newline
    index = next((i for i, raw in enumerate(lines) if pattern.match(raw)), None)
    if index is None:
        if lines and not lines[-1].endswith((b"\n", b"\r")):
            lines[-1] += newline
        return b"".join(lines) + line
    rest = [raw for raw in lines[index + 1 :] if not pattern.match(raw)]
    return b"".join([*lines[:index], line, *rest])


# ---------------------------------------------------------------------------
# EN: Entry points
# JA: 公開関数
# ---------------------------------------------------------------------------


def assert_world_unused(layout: WorldLayout) -> None:
    """
    EN: Detect a server that SectorTail does not track: Java Edition locks session.lock while a world is open, and
        Bedrock keeps no lock file, so its executable is looked up among the running processes instead.
    JA: SectorTail が管理していない稼働中のサーバーを検出する。Java 版はワールドを開いている間 session.lock を
        ロックする。Bedrock はロックファイルを持たないため、実行中のプロセスから実行ファイルを探す。
    """
    if layout.is_bedrock:
        if _runs_from(layout.server_dir):
            raise WorldResetError("world_in_use", layout.world_root)
        return
    for root in layout.level_roots:
        path = layout.server_dir / root / "session.lock"
        if path.is_file() and _is_locked(path):
            raise WorldResetError("world_in_use", root)


def _runs_from(server_dir: Path) -> bool:
    for process in psutil.process_iter(["exe"]):
        exe = process.info.get("exe")
        if exe and Path(exe).parent == server_dir:
            return True
    return False


def _is_locked(path: Path) -> bool:
    try:
        with open(path, "r+b") as handle:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.lockf(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.lockf(handle, fcntl.LOCK_UN)
    except OSError:
        return True
    return False


def execute_reset(
    plan: ResetPlan,
    *,
    server_id: str,
    job_id: str,
    label: str,
    backup_dir: Optional[str],
    keep_marker: bool = False,
) -> ResetResult:
    """
    EN: Back up, then replace the world files. backup_dir=None skips the backup the user explicitly disabled.
    JA: 退避してからワールドのファイルを入れ替える。利用者が明示的に無効化した場合のみ backup_dir=None を渡す。
    """
    layout = plan.layout
    assert_world_unused(layout)
    backup_path = create_backup(plan, server_id, label, backup_dir) if backup_dir else None

    transaction = _Transaction(layout.server_dir, job_id)
    for rel in plan.remove:
        transaction.plan_move(rel, transaction.held(rel))
    for rel in plan.keep:
        transaction.plan_mkdirs(Path(rel).parent.as_posix(), after_removal=plan.remove)
        parent = next(item for item in plan.remove if rel.startswith(f"{item}/"))
        transaction.plan_move(transaction.held(rel), rel, replaces=parent)
    if layout.is_bedrock and plan.mode == MODE_TERRAIN:
        transaction.plan_mkdirs(f"{layout.world_root}/db", after_removal=plan.remove)
    properties = layout.server_dir / "server.properties"
    if plan.level_seed is not None:
        transaction.properties = properties.read_bytes()

    def finish() -> None:
        if plan.level_seed is not None and transaction.properties is not None:
            _write_atomic(properties, _with_level_seed(transaction.properties, plan.level_seed))
        _verify(plan)

    try:
        _run_transaction(transaction, finish, keep_marker=keep_marker)
    except WorldResetError as exc:
        if backup_path and exc.world_intact:
            Path(backup_path).unlink(missing_ok=True)
        raise
    return ResetResult(plan.targets, backup_path, plan.remove)


def _verify(plan: ResetPlan) -> None:
    root = plan.layout.server_dir
    if plan.mode == MODE_RECREATE:
        leftover = [rel for rel in plan.remove if (root / rel / "level.dat").exists()]
    else:
        leftover = [rel for rel in plan.remove if (root / rel).is_file() or _contains_files(root / rel)]
    if leftover:
        raise WorldResetError("verification_failed", ", ".join(leftover))


def _contains_files(path: Path) -> bool:
    return any(files for _current, _dirs, files in os.walk(path))


def replace_paths(
    server_dir: str, job_id: str, replacements: list[tuple[Path, str]], *, level_seed: Optional[str] = None
) -> None:
    """
    EN: Swap staged paths into place transactionally; used by restores and world imports.
    JA: 準備済みのパスを取り消し可能な手順で差し替える。復元とワールドの取り込みで使う。
    """
    root = Path(server_dir).resolve()
    transaction = _Transaction(root, job_id)
    for _staged, rel in replacements:
        try:
            resolve_within(root, rel)
        except UnsafePathError as exc:
            raise WorldResetError("unsafe_path", rel) from exc
        if (root / rel).exists():
            transaction.plan_move(rel, transaction.held(rel))
    for staged, rel in replacements:
        if not staged.exists():
            continue
        transaction.plan_mkdirs(Path(rel).parent.as_posix())
        transaction.plan_move(transaction.rel(staged), rel, replaces=rel if (root / rel).exists() else "")
    properties = root / "server.properties"
    if level_seed is not None and properties.is_file():
        transaction.properties = properties.read_bytes()

    def finish() -> None:
        if transaction.properties is not None and level_seed is not None:
            _write_atomic(properties, _with_level_seed(transaction.properties, level_seed))

    _run_transaction(transaction, finish)
