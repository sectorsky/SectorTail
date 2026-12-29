# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft server lifecycle operations controller handling start, stop, restart, and force-kill.
JA: 起動、停止、再起動、および強制停止を統括する Minecraft サーバーライフサイクル操作コントローラー。
"""

from __future__ import annotations

import functools
import os
from dataclasses import dataclass, field

# EN: Used for recording server last started timestamp (last_started_at).
# JA: サーバー最終起動日時 (last_started_at) の記録に使用する。
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Optional

from core.logging import get_logger
from models import MinecraftServer
from sqlalchemy import select

from services import crash_guard_service, lifecycle_guard
from services.java_manager import resolve_java_for_server
from services.launch_command import _bedrock_default_exe, launch_file_exists
from services.minecraft import (
    BedrockProcess,
    FabricProcess,
    ForgeProcess,
    MinecraftManager,
    MinecraftProcess,
    NeoForgeProcess,
)
from services.server_properties import NON_LISTENING_TYPES
from services.server_properties import sync_server_properties as _sync_props_impl

logger = get_logger(__name__)

# EN: Mapping of Java server types that require specialized launcher classes.
# JA: 専用ランチャークラスを要求する Java サーバー種別とプロセスクラスの対応表。
_PROCESS_CLS_BY_TYPE: dict[str, type[MinecraftProcess]] = {
    "forge": ForgeProcess,
    "neoforge": NeoForgeProcess,
    "fabric": FabricProcess,
}


# ---------------------------------------------------------------------------
# 結果型
# ---------------------------------------------------------------------------
@dataclass
class ServerControlResult:
    ok: bool
    skipped: bool = False
    message: str = ""
    detail: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# 内部ユーティリティ (router 側の同名ヘルパーと整合)
# ---------------------------------------------------------------------------
# EN: Proxy and companion server types that do not require Minecraft EULA agreement.
# JA: Minecraft EULA 同意を必要としないプロキシおよびネットワーク補助サーバー種別。
_NON_EULA_TYPES: tuple[str, ...] = (
    "velocity",
    "bungeecord",
    "waterdogpe",
    "geyser_standalone",
    "bedrock_connect",
    "mc_xbox_broadcast",
    "viaproxy",
)
NON_EULA_TYPES: tuple[str, ...] = _NON_EULA_TYPES

# EN: Companion server types that operate as outbound clients without binding a listening port.
# JA: 受信待受ポートをバインドせずアウトバウンドクライアントとして動作する補助サーバー種別。
_NON_LISTENING_TYPES: tuple[str, ...] = NON_LISTENING_TYPES


async def find_active_port_conflict(
    db: Any,
    server: MinecraftServer,
) -> Optional[MinecraftServer]:
    """
    EN: Find another managed server that is currently running or starting on any overlapping listening port.
    JA: 待受ポートが重複した状態で現在稼働中または起動処理中の他の管理対象サーバーを検索する。
    """
    from services import server_lifecycle_service

    if not server:
        return None
    my_ports = set(server_lifecycle_service.get_server_listening_ports(server))
    if not my_ports:
        return None

    res = await db.execute(select(MinecraftServer).where(MinecraftServer.id != server.id))
    scalars = res.scalars()
    candidates = scalars.all() if scalars is not None else []
    for other in candidates:
        if not isinstance(other, MinecraftServer):
            continue
        other_ports = set(server_lifecycle_service.get_server_listening_ports(other))
        if not (my_ports & other_ports):
            continue
        other_proc = MinecraftManager.get(other.id)
        if other_proc is not None:
            if getattr(other_proc, "status", "") in ("running", "starting"):
                return other
        elif getattr(other, "status", "") in ("running", "starting"):
            return other
    return None


def find_conflicting_port_number(server: Any, conflict: Any) -> int:
    """
    EN: Resolve the most specific overlapping port number between two server instances for diagnostics.
    JA: エラーメッセージ表示用に2サーバー間で重複している具体的なポート番号を解決する。
    """
    from services import server_lifecycle_service

    my_ports = server_lifecycle_service.get_server_listening_ports(server)
    other_ports = set(server_lifecycle_service.get_server_listening_ports(conflict))
    for p in my_ports:
        if p in other_ports:
            return p
    return int(getattr(server, "port", 25565) or 25565)


# EN: Result of a start that ended before the launch because the group operation it belongs to was cancelled.
# JA: 所属するグループの操作が中止され、起動前に終わったときの結果コード。
RESULT_CANCELLED = "start_cancelled"

# EN: An automation often stops a server and starts it again in the next step.
# JA: オートメーションでは、サーバーを停止し、次のアクションで起動することが多いため。
_UNATTENDED_PORT_WAIT_SECONDS = 5.0
_RESTART_PORT_WAIT_SECONDS = 5.0


def _dir_exists(server: MinecraftServer) -> bool:
    return bool(server.directory) and os.path.isdir(server.directory)


def _check_jar_ready(server: MinecraftServer) -> bool:
    """
    EN: Verify that server executable or launcher files are present before process startup.
    JA: プロセス起動前にサーバー実行ファイルまたはランチャー構成が存在するか検査する。
    """
    import glob
    import platform

    from core.platform_utils import is_termux

    if not server.directory or not os.path.isdir(server.directory):
        return False

    if server.server_type == "bedrock":
        # EN: Official Bedrock binaries cannot run under Termux, so mark as not startable.
        # JA: Termux 環境では Bedrock 公式バイナリが動作しないため起動不可と判定する。
        if is_termux():
            return False
        # EN: Verify launch target via launch_file_exists, defaulting to OS-native Bedrock executable when unset.
        # JA: launch_file 指定時は実在ファイルを検証し、未指定時は OS 既定の実行ファイル名で判定する。
        return launch_file_exists(
            server.directory,
            "bedrock",
            (getattr(server, "launch_file", "") or "").strip(),
            _bedrock_default_exe(),
        )

    if server.server_type in ("forge", "neoforge"):
        # Forge / NeoForge は argfile / run.sh 経由でも起動できるため、
        # launch_file (jar) が無くても argfile 等が存在すれば起動可能とみなす。
        arg_name = "win_args.txt" if platform.system().lower() == "windows" else "unix_args.txt"
        if server.server_type == "forge":
            sub = ("libraries", "net", "minecraftforge", "forge")
        else:
            sub = ("libraries", "net", "neoforged", "neoforge")
        if glob.glob(os.path.join(server.directory, *sub, "*", arg_name)):
            return True
        run_script = "run.bat" if platform.system().lower() == "windows" else "run.sh"
        if os.path.isfile(os.path.join(server.directory, run_script)):
            return True
        # argfile / run.sh が無い場合は launch_file (jar) の実在で判定する。
        return launch_file_exists(
            server.directory,
            server.server_type,
            (getattr(server, "launch_file", "") or "").strip(),
            server.jar_file,
        )

    # 起動ファイル名 (launch_file) 優先で実在確認する。
    # 実在判定ロジックを単一ソース (launch_file_exists) に統一。
    return launch_file_exists(
        server.directory,
        server.server_type,
        (getattr(server, "launch_file", "") or "").strip(),
        server.jar_file,
    )


def _sync_server_properties(server_dir: str, port: int) -> None:
    """
    EN: Synchronize network port settings between database record and server.properties file.
    JA: データベース登録値と server.properties ファイル間のネットワークポート設定を同期する。
    """

    class _ServerShim:
        __slots__ = ("directory", "port", "server_type", "motd", "name", "port_secondary", "mc_version")

        def __init__(self, directory: str, port: int):
            self.directory = directory
            self.port = int(port)
            self.mc_version = ""
            # EN: Default to Java keys when platform type is unknown; Bedrock sets IPv6 explicitly via router paths.
            # JA: 種別不明経路では既定として Java キー群を同期し、Bedrock の IPv6 キーは詳細ルート側から同期する。
            self.server_type = ""
            # EN: Leave motd unset so lightweight port sync never overwrites existing MOTD values.
            # JA: MOTD の空上書きを防ぐため、ポート同期専用シムでは motd を None のままにする。
            self.motd = None
            self.port_secondary = None
            self.name = os.path.basename(directory.rstrip(os.sep)) or directory

    _sync_props_impl(_ServerShim(server_dir, port), create=False)


# ---------------------------------------------------------------------------
# EN: Server process instantiation helper shared across routers and services.
# JA: ルーターおよび制御サービス共通の MinecraftProcess 生成ヘルパー。
# ---------------------------------------------------------------------------
async def build_process_for_server(server: MinecraftServer) -> MinecraftProcess:
    """
    EN: Instantiate an appropriate MinecraftProcess subclass configured with current DB resource limits.
    JA: データベース上の最新設定およびリソース上限を引き継いだ適切な MinecraftProcess サブクラスを生成する。
    """
    launch_file = (getattr(server, "launch_file", "") or "").strip()
    memory_max_mb = getattr(server, "memory_max_mb", None)
    cpu_quota_percent = getattr(server, "cpu_quota_percent", None)

    if server.server_type == "bedrock":
        return BedrockProcess(
            server_id=server.id,
            server_dir=server.directory,
            launch_file=launch_file,
            memory_max_mb=memory_max_mb,
            cpu_quota_percent=cpu_quota_percent,
        )

    java_path = await resolve_java_for_server(server)
    proc_cls = _PROCESS_CLS_BY_TYPE.get(server.server_type)
    if proc_cls is not None:
        return proc_cls(
            server_id=server.id,
            server_dir=server.directory,
            jar_file=server.jar_file,
            launch_file=launch_file,
            java_path=java_path,
            min_mem=server.min_memory,
            max_mem=server.max_memory,
            jvm_args=server.jvm_args,
            memory_max_mb=memory_max_mb,
            cpu_quota_percent=cpu_quota_percent,
        )

    return MinecraftProcess(
        server_id=server.id,
        server_dir=server.directory,
        jar_file=server.jar_file,
        launch_file=launch_file,
        java_path=java_path,
        min_mem=server.min_memory,
        max_mem=server.max_memory,
        jvm_args=server.jvm_args,
        server_type=server.server_type,
        memory_max_mb=memory_max_mb,
        cpu_quota_percent=cpu_quota_percent,
    )


_build_process_for = build_process_for_server


def validate_server_startable(server: MinecraftServer) -> Optional[str]:
    """
    EN: Verify filesystem directory, EULA acceptance, and launch file readiness before launching a server.
    JA: 起動前前提条件（ディレクトリ存在、EULA 同意、起動ファイル準備状態）を検証し、不備時は理由コードを返す。
    """
    if not _dir_exists(server):
        return "server_dir_missing"
    if not server.eula_accepted and (server.server_type or "").lower() not in _NON_EULA_TYPES:
        return "eula_not_accepted"
    if not _check_jar_ready(server):
        lf = (getattr(server, "launch_file", "") or "").strip()
        if not launch_file_exists(
            server.directory or "",
            server.server_type or "",
            lf,
            server.jar_file or "",
        ):
            return "launch_file_not_found"
        return "jar_not_ready"
    return None


async def _save_status(db: Any, server: MinecraftServer, context: str, **values: Any) -> None:
    """
    EN: Store the new state of a server. A database that is busy for a moment must not undo or fail what has already been
        done to the server, so this tries twice and never raises. The reload is needed because a failed commit expires the
        row, and reading an expired one outside a query is an error.
    JA: サーバーの新しい状態を保存する。データベースが一時的に混んでいても、すでに終えた起動や停止を失敗にしては
        ならないため、2 回試し、例外は送出しない。保存に失敗すると行が失効し、そのまま参照するとエラーになるため
        読み直す。
    """
    for _attempt in range(2):
        try:
            for name, value in values.items():
                setattr(server, name, value)
            await db.commit()
            return
        except Exception as exc:  # noqa: BLE001
            logger.warning("%s: DB status update failed: %s", context, str(exc))
        try:
            await db.rollback()
            await db.refresh(server)
        except Exception as exc:  # noqa: BLE001
            logger.warning("%s: server could not be reloaded: %s", context, str(exc))
            return


async def _persist_stopped_status(db: Any, server: Optional[MinecraftServer], context: str) -> None:
    """
    EN: Persist DB server status as stopped when a lifecycle stop succeeds or a restart fails mid-flight.
    JA: ライフサイクル停止後または再起動途中の失敗時に DB ステータスを stopped へ同期保存する。
    """
    if server is not None:
        await _save_status(db, server, context, status="stopped")


async def _wait_for_ports(server: MinecraftServer, timeout: float, detail: dict[str, Any]) -> Optional[str]:
    """
    EN: Wait until the server can listen on its ports, and return the reason when it cannot or must not be started. A port
        that stays taken is added to `detail`.
    JA: サーバーが自分のポートで待ち受けられるようになるまで待つ。起動できない場合、または起動してはならない場合は、
        理由を返す。空かなかったポートは `detail` に加える。
    """
    from services import server_lifecycle_service

    busy_port = await server_lifecycle_service.wait_for_ports_released(
        server_lifecycle_service.get_server_listening_ports(server),
        timeout=timeout,
        gave_up=lambda: lifecycle_guard.gave_up(server.id),
    )
    if lifecycle_guard.was_killed(server.id):
        return "force_stopped"
    if lifecycle_guard.gave_up(server.id):
        return RESULT_CANCELLED
    if busy_port is None:
        return None
    detail["port"] = busy_port
    return "port_in_use"


async def ensure_minecraft_process(
    db: Any,
    server_id: str,
    *,
    require_startable: bool = False,
    check_os_ports: bool = False,
    rebuild_inactive: bool = False,
    port_wait_seconds: float = 0.0,
    detail: Optional[dict[str, Any]] = None,
) -> tuple[Optional[MinecraftProcess], Optional[MinecraftServer], Optional[str]]:
    """
    EN: Resolve an existing MinecraftProcess for server_id or construct one after optional preflight checks.
    JA: server_id に対応する MinecraftProcess を取得し、必要に応じた起動前検証を行って登録・返却する。
    """
    if not server_id:
        return None, None, "server_id_required"

    res = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = res.scalar_one_or_none()
    if not server:
        return None, None, "server_not_found"

    proc = MinecraftManager.get(server_id)

    if not require_startable:
        return proc, server, None

    invalid_reason = validate_server_startable(server)
    if invalid_reason is not None:
        return None, server, invalid_reason

    # EN: Block startup if another managed server is currently active on an overlapping port.
    # JA: ソケットバインド失敗を防ぐため、待受ポートが重複する他サーバーが稼働中の場合は起動を拒否する。
    conflict = await find_active_port_conflict(db, server)
    if conflict is not None:
        return None, server, "port_active_conflict"

    if check_os_ports:
        reason = await _wait_for_ports(server, port_wait_seconds, detail if detail is not None else {})
        if reason is not None:
            return None, server, reason

    if server.directory:
        _sync_props_impl(server, create=False)

    if not proc or (rebuild_inactive and getattr(proc, "status", "") not in ("running", "starting", "stopping")):
        MinecraftManager.cancel_pending_restart(server_id)
        proc = await build_process_for_server(server)
        MinecraftManager.set(server_id, proc)

    return proc, server, None


# ---------------------------------------------------------------------------
# EN: High-level lifecycle workflows shared by automation tasks and maintenance operations.
# JA: オートメーションおよび保守処理から利用する高水準ライフサイクル制御 API。
# ---------------------------------------------------------------------------
def _exclusive(
    operation: str,
) -> Callable[[Callable[..., Awaitable[ServerControlResult]]], Callable[..., Awaitable[ServerControlResult]]]:
    """
    EN: Give way when another operation has the server. Callers that would rather wait reserve it themselves first.
    JA: 別の操作がサーバーを使用中の場合は見送る。待ちたい呼び出し元は、先に自身でサーバーを確保しておく。
    """

    def decorate(workflow: Callable[..., Awaitable[ServerControlResult]]) -> Callable[..., Awaitable[ServerControlResult]]:
        @functools.wraps(workflow)
        async def run(db: Any, server_id: str, **options: Any) -> ServerControlResult:
            try:
                async with lifecycle_guard.reserve(server_id, operation):
                    return await workflow(db, server_id, **options)
            except lifecycle_guard.LifecycleBusyError:
                return ServerControlResult(
                    ok=False, skipped=True, message=lifecycle_guard.RESULT_BUSY, detail={"server_id": server_id}
                )

        return run

    return decorate


async def _skip_when_crash_guard_open(db: Any, server_id: str) -> Optional[ServerControlResult]:
    """
    EN: Return a skipped result when the crash guard blocks unattended starts of the server.
    JA: クラッシュガードが対象サーバーの無人起動を遮断している場合、見送りの結果を返す。
    """
    if not await crash_guard_service.is_blocked(db, server_id):
        return None
    logger.info("Unattended start of server %s skipped because the crash guard is open", server_id)
    return ServerControlResult(
        ok=True, skipped=True, message=crash_guard_service.RESULT_BLOCKED, detail={"server_id": server_id}
    )


def _start_failure_code(proc: Any) -> str:
    """
    EN: Name the world reset reason that refused a launch, or the generic failure code.
    JA: ワールドリセットの都合で起動を断った場合はその理由を、それ以外は汎用の失敗コードを返す。
    """
    reason = getattr(proc, "last_start_error", "")
    return f"world_reset_start_{reason}" if isinstance(reason, str) and reason else "start_failed"


@_exclusive(lifecycle_guard.STARTING)
async def perform_server_start(
    db: Any, server_id: str, *, unattended: bool = False, port_wait_seconds: float = 0.0
) -> ServerControlResult:
    """
    EN: Execute server startup with managed-server and host OS port conflict verification.
        Pass unattended=True for launches no person asked for, which the crash guard may block. `port_wait_seconds` is
        for starts that follow a stop, because the ports of the stopped server can stay taken for a moment. Connections
        of a server that has ended are waited for in any case, because nothing else uses the port.
    JA: 管理サーバー間およびホスト OS レベルのポート検証を伴うサーバー起動を実行する。
        人の操作によらない起動では unattended=True を指定し、クラッシュガードによる遮断の対象とする。
        停止したサーバーのポートは少しの間ふさがっていることがあるため、停止に続く起動では `port_wait_seconds` を
        指定して待つ。終了したサーバーの接続だけが残っている場合は、ほかに使っているものがないため、指定がなくても待つ。
    """
    await MinecraftManager.wait_crash_recorded(server_id)
    if unattended:
        blocked = await _skip_when_crash_guard_open(db, server_id)
        if blocked is not None:
            return blocked

    existing_proc = MinecraftManager.get(server_id)
    if existing_proc:
        status = getattr(existing_proc, "status", "")
        if status == "running":
            return ServerControlResult(
                ok=True, skipped=True, message="already_running", detail={"server_id": server_id}
            )
        if status == "starting":
            return ServerControlResult(ok=False, message="not_running_starting", detail={"server_id": server_id})
        if status == "stopping":
            return ServerControlResult(ok=False, message="not_running_stopping", detail={"server_id": server_id})

    detail: dict[str, Any] = {"server_id": server_id}
    proc, server, reason = await ensure_minecraft_process(
        db,
        server_id,
        require_startable=True,
        check_os_ports=True,
        rebuild_inactive=True,
        port_wait_seconds=max(port_wait_seconds, _UNATTENDED_PORT_WAIT_SECONDS if unattended else 0.0),
        detail=detail,
    )
    if not proc:
        msg = reason or "server_not_found"
        return ServerControlResult(ok=False, message=msg, detail=detail)

    detail["server_name"] = getattr(server, "name", "")

    if proc.status == "running":
        return ServerControlResult(ok=True, skipped=True, message="already_running", detail=detail)

    was_open = False
    if not unattended and server is not None:
        was_open = await crash_guard_service.begin_manual_start(db, server)
    ok = await proc.start()
    if not ok and server is not None:
        await crash_guard_service.cancel_manual_start(db, server, was_open)
    if ok and server is not None:
        # EN: Persist last started timestamp when started via automation or control service.
        # JA: オートメーションや制御サービス経由の起動でも最終起動日時を記録する。
        await _save_status(
            db, server, "server_start", status="running", last_started_at=datetime.now(timezone.utc)
        )
        if getattr(server, "upnp_enabled", False):
            from services import port_mapping_manager

            port_mapping_manager.schedule_server_mappings(str(server.id))
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "server_status",
                "server.status_changed",
                server_id=str(server.id),
                payload={"status": "running", "name": server.name},
            )
        except Exception:  # noqa: BLE001
            pass
        try:
            from services.discord_service import get_discord_service

            dsvc = get_discord_service()
            await dsvc.on_mc_server_started(server.id)
            await dsvc.notify_server_event(
                server.id,
                event="start",
                server_name=(server.display_name or server.name or server.id),
            )
        except Exception:  # noqa: BLE001
            pass
    elif server is not None:
        await _persist_stopped_status(db, server, "server_start")

    return ServerControlResult(
        ok=bool(ok),
        message="started" if ok else _start_failure_code(proc),
        detail=detail,
    )


@_exclusive(lifecycle_guard.STOPPING)
async def perform_server_stop(db: Any, server_id: str) -> ServerControlResult:
    """
    EN: Gracefully stop a running server and synchronize DB status.
    JA: 稼働中サーバーを正常停止し、データベースの状態を stopped へ同期する。
    """
    proc, server, reason = await ensure_minecraft_process(db, server_id, require_startable=False)
    if not server:
        return ServerControlResult(ok=False, message=reason or "server_not_found", detail={"server_id": server_id})

    detail = {"server_id": server_id, "server_name": getattr(server, "name", "")}

    if not proc or proc.status != "running":
        if server.status != "stopped":
            await _persist_stopped_status(db, server, "server_stop")
        return ServerControlResult(ok=True, skipped=True, message="already_stopped", detail=detail)

    try:
        ok = bool(await proc.stop())
    except Exception as exc:  # noqa: BLE001
        logger.warning("server_stop failed: %s", exc)
        return ServerControlResult(ok=False, message="stop_failed", detail=detail)

    if ok:
        await _persist_stopped_status(db, server, "server_stop")
        from services import port_mapping_manager

        port_mapping_manager.schedule_release_server_mappings(str(server.id))
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "server_status",
                "server.status_changed",
                server_id=str(server.id),
                payload={"status": "stopped", "name": getattr(server, "name", "")},
            )
        except Exception:  # noqa: BLE001
            pass
        try:
            from services.discord_service import get_discord_service

            dsvc = get_discord_service()
            await dsvc.notify_server_event(
                server.id,
                event="stop",
                server_name=(server.display_name or server.name or server.id),
            )
            await dsvc.on_mc_server_stopped(server.id)
        except Exception:  # noqa: BLE001
            pass
    return ServerControlResult(
        ok=ok,
        message="stopped" if ok else "stop_failed",
        detail=detail,
    )


async def _execute_restart_workflow(
    db: Any,
    server_id: str,
    *,
    force_kill_existing: bool,
    unattended: bool = False,
) -> ServerControlResult:
    """
    EN: Stop or kill any active process, await host socket release, rebuild process from DB, and restart.
    JA: 既存プロセスを停止・破棄してソケット解放を待機し、最新設定からプロセスを再生成して起動する。
    """
    if not server_id:
        return ServerControlResult(ok=False, message="server_id_required", detail={"server_id": server_id})

    res = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = res.scalar_one_or_none()
    if not server:
        return ServerControlResult(ok=False, message="server_not_found", detail={"server_id": server_id})

    detail: dict[str, Any] = {"server_id": server_id, "server_name": getattr(server, "name", "")}
    action_label = "server_force_restart" if force_kill_existing else "server_restart"

    invalid_reason = validate_server_startable(server)
    if invalid_reason is not None:
        return ServerControlResult(ok=False, message=invalid_reason, detail=detail)

    await MinecraftManager.wait_crash_recorded(server_id)
    if unattended:
        blocked = await _skip_when_crash_guard_open(db, server_id)
        if blocked is not None:
            return blocked

    old_proc = MinecraftManager.get(server_id)
    if old_proc:
        old_status = getattr(old_proc, "status", "")
        if old_status == "starting":
            return ServerControlResult(ok=False, message="not_running_starting", detail=detail)
        if not force_kill_existing and old_status == "stopping":
            return ServerControlResult(ok=False, message="not_running_stopping", detail=detail)

    # EN: Reject before stopping this server if a different managed server already occupies an overlapping port.
    # JA: 他の管理サーバーとポートが競合する場合は、自サーバーを無駄に停止させる前にエラーを返す。
    conflict = await find_active_port_conflict(db, server)
    if conflict is not None:
        return ServerControlResult(ok=False, message="port_active_conflict", detail=detail)

    had_existing_proc = old_proc is not None
    if old_proc:
        try:
            if force_kill_existing or getattr(old_proc, "status", "") != "running":
                await old_proc.force_kill()
            else:
                await old_proc.stop()
        except Exception as exc:  # noqa: BLE001
            logger.warning("%s: stop/kill failed: %s", action_label, exc)
        MinecraftManager.remove(server_id)

    blocked_by = await _wait_for_ports(server, _RESTART_PORT_WAIT_SECONDS if had_existing_proc else 0.0, detail)
    if blocked_by is not None:
        await _persist_stopped_status(db, server, action_label)
        return ServerControlResult(ok=False, message=blocked_by, detail=detail)

    if server.directory:
        _sync_props_impl(server, create=False)

    proc = await build_process_for_server(server)
    MinecraftManager.set(server_id, proc)

    was_open = False
    if not unattended:
        was_open = await crash_guard_service.begin_manual_start(db, server)
    started = False
    try:
        started = bool(await proc.start())
    except Exception as exc:  # noqa: BLE001
        logger.warning("%s: start failed: %s", action_label, exc)
        await crash_guard_service.cancel_manual_start(db, server, was_open)
        await _persist_stopped_status(db, server, action_label)
        return ServerControlResult(ok=False, message="start_failed", detail=detail)

    if started:
        # EN: Update last started timestamp upon successful restart.
        # JA: 再起動成功時も最終起動日時を更新する。
        await _save_status(db, server, action_label, status="running", last_started_at=datetime.now(timezone.utc))
        if getattr(server, "upnp_enabled", False):
            from services import port_mapping_manager

            port_mapping_manager.schedule_server_mappings(str(server.id))
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "server_status",
                "server.status_changed",
                server_id=str(server.id),
                payload={"status": "running", "name": server.name},
            )
        except Exception:  # noqa: BLE001
            pass
        try:
            from services.discord_service import get_discord_service

            dsvc = get_discord_service()
            await dsvc.on_mc_server_started(server.id)
            await dsvc.notify_server_event(
                server.id,
                event="restart",
                server_name=(server.display_name or server.name or server.id),
            )
        except Exception:  # noqa: BLE001
            pass
    else:
        await crash_guard_service.cancel_manual_start(db, server, was_open)
        await _persist_stopped_status(db, server, action_label)

    success_msg = "force_restarted" if force_kill_existing else "restarted"
    return ServerControlResult(
        ok=started,
        message=success_msg if started else _start_failure_code(proc),
        detail=detail,
    )


@_exclusive(lifecycle_guard.RESTARTING)
async def perform_server_restart(db: Any, server_id: str, *, unattended: bool = False) -> ServerControlResult:
    """
    EN: Execute graceful server restart workflow awaiting clean shutdown prior to launching process.
    JA: プロセス再起動前に正常停止とソケット解放の完了を待機してサーバー再起動ワークフローを実行する。
    """
    return await _execute_restart_workflow(db, server_id, force_kill_existing=False, unattended=unattended)


async def perform_server_force_stop(db: Any, server_id: str) -> ServerControlResult:
    """
    EN: Execute immediate force-kill terminating process forcefully (SIGKILL equivalent).
    JA: プロセスを即座に強制終了する（SIGKILL 相当の強制停止）。
    """
    lifecycle_guard.cancel(server_id)
    proc, server, reason = await ensure_minecraft_process(db, server_id, require_startable=False)
    if not server:
        return ServerControlResult(ok=False, message=reason or "server_not_found", detail={"server_id": server_id})

    detail = {"server_id": server_id, "server_name": getattr(server, "name", "")}

    if not proc or proc.status == "stopped":
        if server.status != "stopped":
            await _persist_stopped_status(db, server, "server_force_stop")
        return ServerControlResult(ok=True, skipped=True, message="already_stopped", detail=detail)

    try:
        await proc.force_kill()
    except Exception as exc:  # noqa: BLE001
        logger.warning("server_force_stop failed: %s", exc)
        return ServerControlResult(ok=False, message="force_kill_failed", detail=detail)

    await _persist_stopped_status(db, server, "server_force_stop")
    from services import port_mapping_manager

    port_mapping_manager.schedule_release_server_mappings(str(server.id))
    try:
        from services.event_bus import event_bus

        event_bus.publish_sync(
            "server_status",
            "server.status_changed",
            server_id=str(server.id),
            payload={"status": "stopped", "name": getattr(server, "name", ""), "reason": "force_kill"},
        )
    except Exception:  # noqa: BLE001
        pass
    try:
        from services.discord_service import get_discord_service

        dsvc = get_discord_service()
        await dsvc.notify_server_event(
            server.id,
            event="force_kill",
            server_name=(server.display_name or server.name or server.id),
        )
        await dsvc.on_mc_server_stopped(server.id)
    except Exception:  # noqa: BLE001
        pass
    return ServerControlResult(ok=True, message="force_killed", detail=detail)


@_exclusive(lifecycle_guard.RESTARTING)
async def perform_server_force_restart(db: Any, server_id: str, *, unattended: bool = False) -> ServerControlResult:
    """
    EN: Execute force-restart workflow terminating process immediately followed by clean startup.
    JA: プロセスを強制終了しポート解放を確認したうえで再起動を行う強制再起動ワークフローを実行する。
    """
    return await _execute_restart_workflow(db, server_id, force_kill_existing=True, unattended=unattended)
