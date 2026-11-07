"""
EN: Minecraft server lifecycle operations controller handling start, stop, restart, and force-kill.
JA: 起動、停止、再起動、および強制停止を統括する Minecraft サーバーライフサイクル操作コントローラー。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

# EN: Used for recording server last started timestamp (last_started_at).
# JA: サーバー最終起動日時 (last_started_at) の記録に使用する。
from datetime import datetime, timezone
from typing import Any, Optional

from core.logging import get_logger
from models import MinecraftServer
from sqlalchemy import select

from services.java_manager import resolve_java_for_server

# 起動ファイル名の正規化と実在判定は単一ソース (launch_command) を使う。
from services.launch_command import _bedrock_default_exe, launch_file_exists
from services.minecraft import (
    BedrockProcess,
    FabricProcess,
    ForgeProcess,
    MinecraftManager,
    MinecraftProcess,
    NeoForgeProcess,
)

logger = get_logger(__name__)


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

# EN: Companion server types that operate as outbound clients without binding a listening port.
# JA: 受信待受ポートをバインドせずアウトバウンドクライアントとして動作する補助サーバー種別。
_NON_LISTENING_TYPES: tuple[str, ...] = ("mc_xbox_broadcast",)


async def find_active_port_conflict(
    db: Any,
    server: MinecraftServer,
) -> Optional[MinecraftServer]:
    """
    EN: Find another managed server that is currently running or starting on the same port.
    JA: 同一ポート番号で現在稼働中または起動処理中の他の管理対象サーバーを検索する。
    """
    stype = (getattr(server, "server_type", "") or "").lower()
    server_port = getattr(server, "port", None)
    if stype in _NON_LISTENING_TYPES or not server_port:
        return None

    res = await db.execute(
        select(MinecraftServer).where(
            MinecraftServer.id != server.id,
            MinecraftServer.port == server_port,
        )
    )
    scalars = res.scalars()
    candidates = scalars.all() if scalars is not None else []
    for other in candidates:
        if not isinstance(other, MinecraftServer):
            continue
        other_type = (getattr(other, "server_type", "") or "").lower()
        if other_type in _NON_LISTENING_TYPES:
            continue
        other_proc = MinecraftManager.get(other.id)
        if other_proc is not None:
            if getattr(other_proc, "status", "") in ("running", "starting"):
                return other
        elif getattr(other, "status", "") in ("running", "starting"):
            return other
    return None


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
        # 起動ファイル名 (launch_file) 指定時はその存在を確認する。
        # 実在判定ロジックを単一ソース (launch_file_exists) に統一。
        # 未指定時は OS 既定の実行ファイル名 (従来挙動) で判定する。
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


# 旧来のローカル実装は廃止し、services/server_properties.py の
# 集約実装へ委譲する (Java だけでなく Bedrock の server-portv6 にも対応し、
# ファイルが存在しない場合は作成しない = 従来挙動を維持)。
from services.server_properties import sync_server_properties as _sync_props_impl  # noqa: E402


def _sync_server_properties(server_dir: str, port: int) -> None:
    """
    EN: Synchronize network port settings between database record and server.properties file.
    JA: データベース登録値と server.properties ファイル間のネットワークポート設定を同期する。
    """

    class _ServerShim:
        # port_secondary を追加 (シム経由では未設定=None → 従来挙動を維持)。
        # mc_version を追加 (Java 版 MOTD の保存形式エンコード判定用)。
        __slots__ = ("directory", "port", "server_type", "motd", "name", "port_secondary", "mc_version")

        def __init__(self, directory: str, port: int):
            self.directory = directory
            self.port = int(port)
            # シム経路では MC バージョン不明 → 空文字 (安全側=エスケープで保存)。
            self.mc_version = ""
            # server_type が不明な経路でも Java キー (server-port/query.port) は
            # Bedrock でも存在するため、既定は Java キー群で同期する。
            # Bedrock の IPv6 キーは routers 側 (server_type 判明済み) で同期される。
            self.server_type = ""
            # motd=None → 集約実装が MOTD 行に触れない (既存値の空上書き防止)。
            self.motd = None
            # port_secondary=None → Bedrock=port+1 / Java=port の従来挙動で同期。
            self.port_secondary = None
            self.name = os.path.basename(directory.rstrip(os.sep)) or directory

    _sync_props_impl(_ServerShim(server_dir, port), create=False)


# ---------------------------------------------------------------------------
# サーバー → MinecraftProcess インスタンスの生成 / 取得
# ---------------------------------------------------------------------------
async def _build_process_for(server: MinecraftServer) -> MinecraftProcess:
    """
    EN: Instantiate appropriate MinecraftProcess subclass instance based on server platform type.
    JA: サーバープラットフォーム種別に応じた適切な MinecraftProcess サブクラスインスタンスを生成する。
    """
    if server.server_type == "bedrock":
        # サーバー単位の起動ファイル名を Bedrock プロセスへ渡す。
        return BedrockProcess(
            server_id=server.id,
            server_dir=server.directory,
            launch_file=(getattr(server, "launch_file", "") or "").strip(),
        )

    java_path = await resolve_java_for_server(server)

    # 起動ファイル名を全タイプのプロセスへ統一的に渡すため共通化。
    launch_file = (getattr(server, "launch_file", "") or "").strip()

    if server.server_type == "forge":
        return ForgeProcess(
            server_id=server.id,
            server_dir=server.directory,
            jar_file=server.jar_file,
            launch_file=launch_file,
            java_path=java_path,
            min_mem=server.min_memory,
            max_mem=server.max_memory,
            jvm_args=server.jvm_args,
        )
    if server.server_type == "neoforge":
        # NeoForge は argfile / run.sh 経由の起動に対応するため専用の NeoForgeProcess を生成する。
        return NeoForgeProcess(
            server_id=server.id,
            server_dir=server.directory,
            jar_file=server.jar_file,
            launch_file=launch_file,
            java_path=java_path,
            min_mem=server.min_memory,
            max_mem=server.max_memory,
            jvm_args=server.jvm_args,
        )
    if server.server_type == "fabric":
        return FabricProcess(
            server_id=server.id,
            server_dir=server.directory,
            jar_file=server.jar_file,
            launch_file=launch_file,
            java_path=java_path,
            min_mem=server.min_memory,
            max_mem=server.max_memory,
            jvm_args=server.jvm_args,
        )
    return MinecraftProcess(
        server_id=server.id,
        server_dir=server.directory,
        jar_file=server.jar_file,
        # 起動ファイル名 (launch_file) を明示的に指定して起動する。
        launch_file=launch_file,
        java_path=java_path,
        min_mem=server.min_memory,
        max_mem=server.max_memory,
        jvm_args=server.jvm_args,
        server_type=server.server_type,
    )


async def ensure_minecraft_process(
    db: Any,
    server_id: str,
    *,
    require_startable: bool = False,
) -> tuple[Optional[MinecraftProcess], Optional[MinecraftServer], Optional[str]]:
    """``server_id`` に対応するプロセスを取得 (なければ生成して登録) する。

    Parameters
    ----------
    db: AsyncSession
    server_id: str
    require_startable: bool
        True の場合: EULA / jar / ディレクトリの起動前チェックを行い、
        通らなければ proc=None と理由を返す。
        False の場合: 既存のプロセスを返すだけで OK (例: 停止 / 強制停止)。

    Returns
    -------
    (proc, server, reason)
        proc==None なら理由が reason に入る。
        server も None の場合は DB レコードが見つからなかった意味。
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

    # 起動可能性チェック
    if not _dir_exists(server):
        return None, server, "server_dir_missing"
    if not server.eula_accepted and (server.server_type or "").lower() not in _NON_EULA_TYPES:
        return None, server, "eula_not_accepted"
    if not _check_jar_ready(server):
        # EN: Distinguish missing launch target file from uninitialized server jar.
        # JA: 設定された起動ファイル名が実在しないケースを区別して理由コードを返す。
        lf = (getattr(server, "launch_file", "") or "").strip()
        if not launch_file_exists(server.directory or "", server.server_type or "", lf, server.jar_file or ""):
            return None, server, "launch_file_not_found"
        return None, server, "jar_not_ready"

    # EN: Block startup if another managed server is currently active on the same port to prevent socket bind failures.
    # JA: ソケットバインド失敗を防ぐため、同一ポートを使用する他の管理対象サーバーが稼働中の場合は起動を拒否する。
    conflict = await find_active_port_conflict(db, server)
    if conflict is not None:
        return None, server, "port_active_conflict"

    # 起動直前ポート同期。
    # server レコードが完全に手元にあるため server_type まで正確に反映できる
    # 集約実装を直接呼ぶ (Bedrock も server-port / server-portv6 を同期)。
    if server.directory:
        _sync_props_impl(server, create=False)

    if not proc:
        proc = await _build_process_for(server)
        MinecraftManager.set(server_id, proc)

    return proc, server, None


# ---------------------------------------------------------------------------
# 高水準 API (スケジューラから呼ぶ)
# ---------------------------------------------------------------------------
async def perform_server_start(db: Any, server_id: str) -> ServerControlResult:
    """サーバー起動。

    semantics:
      - server_id 不正 → ok=False
      - DB に server なし → ok=False message=server_not_found
      - 既に running → ok=True skipped=True message=already_running
      - 起動成功 → ok=True message=started, DB の status を 'running' に更新
      - 起動失敗 → ok=False message=start_failed
    """
    proc, server, reason = await ensure_minecraft_process(db, server_id, require_startable=True)
    if not proc:
        msg = reason or "server_not_found"
        return ServerControlResult(ok=False, message=msg, detail={"server_id": server_id})

    detail = {"server_id": server_id, "server_name": getattr(server, "name", "")}

    if proc.status == "running":
        return ServerControlResult(ok=True, skipped=True, message="already_running", detail=detail)

    ok = await proc.start()
    if ok and server is not None:
        try:
            server.status = "running"
            # EN: Persist last started timestamp when started via scheduler or control service.
            # JA: スケジューラや制御サービス経由の起動でも最終起動日時を記録する。
            server.last_started_at = datetime.now(timezone.utc)
            await db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("server_start: DB status update failed: %s", exc)
    return ServerControlResult(
        ok=bool(ok),
        message="started" if ok else "start_failed",
        detail=detail,
    )


async def perform_server_stop(db: Any, server_id: str) -> ServerControlResult:
    """サーバー停止。

    semantics:
      - server_id 不正 → ok=False
      - DB に server なし → ok=False message=server_not_found
      - プロセスが無い or status!="running" → ok=True skipped=True message=already_stopped (no-op)
      - 停止成功 → ok=True message=stopped, DB の status を 'stopped' に更新
      - 停止失敗 → ok=False message=stop_failed
    """
    proc, server, reason = await ensure_minecraft_process(db, server_id, require_startable=False)
    if not server:
        return ServerControlResult(ok=False, message=reason or "server_not_found", detail={"server_id": server_id})

    detail = {"server_id": server_id, "server_name": getattr(server, "name", "")}

    if not proc or proc.status != "running":
        # 「もう止まっている」は no-op success
        try:
            if server.status != "stopped":
                server.status = "stopped"
                await db.commit()
        except Exception:  # noqa: BLE001
            pass
        return ServerControlResult(ok=True, skipped=True, message="already_stopped", detail=detail)

    ok = False
    try:
        ok = bool(await proc.stop())
    except Exception as exc:  # noqa: BLE001
        logger.warning("server_stop failed: %s", exc)
        return ServerControlResult(ok=False, message="stop_failed", detail=detail)

    if ok:
        try:
            server.status = "stopped"
            await db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("server_stop: DB status update failed: %s", exc)
    return ServerControlResult(
        ok=ok,
        message="stopped" if ok else "stop_failed",
        detail=detail,
    )


async def perform_server_restart(db: Any, server_id: str) -> ServerControlResult:
    """
    EN: Execute graceful server restart workflow awaiting clean shutdown prior to launching process.
    JA: プロセス再起動前に正常停止の完了を待機してサーバー再起動ワークフローを実行する。
    """
    # まず起動可能性を確認 (EULA / jar / dir)
    proc, server, reason = await ensure_minecraft_process(db, server_id, require_startable=True)
    if not proc:
        return ServerControlResult(ok=False, message=reason or "server_not_found", detail={"server_id": server_id})

    detail = {"server_id": server_id, "server_name": getattr(server, "name", "")}

    if proc.status == "running":
        try:
            await proc.stop()
        except Exception as exc:  # noqa: BLE001
            logger.warning("server_restart: stop failed: %s", exc)

    started = False
    try:
        started = bool(await proc.start())
    except Exception as exc:  # noqa: BLE001
        logger.warning("server_restart: start failed: %s", exc)
        return ServerControlResult(ok=False, message="start_failed", detail=detail)

    if started and server is not None:
        try:
            server.status = "running"
            # EN: Update last started timestamp upon successful restart.
            # JA: 再起動成功時も最終起動日時を更新する。
            server.last_started_at = datetime.now(timezone.utc)
            await db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("server_restart: DB status update failed: %s", exc)

    return ServerControlResult(
        ok=started,
        message="restarted" if started else "start_failed",
        detail=detail,
    )


async def perform_server_force_stop(db: Any, server_id: str) -> ServerControlResult:
    """
    EN: Execute immediate force-kill terminating process forcefully (SIGKILL equivalent).
    JA: プロセスを即座に強制終了する（SIGKILL 相当の強制停止）。
    """
    proc, server, reason = await ensure_minecraft_process(db, server_id, require_startable=False)
    if not server:
        return ServerControlResult(ok=False, message=reason or "server_not_found", detail={"server_id": server_id})

    detail = {"server_id": server_id, "server_name": getattr(server, "name", "")}

    if not proc or proc.status == "stopped":
        try:
            if server.status != "stopped":
                server.status = "stopped"
                await db.commit()
        except Exception:  # noqa: BLE001
            pass
        return ServerControlResult(ok=True, skipped=True, message="already_stopped", detail=detail)

    try:
        await proc.force_kill()
    except Exception as exc:  # noqa: BLE001
        logger.warning("server_force_stop failed: %s", exc)
        return ServerControlResult(ok=False, message="force_kill_failed", detail=detail)

    try:
        server.status = "stopped"
        await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("server_force_stop: DB status update failed: %s", exc)

    return ServerControlResult(ok=True, message="force_killed", detail=detail)


async def perform_server_force_restart(db: Any, server_id: str) -> ServerControlResult:
    """
    EN: Execute force-restart workflow terminating process immediately followed by clean startup.
    JA: プロセスを強制終了した直後に新規起動を行う強制再起動ワークフローを実行する。
    """
    proc, server, reason = await ensure_minecraft_process(db, server_id, require_startable=True)
    if not proc:
        return ServerControlResult(ok=False, message=reason or "server_not_found", detail={"server_id": server_id})

    detail = {"server_id": server_id, "server_name": getattr(server, "name", "")}

    # force kill (running でなくても呼んで構わない / 例外は握りつぶす)
    try:
        await proc.force_kill()
    except Exception:  # noqa: BLE001
        pass

    started = False
    try:
        started = bool(await proc.start())
    except Exception as exc:  # noqa: BLE001
        logger.warning("server_force_restart: start failed: %s", exc)
        return ServerControlResult(ok=False, message="start_failed", detail=detail)

    if started and server is not None:
        try:
            server.status = "running"
            # EN: Update last started timestamp upon successful force-restart.
            # JA: 強制再起動成功時も最終起動日時を更新する。
            server.last_started_at = datetime.now(timezone.utc)
            await db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("server_force_restart: DB status update failed: %s", exc)

    return ServerControlResult(
        ok=started,
        message="force_restarted" if started else "start_failed",
        detail=detail,
    )
