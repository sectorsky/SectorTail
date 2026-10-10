"""[今回追加: インポート刷新 Part 02] 共通 Import Session 管理サービス。

要件 REQ-002 / REQ-013 / REQ-014 / REQ-026 / REQ-029 / REQ-008(事前確認)。
パート間契約 全体編 §H-3 の Part 02 担当分を実装する。

- 本モジュールが内部状態 (SESSION_STATUSES) と遷移表 (ALLOWED_TRANSITIONS) の
  唯一の正 (§H-1)。状態機械は §F-2 の確定仕様を忠実に写す。
- セッションの作成 / 取得 / 一覧 / 更新 / キャンセルと、ポート予約・
  ストレージ事前確認・監査記録を統合する。
- エラーは §F-3 の安定コード形式 (code / i18n_key / params) で HTTPException を
  送出し、原因の握りつぶし (裸の except: pass) は行わない。
- 監査は models.AuditLog の ``ip_address`` カラムを使用する (旧コードの ``ip=``
  はモデルに存在しない。全体編 §I-1 の疑義に基づく) 。

パート構成 (§H-3 契約):
  Part 02: CRUD / ポート予約 / 監査 / 状態遷移。
  Part 03: (import_upload_service) アップロード受信。
  Part 04: maybe_dispatch_phase4 (Phase 4 起動ディスパッチ)。
  Part 05: 末尾の compute_session_progress / recover_sessions_on_startup /
    gc_import_sessions / gc_loop (全体進捗・起動時復旧・GC)。
PUT /{id}/chunks (Part 03) / POST /{id}/commit (Part 05) は routers/import_sessions.py。

OS 依存処理なし (Windows / Ubuntu / Termux 共通)。パスは pathlib、
ディスク確認は shutil.disk_usage / core.platform_utils.termux_disk_usage、
ポート bind 確認は標準 socket のみで実装する。
"""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
import socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from core.config import settings
from core.ids import new_uuid7
from core.platform_utils import is_termux, psutil_disk_root, termux_disk_usage
from fastapi import HTTPException
from models import AuditLog, ImportSession, ImportTask, MinecraftServer, User
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# 内部状態・種別・状態遷移表 (§F-2 / §H-1: 本モジュールが唯一の正)
# ──────────────────────────────────────────────

SESSION_STATUSES: frozenset[str] = frozenset(
    {
        "created",
        "uploading",
        "commit_pending",
        "extracting",
        "processing",
        "registering",
        "completed",
        "failed",
        "cancelling",
        "cancelled",
        "interrupted",
        "expired",
    }
)

IMPORT_TYPES: frozenset[str] = frozenset({"archive", "folder", "directory", "orphan"})

# §F-2 の状態機械を忠実に写した遷移表。
#  - 正常系: created → uploading → commit_pending → extracting → processing
#           → registering → completed
#  - directory / orphan は created から直接 processing 相当へ (upload 系を
#    スキップ)〔判断 H-01〕
#  - 異常系: いずれからも failed / cancelling→cancelled / interrupted / expired
ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "created": frozenset({"uploading", "processing", "cancelling", "failed", "interrupted", "expired"}),
    "uploading": frozenset({"commit_pending", "extracting", "cancelling", "failed", "interrupted", "expired"}),
    "commit_pending": frozenset({"extracting", "processing", "cancelling", "failed", "interrupted", "expired"}),
    "extracting": frozenset({"processing", "cancelling", "failed", "interrupted", "expired"}),
    "processing": frozenset({"registering", "cancelling", "failed", "interrupted", "expired"}),
    "registering": frozenset({"completed", "cancelling", "failed", "interrupted", "expired"}),
    "cancelling": frozenset({"cancelled", "failed"}),
    "completed": frozenset({"expired"}),
    "failed": frozenset({"expired"}),
    "cancelled": frozenset({"expired"}),
    "interrupted": frozenset({"uploading", "cancelling", "expired", "failed"}),
    "expired": frozenset(),
}

# PATCH で設定の更新を許可する状態 (全体編 §F-3-2〔補完 C-19〕)
_PATCHABLE_STATUSES: frozenset[str] = frozenset({"created", "uploading", "commit_pending"})

# ポート予約を保持する状態 (キャンセル・失敗・期限切れ等の終端では解放する)
_PORT_RESERVED_STATUSES: frozenset[str] = frozenset(
    {
        "created",
        "uploading",
        "commit_pending",
        "extracting",
        "processing",
        "registering",
        "interrupted",
    }
)

# フォルダマニフェストの件数上限〔補完 C-25〕
_MAX_MANIFEST_FILES: int = 2_000_000

# ストレージ安全余裕 (64MiB)。申告容量 * 許容率 に加えて要求する。
_STORAGE_SAFETY_MARGIN_BYTES: int = 64 * 1024 * 1024

# ──────────────────────────────────────────────
# エラー・ヘルパー
# ──────────────────────────────────────────────


def _err(status_code: int, code: str, i18n_key: str, params: Optional[dict[str, Any]] = None) -> HTTPException:
    """§F-3 の安定エラー形式 {code, i18n_key, params} の HTTPException を組み立てる。"""
    return HTTPException(
        status_code=status_code,
        detail={"code": code, "i18n_key": i18n_key, "params": params or {}},
    )


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def staging_dir_for(session_id: str) -> Path:
    """セッションのステージングディレクトリ。

    ``<SERVERS_DIR の親>/.import-staging/<session_id>``。
    既存 server_import_service.folder_staging_root() と同一ルート規則を踏襲
    する (§H-3 [確認済])。本関数はパスを返すだけで作成は行わない。
    """
    return Path(settings.SERVERS_DIR).resolve().parent / ".import-staging" / session_id


def check_port_bindable(port: int) -> bool:
    """OS レベルでポートに bind 可能か確認する〔補完 C-21〕。

    SO_REUSEADDR は付けずに bind → 即 close する。例外時は False。
    実際に待受プロセスを残さないため、予約確認としてのみ機能する。
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("0.0.0.0", int(port)))
        return True
    except OSError:
        return False


def _free_disk_bytes() -> int:
    """ステージング配置先ボリュームの実空き容量 (バイト)。

    Termux は ``termux_disk_usage`` (os.statvfs ベース) の考え方に倣い安全側
    を返し、それ以外は ``shutil.disk_usage`` を psutil_disk_root() 相当の
    ルートに対して用いる。
    """
    if is_termux():
        usage = termux_disk_usage()
        return int(usage.get("free_gb", 0.0) * (1024**3))
    try:
        return int(shutil.disk_usage(psutil_disk_root()).free)
    except OSError:
        # 取得不能時は安全側 (0 = 不足扱い) に倒す。
        logger.warning("ディスク空き容量の取得に失敗しました", exc_info=True)
        return 0


async def _is_name_in_use(db: AsyncSession, name: str, *, exclude_session_id: Optional[str] = None) -> bool:
    """既存サーバー名・他セッションの予約名との重複を確認する (REQ-013)。"""
    result = await db.execute(select(MinecraftServer.id).where(MinecraftServer.name == name).limit(1))
    if result.first() is not None:
        return True
    query = select(ImportSession.id).where(
        ImportSession.target_server_name == name,
        ImportSession.deleted_at.is_(None),
        ImportSession.status.notin_(["cancelled", "failed", "expired", "completed"]),
    )
    if exclude_session_id:
        query = query.where(ImportSession.id != exclude_session_id)
    result = await db.execute(query.limit(1))
    return result.first() is not None


async def _owner_actor(db: AsyncSession, session: ImportSession) -> User:
    """監査記録用の実行者 (セッション所有者) を取得する。

    patch_session は契約 §H-3 上 actor を受け取らないため、監査の user_id は
    セッション所有者とする。非同期セッションでの遅延ロード (MissingGreenlet) を
    避けるため relationship ではなく db.get で取得する。
    """
    actor = await db.get(User, session.user_id)
    if actor is None:
        actor = User(id=session.user_id)
    return actor


# ──────────────────────────────────────────────
# 監査 (REQ-026)
# ──────────────────────────────────────────────


async def audit_import(db: AsyncSession, actor: User, action: str, session: ImportSession, detail: str) -> None:
    """インポート操作の監査ログを記録する。

    ``AuditLog.ip_address`` カラムを使用する (旧コードの ``ip=`` はモデルに
    存在しない。全体編 §I-1)。detail にセッションIDを必ず含め、
    ファイル内容・機密情報は記録しない。
    """
    db.add(
        AuditLog(
            user_id=actor.id,
            action=action,
            target=session.target_server_name or "",
            detail=f"session_id={session.id} {detail}".strip(),
            ip_address="",
            server_id=session.server_id,
        )
    )


# ──────────────────────────────────────────────
# ポート予約 (REQ-014)
# ──────────────────────────────────────────────


async def reserve_port(db: AsyncSession, server_type: str, preferred: Optional[int]) -> tuple[int, Optional[int]]:
    """ポートを予約する。戻り値は (port, port_secondary)。

    DB トランザクション内で ``minecraft_servers.port`` 使用分と
    ``import_sessions.assigned_port`` (終端状態を除く) を読み、
    既存 ``_next_java_port`` / ``_next_bedrock_port`` の起点ルール
    (Java=25565〜 / Bedrock=19132〜) を維持して ``IMPORT_PORT_SCAN_LIMIT``
    まで走査し、``check_port_bindable`` (OS bind 確認) で採番する。
    preferred 指定時は空いていればそれを使い、使用中なら 409 を送出する。
    """
    result = await db.execute(select(MinecraftServer.port))
    used: set[int] = {row[0] for row in result.all() if row[0] is not None}
    result = await db.execute(
        select(ImportSession.assigned_port).where(
            ImportSession.assigned_port.is_not(None),
            ImportSession.deleted_at.is_(None),
            ImportSession.status.in_(_PORT_RESERVED_STATUSES),
        )
    )
    used |= {row[0] for row in result.all()}

    is_bedrock = server_type == "bedrock"
    if preferred is not None:
        if not (1 <= preferred <= 65535):
            raise _err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": preferred})
        if preferred in used or not check_port_bindable(preferred):
            raise _err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": preferred})
        return preferred, (preferred + 1 if is_bedrock else preferred)

    start = 19132 if is_bedrock else 25565
    for offset in range(max(1, settings.IMPORT_PORT_SCAN_LIMIT)):
        candidate = start + offset
        if candidate > 65535:
            break
        if candidate in used or not check_port_bindable(candidate):
            continue
        return candidate, (candidate + 1 if is_bedrock else candidate)
    raise _err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": start})


async def release_port_reservation(db: AsyncSession, session: ImportSession) -> None:
    """セッションのポート予約を解放する (assigned_port / port_secondary を NULL 化)。"""
    if session.assigned_port is None and session.port_secondary is None:
        return
    session.assigned_port = None
    session.port_secondary = None
    await db.flush()


# ──────────────────────────────────────────────
# 警告追記 (config_json.warnings, 上限 1000〔補完 C-27〕)
# ──────────────────────────────────────────────


async def append_warning(db: AsyncSession, session: ImportSession, code: str, path: str, detail: str) -> None:
    """config_json.warnings へ警告を追記する (上限 1000 件)。"""
    try:
        config = json.loads(session.config_json or "{}")
    except (ValueError, TypeError):
        config = {}
    warnings = config.get("warnings")
    if not isinstance(warnings, list):
        warnings = []
    if len(warnings) < 1000:
        warnings.append({"code": code, "path": path, "detail": detail})
    config["warnings"] = warnings
    session.config_json = json.dumps(config, ensure_ascii=False)
    await db.flush()


# ──────────────────────────────────────────────
# 状態遷移 (§F-2)
# ──────────────────────────────────────────────


async def transition(db: AsyncSession, session: ImportSession, new_status: str) -> ImportSession:
    """ALLOWED_TRANSITIONS に基づき状態を遷移する。不正遷移は ValueError。"""
    if new_status not in SESSION_STATUSES:
        raise ValueError(f"unknown status: {new_status}")
    allowed = ALLOWED_TRANSITIONS.get(session.status, frozenset())
    if new_status not in allowed:
        raise ValueError(f"invalid transition: {session.status} -> {new_status}")
    session.status = new_status
    now = _utcnow()
    if new_status == "completed":
        session.completed_at = now
    elif new_status == "cancelled":
        session.cancelled_at = now
    elif new_status == "failed":
        session.failed_at = now
    await db.flush()
    return session


# ──────────────────────────────────────────────
# セッション CRUD
# ──────────────────────────────────────────────


async def create_session(db: AsyncSession, *, user: User, import_type: str, payload: dict[str, Any]) -> ImportSession:
    """セッションを作成する (REQ-002 / REQ-013 / REQ-014 / REQ-026 / REQ-008)。

    処理順序: 入力検証 → ストレージ事前確認 (不足は 507) → 名前候補決定
    (重複は 409) → ポート予約 → INSERT (status='created') → 監査 import.create。
    例外時はポート予約を解放して伝播させ、原因を握りつぶさない。
    """
    if import_type not in ("archive", "folder"):
        raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"import_type": import_type})

    # ── 申告容量・件数・形式の検証 ──
    file_name = str(payload.get("file_name") or "")
    manifest = payload.get("manifest") or {}
    total_bytes = int(payload.get("total_bytes") or 0)
    total_files = 0
    empty_dirs: list[str] = []
    if import_type == "archive":
        if not file_name:
            raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "file_name_required"})
        if total_bytes <= 0:
            raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "total_bytes_required"})
    else:  # folder
        files = manifest.get("files") or []
        if not isinstance(files, list):
            raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "manifest_files_invalid"})
        total_files = int(manifest.get("total_files") or len(files))
        total_bytes = int(manifest.get("total_bytes") or 0)
        empty_dirs = list(manifest.get("empty_dirs") or [])
        if total_files > _MAX_MANIFEST_FILES:
            raise _err(400, "IMPORT_TOO_LARGE", "api.import.too_large", {"total_files": total_files})

    # ── ストレージ事前確認 (REQ-008 事前確認) ──
    tolerance = max(100, int(settings.IMPORT_DECLARE_TOLERANCE_PERCENT))
    required_bytes = int(total_bytes * (tolerance / 100.0)) + _STORAGE_SAFETY_MARGIN_BYTES
    free_bytes = _free_disk_bytes()
    if free_bytes < required_bytes:
        raise _err(
            507,
            "IMPORT_STORAGE_EXHAUSTED",
            "api.import.storage_exhausted",
            {"free_bytes": free_bytes, "required_bytes": required_bytes},
        )

    # ── 名前候補の決定 (REQ-013: ユーザー指定 > ルートフォルダ名 > アーカイブ名 > 自動生成) ──
    requested_name = str(payload.get("target_server_name") or "").strip()
    if requested_name:
        candidate = requested_name
    elif import_type == "folder":
        first_dir = next(
            (str(f.get("path", "")).split("/")[0] for f in (manifest.get("files") or []) if f.get("path")),
            "",
        )
        candidate = first_dir or (empty_dirs[0] if empty_dirs else "") or f"import-{new_uuid7()[:8]}"
    else:  # archive
        stem = Path(file_name).stem
        for suffix in (".tar.gz", ".tar.bz2", ".tar.xz"):
            if file_name.lower().endswith(suffix):
                stem = file_name[: -len(suffix)]
                break
        candidate = stem or f"import-{new_uuid7()[:8]}"
    candidate = candidate.strip() or f"import-{new_uuid7()[:8]}"

    # REQ-002: archive の自動初期候補の場合のみ、衝突時に <base>-2, <base>-3, ... を自動採番〔C-01/C-08〕
    if not requested_name and import_type == "archive":
        if await _is_name_in_use(db, candidate):
            base_name = candidate
            idx = 2
            while True:
                next_cand = f"{base_name}-{idx}"
                if not await _is_name_in_use(db, next_cand):
                    candidate = next_cand
                    break
                idx += 1
    elif await _is_name_in_use(db, candidate):
        raise _err(409, "IMPORT_NAME_IN_USE", "api.import.name_in_use", {"name": candidate})

    # ── ポート予約 (REQ-014) ──
    server_type = str(payload.get("server_type") or "vanilla")
    preferred = payload.get("assigned_port")
    port: Optional[int] = None
    port_secondary: Optional[int] = None
    session = ImportSession(
        id=new_uuid7(),
        user_id=user.id,
        import_type=import_type,
        status="created",
        target_server_name=candidate,
        display_name=str(payload.get("display_name") or candidate),
        total_bytes=total_bytes,
        total_files=total_files,
        received_bytes=0,
        received_files=0,
        next_chunk_index=0,
        commit_requested=False,
        config_json=json.dumps(
            {
                "server_type": server_type,
                "source_name": file_name or candidate,
                "empty_dirs": empty_dirs,
                # [今回追加: インポート刷新 Part 03] フォルダのマニフェスト突合
                # (Part 03 P4-1) と Part 04 への引き継ぎ (P8: config_json.manifest)
                # のため、folder ではマニフェストを config_json に永続化する。
                "manifest": (manifest if import_type == "folder" else {}),
                "warnings": [],
                "phase4_dispatched": False,
            },
            ensure_ascii=False,
        ),
        last_heartbeat=_utcnow(),
    )
    try:
        port, port_secondary = await reserve_port(db, server_type, preferred)
        session.assigned_port = port
        session.port_secondary = port_secondary
        db.add(session)
        await db.flush()
        await audit_import(db, user, "import.create", session, f"import_type={import_type} port={port}")
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except Exception:  # noqa: BLE001
        # 例外時はポート予約解放とロールバックを必ず行い、原因を隠さない。
        await db.rollback()
        logger.error("import セッション作成に失敗しました", exc_info=True)
        raise _err(500, "IMPORT_INTERNAL", "api.import.internal_error", {}) from None
    await db.refresh(session)
    return session


async def get_session_for_user(db: AsyncSession, session_id: str, user: User) -> ImportSession:
    """本人または管理者のみ取得。非所有は 404 IMPORT_NOT_FOUND (存在秘匿)〔REQ-029〕。"""
    result = await db.execute(
        select(ImportSession).where(
            ImportSession.id == session_id,
            ImportSession.deleted_at.is_(None),
        )
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise _err(404, "IMPORT_NOT_FOUND", "api.import.not_found", {"id": session_id})
    if session.user_id != user.id and getattr(user, "role", "user") != "admin":
        raise _err(404, "IMPORT_NOT_FOUND", "api.import.not_found", {"id": session_id})
    return session


async def list_sessions(
    db: AsyncSession, user: User, *, offset: int, limit: int, status: Optional[str]
) -> tuple[list[ImportSession], int]:
    """セッション一覧。一般=本人のみ、管理者=全件可 (REQ-029)。ページング付き。"""
    query = select(ImportSession).where(ImportSession.deleted_at.is_(None))
    count_query = select(func.count(ImportSession.id)).where(ImportSession.deleted_at.is_(None))
    if getattr(user, "role", "user") != "admin":
        query = query.where(ImportSession.user_id == user.id)
        count_query = count_query.where(ImportSession.user_id == user.id)
    if status:
        query = query.where(ImportSession.status == status)
        count_query = count_query.where(ImportSession.status == status)
    total = (await db.execute(count_query)).scalar_one()
    result = await db.execute(
        query.order_by(ImportSession.created_at.desc()).offset(max(0, offset)).limit(max(1, limit))
    )
    return list(result.scalars().all()), int(total)


async def patch_session(db: AsyncSession, session: ImportSession, patch: dict[str, Any]) -> ImportSession:
    """セッション設定を更新する (許可状態: created/uploading/commit_pending のみ)。

    名前競合は 409 (自動改名しない)〔REQ-013〕、ポート不可は 409〔REQ-014〕。
    監査 import.rename / import.port_change を記録する (REQ-026)。
    """
    if session.status not in _PATCHABLE_STATUSES:
        raise _err(409, "IMPORT_INVALID_STATE", "api.import.invalid_state", {"status": session.status})

    try:
        # ── 名前 (アトミックに競合確認 → 更新。自動改名はしない) ──
        if "target_server_name" in patch and patch["target_server_name"] is not None:
            new_name = str(patch["target_server_name"]).strip()
            if not new_name:
                raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "name_empty"})
            if new_name != session.target_server_name:
                if await _is_name_in_use(db, new_name, exclude_session_id=session.id):
                    raise _err(409, "IMPORT_NAME_IN_USE", "api.import.name_in_use", {"name": new_name})
                old_name = session.target_server_name
                session.target_server_name = new_name
                await audit_import(
                    db, await _owner_actor(db, session), "import.rename", session, f"from={old_name} to={new_name}"
                )
        if "display_name" in patch and patch["display_name"] is not None:
            session.display_name = str(patch["display_name"])

        # ── ポート変更 ──
        if "assigned_port" in patch and patch["assigned_port"] is not None:
            new_port = int(patch["assigned_port"])
            if not (1 <= new_port <= 65535):
                raise _err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": new_port})
            result = await db.execute(select(MinecraftServer.port))
            used = {row[0] for row in result.all() if row[0] is not None}
            result = await db.execute(
                select(ImportSession.assigned_port).where(
                    ImportSession.assigned_port.is_not(None),
                    ImportSession.id != session.id,
                    ImportSession.deleted_at.is_(None),
                    ImportSession.status.in_(_PORT_RESERVED_STATUSES),
                )
            )
            used |= {row[0] for row in result.all()}
            if new_port in used or not check_port_bindable(new_port):
                raise _err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": new_port})
            old_port = session.assigned_port
            session.assigned_port = new_port
            await audit_import(
                db, await _owner_actor(db, session), "import.port_change", session, f"from={old_port} to={new_port}"
            )
        if "port_secondary" in patch and patch["port_secondary"] is not None:
            session.port_secondary = int(patch["port_secondary"])

        # ── 設定 (config_json) の更新 ──
        try:
            config = json.loads(session.config_json or "{}")
        except (ValueError, TypeError):
            config = {}
        for key in ("max_memory", "min_memory", "server_type", "mc_version", "java_version"):
            if key in patch and patch[key] is not None:
                config[key] = patch[key]
        session.config_json = json.dumps(config, ensure_ascii=False)
        session.last_heartbeat = _utcnow()
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except Exception:  # noqa: BLE001
        await db.rollback()
        logger.error("import セッション更新に失敗しました (id=%s)", session.id, exc_info=True)
        raise _err(500, "IMPORT_INTERNAL", "api.import.internal_error", {}) from None
    await db.refresh(session)
    return session


async def cancel_session(db: AsyncSession, session: ImportSession, actor: User) -> ImportSession:
    """セッションをキャンセルする (冪等)〔REQ-007 / REQ-026〕。

    - 終端状態 (cancelled/failed/expired) への再呼出はそのまま成功 (冪等)。
    - completed への呼出は論理削除 (監査保持、登録済みサーバーは削除しない)。
    - それ以外は cancelling → ステージング/ポート/タスク解放 → cancelled。
    - 監査 import.cancel を記録する。
    """
    now = _utcnow()
    if session.status in ("cancelled", "failed", "expired"):
        # 冪等成功 (既に解放済み)
        return session
    if session.status == "completed":
        # 完了済みは論理削除のみ (監査保持。登録済みサーバーは削除しない)
        session.deleted_at = now
        await audit_import(db, actor, "import.cancel", session, "completed_deleted=1")
        await db.commit()
        return session

    try:
        if session.status != "cancelling":
            await transition(db, session, "cancelling")
        # ステージング解放
        staging = staging_dir_for(session.id)
        if staging.exists():
            await asyncio.to_thread(shutil.rmtree, staging, True)
        # ポート予約解放
        await release_port_reservation(db, session)
        await transition(db, session, "cancelled")
        await audit_import(db, actor, "import.cancel", session, "")
        await db.commit()
    except Exception:  # noqa: BLE001
        await db.rollback()
        logger.error("import セッションキャンセルに失敗しました (id=%s)", session.id, exc_info=True)
        raise _err(500, "IMPORT_INTERNAL", "api.import.internal_error", {}) from None
    await db.refresh(session)
    return session


# ──────────────────────────────────────────────
# Phase 4 起動ディスパッチ (Part 04 が実装。呼び出し配線は Part 05)
# ──────────────────────────────────────────────


async def maybe_dispatch_phase4(session_id: str) -> Optional[str]:
    """commit_requested かつアップロード完了 (または local) なら Phase 4 を起動する。

    全体編 §H-3 の確定契約:
      - ``import_tasks`` 行を作成し、``import_phase4_worker.run_import_phase4`` を
        ``asyncio.create_task`` で起動する。
      - ``config_json.phase4_dispatched`` による一回性保証 (冪等)〔補完 C-20〕。
      - 戻り値は task_id (起動しなかった場合は None)。

    本パート (04) では本体のみ実装し、chunks 完了時 / commit 時の呼び出し配線は
    Part 05 が行う (P2 スコープ外のため呼び出し点は追加しない)。
    呼び出し側はセッションの db トランザクションを確定させてから呼ぶこと。
    """
    # 循環 import とテストでのセッションファクトリ差し替えのため遅延 import。
    from database import AsyncSessionLocal

    from services import import_phase4_worker
    from services import import_upload_service as upload_svc

    async with AsyncSessionLocal() as db:
        session = await db.get(ImportSession, session_id)
        if session is None:
            logger.warning("maybe_dispatch_phase4: セッションが見つかりません (id=%s)", session_id)
            return None
        try:
            config = json.loads(session.config_json or "{}")
        except (ValueError, TypeError):
            config = {}
        if config.get("phase4_dispatched"):
            return None  # 冪等: 既に起動済み
        if not session.commit_requested:
            return None

        is_local = session.import_type in ("directory", "orphan")
        if not is_local:
            # アップロード完了の確認 (archive: 受信バイト≧申告容量 / folder: マニフェスト突合)
            if session.import_type == "archive":
                complete = upload_svc._archive_upload_complete(session)
            else:
                complete = upload_svc._folder_upload_complete(session, upload_svc._load_config(session))
            if not complete:
                return None
            if session.status not in ("uploading", "commit_pending"):
                return None
        elif session.status != "created":
            return None

        # 一回性の印を先に永続化してから起動する (多重起動防止)
        config["phase4_dispatched"] = True
        session.config_json = json.dumps(config, ensure_ascii=False)
        task = ImportTask(
            task_id=new_uuid7(),
            session_id=session.id,
            phase="phase4",
            status="running",
            progress_percent=0,
        )
        db.add(task)
        if session.status == "uploading":
            await transition(db, session, "commit_pending")
        await db.commit()

        asyncio.create_task(import_phase4_worker.run_import_phase4(task.task_id, session.id))
        logger.info("Phase 4 を起動しました (session=%s, task=%s)", session.id, task.task_id)
        return task.task_id


# ──────────────────────────────────────────────
# [今回追加: インポート刷新 Part 05] 全体進捗・起動時復旧・GC
# (REQ-006 / REQ-007 / REQ-020 / REQ-023。§H-3 契約の Part 05 担当分。
#  Part 02/04 の既存関数は一切変更していない)
# ──────────────────────────────────────────────

# アップロード系フェーズの状態 (GC の interrupted 判定対象)
_UPLOAD_PHASE_STATUSES: frozenset[str] = frozenset({"created", "uploading", "commit_pending"})
# Phase 4 (永続化タスク) 実行中の状態 (起動時復旧の自動再開対象)
_PHASE4_STATUSES: frozenset[str] = frozenset({"extracting", "processing", "registering"})

# 全体進捗の重み (全体編 §F-7〔補完 C-07〕): (下限, 上限) = (lo, hi)
#   upload 系: upload 0-60 / extract 60-80 / process 80-92 / register 92-100
#   local (directory/orphan): scan 0-10 / process 10-60 / register 60-100
_PROGRESS_WEIGHTS_UPLOAD: dict[str, tuple[int, int]] = {
    "created": (0, 0),
    "uploading": (0, 60),
    "commit_pending": (0, 60),
    "extracting": (60, 80),
    "processing": (80, 92),
    "registering": (92, 100),
}
_PROGRESS_WEIGHTS_LOCAL: dict[str, tuple[int, int]] = {
    "created": (0, 10),  # scan 0-10 (created は scan 前の 0 地点)
    "processing": (10, 60),
    "registering": (60, 100),
}

# 速度・ETA の移動平均ウィンドウ: 直近 30 秒の受信バイト〔補完 C-08〕
_PROGRESS_WINDOW_SECONDS: float = 30.0
# 速度推定に必要な最小サンプル数 (データ 3 点未満は None)〔補完 C-08〕
_PROGRESS_MIN_SAMPLES: int = 3
# プロセス内の進捗サンプル保持 (セッションID → [(時刻, received_bytes), ...])。
# メモリリーク防止のため保持セッション数に上限を設け、終端化したセッションは
# GC / 完了遷移時に除去する。
_progress_samples: dict[str, list] = {}
_PROGRESS_SAMPLE_MAX_SESSIONS: int = 256


def _as_utc(value):
    """DateTime(timezone=True) を SQLite が naive で返す場合への正規化。

    naive は UTC とみなして tzinfo を付与し、aware はそのまま返す。
    None は None のまま返す。
    """
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


async def _latest_task_progress(session_id: str) -> int:
    """セッションの最新 import_tasks.progress_percent を返す (行が無ければ 0)。

    呼び出し側 (GET) の db セッションと独立に最新コミット済み値を読むため、
    専用セッションで取得する (遅延 import は循環 import とテストでの
    セッションファクトリ差し替えのため)。
    """
    from database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ImportTask.progress_percent)
            .where(ImportTask.session_id == session_id)
            .order_by(ImportTask.created_at.desc())
            .limit(1)
        )
        row = result.first()
    if row is None or row[0] is None:
        return 0
    return max(0, min(100, int(row[0])))


def _estimate_speed_and_eta(session: ImportSession) -> tuple[Optional[float], Optional[int]]:
    """直近 30 秒の受信バイト移動平均から速度・ETA を推定する〔補完 C-08〕。

    - アップロード系フェーズ (created/uploading/commit_pending) のみ推定する
      (Phase 4 以降はバイト受信が進まないため速度・ETA は意味を持たない)。
    - サンプルが 3 点未満、または観測時間が 0 以下の場合は (None, None)。
    """
    if session.status not in _UPLOAD_PHASE_STATUSES:
        return None, None
    now = _utcnow()
    samples = _progress_samples.get(session.id)
    if samples is None:
        samples = []
        _progress_samples[session.id] = samples
        if len(_progress_samples) > _PROGRESS_SAMPLE_MAX_SESSIONS:
            # 最も古く追加されたセッションから除去 (dict は挿入順)
            _progress_samples.pop(next(iter(_progress_samples)))
    samples.append((now, int(session.received_bytes)))
    from datetime import timedelta as _td

    cutoff = now - _td(seconds=_PROGRESS_WINDOW_SECONDS)
    while samples and samples[0][0] < cutoff:
        samples.pop(0)
    if len(samples) < _PROGRESS_MIN_SAMPLES:
        return None, None
    elapsed = (samples[-1][0] - samples[0][0]).total_seconds()
    if elapsed <= 0:
        return None, None
    bps = max(0.0, (samples[-1][1] - samples[0][1]) / elapsed)
    remaining = max(0, int(session.total_bytes) - int(session.received_bytes))
    if remaining <= 0:
        return bps, 0
    if bps <= 0:
        return bps, None
    return bps, int(remaining / bps)


async def compute_session_progress(session: ImportSession) -> dict[str, Any]:
    """セッションの全体進捗を算出する (REQ-020 / §F-7 / §H-3 契約)。

    戻り値: ``{"overall_percent": int, "phase": str, "phase_percent": int,
    "bytes_per_sec": float|None, "eta_seconds": int|None}``。

    - 重み: upload 系は upload 0-60 / extract 60-80 / process 80-92 /
      register 92-100、local (directory/orphan) は scan 0-10 /
      process 10-60 / register 60-100〔補完 C-07〕。
    - フェーズ内進捗: upload 系は受信量 (archive はバイト、folder は件数)、
      Phase 4 系は import_tasks.progress_percent の最新値。
    - 完了は常に 100、終端・異常系 (failed/cancelled/expired/interrupted 等) は
      0 を返す (既知の重みが無いため)。
    """
    if session.status == "completed":
        return {
            "overall_percent": 100,
            "phase": "completed",
            "phase_percent": 100,
            "bytes_per_sec": None,
            "eta_seconds": None,
        }

    is_local = session.import_type in ("directory", "orphan")
    weights = _PROGRESS_WEIGHTS_LOCAL if is_local else _PROGRESS_WEIGHTS_UPLOAD
    bounds = weights.get(session.status)
    if bounds is None:
        # 終端・異常系は 0 (重み表に無い状態)
        return {
            "overall_percent": 0,
            "phase": session.status,
            "phase_percent": 0,
            "bytes_per_sec": None,
            "eta_seconds": None,
        }
    lo, hi = bounds

    phase_percent = 0
    if session.status in _UPLOAD_PHASE_STATUSES and not is_local:
        if session.import_type == "archive":
            if int(session.total_bytes) > 0:
                phase_percent = int(int(session.received_bytes) * 100 / int(session.total_bytes))
        else:  # folder
            if int(session.total_files) > 0:
                phase_percent = int(int(session.received_files) * 100 / int(session.total_files))
    elif session.status in _PHASE4_STATUSES:
        phase_percent = await _latest_task_progress(session.id)
    phase_percent = max(0, min(100, phase_percent))

    overall = lo + int((hi - lo) * phase_percent / 100)
    bps, eta = _estimate_speed_and_eta(session)
    return {
        "overall_percent": max(0, min(100, overall)),
        "phase": session.status,
        "phase_percent": phase_percent,
        "bytes_per_sec": bps,
        "eta_seconds": eta,
    }


def _remove_staging_tree(path: Path) -> None:
    """ステージングの物理削除 (Windows の読み取り専用ファイル考慮)。

    既存 ``routers/servers.py._safe_rmtree`` と同じ考え方で、読み取り専用は
    書き込み可能にしてから削除する。存在しなければ何もしない。
    """
    import os as _os
    import platform as _platform
    import stat as _stat

    if not path.exists():
        return

    def _force_remove_readonly(func, p, _exc_info) -> None:
        try:
            _os.chmod(p, _stat.S_IWRITE)
            func(p)
        except OSError:
            logger.warning("ステージング内のファイル削除に失敗しました: %s", p, exc_info=True)

    if _platform.system().lower() == "windows":
        shutil.rmtree(path, onerror=_force_remove_readonly)
    else:
        shutil.rmtree(path)


async def recover_sessions_on_startup() -> None:
    """バックエンド再起動時の復旧 (REQ-007 / §F-7)。lifespan から 1 回呼ぶ。

    - ``extracting``/``processing``/``registering`` で、かつ running の
      import_tasks (Phase 4 永続化タスク) を持つセッションのみ、永続化済み
      task_id で ``run_import_phase4`` を自動再開する (1 インポート 1 親
      タスクの REQ-020 を維持するため新規タスク行は作らない)。
      ※ ``maybe_dispatch_phase4`` は ``config_json.phase4_dispatched`` による
      一回性保証〔補完 C-20〕で既起動セッションには no-op となる契約のため、
      復旧では永続化タスクの直接再開で同等の再開を実現する
      (§H-3 のシグネチャ契約自体は変更しない)。
    - ``created``/``uploading``/``commit_pending`` (uploading 系) は
      ``interrupted`` にする (ユーザー操作で再開/キャンセルを選ばせる。§9)。
    - Phase 4 状態だが running タスクを持たない等の状態不明確なセッションも
      ``interrupted`` にする (要件 §4「不明状態は interrupted」)。
    - ``cancelling`` で停止したものはキャンセル処理を完了させる
      (ステージング/ポート解放 → cancelled)。
    - 全体が冪等で、1 セッションの失敗は他の復旧を止めない。
    """
    from database import AsyncSessionLocal

    from services import import_phase4_worker

    resume: list[tuple[str, str]] = []  # (task_id, session_id)
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(ImportSession).where(ImportSession.deleted_at.is_(None)))
        sessions = list(result.scalars().all())
        interrupted = 0
        for session in sessions:
            try:
                if session.status in _PHASE4_STATUSES:
                    task_result = await db.execute(
                        select(ImportTask.task_id)
                        .where(
                            ImportTask.session_id == session.id,
                            ImportTask.status == "running",
                        )
                        .order_by(ImportTask.created_at.desc())
                        .limit(1)
                    )
                    row = task_result.first()
                    if row is not None:
                        resume.append((row[0], session.id))
                    else:
                        # Phase 4 状態だが永続化タスクが running でない = 状態不明確
                        await transition(db, session, "interrupted")
                        interrupted += 1
                elif session.status in _UPLOAD_PHASE_STATUSES:
                    await transition(db, session, "interrupted")
                    interrupted += 1
                elif session.status == "cancelling":
                    # 停止中に中断されたキャンセルを完了させる (冪等)
                    staging = staging_dir_for(session.id)
                    if staging.exists():
                        await asyncio.to_thread(_remove_staging_tree, staging)
                    await release_port_reservation(db, session)
                    await transition(db, session, "cancelled")
            except Exception:  # noqa: BLE001
                # 1 セッションの復旧失敗で他の復旧を止めない (記録して継続)。
                logger.error("セッション復旧に失敗しました (id=%s)", session.id, exc_info=True)
        await db.commit()

    for task_id, session_id in resume:
        try:
            asyncio.create_task(import_phase4_worker.run_import_phase4(task_id, session_id))
            logger.info("Phase 4 を自動再開しました (session=%s, task=%s)", session_id, task_id)
        except Exception:  # noqa: BLE001
            logger.error("Phase 4 の自動再開に失敗しました (session=%s)", session_id, exc_info=True)
    _progress_samples.clear()
    if resume or interrupted:
        logger.info("起動時復旧が完了しました (再開=%d, interrupted=%d)", len(resume), interrupted)


async def gc_import_sessions() -> None:
    """インポートセッションの GC (REQ-023 / §F-7)。GC ループから周期的に呼ぶ。

    規則 (§F-7 の確定仕様):
      - ``created``/``uploading``/``commit_pending`` で ``last_heartbeat``
        (未設定時 ``updated_at``) が ``IMPORT_INTERRUPT_MINUTES`` (既定 30 分)
        超 → ``interrupted``。``last_heartbeat`` が更新されている (通信継続中の)
        セッションは、単純な時間経過だけでは期限切れにしない。
      - ``interrupted`` が ``IMPORT_COMPLETED_RETENTION_DAYS`` (既定 7 日)
        無操作 → ``expired`` + ステージング物理削除 + ポート予約解放。
      - ``completed`` は ``completed_at`` から 7 日保持 → 論理削除
        (deleted_at。監査保持。登録済みサーバーは削除しない)。
      - ``failed``/``cancelled`` のステージング残骸を整理する。
    - 全体が冪等で、1 セッションの失敗は他の GC を止めない。
      物理削除は asyncio.to_thread でイベントループをブロックしない (§17)。
    """
    from datetime import timedelta as _td

    from database import AsyncSessionLocal

    now = _utcnow()
    interrupt_after = _td(minutes=max(1, int(settings.IMPORT_INTERRUPT_MINUTES)))
    expire_after = _td(days=max(1, int(settings.IMPORT_COMPLETED_RETENTION_DAYS)))

    n_interrupted = 0
    n_expired = 0
    n_deleted = 0
    n_cleaned = 0
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(ImportSession).where(ImportSession.deleted_at.is_(None)))
        sessions = list(result.scalars().all())
        for session in sessions:
            try:
                if session.status in _UPLOAD_PHASE_STATUSES:
                    heartbeat = _as_utc(session.last_heartbeat) or _as_utc(session.updated_at)
                    if heartbeat is not None and now - heartbeat > interrupt_after:
                        await transition(db, session, "interrupted")
                        _progress_samples.pop(session.id, None)
                        n_interrupted += 1
                elif session.status == "interrupted":
                    base = _as_utc(session.updated_at) or _as_utc(session.last_heartbeat)
                    if base is not None and now - base > expire_after:
                        await transition(db, session, "expired")
                        await release_port_reservation(db, session)
                        staging = staging_dir_for(session.id)
                        if staging.exists():
                            await asyncio.to_thread(_remove_staging_tree, staging)
                        _progress_samples.pop(session.id, None)
                        n_expired += 1
                elif session.status == "completed":
                    completed_at = _as_utc(session.completed_at)
                    if completed_at is not None and now - completed_at > expire_after:
                        # 完了データは保持期間後に論理削除 (監査保持)
                        session.deleted_at = now
                        _progress_samples.pop(session.id, None)
                        n_deleted += 1
                elif session.status in ("failed", "cancelled"):
                    staging = staging_dir_for(session.id)
                    if staging.exists():
                        await asyncio.to_thread(_remove_staging_tree, staging)
                        n_cleaned += 1
            except Exception:  # noqa: BLE001
                # 1 セッションの GC 失敗で他の GC を止めない (記録して継続)。
                logger.error("セッション GC に失敗しました (id=%s)", session.id, exc_info=True)
        await db.commit()
    if n_interrupted or n_expired or n_deleted or n_cleaned:
        logger.info(
            "インポート GC を実行しました (interrupted=%d, expired=%d, 論理削除=%d, 残骸整理=%d)",
            n_interrupted,
            n_expired,
            n_deleted,
            n_cleaned,
        )


async def gc_loop() -> None:
    """GC のバックグラウンドループ (REQ-023)。main.py の lifespan から起動する。

    ``IMPORT_GC_INTERVAL_SECONDS`` (既定 60 秒) 周期で ``gc_import_sessions()``
    を呼ぶ。例外はループ内で捕捉して継続し (既存 retention_cleanup_loop 等と
    同じパターン)、asyncio.CancelledError は再送出して graceful shutdown に
    従う (§11)。
    """
    interval = max(1, int(settings.IMPORT_GC_INTERVAL_SECONDS))
    while True:
        try:
            await gc_import_sessions()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            # GC ループ全体の失敗でバックエンドを止めない (記録して継続)。
            logger.error("インポート GC ループで例外が発生しました", exc_info=True)
        await asyncio.sleep(interval)
