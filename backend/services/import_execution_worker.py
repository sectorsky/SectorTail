# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Import commit background worker extracting staging data, flattening structure, and registering servers.
JA: ステージングデータの展開、ディレクトリ平坦化、およびサーバー登録を行うインポート確定バックグラウンドワーカー。
"""

from __future__ import annotations

import asyncio
import errno
import json
import logging
import os
import platform
import re
import shutil
import stat
import sys
from pathlib import Path
from typing import Any, Optional

from core.config import settings
from core.platform_utils import is_windows
from models import ImportSession, ImportTask, MinecraftServer, User
from sqlalchemy import select

from services import import_session_service as svc
from services import server_properties
from services.backup_state import get_lock
from services.import_engine import archives, flatten, minecraft_detect, os_fixups
from services.import_state_store import ARCHIVE_FILE_NAME, PAYLOAD_DIR_NAME, ImportStateStore
from services.java_manager import get_required_java
from services.minecraft_control import NON_EULA_TYPES
from services.notification_service import NotificationService
from services.server_order_service import next_server_sort_order
from services.task_manager import TaskManager

logger = logging.getLogger(__name__)

# EN: Stage progress allocations for archive/folder and local import flows.
# JA: 各処理ステージの親タスク進捗配分 (archive: extract 60-80 / process 80-92 / register 92-100、local: scan 0-10 / process 10-60 / register 60-100)。
_PHASE_PROGRESS_ARCHIVE = {"extracting": 70, "processing": 86, "registering": 96}
_PHASE_PROGRESS_LOCAL = {"scanning": 5, "processing": 35, "registering": 80}


_STAGES = ("extracting", "processing", "registering")

# EN: Failures that trying again with the same files cannot fix.
# JA: 同じファイルでもう一度試しても解決しない失敗。
_FINAL_FAILURES = frozenset({"IMPORT_ARCHIVE_UNSUPPORTED", "IMPORT_ARCHIVE_INVALID"})

_LIMIT_SETTINGS = {
    "max_entries": "IMPORT_MAX_ENTRIES",
    "max_extract_bytes": "IMPORT_MAX_EXTRACT_BYTES",
    "max_ratio": "IMPORT_MAX_COMPRESSION_RATIO",
}


class _ImportExecutionFailure(Exception):
    """
    EN: Internal exception indicating a handled commit failure already recorded to database and audit logs.
    JA: データベースおよび監査ログに記録済みのインポート確定処理失敗を示す内部例外。
    """


class _ImportNeedsChoice(Exception):
    """
    EN: Internal exception raised when the user has to choose something before the import can continue.
    JA: 取り込みを続ける前に利用者の選択が必要な場合に送出する内部例外。
    """


class _ImportExecutionAborted(Exception):
    """
    EN: Internal exception raised when an active import task is cancelled.
    JA: キャンセル等による中断を示す内部例外。
    """


# ──────────────────────────────────────────────
# EN: Notification Center dispatch helpers for import completion and failure events.
# JA: インポート完了・失敗時の通知センター配信ヘルパー。
# ──────────────────────────────────────────────


async def _notify_import_completed(db, session: ImportSession, server: MinecraftServer, config: dict[str, Any]) -> None:
    """
    EN: Send an import completion notification with resolved server name and port to NotificationService.
    JA: サーバー名と確定ポートを含むインポート完了通知を NotificationService 経由で送信する。
    """
    from core.i18n_helper import _i18n_param

    detail = {
        "server_name": server.name,
        "port": server.port,
        "warnings_count": len(config.get("warnings") or []),
        "sanitized": list(config.get("sanitized") or []),
        "eula_changed": bool(config.get("eula_accepted")),
        "session_id": session.id,
    }
    await NotificationService.create(
        db,
        type="import",
        title=(f"i18n:notif.import_completed?name={_i18n_param(server.name)}&port={server.port}"),
        message="",
        detail=json.dumps(detail, ensure_ascii=False),
        server_id=server.id,
        user_id=session.user_id,
        status="success",
        progress=100,
    )


async def _notify_import_failed(db, session: ImportSession, code: str, i18n_key: str, params: dict[str, Any]) -> None:
    """
    EN: Send an import failure notification with stable error code and i18n key to NotificationService.
    JA: 安定エラーコードおよび i18n キーを格納したインポート失敗通知を通知センターへ送信する。
    """
    from core.i18n_helper import _i18n_param

    detail = {
        "error_code": code,
        "i18n_key": i18n_key,
        "params": params or {},
        "session_id": session.id,
    }
    await NotificationService.create(
        db,
        type="import",
        title=(f"i18n:notif.import_failed?name={_i18n_param(session.target_server_name)}&code={_i18n_param(code)}"),
        message="",
        detail=json.dumps(detail, ensure_ascii=False),
        server_id=session.server_id,
        user_id=session.user_id,
        status="failed",
        progress=100,
    )


async def _notify_import_waiting(db, session: ImportSession, code: str, i18n_key: str, params: dict[str, Any]) -> None:
    """
    EN: Tell the owner that the import stopped and can go on, because the import screen may be closed by now.
    JA: 取り込みの画面を閉じていても気付けるよう、止まっていて続きができることを所有者に知らせる。
    """
    from core.i18n_helper import _i18n_param

    detail = {"error_code": code, "i18n_key": i18n_key, "params": params, "session_id": session.id}
    await NotificationService.create(
        db,
        type="import",
        title=f"i18n:notif.import_waiting?name={_i18n_param(session.target_server_name)}",
        message=_message(i18n_key, params),
        detail=json.dumps(detail, ensure_ascii=False),
        user_id=session.user_id,
        status="warning",
        progress=100,
    )


def _message(i18n_key: str, params: dict[str, Any]) -> str:
    """
    EN: Return the translatable form of a message with the parameters that fit into one line.
    JA: 翻訳できる形のメッセージを、1 行に収まるパラメータとともに返す。
    """
    from core.i18n_helper import _i18n_param

    query = "&".join(f"{key}={_i18n_param(value)}" for key, value in params.items() if isinstance(value, (str, int)))
    return f"i18n:{i18n_key}?{query}" if query else f"i18n:{i18n_key}"


def _load_config(session: ImportSession) -> dict[str, Any]:
    try:
        value = json.loads(session.config_json or "{}")
    except (ValueError, TypeError):
        value = {}
    return value if isinstance(value, dict) else {}


def _save_config(session: ImportSession, config: dict[str, Any]) -> None:
    session.config_json = json.dumps(config, ensure_ascii=False)


def _force_remove_readonly(func, path, _exc) -> None:
    """
    EN: Clear read-only file attributes on Windows to enable clean directory removal upon error recovery.
    JA: エラー復旧時にディレクトリを確実に削除できるよう、Windows の読み取り専用属性を解除する。
    """
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        logger.warning("作業ディレクトリの削除に失敗しました: %s", path, exc_info=True)


def _remove_tree(path: Path) -> None:
    """
    EN: Remove temporary staging or partially created server directory trees safely during cleanup.
    JA: クリーンアップ時、作りかけのサーバーディレクトリまたは一時ツリーを安全に削除する。
    """
    if not path.exists():
        return
    if platform.system().lower() == "windows":
        # EN: shutil.rmtree introduced onexc in Python 3.12 while Python 3.11 requires onerror.
        # JA: shutil.rmtree の onexc 引数は Python 3.12 以降専用のため、3.11 では onerror を使用する。
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=_force_remove_readonly)
        else:
            shutil.rmtree(path, onerror=_force_remove_readonly)
    else:
        shutil.rmtree(path)


def _take_back(placed: Path, work_root: Path) -> None:
    """
    EN: Undo the placement of an import that was not registered. The files may have been placed or not, depending on
        when it stopped; an empty working folder means that they were.
    JA: 登録されなかった取り込みの配置を元に戻す。止まった時点によって、ファイルは配置済みの場合とそうでない場合が
        ある。作業フォルダが空なら配置済みと分かる。
    """
    if not placed.is_dir() or (work_root.is_dir() and any(work_root.iterdir())):
        return
    if work_root.is_dir():
        work_root.rmdir()
    os.replace(placed, work_root)


def _place(source: Path, dest: Path) -> None:
    """
    EN: Move the server to its final folder. Received files are normally on the same volume, where this is one rename.
    JA: サーバーを最終的なフォルダへ移す。受信したファイルは通常同じボリュームにあり、名前の変更 1 回で済む。
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(source, dest)
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            raise
        try:
            shutil.copytree(source, dest)
        except OSError:
            _remove_tree(dest)
            raise
        _remove_tree(source)


def _eula_file_accepted(eula_path: Path) -> bool:
    """
    EN: Check whether existing eula.txt contains eula=true agreement flag.
    JA: 既存の eula.txt に eula=true の同意フラグが含まれているか判定する。
    """
    if not eula_path.is_file():
        return False
    try:
        return "eula=true" in eula_path.read_bytes().decode("utf-8", errors="replace").lower()
    except (PermissionError, OSError):
        return False


def _write_eula_true(eula_path: Path) -> None:
    """
    EN: Write eula=true to eula.txt preserving existing line comments and formatting.
    JA: 既存のコメント行や構造を保持しながら eula.txt に eula=true を書き込む。
    """
    lines: list[str] = []
    if eula_path.is_file():
        try:
            lines = eula_path.read_bytes().decode("utf-8", errors="replace").splitlines()
        except (PermissionError, OSError):
            lines = []
    out: list[str] = []
    written = False
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and stripped.partition("=")[0].strip() == "eula":
            out.append("eula=true")
            written = True
        else:
            out.append(line)
    if not written:
        out.append("eula=true")
    eula_path.write_text("\n".join(out) + "\n", encoding="utf-8")


async def run_import_execution(task_id: str, session_id: str) -> None:
    """
    EN: Execute server import finalization workflow (archive extraction, detection, DB registration).
    JA: サーバーインポート確定ワークフロー（アーカイブ展開、検出、DB 登録）を実行する。
    """
    # テストでのセッションファクトリ差し替えと循環 import 回避のため遅延 import。
    from database import AsyncSessionLocal

    bg = TaskManager.create(label="i18n:tasks.import_label", task_type="import")
    async with AsyncSessionLocal() as db:
        session = await db.get(ImportSession, session_id)
        if session is None:
            logger.error("Import Worker: セッションが見つかりません (id=%s)", session_id)
            TaskManager.error(bg.id, detail="i18n:api.import.not_found")
            return
        itask = await db.get(ImportTask, task_id)
        owner = await db.get(User, session.user_id) or User(id=session.user_id)

        config = _load_config(session)
        is_local = session.import_type in ("directory", "orphan")
        move = not is_local
        servers_root = Path(settings.SERVERS_DIR).resolve()
        staging = svc.staging_dir_for(session.id)
        if session.import_type == "archive":
            work_root = staging / PAYLOAD_DIR_NAME
        elif session.import_type == "folder":
            # EN: A finalization started by v0.0.12 or earlier has its files directly in the staging folder.
            # JA: v0.0.12 以前が開始した確定処理では、ファイルが作業フォルダの直下にある。
            payload = staging / PAYLOAD_DIR_NAME
            work_root = payload if payload.is_dir() else staging
        else:
            work_root = Path(str(config.get("source_path") or ""))
        dest = servers_root / session.target_server_name if move else work_root

        async def _fail(code: str, i18n_key: str, params: dict[str, Any]) -> None:
            """
            EN: End the import with an error. Received files are kept unless trying again cannot succeed.
            JA: 取り込みをエラーで終える。もう一度試しても成功しない場合を除き、受信したファイルは残す。
            """
            # EN: Cancelling removes the files, which makes the running step fail. Keep the cancelled state.
            # JA: キャンセルするとファイルが消え、実行中の処理は失敗する。その場合はキャンセルの状態を保つ。
            current = await db.scalar(select(ImportSession.status).where(ImportSession.id == session_id))
            if current in ("cancelling", "cancelled"):
                raise _ImportExecutionAborted()
            if move and code not in _FINAL_FAILURES:
                await _wait_for_user(code, i18n_key, params)
            session.error_code = code
            session.error_detail = i18n_key
            if itask is not None:
                itask.status = "error"
                itask.error_code = code
                itask.completed_at = svc._utcnow()
            if session.status not in ("completed", "failed", "cancelled", "expired"):
                await svc.transition(db, session, "failed")
            await svc.audit_import(db, owner, "import.fail", session, f"code={code}")
            await svc.release_port_reservation(db, session)
            await db.commit()
            # EN: Notify failure to notification center cleanly without disrupting core failure rollback.
            # JA: 通知配送失敗によってインポート失敗状態確定処理が中断されないよう例外を捕捉・記録して続行する。
            try:
                await _notify_import_failed(db, session, code, i18n_key, params)
            except Exception:  # noqa: BLE001
                logger.warning("失敗通知の送信に失敗しました (session=%s)", session_id, exc_info=True)
            TaskManager.error(bg.id, detail=_message(i18n_key, params))
            if move:
                try:
                    await asyncio.to_thread(_remove_tree, staging)
                except OSError:
                    logger.warning("ステージングの回収に失敗しました: %s", staging, exc_info=True)
            raise _ImportExecutionFailure(code)

        async def _wait_for_user(code: str, i18n_key: str, params: dict[str, Any]) -> None:
            """
            EN: Return to the state before finalization and keep the received files, so that nothing is sent again
                after the user has chosen something or removed the cause.
            JA: 受信したファイルを残したまま確定前の状態に戻す。利用者が選び直すか原因を取り除いた後に、送り直しを
                不要にするため。
            """
            config["attention"] = {"code": code, "i18n_key": i18n_key, "params": params}
            config["phase4_dispatched"] = False
            _save_config(session, config)
            session.commit_requested = False
            await svc.transition(db, session, "commit_pending")
            if itask is not None:
                itask.status = "error"
                itask.error_code = code
                itask.completed_at = svc._utcnow()
            session.last_heartbeat = svc._utcnow()
            await svc.audit_import(db, owner, "import.wait", session, f"code={code}")
            await db.commit()
            try:
                await _notify_import_waiting(db, session, code, i18n_key, params)
            except Exception:  # noqa: BLE001
                logger.warning("Import: could not notify about the waiting session %s", session_id, exc_info=True)
            TaskManager.error(bg.id, detail=_message(i18n_key, params))
            raise _ImportNeedsChoice(code)

        async def _set_phase(new_status: str, phase_label: str) -> None:
            """
            EN: Transition import stage, persisting progress to database and checking for cancellation.
            JA: インポートステージを遷移し、タスクマネージャーへ進捗を永続化してキャンセル要求を検知する。
            """
            await db.refresh(session)
            if session.status in ("cancelling", "cancelled"):
                raise _ImportExecutionAborted()
            # EN: A finalization resumed after a restart repeats earlier steps while its status is already further on.
            # JA: 再起動後に再開した確定処理は、状態が先へ進んでいても、それより前の段階からやり直す。
            if session.status not in _STAGES or _STAGES.index(session.status) < _STAGES.index(new_status):
                await svc.transition(db, session, new_status)
            progress = (_PHASE_PROGRESS_LOCAL if is_local else _PHASE_PROGRESS_ARCHIVE).get(phase_label, 0)
            if itask is not None:
                itask.phase = phase_label
                itask.progress_percent = progress
            session.last_heartbeat = svc._utcnow()
            await db.commit()
            TaskManager.update(bg.id, progress, detail=f"i18n:tasks.import_phase_{phase_label}")

        try:
            if move and config.get("placing"):
                await asyncio.to_thread(_take_back, servers_root / str(config.pop("placing")), work_root)

            # ── ① 展開 (archive のみ) / スキャン (local) ──
            if is_local:
                await _set_phase("processing", "scanning")
            else:
                await _set_phase("extracting", "extracting")
            if session.import_type == "archive" and not config.get("extracted"):
                archive_file = staging / ARCHIVE_FILE_NAME
                source_name = str(config.get("source_name") or ARCHIVE_FILE_NAME)
                try:
                    fmt = archives.detect_archive_format(archive_file, source_name)
                except ValueError:
                    await _fail(
                        "IMPORT_ARCHIVE_UNSUPPORTED", "api.import.archive_unsupported", {"file_name": source_name}
                    )
                    return
                # EN: Start from an empty folder, because an earlier attempt may have stopped halfway.
                # JA: 以前の試行が途中で止まっている場合があるため、空のフォルダから始める。
                await asyncio.to_thread(_remove_tree, work_root)
                limits = archives.default_limits()
                room = max(0, await asyncio.to_thread(svc._free_disk_bytes) - svc._STORAGE_SAFETY_MARGIN_BYTES)
                try:
                    report = await archives.extract_archive(
                        archive_file,
                        work_root,
                        fmt=fmt,
                        limits=limits._replace(max_extract_bytes=min(limits.max_extract_bytes, room)),
                    )
                except archives.ExtractTooLarge as exc:
                    await asyncio.to_thread(_remove_tree, work_root)
                    if exc.reason == "max_extract_bytes" and exc.limit < limits.max_extract_bytes:
                        raise OSError(errno.ENOSPC, "not enough space to extract") from exc
                    params = {"setting": _LIMIT_SETTINGS.get(exc.reason, exc.reason), "limit": exc.limit}
                    await _fail("IMPORT_TOO_LARGE", "api.import.extract_limit", params)
                    return
                except archives.ArchiveInvalid as exc:
                    await _fail("IMPORT_ARCHIVE_INVALID", "api.import.archive_invalid", {"reason": str(exc)})
                    return
                except OSError:
                    await asyncio.to_thread(_remove_tree, work_root)
                    raise
                for warning in report.warnings:
                    await svc.append_warning(
                        db,
                        session,
                        str(warning.get("code") or "unsafe_entry"),
                        str(warning.get("path") or ""),
                        str(warning.get("detail") or ""),
                    )
                # append_warning が session.config_json を更新するため、ローカルの
                # config を再読込して同期する (古い辞書の上書きで警告を消さない)。
                config = _load_config(session)
                config["skipped_entries_count"] = len(report.skipped)
                config["extracted"] = True
                config["stored_bytes"] = report.extracted_bytes
                _save_config(session, config)
                await db.commit()
                # EN: The extracted files replace the archive from here on, so do not keep both on the disk.
                # JA: 以後は展開したファイルだけを使うため、圧縮ファイルとの両方をディスクに残さない。
                await asyncio.to_thread(archive_file.unlink, missing_ok=True)

            # ── ② サーバー本体のフォルダを特定 (upload 系のみ) ──
            if move:
                received_root, work_root = work_root, await asyncio.to_thread(flatten.server_root, work_root)
                config["flatten_applied"] = work_root != received_root

            # ── Minecraft server detection ──
            await _set_phase("processing", "processing")
            detected = await asyncio.to_thread(minecraft_detect.detect_server, work_root)
            config["detected"] = {
                "server_type": detected.server_type,
                "mc_version": detected.mc_version,
                "ambiguous": detected.ambiguous,
            }
            cfg_type = str(config.get("server_type") or "").lower()
            if detected.server_type == "bedrock":
                server_type = "bedrock"
            elif cfg_type and cfg_type != "vanilla":
                server_type = cfg_type
            else:
                server_type = detected.server_type
            if server_type not in minecraft_detect.ALLOWED_SERVER_TYPES:
                await _fail(
                    "IMPORT_VALIDATION",
                    "api.import.invalid_request",
                    {"reason": "invalid_server_type", "server_type": server_type},
                )
                return
            if detected.ambiguous and not config.get("jar_file"):
                params = {"reason": "ambiguous_server", "candidates": detected.candidates}
                if move:
                    await _fail("IMPORT_JAR_AMBIGUOUS", "api.import.jar_ambiguous", params)
                await _fail("IMPORT_VALIDATION", "api.import.invalid_request", params)
                return
            jar_file = str(
                config.get("jar_file") or detected.jar_file or ("" if server_type == "bedrock" else "server.jar")
            )
            mc_version = str(config.get("mc_version") or detected.mc_version or "")
            cfg_java = str(config.get("java_version") or "").strip()
            if server_type == "bedrock":
                resolved_java_ver: Optional[str] = None
            elif cfg_java and re.match(r"^[A-Za-z0-9._-]{1,32}$", cfg_java):
                resolved_java_ver = cfg_java
            else:
                resolved_java_ver = str(get_required_java(mc_version, server_type=server_type))

            # ── OS filename/runtime fixups ──
            fixups = await asyncio.to_thread(os_fixups.apply_os_fixups, work_root, server_type=server_type)
            renamed = list(fixups.get("renamed") or [])
            store = ImportStateStore(staging)
            if session.import_type == "folder" and store.exists():
                renamed = await asyncio.to_thread(store.renamed) + renamed
            earlier = [item for item in config.get("sanitized") or [] if item not in renamed]
            renamed = earlier + renamed
            config["sanitized"] = renamed
            if renamed:
                await svc.audit_import(db, owner, "import.sanitize", session, f"renamed={len(renamed)}")
                await db.flush()

            # ── Update existing keys in server.properties ──
            if session.assigned_port is None:
                port, secondary = await svc.reserve_port(db, server_type, None)
                session.assigned_port = port
                session.port_secondary = secondary
                await db.flush()
            # 予約ポートを確定値として取得 (以降の DB 登録・完了判定でも使用するため
            # ここで確定させる。None のまま後続へ進まない)。
            final_port = int(session.assigned_port)
            await asyncio.to_thread(
                server_properties.apply_import_properties,
                str(work_root),
                server_type=server_type,
                port=final_port,
                port_secondary=session.port_secondary,
            )
            _save_config(session, config)

            # ── ⑥ EULA ──
            # EN: Proxy and companion server types listed in NON_EULA_TYPES do not require EULA acceptance.
            # JA: NON_EULA_TYPES に定義されたプロキシ・補助サーバーは EULA 不要のため常時 accepted=True とする。
            eula_path = work_root / "eula.txt"
            consent = bool(config.get("eula_accepted"))
            existing_eula = await asyncio.to_thread(_eula_file_accepted, eula_path)
            if consent:
                await asyncio.to_thread(_write_eula_true, eula_path)
                await svc.audit_import(db, owner, "import.eula_change", session, "eula=true")
            if (server_type or "").lower() in NON_EULA_TYPES:
                eula_accepted = True
            else:
                eula_accepted = consent or existing_eula

            # ── Re-check name conflict (DB and filesystem) ──
            await _set_phase("registering", "registering")
            result = await db.execute(
                select(MinecraftServer.id).where(MinecraftServer.name == session.target_server_name).limit(1)
            )
            if result.first() is not None or (move and dest.exists()):
                await _fail("IMPORT_NAME_IN_USE", "api.import.name_in_use", {"name": session.target_server_name})
                return

            # ── Atomic placement into server directory ──
            if move:
                # EN: Remember the destination first. A restart before the server is registered leaves the files there.
                # JA: 先に配置先を記録する。サーバーを登録する前に再起動すると、ファイルが配置先に残るため。
                config["placing"] = dest.name
                _save_config(session, config)
                await db.commit()
                await asyncio.to_thread(_place, work_root, dest)
                config.pop("placing")

            # ── Database registration ──
            _save_config(session, config)
            if is_windows():
                default_launch = "bedrock_server.exe"
            else:
                default_launch = "bedrock_server"
            is_bedrock = server_type == "bedrock"
            max_memory = str(config.get("max_memory") or ("" if is_bedrock else "2G"))
            min_memory = str(config.get("min_memory") or ("" if is_bedrock else "1G"))
            server = MinecraftServer(
                name=session.target_server_name,
                display_name=session.display_name or session.target_server_name,
                server_type=server_type,
                mc_version=mc_version,
                java_version=resolved_java_ver,
                port=int(session.assigned_port),
                port_secondary=session.port_secondary,
                max_memory=max_memory,
                min_memory=min_memory,
                jvm_args="",
                jar_file=("" if is_bedrock else jar_file),
                launch_file=(default_launch if is_bedrock else jar_file),
                motd=(
                    server_properties.normalize_bedrock_server_name("A Minecraft Server powered by SectorTail")
                    if is_bedrock
                    else server_properties.encode_java_motd_for_properties(
                        "A Minecraft Server powered by SectorTail", mc_version
                    )
                ),
                auto_restart=False,
                directory=str(dest.resolve()),
                status="stopped",
                eula_accepted=eula_accepted,
                rcon_enabled=False,
                sort_order=await next_server_sort_order(db),
            )
            db.add(server)
            await db.flush()  # server.id を確定させる
            session.server_id = server.id
            await svc.audit_import(db, owner, "import.complete", session, f"server_id={server.id} port={server.port}")

            # ── ⑩ 完了 + ポート予約引き継ぎ (解放) + 永続化 ──
            await svc.transition(db, session, "completed")
            await svc.release_port_reservation(db, session)
            if itask is not None:
                itask.status = "done"
                itask.progress_percent = 100
                itask.completed_at = svc._utcnow()
            await db.commit()

            # upload 系のステージング残骸 (archive.bin 等) を回収する
            if move:
                try:
                    await asyncio.to_thread(_remove_tree, staging)
                except OSError:
                    logger.warning("ステージングの回収に失敗しました: %s", staging, exc_info=True)

            # EN: Acquire the per-server lock after registration to coordinate with concurrent backups.
            # JA: 登録後サーバーに対して既存の共通排他ロックを取得し、対象サーバーのバックアップとの競合を防止する。
            async with get_lock(server.id):
                pass

            # EN: Deliver completion notification without reverting already persisted server registration on transient errors.
            # JA: 通知配送の一時的な失敗で登録済みサーバー確定処理を巻き戻さないよう例外を捕捉して記録する。
            try:
                await _notify_import_completed(db, session, server, config)
            except Exception:  # noqa: BLE001
                logger.warning("完了通知の送信に失敗しました (session=%s)", session_id, exc_info=True)

            TaskManager.done(bg.id)
        except (_ImportExecutionFailure, _ImportNeedsChoice):
            return
        except _ImportExecutionAborted:
            logger.info("Import Worker はキャンセルされました (session=%s)", session_id)
            try:
                if itask is not None:
                    itask.status = "cancelled"
                    itask.completed_at = svc._utcnow()
                    await db.commit()
            except Exception:  # noqa: BLE001
                logger.warning("キャンセル状態の永続化に失敗しました", exc_info=True)
            TaskManager.error(bg.id, detail="cancelled")
            if move:
                try:
                    await asyncio.to_thread(_remove_tree, staging)
                except OSError:
                    logger.warning("ステージングの回収に失敗しました: %s", staging, exc_info=True)
            return
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("Import Worker が想定外の例外で失敗しました (session=%s)", session_id, exc_info=True)
            try:
                await db.rollback()
                # EN: The rollback expires every loaded row, and reading an expired one outside a query is an error.
                # JA: ロールバックすると読み込み済みの行はすべて失効し、そのまま参照するとエラーになる。
                for row in (session, itask, owner):
                    if row is not None and row in db:
                        await db.refresh(row)
                config = _load_config(session)
                if session.status == "completed":
                    TaskManager.done(bg.id)
                    return
                if move and config.get("placing"):
                    await asyncio.to_thread(_take_back, servers_root / str(config.pop("placing")), work_root)
                if isinstance(exc, OSError) and exc.errno in (errno.ENOSPC, errno.EDQUOT):
                    await _fail("IMPORT_STORAGE_EXHAUSTED", "api.import.storage_exhausted", {})
                await _fail("IMPORT_INTERNAL", "api.import.internal_error", {})
            except (_ImportExecutionFailure, _ImportNeedsChoice):
                pass
            except _ImportExecutionAborted:
                TaskManager.error(bg.id, detail="cancelled")
            except Exception:  # noqa: BLE001
                logger.error("failed への遷移自体に失敗しました (session=%s)", session_id, exc_info=True)
            return
