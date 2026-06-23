"""
Minecraft サーバー制御の共通ヘルパー
=====================================

サーバー起動 / 停止 / 再起動 / 強制停止 / 強制再起動 を
HTTP ルータ (routers/servers.py) とスケジューラ
(services/scheduler_engine/task_handlers.py) の双方から
**同一ロジック** で呼び出せるようにするための共通サービス層。

設計目的
--------
旧実装では、サーバー起動に必要な ``MinecraftProcess`` インスタンスの組み立て
(EULA 確認 / Java 解決 / Forge / Fabric / Bedrock 切替 / server.properties 同期 /
MinecraftManager への登録) が *HTTP ルータ内部にのみ存在* していたため、
スケジューラ経由でサーバー起動タスクを実行しても、

    proc = MinecraftManager.get(server_id)   # → None (まだ作られていない)
    if not proc: return "server_not_found"

で silent failure になっていた。

本モジュールは、その「プロセスを用意して MinecraftManager に登録する」処理を
1 ヶ所に集約する。HTTP ルータ・スケジューラの双方は本モジュールを呼ぶだけで、
同じ前提・同じ副作用でサーバー制御を実行できる。

公開関数
--------
- ``ensure_minecraft_process(db, server_id)`` :
      DB レコードを引き、未登録なら適切な MinecraftProcess サブクラスを生成して
      MinecraftManager に登録した上で、(proc, server, reason) を返す。
      実体作成に失敗した場合 proc は None で reason に理由文字列を入れる。

- ``perform_server_start / stop / restart / force_stop / force_restart`` :
      スケジューラタスクハンドラから呼ぶための高水準 API。
      DB の MinecraftServer.status を更新し、監査ログを残し、
      成功 / 失敗 / no-op を区別した ``ServerControlResult`` を返す。

戻り値設計
----------
``ServerControlResult`` は dataclass。

- ``ok``       : True なら成功
- ``skipped``  : True なら no-op (例: 既に起動中・既に停止中)
- ``message``  : 英字キー (例: "started" / "already_running")。i18n キーへ写像可能。
- ``detail``   : 追加メタ (server_id / status 等)

ハンドラ層は ``TaskExecResult(ok=..., skipped=..., message=..., detail=...)``
にそのまま転記できる構造になっている。

セキュリティ
------------
本モジュールは認証情報 (token / password) を扱わない。
監査ログ書き込みは省略可能 (``user`` が None なら audit_log を残さない)。
履歴・通知へ流す詳細は server_id / server_name / status / exit_status 等のみ。
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy import select

from models import MinecraftServer
from services.minecraft import (
    BedrockProcess,
    FabricProcess,
    ForgeProcess,
    MinecraftManager,
    MinecraftProcess,
)
from services.java_manager import ensure_java, get_required_java

logger = logging.getLogger(__name__)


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
def _dir_exists(server: MinecraftServer) -> bool:
    return bool(server.directory) and os.path.isdir(server.directory)


def _check_jar_ready(server: MinecraftServer) -> bool:
    """実行ファイルが揃っているかの簡易チェック。
    routers/servers.py の同名関数と互換。完全な再実装は避け、最低限の確認のみ行う。
    Forge / Fabric の細部チェックは MinecraftProcess.start() 側でも行うので、
    ここでは「ディレクトリと jar (or run.sh / unix_args.txt) のどれかがある」程度で十分。
    """
    import glob
    import platform

    if not server.directory or not os.path.isdir(server.directory):
        return False

    if server.server_type == "bedrock":
        exe = "bedrock_server.exe" if platform.system().lower() == "windows" else "bedrock_server"
        path = os.path.join(server.directory, exe)
        return os.path.isfile(path) and os.path.getsize(path) > 0

    if server.server_type == "forge":
        if server.jar_file:
            jar_path = os.path.join(server.directory, server.jar_file)
            if os.path.isfile(jar_path) and os.path.getsize(jar_path) > 0:
                return True
        arg_name = "win_args.txt" if platform.system().lower() == "windows" else "unix_args.txt"
        if glob.glob(os.path.join(
            server.directory, "libraries", "net", "minecraftforge", "forge", "*", arg_name
        )):
            return True
        run_script = "run.bat" if platform.system().lower() == "windows" else "run.sh"
        if os.path.isfile(os.path.join(server.directory, run_script)):
            return True
        return False

    if not server.jar_file:
        return False
    jar_path = os.path.join(server.directory, server.jar_file)
    return os.path.isfile(jar_path) and os.path.getsize(jar_path) > 0


def _sync_server_properties(server_dir: str, port: int) -> None:
    """server.properties の server-port / query.port を書き換える。
    router 側の同名関数を services 層に複製した版 (両者が壊れない保証のため)。
    """
    props_path = os.path.join(server_dir, "server.properties")
    if not os.path.isfile(props_path):
        return
    try:
        with open(props_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        new_lines, port_written, query_written = [], False, False
        for line in lines:
            if line.startswith("server-port="):
                new_lines.append(f"server-port={port}\n")
                port_written = True
            elif line.startswith("query.port="):
                new_lines.append(f"query.port={port}\n")
                query_written = True
            else:
                new_lines.append(line)
        if not port_written:
            new_lines.append(f"server-port={port}\n")
        if not query_written:
            new_lines.append(f"query.port={port}\n")
        with open(props_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        logger.info(f"server.properties synced port={port} at {server_dir}")
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Failed to sync server.properties: {exc}")


# ---------------------------------------------------------------------------
# サーバー → MinecraftProcess インスタンスの生成 / 取得
# ---------------------------------------------------------------------------
async def _build_process_for(server: MinecraftServer) -> MinecraftProcess:
    """``MinecraftServer`` レコードから適切なサブクラスのプロセスを new する。
    router の start_server() と整合する構成。
    """
    if server.server_type == "bedrock":
        return BedrockProcess(server_id=server.id, server_dir=server.directory)

    java_path = await ensure_java(server.mc_version)

    if server.server_type == "forge":
        return ForgeProcess(
            server_id=server.id,
            server_dir=server.directory,
            jar_file=server.jar_file,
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
            java_path=java_path,
            min_mem=server.min_memory,
            max_mem=server.max_memory,
            jvm_args=server.jvm_args,
        )
    return MinecraftProcess(
        server_id=server.id,
        server_dir=server.directory,
        jar_file=server.jar_file,
        java_path=java_path,
        min_mem=server.min_memory,
        max_mem=server.max_memory,
        jvm_args=server.jvm_args,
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
    if not server.eula_accepted:
        return None, server, "eula_not_accepted"
    if not _check_jar_ready(server):
        return None, server, "jar_not_ready"

    # 起動直前ポート同期 (Bedrock は除外)
    if server.server_type != "bedrock" and server.directory:
        _sync_server_properties(server.directory, server.port)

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
            if server.server_type != "bedrock":
                server.java_version = str(get_required_java(server.mc_version))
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
        return ServerControlResult(ok=False, message=reason or "server_not_found",
                                   detail={"server_id": server_id})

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
        return ServerControlResult(ok=False, message=f"stop_failed", detail=detail)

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
    """サーバー再起動。 stop → start。プロセス未登録でも起動できる。"""
    # まず起動可能性を確認 (EULA / jar / dir)
    proc, server, reason = await ensure_minecraft_process(db, server_id, require_startable=True)
    if not proc:
        return ServerControlResult(ok=False, message=reason or "server_not_found",
                                   detail={"server_id": server_id})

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
            if server.server_type != "bedrock":
                server.java_version = str(get_required_java(server.mc_version))
            await db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("server_restart: DB status update failed: %s", exc)

    return ServerControlResult(
        ok=started,
        message="restarted" if started else "start_failed",
        detail=detail,
    )


async def perform_server_force_stop(db: Any, server_id: str) -> ServerControlResult:
    """強制停止 (SIGKILL 相当)。プロセスが無ければ no-op success。"""
    proc, server, reason = await ensure_minecraft_process(db, server_id, require_startable=False)
    if not server:
        return ServerControlResult(ok=False, message=reason or "server_not_found",
                                   detail={"server_id": server_id})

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
        return ServerControlResult(ok=False, message=f"force_kill_failed", detail=detail)

    try:
        server.status = "stopped"
        await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("server_force_stop: DB status update failed: %s", exc)

    return ServerControlResult(ok=True, message="force_killed", detail=detail)


async def perform_server_force_restart(db: Any, server_id: str) -> ServerControlResult:
    """強制再起動: force_kill → start。プロセス未登録でも起動できる。"""
    proc, server, reason = await ensure_minecraft_process(db, server_id, require_startable=True)
    if not proc:
        return ServerControlResult(ok=False, message=reason or "server_not_found",
                                   detail={"server_id": server_id})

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
            if server.server_type != "bedrock":
                server.java_version = str(get_required_java(server.mc_version))
            await db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("server_force_restart: DB status update failed: %s", exc)

    return ServerControlResult(
        ok=started,
        message="force_restarted" if started else "start_failed",
        detail=detail,
    )
