# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Backup execution runtime coordinating staging, verification, encryption, and storage delivery.
JA: ステージング、検証、暗号化、およびストレージ配送を統括するバックアップ実行ランタイム。
"""

import asyncio
import base64
import hashlib
import json
import os
import re
import struct
import tempfile
import time as _time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from core.config import settings
from core.logging import get_logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# EN: Unified timezone resolver falling back across zoneinfo, pytz (for Android/Termux without tzdata), and UTC.
# JA: 共通タイムゾーン解決ヘルパー。Termux 等システム tzdata が無い環境でも動作するよう zoneinfo → pytz → UTC で解決する。
from services import lifecycle_guard
from services.automation_engine.timezone_resolver import resolve_tz
from services.backup_archiver import (
    calculate_hashes,
    collect_backup_items,
    create_archive,
    resolve_level,
    verify_archive_contents,
    verify_archive_integrity,
)
from services.backup_scope import (
    ensure_local_target_usable,
    ensure_not_foreign_area,
    remote_delete_reference,
)
from services.backup_staging import (
    StagingIntegrityError,
    cleanup_staging,
    manifest_items_for_archive,
    stage_items,
)
from services.backup_state import (
    BackupCancelled,
    clear_cancel_event,
    hold_lock,
    is_cancelled,
    mark_job_running,
    mark_job_terminated,
    raise_if_cancelled,
    register_cancel_event,
)
from services.minecraft import MinecraftManager
from services.minecraft_save_control import freeze_world_writes
from services.notification_service import NotificationService
from services.path_safety import (
    UnsafePathError,
    resolve_within,
    validate_local_backup_path,
)
from services.storage_service import StorageService

logger = get_logger("tasks.backup.runtime")


# EN: Default fallback timezone identifier when AppSetting omits explicit configuration.
# JA: AppSetting にタイムゾーン設定が無い場合の既定タイムゾーン識別子。
_DEFAULT_TIMEZONE = "Asia/Tokyo"


async def _update_notification_isolated(db: Any, notif_id: str, **kwargs: Any) -> None:
    """
    EN: Emit background notification progress using an isolated AsyncSession so concurrent tasks never corrupt the caller's session.
    JA: バックグラウンドの進捗通知を独立した AsyncSession で実行し、呼び出し元の共有セッション競合を防ぐ。
    """
    if isinstance(db, AsyncSession):
        bind = getattr(db, "bind", None)
        if bind is not None:
            async with AsyncSession(bind=bind, expire_on_commit=False) as isolated_db:
                await NotificationService.update(isolated_db, notif_id, **kwargs)
            return
        await NotificationService.update(None, notif_id, **kwargs)
        return
    await NotificationService.update(db, notif_id, **kwargs)


# ---------------------------------------------------------------------------
# EN: Throttled overall task progress emitter preserving immediate 0% and 100% updates.
# JA: 開始時 (0%) と完了時 (100%) を即時通知しつつ過剰更新を間引く全体タスク進捗レポーター。
#     min_interval (0.15s) と最小デルタガードにより UI 追従性と巨大ファイル処理時の負荷抑制を両立する。
# ---------------------------------------------------------------------------
class _SubReporter:
    """
    EN: Sub-progress reporter helper relaying fine-grained stage progress to notification center.
    JA: 通知センターへ詳細なステージ進捗を中継するサブ進捗レポーターヘルパー。
    """

    # EN: Minimum emission interval in seconds to prevent excessive DB write amplification.
    # JA: 過剰な DB 更新を抑制するための最小通知間隔（秒）。
    DEFAULT_MIN_INTERVAL: float = 0.15
    # EN: Minimum whole-percentage progress delta required before emitting intermediate updates.
    # JA: 途中進捗を発行するための最小パーセント変化量。
    MIN_PCT_DELTA: int = 1

    def __init__(
        self,
        db,
        notif_id: str,
        base: int,
        span: int,
        label_key: str,
        label_params: Optional[dict[str, Any]] = None,
        task_index: Optional[int] = None,
        task_total: Optional[int] = None,
        min_interval: Optional[float] = None,
    ):
        self._db = db
        self._notif_id = notif_id
        self._base = max(0, min(100, int(base)))
        self._span = max(0, min(100 - self._base, int(span)))
        self._label_key = label_key
        self._label_params = dict(label_params or {})
        self._task_index = task_index
        self._task_total = task_total
        self._min_interval = float(self.DEFAULT_MIN_INTERVAL if min_interval is None else min_interval)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._lock: Optional[asyncio.Lock] = None
        self._pending: set[asyncio.Task[Any]] = set()
        self._last_emit = 0.0
        self._started_at = 0.0
        self._last_done = 0
        self._last_total = 1
        self._last_sub_pct = -1

    def _schedule_emit(self, sub_pct: int, ratio: float, eta: Optional[int]) -> None:
        """
        EN: Schedule a tracked notification update task onto the active event loop.
        JA: 完了待機対象として追跡される進捗通知タスクをイベントループ上に登録する。
        """
        if self._loop is None or self._loop.is_closed():
            return
        task = self._loop.create_task(self._send_async(sub_pct, ratio, eta=eta))
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._lock = asyncio.Lock()
        self._pending.clear()
        self._started_at = _time.monotonic()
        self._last_done = 0
        self._last_total = 1
        self._last_sub_pct = -1
        self._schedule_emit(0, 0.0, None)

    def emit(self, done: int, total: int) -> None:
        """
        EN: Thread-safe throttled progress callback checking cancellation state from worker threads.
        JA: ワーカースレッドから呼び出されるキャンセルチェック付きスロットリング進捗通知。
        """
        if is_cancelled(self._notif_id):
            raise BackupCancelled("backup job cancelled by user")

        if self._loop is None:
            return

        ratio = 0.0 if total <= 0 else max(0.0, min(1.0, done / total))
        sub_pct = int(ratio * 100)

        is_terminal = total > 0 and done >= total
        is_first = self._last_sub_pct < 0

        now = _time.monotonic()
        if not (is_terminal or is_first):
            if (now - self._last_emit) < self._min_interval:
                return
            if sub_pct - self._last_sub_pct < self.MIN_PCT_DELTA:
                return

        self._last_emit = now
        self._last_sub_pct = sub_pct

        elapsed = max(0.001, now - self._started_at)
        eta: Optional[int]
        if ratio <= 0.001:
            eta = None
        else:
            remain = elapsed * (1 - ratio) / ratio
            eta = max(0, int(remain))

        self._last_done = done
        self._last_total = max(1, total)

        try:
            self._loop.call_soon_threadsafe(self._schedule_emit, sub_pct, ratio, eta)
        except RuntimeError:
            pass

    async def finish(self) -> None:
        if self._pending:
            await asyncio.gather(*list(self._pending), return_exceptions=True)
        await self._send_async(100, 1.0, eta=0)

    async def _send_async(self, sub_pct: int, ratio: float, eta: Optional[int]) -> None:
        overall = self._base + int(self._span * max(0.0, min(1.0, ratio)))
        try:
            if self._lock is not None:
                async with self._lock:
                    await _update_notification_isolated(
                        self._db,
                        self._notif_id,
                        progress=overall,
                        sub_progress=sub_pct,
                        sub_label_key=self._label_key,
                        sub_label_params=self._label_params,
                        sub_eta_seconds=eta if eta is not None else 0 if sub_pct >= 100 else 0,
                        task_index=self._task_index,
                        task_total=self._task_total,
                    )
            else:
                await _update_notification_isolated(
                    self._db,
                    self._notif_id,
                    progress=overall,
                    sub_progress=sub_pct,
                    sub_label_key=self._label_key,
                    sub_label_params=self._label_params,
                    sub_eta_seconds=eta if eta is not None else 0 if sub_pct >= 100 else 0,
                    task_index=self._task_index,
                    task_total=self._task_total,
                )
        except Exception as exc:  # noqa: BLE001
            logger.debug("sub-progress emit failed: %s", exc)


def _tasks_total(profile) -> int:
    pre = parse_tasks(profile.pre_tasks) if profile else []
    post = parse_tasks(profile.post_tasks) if profile else []
    enabled_targets = StorageService.normalize_targets(profile.storage_targets) if profile else []
    enabled_targets = [t for t in enabled_targets if t.get("is_enabled")]
    encrypt_step = 1 if (profile and profile.encryption_password) else 0
    base = 1 + 1 + 1 + 1 + encrypt_step + max(1, len(enabled_targets) or 1) + 1 + 1
    if pre:
        base += 0
    if post:
        base += 0
    return base


async def _get_app_timezone(db) -> str:
    try:
        from models import AppSetting

        result = await db.execute(select(AppSetting).where(AppSetting.key == "timezone"))
        row = result.scalar_one_or_none()
        if row and row.value:
            return str(row.value)
    except Exception as exc:  # noqa: BLE001
        logger.warning("failed to load timezone setting: %s", exc)
    return _DEFAULT_TIMEZONE


def _stamp_in_tz(tz_name: str) -> str:
    # EN: Format snapshot timestamp using resolve_tz for cross-platform zoneinfo/pytz compatibility.
    # JA: OS 間の互換性を確保するため resolve_tz() 経由でスナップショット用日時文字列を生成する。
    try:
        return datetime.now(resolve_tz(tz_name)).strftime("%Y%m%d_%H%M%S")
    except Exception:  # noqa: BLE001
        return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def parse_json_list(raw: str | None) -> list[str]:
    try:
        values = json.loads(raw or "[]")
        return [str(item).strip("/") for item in values if str(item).strip()]
    except json.JSONDecodeError:
        return []


def parse_tasks(raw: str | None) -> list[dict[str, str]]:
    try:
        values = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    tasks: list[dict[str, str]] = []
    for item in values:
        if isinstance(item, str):
            tasks.append({"type": item})
        elif isinstance(item, dict):
            tasks.append({"type": str(item.get("type", "")), "command": str(item.get("command", ""))})
    return [task for task in tasks if task.get("type")]


def encrypt_file(file_path: str, password: str) -> None:
    encrypt_file_with_progress(file_path, password, None)


def encrypt_profile_password(plain: str | None) -> str:
    """
    EN: Encrypt a backup profile archive password for database storage using Fernet.
    JA: バックアッププロファイルのアーカイブ暗号化パスワードをデータベース保存用に暗号化する。
    """
    if not plain:
        return ""
    if plain.startswith("enc:v1:"):
        return plain
    from core.crypto import encrypt_str

    return f"enc:v1:{encrypt_str(plain)}"


def decrypt_profile_password(stored: str | None) -> str:
    """
    EN: Decrypt an encrypted backup profile archive password, preserving legacy plaintext values.
    JA: 暗号化済みバックアッププロファイルパスワードを復号し、従来の平文値もそのまま互換処理する。
    """
    if not stored:
        return ""
    if stored.startswith("enc:v1:"):
        from core.crypto import decrypt_str

        return decrypt_str(stored[len("enc:v1:") :])
    return stored


_STENC_MAGIC = b"STENC1\x00\x01"
_STENC_HEADER_STRUCT = struct.Struct(">8s16sIIHHI")
_STENC_CHUNK_HDR_STRUCT = struct.Struct(">12sI")
_STENC_DEFAULT_TIME_COST = 2
_STENC_DEFAULT_MEMORY_COST = 65536
_STENC_DEFAULT_PARALLELISM = 2
_STENC_DEFAULT_CHUNK_SIZE = 1024 * 1024


def _derive_stenc_key(
    password: str,
    salt: bytes,
    time_cost: int,
    memory_cost: int,
    parallelism: int,
) -> bytes:
    """
    EN: Derive a 256-bit AES key from an archive password using Argon2id.
    JA: Argon2id を用いてアーカイブパスワードから 256-bit AES 鍵を導出する。
    """
    from argon2.low_level import Type, hash_secret_raw

    return hash_secret_raw(
        secret=password.encode("utf-8"),
        salt=salt,
        time_cost=time_cost,
        memory_cost=memory_cost,
        parallelism=parallelism,
        hash_len=32,
        type=Type.ID,
    )


def _atomic_sibling_temp(target_path: str, tag: str) -> str:
    """
    EN: Build a unique sibling temporary path in the same directory for crash-safe atomic replacement.
    JA: 同一ディレクトリ内にアトミック置換用の一意な一時ファイルパスを生成する。
    """
    return f"{target_path}.{tag}.{os.getpid()}.{uuid.uuid4().hex[:8]}"


def is_encrypted_backup_file(file_path: str) -> bool:
    """
    EN: Detect whether an archive on disk uses SectorTail streaming AEAD (STENC1) or legacy Fernet encryption.
    JA: ディスク上のアーカイブがストリーミング AEAD（STENC1）または従来の Fernet で暗号化されているか判定する。
    """
    if not file_path or not os.path.isfile(file_path):
        return False
    try:
        with open(file_path, "rb") as fh:
            head = fh.read(8)
        return head.startswith(_STENC_MAGIC) or head.startswith(b"gAAAAA")
    except OSError:
        return False


is_fernet_encrypted_file = is_encrypted_backup_file


def _decrypt_stenc1(src_path: str, dst_path: str, password: str) -> None:
    """
    EN: Stream-decrypt a STENC1 chunked AES-256-GCM archive into dst_path using atomic sibling replacement.
    JA: STENC1 チャンク形式の AES-256-GCM 暗号化アーカイブをストリーム復号し出力先へアトミック置換保存する。
    """
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    tmp_path = _atomic_sibling_temp(dst_path, "dec.tmp")
    try:
        with open(src_path, "rb") as fin:
            header_bytes = fin.read(_STENC_HEADER_STRUCT.size)
            if len(header_bytes) != _STENC_HEADER_STRUCT.size:
                raise ValueError("i18n:backup.notif.decryption_failed")
            magic, salt, time_cost, memory_cost, parallelism, _reserved, chunk_size = _STENC_HEADER_STRUCT.unpack(
                header_bytes
            )
            if magic != _STENC_MAGIC:
                raise ValueError("i18n:backup.notif.decryption_failed")
            if not (1 <= time_cost <= 16 and 8192 <= memory_cost <= 1048576 and 1 <= parallelism <= 16):
                raise ValueError("i18n:backup.notif.decryption_failed")
            if not (4096 <= chunk_size <= 16 * 1024 * 1024):
                raise ValueError("i18n:backup.notif.decryption_failed")

            key = _derive_stenc_key(password, salt, time_cost, memory_cost, parallelism)
            aesgcm = AESGCM(key)

            with open(tmp_path, "wb") as fout:
                chunk_index = 0
                saw_final = False
                while True:
                    hdr = fin.read(_STENC_CHUNK_HDR_STRUCT.size)
                    if not hdr:
                        break
                    if saw_final or len(hdr) != _STENC_CHUNK_HDR_STRUCT.size:
                        raise ValueError("i18n:backup.notif.decryption_failed")
                    nonce, ct_len = _STENC_CHUNK_HDR_STRUCT.unpack(hdr)
                    if ct_len < 16 or ct_len > chunk_size + 16:
                        raise ValueError("i18n:backup.notif.decryption_failed")
                    ct = fin.read(ct_len)
                    if len(ct) != ct_len:
                        raise ValueError("i18n:backup.notif.decryption_failed")

                    peek = fin.read(1)
                    is_eof = len(peek) == 0
                    if not is_eof:
                        fin.seek(-1, os.SEEK_CUR)
                    is_final = 1 if is_eof else 0
                    aad = header_bytes + struct.pack(">QB", chunk_index, is_final)
                    try:
                        pt = aesgcm.decrypt(nonce, ct, aad)
                    except InvalidTag as exc:
                        raise ValueError("i18n:backup.notif.decryption_failed") from exc
                    if pt:
                        fout.write(pt)
                    chunk_index += 1
                    if is_final == 1:
                        saw_final = True
                if not saw_final:
                    raise ValueError("i18n:backup.notif.decryption_failed")
                fout.flush()
                os.fsync(fout.fileno())
        os.replace(tmp_path, dst_path)
    except BaseException:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def decrypt_file_to(src_path: str, dst_path: str, password: str) -> None:
    """
    EN: Decrypt a STENC1 or legacy Fernet encrypted backup archive to dst_path using the archive password.
    JA: アーカイブパスワードを用いて STENC1 または従来の Fernet 暗号化アーカイブを復号して出力する。
    """
    from cryptography.fernet import Fernet, InvalidToken

    if not password:
        raise ValueError("i18n:backup.notif.decryption_password_required")

    with open(src_path, "rb") as fh:
        head = fh.read(8)

    if head.startswith(_STENC_MAGIC):
        _decrypt_stenc1(src_path, dst_path, password)
        return

    if head.startswith(b"gAAAAA"):
        key = base64.urlsafe_b64encode(hashlib.sha256(password.encode()).digest())
        cipher = Fernet(key)
        raw = Path(src_path).read_bytes()
        try:
            dec = cipher.decrypt(raw)
        except InvalidToken as exc:
            raise ValueError("i18n:backup.notif.decryption_failed") from exc
        tmp_path = _atomic_sibling_temp(dst_path, "fernet.tmp")
        try:
            with open(tmp_path, "wb") as fout:
                fout.write(dec)
                fout.flush()
                os.fsync(fout.fileno())
            os.replace(tmp_path, dst_path)
        except BaseException:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise
        return

    raise ValueError("i18n:backup.notif.decryption_failed")


def parse_remote_artifacts(raw: str | None) -> dict[str, dict[str, Any]]:
    """
    EN: Parse stored remote artifact metadata mapping destination IDs to uploaded file descriptors.
    JA: 保存先 ID とアップロード先ファイル情報の対応を保持するリモートアーティファクト JSON を解釈する。
    """
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return {}
    if isinstance(parsed, dict):
        return {str(k): v for k, v in parsed.items() if isinstance(v, dict)}
    if isinstance(parsed, list):
        mapped: dict[str, dict[str, Any]] = {}
        for item in parsed:
            if not isinstance(item, dict):
                continue
            tid = str(item.get("destination_id") or item.get("id") or "")
            if tid:
                mapped[tid] = item
        return mapped
    return {}


def _emit_encrypt_progress(progress_cb: Any, done: int, total: int) -> None:
    if not progress_cb:
        return
    try:
        progress_cb(done, total)
    except BackupCancelled:
        raise
    except Exception:  # noqa: BLE001
        pass


def encrypt_file_with_progress(
    file_path: str,
    password: str,
    progress_cb,
    *,
    cancel_check=None,
) -> None:
    """
    EN: Stream-encrypt an archive file using STENC1 chunked AES-256-GCM and Argon2id key derivation.
    JA: STENC1 チャンク形式の AES-256-GCM および Argon2id 鍵導出を用いてアーカイブをストリーミング暗号化する。
    """
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    salt = os.urandom(16)
    header_bytes = _STENC_HEADER_STRUCT.pack(
        _STENC_MAGIC,
        salt,
        _STENC_DEFAULT_TIME_COST,
        _STENC_DEFAULT_MEMORY_COST,
        _STENC_DEFAULT_PARALLELISM,
        0,
        _STENC_DEFAULT_CHUNK_SIZE,
    )
    key = _derive_stenc_key(
        password,
        salt,
        _STENC_DEFAULT_TIME_COST,
        _STENC_DEFAULT_MEMORY_COST,
        _STENC_DEFAULT_PARALLELISM,
    )
    aesgcm = AESGCM(key)

    total = max(1, os.path.getsize(file_path))
    _emit_encrypt_progress(progress_cb, 0, total)
    tmp_path = _atomic_sibling_temp(file_path, "stenc.tmp")
    processed = 0

    try:
        with open(file_path, "rb") as fin, open(tmp_path, "wb") as fout:
            fout.write(header_bytes)
            chunk_index = 0
            current = fin.read(_STENC_DEFAULT_CHUNK_SIZE)
            while True:
                if cancel_check and cancel_check():
                    raise BackupCancelled()
                nxt = fin.read(_STENC_DEFAULT_CHUNK_SIZE) if current else b""
                is_final = 1 if not nxt else 0
                nonce = os.urandom(12)
                aad = header_bytes + struct.pack(">QB", chunk_index, is_final)
                ct = aesgcm.encrypt(nonce, current, aad)
                fout.write(_STENC_CHUNK_HDR_STRUCT.pack(nonce, len(ct)))
                fout.write(ct)
                processed += len(current)
                _emit_encrypt_progress(progress_cb, min(total, processed), total)
                if is_final == 1:
                    break
                chunk_index += 1
                current = nxt
            fout.flush()
            os.fsync(fout.fileno())
        os.replace(tmp_path, file_path)
        _emit_encrypt_progress(progress_cb, total, total)
    except BaseException:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def resolve_backup_dir(profile: Any, server_id: str) -> Path:
    raw_custom = str(getattr(profile, "storage_path", "") or "").strip()
    if raw_custom:
        base = validate_local_backup_path(raw_custom)
    else:
        base = resolve_within(Path(settings.BACKUP_DIR).resolve(), str(server_id))
    if base.is_symlink():
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
    base.mkdir(parents=True, exist_ok=True)
    return base


def _i18n(key: str, **params: Any) -> str:
    if not params:
        return f"i18n:{key}"
    try:
        from urllib.parse import urlencode

        return f"i18n:{key}?{urlencode({k: ('' if v is None else str(v)) for k, v in params.items()})}"
    except Exception:  # noqa: BLE001
        return f"i18n:{key}"


def _resolve_staging_root(server_id: str) -> str:
    """
    EN: Resolve filesystem staging root directory for intermediate archive preparation.
    JA: 中間アーカイブ作成用の一時ステージング親ディレクトリパスを解決する。
    """
    root = Path(settings.BACKUP_DIR) / server_id / ".staging"
    root.mkdir(parents=True, exist_ok=True)
    return str(root)


# ---------------------------------------------------------------------------
# メイン: プロファイルバックアップの実行
# ---------------------------------------------------------------------------
def format_backup_size_bytes(size_bytes: int) -> str:
    """
    EN: Format archive byte counts into human-readable B / KB / MB / GB strings.
    JA: バックアップアーカイブのバイト数を人間が読みやすい B / KB / MB / GB 表記へ整形する。
    """
    size = max(0, int(size_bytes or 0))
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    if size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    return f"{size / (1024 * 1024 * 1024):.2f} GB"


def _archive_filename_and_size(archive_path: str, record: Any = None) -> tuple[str, str]:
    fname = os.path.basename(archive_path) if archive_path else str(getattr(record, "name", "") or "")
    sz = 0
    if archive_path and os.path.isfile(archive_path):
        try:
            sz = os.path.getsize(archive_path)
        except OSError:
            sz = 0
    if sz <= 0 and record is not None:
        sz = int(getattr(record, "size_bytes", 0) or 0)
    return fname, (format_backup_size_bytes(sz) if sz > 0 else "")


async def execute_profile_backup(db, profile, server, notif_id: str) -> bool:
    """
    バックアッププロファイルを実行する本体。
    """
    from models import Backup

    register_cancel_event(notif_id)
    mark_job_running(notif_id, server.id)

    # EN: Fire automation event hook for backup start into AutomationStateTracker.
    # JA: バックアップ開始イベント（backup.started）を AutomationStateTracker へ記録する。
    try:
        from services.automation_engine.state_tracker import AutomationStateTracker

        AutomationStateTracker.instance().record_event(server.id, "backup.started")
    except Exception:  # noqa: BLE001
        pass

    targets_normalized = StorageService.normalize_targets(profile.storage_targets)
    enabled_targets = [t for t in targets_normalized if t.get("is_enabled")]
    upload_count = len(enabled_targets)
    plain_encryption_password = decrypt_profile_password(getattr(profile, "encryption_password", "") or "")
    encrypt_step = 1 if plain_encryption_password else 0
    task_total = 1 + 1 + 1 + 1 + 1 + encrypt_step + max(0, upload_count) + 1 + 1

    staging_dir: Optional[str] = None
    archive_path: Optional[str] = None

    # EN: Pre and post tasks may stop and start the server. Beginning in the middle of a restart, above all one of a
    #     whole group, would stop a server that is just coming up. Operations that begin later wait for the lock instead.
    # JA: 事前・事後タスクはサーバーを停止・起動することがある。再起動（特にグループ全体の再起動）の途中で始めると、
    #     起動中のサーバーを止めてしまう。後から始まる操作は、逆にこのロックが空くのを待つ。
    if not await lifecycle_guard.wait_until_free(server.id):
        logger.warning("Backup of server %s starts although another operation is still running", server.id)

    async with hold_lock(server.id):
        proc = MinecraftManager.get(server.id)
        record = None
        try:
            # ------------------ 1: pre tasks ------------------
            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db,
                notif_id,
                progress=3,
                message=_i18n("backup.notif.pre_tasks"),
                task_index=1,
                task_total=task_total,
                clear_sub=True,
            )
            await execute_tasks(proc, parse_tasks(profile.pre_tasks))

            # ------------------ 2: collect ------------------
            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db,
                notif_id,
                progress=8,
                message=_i18n("backup.notif.collecting"),
                task_index=2,
                task_total=task_total,
                clear_sub=True,
            )
            items = await asyncio.to_thread(
                collect_backup_items,
                server.directory,
                parse_json_list(profile.target_include),
                parse_json_list(profile.target_exclude),
            )
            if not items:
                raise ValueError("No files matched the backup target settings.")

            tz_name = await _get_app_timezone(db)
            stamp = _stamp_in_tz(tz_name)
            fmt = profile.format if profile.format in {"zip", "tar.gz", "7z"} else "zip"
            safe_profile_name = re.sub(r"[^A-Za-z0-9._-]+", "_", str(getattr(profile, "name", "") or "backup")).strip("._") or "backup"
            archive_name = f"{safe_profile_name}_{stamp}"
            backup_dir = resolve_backup_dir(profile, server.id)
            await ensure_not_foreign_area(db, server.id, backup_dir)
            archive_path = str(resolve_within(backup_dir, f"{archive_name}.{archive_ext(fmt)}"))
            level = resolve_level(profile.compression_mode, profile.compression_preset, profile.compression_level)

            # ------------------ 3: stage (with freeze) ------------------
            raise_if_cancelled(notif_id)
            staging_root = _resolve_staging_root(server.id)
            staging_dir = tempfile.mkdtemp(prefix=f"snap_{stamp}_", dir=staging_root)
            logger.info("staging directory created: %s", staging_dir)

            await NotificationService.update(
                db,
                notif_id,
                progress=12,
                message=_i18n("backup.notif.staging"),
                task_index=3,
                task_total=task_total,
                sub_progress=0,
                sub_label_key="backup.sub.live_freeze",
            )

            stage_reporter = _SubReporter(
                db,
                notif_id,
                base=12,
                span=28,
                label_key="backup.sub.staging",
                task_index=3,
                task_total=task_total,
            )
            stage_reporter.start()

            cancel_check_fn = lambda nid=notif_id: is_cancelled(nid)  # noqa: E731

            stage_result = None
            try:
                async with freeze_world_writes(proc) as freeze_state:
                    if freeze_state.get("frozen"):
                        logger.info(
                            "live freeze engaged for server=%s before staging",
                            server.id,
                        )
                    else:
                        logger.info(
                            "live freeze skipped for server=%s reason=%s",
                            server.id,
                            freeze_state.get("reason"),
                        )
                    await NotificationService.update(
                        db,
                        notif_id,
                        sub_label_key="backup.sub.staging",
                        sub_progress=0,
                        task_index=3,
                        task_total=task_total,
                    )
                    stage_result = await asyncio.to_thread(
                        stage_items,
                        server.directory,
                        items,
                        staging_dir,
                        progress_cb=stage_reporter.emit,
                        cancel_check=cancel_check_fn,
                    )
            finally:
                await stage_reporter.finish()

            # ------------------ 4: archive ------------------
            raise_if_cancelled(notif_id)
            archive_items = manifest_items_for_archive(
                staging_dir,
                stage_result.manifest,
            )
            if not archive_items:
                raise ValueError("staging produced empty manifest")

            checksums = await create_with_verification(
                db,
                notif_id,
                staging_dir,
                archive_path,
                fmt,
                level,
                archive_items,
                int(profile.retry_limit or 2),
                expected_manifest=[(e.rel, e.size) for e in stage_result.manifest],
                task_index=4,
                task_total=task_total,
            )

            if plain_encryption_password:
                raise_if_cancelled(notif_id)
                enc_reporter = _SubReporter(
                    db,
                    notif_id,
                    base=72,
                    span=4,
                    label_key="backup.sub.encrypting",
                    task_index=6,
                    task_total=task_total,
                )
                enc_reporter.start()
                await NotificationService.update(
                    db,
                    notif_id,
                    progress=72,
                    message=_i18n("backup.notif.encrypting"),
                    task_index=6,
                    task_total=task_total,
                )
                try:
                    await asyncio.to_thread(
                        encrypt_file_with_progress,
                        archive_path,
                        plain_encryption_password,
                        enc_reporter.emit,
                        cancel_check=cancel_check_fn,
                    )
                finally:
                    await enc_reporter.finish()
                # EN: Append .enc suffix to encrypted archives before hashing and external upload.
                # JA: 暗号化済みアーカイブへ .enc 拡張子を付与してからハッシュ計算および外部保存先への送信を行う。
                enc_archive_path = f"{archive_path}.enc"
                os.replace(archive_path, enc_archive_path)
                archive_path = enc_archive_path
                hash_reporter = _SubReporter(
                    db,
                    notif_id,
                    base=76,
                    span=2,
                    label_key="backup.sub.verifying",
                    task_index=6,
                    task_total=task_total,
                )
                hash_reporter.start()
                checksums = await asyncio.to_thread(
                    calculate_hashes,
                    archive_path,
                    hash_reporter.emit,
                )
                await hash_reporter.finish()

            record = Backup(
                server_id=server.id,
                profile_id=profile.id,
                profile_name=profile.name,
                name=archive_name,
                path=archive_path,
                format=fmt,
                size_bytes=os.path.getsize(archive_path),
                status="done",
                checksum_md5=checksums["md5"],
                checksum_sha256=checksums["sha256"],
                checksum_verified=True,
                is_encrypted=bool(plain_encryption_password),
                verification_log=json.dumps(
                    {
                        "local": "md5+sha256 verified",
                        "manifest": {
                            "expected": len(stage_result.manifest),
                            "found": len(archive_items),
                        },
                    }
                ),
            )
            db.add(record)
            await db.commit()
            await db.refresh(record)

            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db,
                notif_id,
                progress=80,
                message=_i18n("backup.notif.local_saved"),
                clear_sub=True,
            )

            results = await _upload_with_progress_notifications(
                db,
                notif_id,
                archive_path,
                targets_normalized,
                checksums,
                server_id=server.id,
                task_total=task_total,
                base_progress=82,
                span=8,
                first_task_index=6 + encrypt_step + 1,
            )
            await _persist_refreshed_tokens(db, profile, targets_normalized)
            remote_artifacts: dict[str, dict[str, Any]] = {}
            for res in results:
                tid = str(res.get("id") or "")
                if res.get("success") and tid:
                    remote_artifacts[tid] = {
                        "storage_type": res.get("storage_type") or "",
                        "file_id": res.get("file_id") or "",
                        "location": res.get("location") or "",
                        "remote_filename": os.path.basename(archive_path),
                    }
            record.remote_artifacts_json = json.dumps(remote_artifacts, ensure_ascii=False)
            record.verification_log = json.dumps(
                {
                    "local": "md5+sha256 verified",
                    "manifest": {
                        "expected": len(stage_result.manifest),
                        "found": len(archive_items),
                    },
                    "storage": results,
                }
            )
            await db.commit()

            # ------------------ 8: post tasks ------------------
            raise_if_cancelled(notif_id)
            await NotificationService.update(
                db,
                notif_id,
                progress=92,
                message=_i18n("backup.notif.post_tasks"),
                task_index=task_total - 1,
                task_total=task_total,
                clear_sub=True,
            )
            await execute_tasks(proc, parse_tasks(profile.post_tasks))

            # ------------------ 9: cleanup ------------------
            await NotificationService.update(
                db,
                notif_id,
                progress=96,
                message=_i18n("backup.notif.cleanup_old"),
                task_index=task_total,
                task_total=task_total,
                clear_sub=True,
            )
            await cleanup_old_backups(db, server.id, profile)

            failed_targets = [r for r in results if not r.get("success")]
            if results and len(failed_targets) == len(results):
                detail = "; ".join(
                    f"{r.get('name')}({r.get('storage_type')}): "
                    f"{_humanize_upload_error(r.get('storage_type', ''), r.get('detail') or '')}"
                    for r in failed_targets
                )
                await NotificationService.update(
                    db,
                    notif_id,
                    progress=100,
                    status="failed",
                    message=_i18n("backup.notif.completed_external_all_failed", detail=detail),
                    clear_sub=True,
                )
            elif failed_targets:
                detail = "; ".join(
                    f"{r.get('name')}({r.get('storage_type')}): "
                    f"{_humanize_upload_error(r.get('storage_type', ''), r.get('detail') or '')}"
                    for r in failed_targets
                )
                await NotificationService.update(
                    db,
                    notif_id,
                    progress=100,
                    status="failed",
                    message=_i18n("backup.notif.completed_external_partial", detail=detail),
                    clear_sub=True,
                )
            else:
                await NotificationService.update(
                    db,
                    notif_id,
                    progress=100,
                    status="success",
                    message=_i18n(
                        "backup.notif.completed_ok",
                        md5=checksums["md5"],
                        sha256=checksums["sha256"],
                    ),
                    clear_sub=True,
                )
            # EN: Fire automation event hooks for backup completion and verification into AutomationStateTracker.
            # JA: バックアップ完了および検証成功イベントを AutomationStateTracker へ記録する。
            _bk_filename, _bk_size = _archive_filename_and_size(archive_path, record)
            _bk_detail = f"{_bk_filename} ({_bk_size})" if (_bk_filename and _bk_size) else (_bk_filename or _bk_size)
            _bk_meta = {
                "backup_filename": _bk_filename,
                "backup_size": _bk_size,
                "detail": _bk_detail,
            }
            try:
                from services.automation_engine.state_tracker import AutomationStateTracker

                tr = AutomationStateTracker.instance()
                tr.record_event(server.id, "backup.completed", meta=_bk_meta)
                if record and getattr(record, "checksum_verified", False):
                    tr.record_event(server.id, "backup.verified_ok", meta=_bk_meta)
            except Exception:  # noqa: BLE001
                pass
            try:
                from services.discord_service import get_discord_service

                asyncio.create_task(
                    get_discord_service().notify_server_event(
                        str(server.id),
                        event="backup",
                        server_name=(server.display_name or server.name or str(server.id)),
                        detail=_bk_detail,
                        backup_filename=_bk_filename,
                        backup_size=_bk_size,
                    )
                )
            except Exception:  # noqa: BLE001
                pass
            return True

        except BackupCancelled:
            logger.info("backup cancelled by user: notif_id=%s", notif_id)
            if record:
                record.status = "cancelled"
                record.checksum_verified = False
                record.verification_log = json.dumps({"cancelled": True})
                await db.commit()
            try:
                if archive_path and os.path.exists(archive_path):
                    os.remove(archive_path)
            except Exception:  # noqa: BLE001
                pass
            await NotificationService.update(
                db,
                notif_id,
                status="cancelled",
                message=_i18n("backup.notif.cancelled"),
                clear_sub=True,
            )
            try:
                from services.automation_engine.state_tracker import AutomationStateTracker

                AutomationStateTracker.instance().record_event(
                    server.id,
                    "backup.aborted",
                    meta={
                        "detail": "cancelled",
                        "backup_filename": os.path.basename(archive_path) if archive_path else "",
                    },
                )
            except Exception:  # noqa: BLE001
                pass
            return False

        except StagingIntegrityError as exc:
            logger.error(
                "Profile backup failed due to staging integrity error: %s",
                exc,
            )
            if record:
                record.status = "failed"
                record.checksum_verified = False
                record.verification_log = json.dumps(
                    {
                        "error": "staging_integrity",
                        "missing": exc.missing,
                    }
                )
                await db.commit()
            try:
                if archive_path and os.path.exists(archive_path):
                    os.remove(archive_path)
            except Exception:  # noqa: BLE001
                pass
            await NotificationService.update(
                db,
                notif_id,
                status="failed",
                message=_i18n(
                    "backup.notif.staging_failed",
                    count=len(exc.missing),
                    sample="; ".join(exc.missing[:3]) + ("…" if len(exc.missing) > 3 else ""),
                ),
                clear_sub=True,
            )
            try:
                from services.automation_engine.state_tracker import AutomationStateTracker

                AutomationStateTracker.instance().record_event(
                    server.id,
                    "backup.failed",
                    meta={
                        "detail": str(exc)[:300],
                        "backup_filename": os.path.basename(archive_path) if archive_path else "",
                    },
                )
            except Exception:  # noqa: BLE001
                pass
            return False

        except Exception as exc:  # noqa: BLE001
            logger.error("Profile backup failed: %s", exc, exc_info=True)
            if record:
                record.status = "failed"
                record.checksum_verified = False
                record.verification_log = json.dumps({"error": str(exc)})
                await db.commit()
            try:
                if archive_path and os.path.exists(archive_path):
                    if record is None or not record.checksum_verified:
                        os.remove(archive_path)
            except Exception:  # noqa: BLE001
                pass
            await NotificationService.update(
                db,
                notif_id,
                status="failed",
                message=_i18n("backup.notif.failed", error=str(exc)),
                clear_sub=True,
            )
            try:
                from services.automation_engine.state_tracker import AutomationStateTracker

                AutomationStateTracker.instance().record_event(
                    server.id,
                    "backup.failed",
                    meta={
                        "detail": str(exc)[:300],
                        "backup_filename": os.path.basename(archive_path) if archive_path else "",
                    },
                )
            except Exception:  # noqa: BLE001
                pass
            return False
        finally:
            try:
                if staging_dir:
                    cleanup_staging(staging_dir)
            except Exception:  # noqa: BLE001
                pass
            clear_cancel_event(notif_id)
            mark_job_terminated(notif_id)


async def _upload_with_progress_notifications(
    db,
    notif_id: str,
    archive_path: str,
    targets: list[dict],
    checksums: dict,
    task_total: int,
    server_id: str,
    base_progress: int = 82,
    span: int = 8,
    first_task_index: int = 6,
) -> list[dict]:
    """外部ストレージ転送をシリアル実行する (擬似サブ進捗付き)。

    不具合⑤ (今回): ticker の wait_for timeout を 1.5s → 0.6s に短縮し、
      アップロード中の通知が「止まって見える」現象を抑える。
      pseudo % は exp ベースで滑らかに進むため、0.6s 単位で更新しても
      実際の DB 書き込み回数は急増しない (= % 変化があるときだけ実 update)。
    """
    if not targets:
        return []
    enabled = [t for t in targets if t.get("is_enabled")]
    enabled.sort(key=lambda item: (int(item.get("priority", 0)), str(item.get("name", ""))))
    if not enabled:
        return []

    total = len(enabled)
    results: list[dict] = []

    for index, target in enumerate(enabled):
        raise_if_cancelled(notif_id)
        type_name = target.get("storage_type", "")
        name = target.get("name") or type_name
        upload_key = "backup.notif.uploading_gdrive" if type_name == "google_drive" else "backup.notif.uploading"
        overall_start = base_progress + int((index / total) * span)
        overall_end = base_progress + int(((index + 1) / total) * span)
        await NotificationService.update(
            db,
            notif_id,
            progress=overall_start,
            message=_i18n(upload_key, name=name, type=type_name),
            sub_progress=0,
            sub_label_key=("backup.sub.uploading_gdrive" if type_name == "google_drive" else "backup.sub.uploading"),
            sub_label_params={"name": name, "type": type_name},
            task_index=first_task_index + index,
            task_total=task_total,
        )

        await _ensure_oauth_token(target, db=db)

        progress_task: Optional[asyncio.Task] = None
        cancel_event = asyncio.Event()

        async def _ticker_loop():
            import math

            started = _time.monotonic()
            k = 30.0
            last_pseudo = -1
            try:
                while not cancel_event.is_set():  # noqa: B023
                    elapsed = _time.monotonic() - started
                    pseudo = int(min(90.0, 90.0 * (1.0 - math.exp(-elapsed / k))))
                    # EN: Persist upload progress only when the computed percentage changes to avoid DB churn.
                    # JA: 算出した進捗率が変化した場合のみ DB へ書き込み、過剰更新を抑制する。
                    if pseudo != last_pseudo:
                        last_pseudo = pseudo
                        overall = overall_start + int((overall_end - overall_start) * (pseudo / 100.0))  # noqa: B023
                        try:
                            await _update_notification_isolated(
                                db,
                                notif_id,
                                progress=overall,
                                sub_progress=pseudo,
                                sub_label_key=(
                                    "backup.sub.uploading_gdrive"
                                    if type_name == "google_drive"  # noqa: B023
                                    else "backup.sub.uploading"
                                ),
                                sub_label_params={"name": name, "type": type_name},  # noqa: B023
                                sub_eta_seconds=int(max(1.0, k * 2.0 - elapsed)),
                                task_index=first_task_index + index,  # noqa: B023
                                task_total=task_total,
                            )
                        except Exception:  # noqa: BLE001
                            pass
                    try:
                        await asyncio.wait_for(cancel_event.wait(), timeout=0.6)  # noqa: B023
                    except asyncio.TimeoutError:
                        continue
            except asyncio.CancelledError:
                return

        progress_task = asyncio.create_task(_ticker_loop())

        try:
            await ensure_local_target_usable(db, server_id, target)
            result = await StorageService.single_upload(archive_path, target, checksums, db=db)
        except UnsafePathError as exc:
            # EN: Report only this target as failed so the archive and the other destinations stay valid.
            # JA: アーカイブと他の保存先を有効に保つため、この保存先だけを失敗として扱う。
            result = StorageService.failure_result(target, str(exc))
        finally:
            cancel_event.set()
            if progress_task is not None:
                try:
                    await asyncio.wait_for(progress_task, timeout=2.0)
                except (asyncio.TimeoutError, asyncio.CancelledError):
                    progress_task.cancel()

        results.append(result)
        if result.get("success"):
            done_key = "backup.notif.uploaded_gdrive" if type_name == "google_drive" else "backup.notif.uploaded"
            await NotificationService.update(
                db,
                notif_id,
                progress=overall_end,
                message=_i18n(
                    done_key,
                    name=name,
                    type=type_name,
                    location=result.get("location") or "ok",
                ),
                sub_progress=100,
                sub_label_key=("backup.sub.uploaded_gdrive" if type_name == "google_drive" else "backup.sub.uploaded"),
                sub_label_params={"name": name, "type": type_name},
                sub_eta_seconds=0,
                task_index=first_task_index + index,
                task_total=task_total,
            )
        else:
            user_msg = _humanize_upload_error(type_name, result.get("detail") or "")
            await NotificationService.update(
                db,
                notif_id,
                progress=overall_end,
                message=_i18n(
                    "backup.notif.upload_failed",
                    name=name,
                    type=type_name,
                    detail=user_msg,
                ),
                sub_progress=100,
                sub_label_key="backup.sub.upload_failed",
                sub_label_params={"name": name, "type": type_name},
                sub_eta_seconds=0,
                task_index=first_task_index + index,
                task_total=task_total,
            )
            logger.warning(
                "backup upload failed for target=%s type=%s detail=%s",
                name,
                type_name,
                _strip_secrets_from_detail(result.get("detail")),
            )
    return results


async def _ensure_oauth_token(target: dict, db: Any = None) -> None:
    """
    EN: Populate OAuth client_secret from store and refresh near-expiry tokens prior to transfer.
    JA: 転送前に金庫から OAuth client_secret を補完し、期限間近のアクセストークンを更新する。
    """
    await StorageService.ensure_oauth_credentials(target, db=db, refresh_if_expired=True)


def _token_near_expiry(creds: dict) -> bool:
    try:
        exp = int(creds.get("expires_at") or 0)
        if not exp:
            return False
        import time as _t

        return exp - int(_t.time()) < 60
    except Exception:  # noqa: BLE001
        return False


def _humanize_upload_error(storage_type: str, detail: str) -> str:
    s = (detail or "").lower()
    if storage_type == "google_drive":
        if "access_token is not set" in s or "missing access_token" in s:
            return (
                "Google Drive の認証セッションが取得できませんでした。"
                "プロファイルを開いて「OAuth でログイン」をやり直して保存してください。"
            )
        if "folder_id is not a valid identifier" in s:
            return "Google Drive のフォルダをピッカーで選び直してください。"
        if "401" in s or "unauthorized" in s or "invalid_grant" in s:
            return "Google Drive の認証が期限切れもしくは無効です。再ログインしてください。"
    return detail or "unknown error"


def _strip_secrets_from_detail(detail: Any) -> str:
    s = str(detail or "")
    import re

    s = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1***", s)
    s = re.sub(r"(access_token\"?\s*:\s*\"?)[^,\"\s}]+", r"\1***", s)
    s = re.sub(r"(refresh_token\"?\s*:\s*\"?)[^,\"\s}]+", r"\1***", s)
    s = re.sub(r"(client_secret\"?\s*:\s*\"?)[^,\"\s}]+", r"\1***", s)
    return s[:500]


async def _persist_refreshed_tokens(db, profile, normalized_targets: list[dict]) -> None:
    refreshed = [t for t in normalized_targets if t.pop("_token_refreshed", False)]
    if not refreshed:
        return
    try:
        items = json.loads(profile.storage_targets or "[]")
        if not isinstance(items, list):
            return
        from services.storage_service import StorageService as _SS

        existing_norm = _SS.normalize_targets(profile.storage_targets)
        by_id = {str(t.get("id")): t for t in existing_norm if t.get("id")}
        for refreshed_target in refreshed:
            tid = str(refreshed_target.get("id") or "")
            if not tid or tid not in by_id:
                continue
            new_creds = dict(refreshed_target.get("credentials") or {})
            old_creds = dict(by_id[tid].get("credentials") or {})
            if not new_creds.get("refresh_token") and old_creds.get("refresh_token"):
                new_creds["refresh_token"] = old_creds["refresh_token"]
            by_id[tid]["credentials"] = new_creds
        profile.storage_targets = _SS.to_storage_json(list(by_id.values()))
        await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("failed to persist refreshed tokens: %s", exc)


async def _start_is_guarded(proc) -> bool:
    """
    EN: Return whether the crash guard forbids starting this inactive server from a backup task.
    JA: 停止中のサーバーをバックアップの付随処理で起動することを、クラッシュガードが禁止しているかを返す。
    """
    if getattr(proc, "status", "") == "running":
        return False
    from services.crash_guard_service import blocks_unattended_start

    return await blocks_unattended_start(str(getattr(proc, "server_id", "") or ""))


_WORLD_SAVE_COMMANDS = frozenset({"save-off", "save-on", "save-all", "save-all flush"})


async def _run_command_task(proc, command: str) -> None:
    """
    EN: Run a hook command on the host. Minecraft's own commands do not exist there: announcements go to the server
        console, and save commands are skipped because the snapshot step already pauses and resumes world saving.
    JA: フックのコマンドをホスト上で実行する。Minecraft のコマンドはホストには存在しないため、参加者への案内は
        サーバーのコンソールへ送り、保存のコマンドは、スナップショットの処理が停止と再開を行うため実行しない。
    """
    if command in _WORLD_SAVE_COMMANDS:
        return
    if command.startswith("say "):
        if proc and proc.status == "running":
            await proc.send_command(command)
        return
    await run_shell_command(command)


async def execute_tasks(proc, tasks: list[dict[str, str]]) -> None:
    for task in tasks:
        task_type = task.get("type")
        if task_type == "stop_server" and proc and proc.status == "running":
            await proc.stop()
        elif task_type in ("start_server", "restart_server") and proc and await _start_is_guarded(proc):
            logger.warning(
                "backup task %s skipped for server %s: crash guard is open", task_type, getattr(proc, "server_id", "")
            )
        elif task_type == "start_server" and proc and proc.status == "stopped":
            await proc.start()
        elif task_type == "restart_server" and proc:
            if proc.status == "running":
                await proc.stop()
            from services.server_lifecycle_service import wait_for_server_ports_by_id

            busy_port = await wait_for_server_ports_by_id(str(getattr(proc, "server_id", "") or ""))
            if busy_port is not None:
                logger.warning(
                    "backup post/pre restart skipped for server %s: port %d is still in use",
                    getattr(proc, "server_id", ""),
                    busy_port,
                )
            else:
                await proc.start()
        elif task_type == "command" and task.get("command"):
            await _run_command_task(proc, task["command"].strip())
        refused = getattr(proc, "last_start_error", "") if task_type in ("start_server", "restart_server") else ""
        if isinstance(refused, str) and refused:
            logger.warning(
                "backup task %s could not start server %s: %s", task_type, getattr(proc, "server_id", ""), refused
            )
        await asyncio.sleep(0.2)


_SCRUB_ENV_EXACT = frozenset({"SECRET_KEY", "DATABASE_URL", "CURSEFORGE_API_KEY"})
_SCRUB_ENV_SUBSTRINGS = ("TOKEN", "PASSWORD", "SECRET", "KEY", "COOKIE", "AUTH")


def _scrubbed_hook_env() -> dict[str, str]:
    """
    EN: Build a process environment excluding application secrets and credentials for hook subprocesses.
    JA: フックサブプロセス向けにアプリケーション秘密情報・認証情報を除外した環境変数辞書を構築する。
    """
    clean: dict[str, str] = {}
    for k, v in os.environ.items():
        upper = k.upper()
        if upper in _SCRUB_ENV_EXACT or any(sub in upper for sub in _SCRUB_ENV_SUBSTRINGS):
            continue
        clean[k] = v
    return clean


async def run_shell_command(command: str) -> None:
    """
    EN: Execute a backup hook command with scrubbed environment variables and bounded timeout.
    JA: 機密環境変数を除外し実行タイムアウト制限を適用してバックアップフックコマンドを実行する。
    """
    timeout_sec = max(1, int(getattr(settings, "BACKUP_COMMAND_HOOK_TIMEOUT_SECONDS", 300) or 300))
    process = await asyncio.create_subprocess_shell(
        command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=_scrubbed_hook_env(),
    )
    try:
        _, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout_sec)
    except asyncio.TimeoutError:
        try:
            process.kill()
        except ProcessLookupError:
            pass
        try:
            await process.wait()
        except Exception:  # noqa: BLE001
            pass
        raise RuntimeError("i18n:backup.error_command_hook_timeout") from None
    if process.returncode != 0:
        raise RuntimeError(stderr.decode("utf-8", errors="ignore") or f"Command failed: {command}")


async def create_with_verification(
    db,
    notif_id: str,
    server_dir: str,
    archive_path: str,
    fmt: str,
    level: int,
    items,
    retry_limit: int,
    expected_manifest: list[tuple[str, int]] | None = None,
    task_index: int = 4,
    task_total: int = 9,
) -> dict[str, str]:
    """
    EN: Create archive with retry verification checking hashes, integrity, and manifest completeness.
    JA: ハッシュ、整合性、およびマニフェスト完全性を検証しながらリトライ付きでアーカイブを作成する。
    """
    attempts = max(1, retry_limit + 1)
    error = "verification-failed"
    for index in range(attempts):
        raise_if_cancelled(notif_id)

        archive_base = 40 + index * 8
        archive_span = 14
        await NotificationService.update(
            db,
            notif_id,
            progress=archive_base,
            message=_i18n("backup.notif.archiving", index=index + 1, total=attempts),
            task_index=task_index,
            task_total=task_total,
        )
        if os.path.exists(archive_path):
            os.remove(archive_path)

        archive_reporter = _SubReporter(
            db,
            notif_id,
            base=archive_base,
            span=archive_span,
            label_key="backup.sub.archiving",
            label_params={"index": index + 1, "total": attempts},
            task_index=task_index,
            task_total=task_total,
        )
        archive_reporter.start()
        try:
            await asyncio.to_thread(
                create_archive,
                server_dir,
                archive_path,
                fmt,
                level,
                items,
                archive_reporter.emit,
            )
        finally:
            await archive_reporter.finish()

        raise_if_cancelled(notif_id)

        verify_base = 60 + index * 4
        verify_span = 10
        await NotificationService.update(
            db,
            notif_id,
            progress=verify_base,
            message=_i18n("backup.notif.verifying"),
            task_index=task_index + 1,
            task_total=task_total,
        )
        try:
            verify_reporter = _SubReporter(
                db,
                notif_id,
                base=verify_base,
                span=verify_span,
                label_key="backup.sub.verifying",
                task_index=task_index + 1,
                task_total=task_total,
            )
            verify_reporter.start()
            try:
                first = await asyncio.to_thread(calculate_hashes, archive_path, verify_reporter.emit)
                second = await asyncio.to_thread(calculate_hashes, archive_path, None)
            finally:
                await verify_reporter.finish()

            if not (await asyncio.to_thread(verify_archive_integrity, archive_path, fmt)):
                error = "archive integrity test failed"
                continue
            if first != second:
                error = "checksum mismatch between two passes"
                continue

            if expected_manifest is not None:
                await NotificationService.update(
                    db,
                    notif_id,
                    sub_label_key="backup.sub.manifest_verifying",
                    sub_progress=0,
                    task_index=task_index + 1,
                    task_total=task_total,
                )
                contents = await asyncio.to_thread(
                    verify_archive_contents,
                    archive_path,
                    fmt,
                    expected_manifest,
                )
                if not contents.get("ok"):
                    missing = contents.get("missing") or []
                    mismatch = contents.get("size_mismatch") or []
                    detail_text = ""
                    if missing:
                        detail_text += f"missing={len(missing)} (e.g. {', '.join(missing[:3])})"
                    if mismatch:
                        if detail_text:
                            detail_text += ", "
                        detail_text += f"size_mismatch={len(mismatch)}"
                    logger.error(
                        "manifest verification failed: missing=%d mismatch=%d (expected=%d found=%d)",
                        len(missing),
                        len(mismatch),
                        contents.get("expected_count", 0),
                        contents.get("found_count", 0),
                    )
                    if os.path.exists(archive_path):
                        try:
                            os.remove(archive_path)
                        except Exception:  # noqa: BLE001
                            pass
                    raise ValueError(f"backup archive is incomplete: {detail_text}")

            return first
        except ValueError:
            raise
        except Exception as exc:  # noqa: BLE001
            error = str(exc)
    raise ValueError(f"Backup verification failed after retries: {error}")


async def cleanup_old_backups(db, server_id: str, profile) -> None:
    from models import Backup

    # EN: 0 follows the app-wide count; a negative value means no limit by count, so it must not fall back to it.
    # JA: 0 は全体設定の保持数に従う。負の値は「回数では制限しない」を表すため、全体設定を適用しない。
    keep_count = int(getattr(profile, "max_keep_count", 0) or 0)
    if keep_count == 0:
        from services.app_settings_helper import get_app_setting_int

        keep_count = await get_app_setting_int("backup_max_count", 10)

    result = await db.execute(
        select(Backup)
        .where(Backup.server_id == server_id, Backup.profile_id == profile.id)
        .order_by(Backup.created_at.desc())
    )
    backups = result.scalars().all()
    deleting = prune_by_retention(backups, keep_count, profile.max_keep_days, profile.max_keep_bytes)
    remote_enabled = bool(getattr(profile, "remote_retention_enabled", False))
    targets = StorageService.normalize_targets(getattr(profile, "storage_targets", "[]")) if remote_enabled else []
    for backup in deleting:
        try:
            if remote_enabled and targets:
                for target in targets:
                    if not target.get("is_enabled", True):
                        continue
                    file_id_or_path, remote_fname = remote_delete_reference(
                        backup, str(target.get("id") or ""), archive_ext(backup.format)
                    )
                    if file_id_or_path or remote_fname:
                        try:
                            await ensure_local_target_usable(db, server_id, target)
                            await StorageService.delete_remote_file(
                                target,
                                file_id_or_path=file_id_or_path,
                                remote_filename=remote_fname,
                                db=db,
                            )
                        except Exception as rem_exc:  # noqa: BLE001
                            logger.warning(
                                "Failed to delete remote retained backup %s on %s: %s",
                                backup.name,
                                target.get("name"),
                                rem_exc,
                            )
            if backup.path and not Path(backup.path).is_symlink():
                try:
                    resolved_old = validate_local_backup_path(backup.path)
                except UnsafePathError:
                    resolved_old = None
                if resolved_old is not None and resolved_old.exists():
                    os.remove(resolved_old)
            await db.delete(backup)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to delete old backup %s: %s", backup.path, exc)
    if remote_enabled and targets:
        await _persist_refreshed_tokens(db, profile, targets)
    await db.commit()


def prune_by_retention(backups: list[Any], keep_count: int, keep_days: int, keep_bytes: int) -> list[Any]:
    deleting: list[Any] = []
    if keep_count > 0 and len(backups) > keep_count:
        deleting.extend(backups[keep_count:])
    if keep_days > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(days=keep_days)
        deleting.extend(item for item in backups if item.created_at < cutoff and item not in deleting)
    if keep_bytes > 0:
        total = sum(item.size_bytes for item in backups if item not in deleting)
        for item in reversed(backups):
            if item in deleting:
                continue
            if total <= keep_bytes:
                break
            deleting.append(item)
            total -= item.size_bytes
    return deleting


def archive_ext(fmt: str) -> str:
    return fmt if fmt in {"zip", "7z"} else "tar.gz"
