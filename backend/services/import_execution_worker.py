# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Import commit background worker extracting staging data, flattening structure, and registering servers.
JA: ステージングデータの展開、ディレクトリ平坦化、およびサーバー登録を行うインポート確定バックグラウンドワーカー。
"""

from __future__ import annotations

import asyncio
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
from services.import_state_store import PAYLOAD_DIR_NAME, ImportStateStore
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
        staging = svc.staging_dir_for(session.id)
        if session.import_type == "archive":
            work_root = staging / "payload"
        elif session.import_type == "folder":
            # EN: A finalization started by v0.0.12 or earlier has its files directly in the staging folder.
            # JA: v0.0.12 以前が開始した確定処理では、ファイルが作業フォルダの直下にある。
            payload = staging / PAYLOAD_DIR_NAME
            work_root = payload if payload.is_dir() else staging
        else:
            work_root = Path(str(config.get("source_path") or ""))
        dest = Path(settings.SERVERS_DIR).resolve() / session.target_server_name if move else work_root

        async def _fail(code: str, i18n_key: str, params: dict[str, Any]) -> None:
            """
            EN: Record import failure state, logging stable error code, auditing event, and releasing ports.
            JA: 安定エラーコードを記録し、監査ログ出力およびポート解放を行ってインポート失敗状態を記録する。
            """
            # EN: Cancelling removes the files, which makes the running step fail. Keep the cancelled state.
            # JA: キャンセルするとファイルが消え、実行中の処理は失敗する。その場合はキャンセルの状態を保つ。
            current = await db.scalar(select(ImportSession.status).where(ImportSession.id == session_id))
            if current in ("cancelling", "cancelled"):
                raise _ImportExecutionAborted()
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
            TaskManager.error(bg.id, detail=f"i18n:{i18n_key}")
            if move:
                try:
                    await asyncio.to_thread(_remove_tree, staging)
                except OSError:
                    logger.warning("ステージングの回収に失敗しました: %s", staging, exc_info=True)
            raise _ImportExecutionFailure(code)

        async def _ask_user(code: str, i18n_key: str, params: dict[str, Any]) -> None:
            """
            EN: Return to the state before finalization and keep the received files, so that nothing is sent again.
            JA: 受信したファイルを残したまま確定前の状態に戻し、送り直しを不要にする。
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
            await db.commit()
            TaskManager.error(bg.id, detail=f"i18n:{i18n_key}")
            raise _ImportNeedsChoice(code)

        async def _set_phase(new_status: str, phase_label: str) -> None:
            """
            EN: Transition import stage, persisting progress to database and checking for cancellation.
            JA: インポートステージを遷移し、タスクマネージャーへ進捗を永続化してキャンセル要求を検知する。
            """
            await db.refresh(session)
            if session.status in ("cancelling", "cancelled"):
                raise _ImportExecutionAborted()
            if session.status != new_status:
                await svc.transition(db, session, new_status)
            progress = (_PHASE_PROGRESS_LOCAL if is_local else _PHASE_PROGRESS_ARCHIVE).get(phase_label, 0)
            if itask is not None:
                itask.phase = phase_label
                itask.progress_percent = progress
            session.last_heartbeat = svc._utcnow()
            await db.commit()
            TaskManager.update(bg.id, progress, detail=f"i18n:tasks.import_phase_{phase_label}")

        try:
            # ── ① 展開 (archive のみ) / スキャン (local) ──
            if session.import_type == "archive" and config.get("extracted"):
                await _set_phase("extracting", "extracting")
            elif session.import_type == "archive":
                await _set_phase("extracting", "extracting")
                archive_file = staging / "archive.bin"
                source_name = str(config.get("source_name") or "archive.bin")
                try:
                    fmt = archives.detect_archive_format(archive_file, source_name)
                except ValueError:
                    await _fail(
                        "IMPORT_ARCHIVE_UNSUPPORTED", "api.import.archive_unsupported", {"file_name": source_name}
                    )
                    return
                try:
                    report = await archives.extract_archive(
                        archive_file,
                        work_root,
                        fmt=fmt,
                        limits=archives.default_limits(),
                    )
                except archives.ExtractTooLarge as exc:
                    await _fail("IMPORT_TOO_LARGE", "api.import.too_large", {"reason": exc.reason, "limit": exc.limit})
                    return
                except archives.ArchiveInvalid as exc:
                    await _fail("IMPORT_ARCHIVE_INVALID", "api.import.archive_invalid", {"reason": str(exc)})
                    return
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
            elif is_local:
                await _set_phase("processing", "scanning")

            # ── ② 平坦化 (upload 系のみ) ──
            if move:
                if session.import_type != "archive":
                    await _set_phase("extracting", "extracting")
                flatten_applied = await asyncio.to_thread(flatten.maybe_flatten, work_root)
                config["flatten_applied"] = bool(flatten_applied)
                # 平坦化 (一段除去) 後は work_root の内容が root 直下へ移動済みのため、
                # 参照先は work_root のまま (内容が移動したのはパスではなくエントリ)。
                # ただし一部環境で work_root 自体が削除される場合に備え、存在しない
                # 場合は parent (root) を使う。
                if not work_root.exists() and work_root.parent.exists():
                    work_root = work_root.parent

            # ── Minecraft server detection ──
            if not is_local:
                await _set_phase("processing", "processing")
            elif session.status != "processing":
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
                    await _ask_user("IMPORT_JAR_AMBIGUOUS", "api.import.jar_ambiguous", params)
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
                params = {"name": session.target_server_name}
                if move:
                    await _ask_user("IMPORT_NAME_IN_USE", "api.import.name_in_use", params)
                await _fail("IMPORT_NAME_IN_USE", "api.import.name_in_use", params)
                return

            # ── Atomic placement into server directory ──
            if move:
                await asyncio.to_thread(dest.parent.mkdir, parents=True, exist_ok=True)
                try:
                    await asyncio.to_thread(os.replace, work_root, dest)
                except OSError:
                    # ファイルシステム跨ぎ等: コピー + 元削除へフォールバック
                    await asyncio.to_thread(shutil.copytree, work_root, dest)
                    await asyncio.to_thread(_remove_tree, work_root)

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
        except Exception:  # noqa: BLE001
            logger.error("Import Worker が想定外の例外で失敗しました (session=%s)", session_id, exc_info=True)
            try:
                await _fail("IMPORT_INTERNAL", "api.import.internal_error", {})
            except _ImportExecutionFailure:
                pass
            except Exception:  # noqa: BLE001
                logger.error("failed への遷移自体に失敗しました (session=%s)", session_id, exc_info=True)
            return
