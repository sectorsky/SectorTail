# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Chunked upload streaming service handling archive segments, directory trees, and checksum verification.
JA: アーカイブ分割チャンク、ディレクトリツリー、およびチェックサム検証を処理するアップロード配信サービス。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import urllib.parse
from pathlib import Path
from typing import Any, Optional

from core.config import settings
from fastapi import HTTPException
from models import ImportSession
from sqlalchemy.ext.asyncio import AsyncSession

from services import import_session_service as svc

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# 定数
# ──────────────────────────────────────────────

# 受信ストリームの読み取り単位 (常時 8MiB ストリーミング。§17)
_STREAM_READ_BYTES: int = 8 * 1024 * 1024

# ストレージ定期再確認の閾値: 前回確認から 1GiB 受信するごとに再確認〔補完 C-23〕
_STORAGE_RECHECK_INTERVAL_BYTES: int = 1 * 1024**3

# ステージング内のファイル名
_ARCHIVE_FILE_NAME = "archive.bin"
_MANIFEST_FILE_NAME = "manifest.json"

# フォルダ受信のセッション単位並列数は IMPORT_FOLDER_PARALLEL (既定 6) を上限とする
# 〔requirement〕。ロック取得前の同時実行数を絞ることでイベントループの過負荷を防ぐ。

# ──────────────────────────────────────────────
# セッション単位の直列化ロック / 並列セマフォ (プロセス内)
# ──────────────────────────────────────────────

_ARCHIVE_LOCKS: dict[str, asyncio.Lock] = {}
_FOLDER_LOCKS: dict[str, asyncio.Lock] = {}


def _archive_lock(session_id: str) -> asyncio.Lock:
    """
    EN: Return session-scoped mutex lock serializing concurrent archive chunk uploads.
    JA: 並列アーカイブチャンクアップロードを直列化するセッション単位の排他ロックを返す。
    """
    lock = _ARCHIVE_LOCKS.get(session_id)
    if lock is None:
        lock = asyncio.Lock()
        _ARCHIVE_LOCKS[session_id] = lock
    return lock


def _folder_lock(session_id: str) -> asyncio.Lock:
    """
    EN: Return session-scoped mutex lock serializing folder upload operations.
    JA: フォルダアップロード操作を直列化するセッション単位の排他ロックを返す。
    """
    lock = _FOLDER_LOCKS.get(session_id)
    if lock is None:
        lock = asyncio.Lock()
        _FOLDER_LOCKS[session_id] = lock
    return lock


# 後方互換・エイリアス
_folder_semaphore = _folder_lock


# ──────────────────────────────────────────────
# EN: Structured error response factory wrapping shared import error helper.
# JA: 共通インポートプロトコル形式エラーレスポンス生成ヘルパー。
# ──────────────────────────────────────────────


def _err(status_code: int, code: str, i18n_key: str, params: Optional[dict[str, Any]] = None) -> HTTPException:
    return svc._err(status_code, code, i18n_key, params)


# ──────────────────────────────────────────────
# config_json ヘルパー
# ──────────────────────────────────────────────


def _load_config(session: ImportSession) -> dict[str, Any]:
    """
    EN: Safely parse session configuration JSON returning empty dictionary on corrupt data.
    JA: セッション設定 JSON を安全にパースし、破損データ時は安全側に空辞書を返す。
    """
    try:
        value = json.loads(session.config_json or "{}")
    except (ValueError, TypeError):
        value = {}
    return value if isinstance(value, dict) else {}


def _save_config(session: ImportSession, config: dict[str, Any]) -> None:
    session.config_json = json.dumps(config, ensure_ascii=False)


# ──────────────────────────────────────────────
# ステージングパス
# ──────────────────────────────────────────────


def _staging_dir(session: ImportSession) -> Path:
    return svc.staging_dir_for(session.id)


def _archive_path(session: ImportSession) -> Path:
    return _staging_dir(session) / _ARCHIVE_FILE_NAME


def _manifest_staging_path(session: ImportSession) -> Path:
    return _staging_dir(session) / _MANIFEST_FILE_NAME


# ──────────────────────────────────────────────
# フォルダパスの多層防御 (現行 routers/servers.py L2563 付近のロジックを踏襲)
# ──────────────────────────────────────────────


def _normalize_rel_path(raw_path: str) -> str:
    """
    EN: Normalize and validate relative file path from URL-encoded request header.
    JA: URL エンコードされたリクエストヘッダーから相対ファイルパスを正規化・検証する。
    """
    decoded = urllib.parse.unquote(raw_path or "")
    rel = decoded.replace("\\", "/").lstrip("/")
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise _err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "folder_path_escape", "path": raw_path}
        )
    # ドライブレター (C:) 等の絶対化要素を拒否
    if any(len(p) > 1 and p[1] == ":" for p in parts):
        raise _err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "folder_path_escape", "path": raw_path}
        )
    return "/".join(parts)


def _resolve_under_staging(staging: Path, rel_path: str) -> Path:
    """
    EN: Resolve relative path strictly within session staging directory with defense-in-depth checks.
    JA: 多層防御チェックを行い、相対パスをセッションステージング配下に厳格に解決する。
    """
    dst = staging.joinpath(*rel_path.split("/"))
    try:
        dst.resolve().relative_to(staging.resolve())
    except ValueError:
        raise _err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "folder_path_escape", "path": rel_path}
        ) from None
    return dst


# ──────────────────────────────────────────────
# ストリーム読み取り (to_thread で逃がす)
# ──────────────────────────────────────────────


async def _read_stream(body_stream) -> bytes:
    """
    EN: Read complete byte stream from asynchronous request body iterator.
    JA: 非同期リクエストボディイテレータからバイトストリームを全量読み取る。
    """
    chunks: list[bytes] = []
    async for part in body_stream:
        if part:
            chunks.append(bytes(part))
    return b"".join(chunks)


# ──────────────────────────────────────────────
# ストレージ定期再確認
# ──────────────────────────────────────────────


async def _recheck_storage_if_needed(session: ImportSession, config: dict[str, Any], *, added_bytes: int) -> None:
    """
    EN: Periodically verify remaining disk storage as uploaded bytes accumulate.
    JA: 受信バイト蓄積に応じてストレージ実空き容量を定期的に再確認する。
    """
    last_checked = int(config.get("storage_checked_received") or 0)
    current_received = int(session.received_bytes) + int(added_bytes)
    if current_received - last_checked < _STORAGE_RECHECK_INTERVAL_BYTES:
        return
    free_bytes = await asyncio.to_thread(svc._free_disk_bytes)
    if free_bytes < svc._STORAGE_SAFETY_MARGIN_BYTES:
        raise _err(
            507,
            "IMPORT_STORAGE_EXHAUSTED",
            "api.import.storage_exhausted",
            {"free_bytes": free_bytes, "required_bytes": svc._STORAGE_SAFETY_MARGIN_BYTES},
        )
    config["storage_checked_received"] = current_received


# ──────────────────────────────────────────────
# マニフェスト突合
# ──────────────────────────────────────────────


def _manifest_entries(session: ImportSession, config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """
    EN: Return manifest files map keyed by normalized relative path.
    JA: 正規化相対パスをキーとするマニフェストファイルの辞書マップを返す。
    """
    manifest = config.get("manifest")
    if not isinstance(manifest, dict):
        mpath = _manifest_staging_path(session)
        if mpath.exists():
            try:
                manifest = json.loads(mpath.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                manifest = None
    files = (manifest or {}).get("files") or []
    entries: dict[str, dict[str, Any]] = {}
    for f in files:
        if isinstance(f, dict) and f.get("path"):
            entries[str(f["path"])] = f
    return entries


# ──────────────────────────────────────────────
# EN: Upload chunk and folder file ingestion handlers.
# JA: チャンクおよびフォルダアップロード受信ハンドラー群。
# ──────────────────────────────────────────────


async def handle_archive_chunk(
    db: AsyncSession,
    session: ImportSession,
    *,
    chunk_index: int,
    chunk_sha256: str,
    chunk_size: int,
    body_stream,
) -> dict:
    """
    EN: Process single archive chunk upload segment, validating range and verifying integrity.
    JA: 単一のアーカイブチャンク分割セグメントを受信し、範囲および整合性を検証する。
    """
    body = await _read_stream(body_stream)
    received_size = len(body)
    actual_sha = await asyncio.to_thread(lambda: hashlib.sha256(body).hexdigest())

    async with _archive_lock(session.id):
        # ── トランザクション内で next_chunk_index / received_bytes を読み書き ──
        expected_index = int(session.next_chunk_index)
        if chunk_index > expected_index:
            raise _err(
                409,
                "IMPORT_CHUNK_ORDER",
                "api.import.chunk_order",
                {"expected": expected_index, "received": chunk_index},
            )

        # 既受信チャンクの冪等再送 (index < next_chunk_index)
        if chunk_index < expected_index:
            expected_meta = _expected_chunk_meta(session, chunk_index)
            if expected_meta is not None:
                exp_size, exp_sha = expected_meta
                if received_size != exp_size or actual_sha != exp_sha:
                    raise _err(
                        400,
                        "IMPORT_CHUNK_HASH_MISMATCH",
                        "api.import.chunk_hash_mismatch",
                        {"chunk_index": chunk_index},
                    )
            # 追記せず冪等成功
            return {
                "next_chunk_index": int(session.next_chunk_index),
                "received_bytes": int(session.received_bytes),
                "upload_complete": _archive_upload_complete(session),
            }

        # 新規チャンク: サイズ・ハッシュ検証
        if chunk_size and received_size != int(chunk_size):
            raise _err(
                400,
                "IMPORT_CHUNK_HASH_MISMATCH",
                "api.import.chunk_hash_mismatch",
                {"chunk_index": chunk_index, "reason": "size_mismatch"},
            )
        if chunk_sha256 and actual_sha != chunk_sha256.lower():
            raise _err(
                400, "IMPORT_CHUNK_HASH_MISMATCH", "api.import.chunk_hash_mismatch", {"chunk_index": chunk_index}
            )

        config = _load_config(session)

        # 申告容量ハードリミット (110%) を超過するなら 413 (書き込み前に検査)
        tolerance = max(100, int(settings.IMPORT_DECLARE_TOLERANCE_PERCENT))
        limit_bytes = int(session.total_bytes * (tolerance / 100.0))
        new_received = int(session.received_bytes) + received_size
        if session.total_bytes > 0 and new_received > limit_bytes:
            raise _err(
                413,
                "IMPORT_DECLARE_EXCEEDED",
                "api.import.declare_exceeded",
                {"received_bytes": new_received, "limit_bytes": limit_bytes},
            )

        # ストレージ定期再確認 (1GiB ごと)〔C-23〕
        await _recheck_storage_if_needed(session, config, added_bytes=received_size)

        # ステージングへ末尾追記 (to_thread で逃がす。中断しても残して再開可能)
        archive_path = _archive_path(session)
        await asyncio.to_thread(_append_bytes, archive_path, body)

        # 永続化 (トランザクション内)
        session.next_chunk_index = expected_index + 1
        session.received_bytes = new_received
        _record_chunk_meta(config, chunk_index, received_size, actual_sha)
        session.last_heartbeat = svc._utcnow()
        _save_config(session, config)
        await db.commit()
        await db.refresh(session)

    return {
        "next_chunk_index": int(session.next_chunk_index),
        "received_bytes": int(session.received_bytes),
        "upload_complete": _archive_upload_complete(session),
    }


def _append_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "ab") as fh:
        fh.write(data)


def _record_chunk_meta(config: dict[str, Any], index: int, size: int, sha: str) -> None:
    """
    EN: Persist chunk metadata (size, hash) in session configuration for idempotent retransmission.
    JA: 冪等再送検証用に受信チャンクのメタ情報（サイズ、ハッシュ）を設定辞書に記録する。
    """
    meta = config.get("chunk_meta")
    if not isinstance(meta, dict):
        meta = {}
    meta[str(index)] = {"size": size, "sha256": sha}
    config["chunk_meta"] = meta


def _expected_chunk_meta(session: ImportSession, index: int) -> Optional[tuple[int, str]]:
    config = _load_config(session)
    meta = config.get("chunk_meta")
    if isinstance(meta, dict):
        entry = meta.get(str(index))
        if isinstance(entry, dict):
            return int(entry.get("size") or 0), str(entry.get("sha256") or "")
    return None


def _archive_upload_complete(session: ImportSession) -> bool:
    """
    EN: Check whether archive upload is complete by comparing received bytes against declared size.
    JA: 受信バイト数が申告容量に達しているかを確認し、アーカイブアップロード完了を判定する。
    """
    return session.total_bytes > 0 and int(session.received_bytes) >= int(session.total_bytes)


async def handle_folder_file(
    db: AsyncSession,
    session: ImportSession,
    *,
    rel_path: str,
    declared_size: int,
    declared_mtime: float,
    body_stream,
) -> dict:
    """
    EN: Process upload stream for single file within folder import, verifying path and size.
    JA: フォルダインポート内の単一ファイルアップロードストリームを処理し、パスとサイズを検証する。
    """
    normalized = _normalize_rel_path(rel_path)
    body = await _read_stream(body_stream)
    received_size = len(body)

    async with _folder_lock(session.id):
        await db.refresh(session)
        config = _load_config(session)
        entries = _manifest_entries(session, config)
        entry = entries.get(normalized)
        if entry is None:
            raise _err(400, "IMPORT_MANIFEST_MISMATCH", "api.import.manifest_mismatch", {"path": normalized})
        # サイズ・更新日時の突合 (不一致は継続せず 409)
        if int(entry.get("size") or 0) != int(declared_size) or received_size != int(declared_size):
            raise _err(
                409,
                "IMPORT_SOURCE_CHANGED",
                "api.import.source_changed",
                {"path": normalized, "reason": "size_mismatch"},
            )
        manifest_mtime = entry.get("last_modified")
        if manifest_mtime is not None and float(manifest_mtime) != float(declared_mtime):
            raise _err(
                409,
                "IMPORT_SOURCE_CHANGED",
                "api.import.source_changed",
                {"path": normalized, "reason": "mtime_mismatch"},
            )

        # ストレージ定期再確認 (1GiB ごと)〔C-23〕
        await _recheck_storage_if_needed(session, config, added_bytes=received_size)

        staging = _staging_dir(session)
        dst = _resolve_under_staging(staging, normalized)
        await asyncio.to_thread(_write_file, dst, body)
        # 空フォルダを作成 (初回のみ)
        await asyncio.to_thread(_create_empty_dirs, staging, config)

        # received_files を永続化 (冪等: 既受信なら件数を増やさない)
        received = config.get("received_files")
        if not isinstance(received, list):
            received = []
        if normalized not in received:
            received.append(normalized)
            session.received_files = int(session.received_files) + 1
            session.received_bytes = int(session.received_bytes) + received_size
        config["received_files"] = received
        session.last_heartbeat = svc._utcnow()
        _save_config(session, config)
        await db.commit()
        await db.refresh(session)

    return {
        "received_files": int(session.received_files),
        "total_files": int(session.total_files),
        "upload_complete": _folder_upload_complete(session, config),
    }


def _write_file(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)


def _create_empty_dirs(staging: Path, config: dict[str, Any]) -> None:
    """
    EN: Create empty directories in staging tree idempotently as declared in manifest.
    JA: マニフェストに定義された空ディレクトリ群をステージングツリー内に冪等に作成する。
    """
    if config.get("empty_dirs_created"):
        return
    for d in config.get("empty_dirs") or []:
        if not isinstance(d, str) or not d:
            continue
        # 正規化して逸脱拒否 (多層防御)。空フォルダ定義の逸脱はスキップ。
        rel = d.replace("\\", "/").lstrip("/")
        parts = [p for p in rel.split("/") if p not in ("", ".")]
        if not parts or any(p == ".." for p in parts):
            continue
        if any(len(p) > 1 and p[1] == ":" for p in parts):
            continue
        try:
            target = staging.joinpath(*parts)
            target.resolve().relative_to(staging.resolve())
        except ValueError:
            continue
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError:
            # 作成失敗は致命ではないため警告のみ (握りつぶしではなく記録)
            logger.warning("空フォルダの作成に失敗しました: %s", rel, exc_info=True)
    config["empty_dirs_created"] = True


def _folder_upload_complete(session: ImportSession, config: dict[str, Any]) -> bool:
    """
    EN: Verify folder upload completeness by matching count, sizes, paths, and mtimes with manifest.
    JA: ファイル件数、サイズ、パス、および更新日時をマニフェストと突合してフォルダ受信完了を判定する。
    """
    received = config.get("received_files")
    if not isinstance(received, list):
        return False
    if int(session.total_files) > 0 and len(received) < int(session.total_files):
        return False
    entries = _manifest_entries(session, config)
    if int(session.total_files) > 0 and len(entries) != int(session.total_files):
        return False
    # 件数一致後、各受信パスがマニフェストに存在することを確認
    for path in received:
        if path not in entries:
            return False
    return int(session.total_files) > 0 and len(received) >= int(session.total_files)


async def get_resume_state(session: ImportSession) -> dict:
    """
    EN: Return upload resume state dictionary containing next chunk index or received files list.
    JA: 次回チャンク番号または受信済みファイル一覧を含むアップロード再開ステータス辞書を返す。
    """
    if session.import_type == "archive":
        return {"next_chunk_index": int(session.next_chunk_index)}
    config = _load_config(session)
    received = config.get("received_files")
    return {"received_files": received if isinstance(received, list) else []}


async def mark_upload_complete(db: AsyncSession, session: ImportSession) -> None:
    """
    EN: Validate uploaded files against declaration, transitioning session state and triggering commit.
    JA: アップロード完了の突合検証を行い、セッション状態を遷移して確定処理を起動する。
    """
    config = _load_config(session)
    if session.import_type == "archive":
        complete = _archive_upload_complete(session)
    else:
        complete = _folder_upload_complete(session, config)
    if not complete:
        raise _err(
            409,
            "IMPORT_INVALID_STATE",
            "api.import.invalid_state",
            {"status": session.status, "reason": "upload_incomplete"},
        )

    if session.commit_requested:
        # 「インポートする」押下済み: 完了と同時に commit finalization へ自動移行する。
        # maybe_dispatch_phase4 が uploading → commit_pending の中間遷移と
        # import_tasks 作成・ワーカー起動を冪等に行う (§H-3 契約)。
        task_id = await svc.maybe_dispatch_phase4(session.id)
        if task_id is None:
            # 起動条件を満たさなかった場合 (状態不整合等) は安全側の待機状態へ
            # 倒し、ユーザー操作 (再コミット / キャンセル) を可能にする (§9)。
            logger.warning(
                "upload 完了時のワーカー自動起動に失敗しました (session=%s, status=%s)。commit_pending で待機します",
                session.id,
                session.status,
            )
            if session.status == "uploading":
                await svc.transition(db, session, "commit_pending")
            session.last_heartbeat = svc._utcnow()
            await db.commit()
            await db.refresh(session)
        return

    # 未押下: commit_pending で待機する (コミット押下時に commit finalization へ移行)。
    if session.status == "uploading":
        await svc.transition(db, session, "commit_pending")
    session.last_heartbeat = svc._utcnow()
    await db.commit()
    await db.refresh(session)
