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

import os
from dataclasses import dataclass, field

# [今回追加] サーバー最終起動日時 (last_started_at) の記録用。
from datetime import datetime, timezone
from typing import Any, Optional

from core.logging import get_logger
from models import MinecraftServer
from sqlalchemy import select

from services.java_manager import ensure_java, get_required_java

# [改修①-2] 起動ファイル名の正規化と実在判定は単一ソース (launch_command) を使う。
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

    from core.platform_utils import is_termux

    if not server.directory or not os.path.isdir(server.directory):
        return False

    if server.server_type == "bedrock":
        # [今回追加] Termux では Bedrock 公式バイナリが動作しないため、
        # 起動可能チェック自体を False に倒して UI 側で開始不可とする。
        if is_termux():
            return False
        # [改修①] 起動ファイル名 (launch_file) 指定時はその存在を確認する。
        # [改修①-2] 実在判定ロジックを単一ソース (launch_file_exists) に統一。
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

    # [改修①] 起動ファイル名 (launch_file) 優先で実在確認する。
    # [改修①-2] 実在判定ロジックを単一ソース (launch_file_exists) に統一。
    return launch_file_exists(
        server.directory,
        server.server_type,
        (getattr(server, "launch_file", "") or "").strip(),
        server.jar_file,
    )


# [改修①] 旧来のローカル実装は廃止し、services/server_properties.py の
# 集約実装へ委譲する (Java だけでなく Bedrock の server-portv6 にも対応し、
# ファイルが存在しない場合は作成しない = 従来挙動を維持)。
from services.server_properties import sync_server_properties as _sync_props_impl  # noqa: E402


def _sync_server_properties(server_dir: str, port: int) -> None:
    """server.properties の server-port / query.port (Bedrock は server-portv6) を
    書き換える薄いラッパー。

    スケジューラ経由の起動では「既に存在する server.properties だけを更新する」
    従来挙動を保つため create=False で委譲する
    (新規作成が必要な経路は routers/servers.py 側で create=True を使う)。
    """

    class _ServerShim:
        # [改修④] port_secondary を追加 (シム経由では未設定=None → 従来挙動を維持)。
        # [今回改修] mc_version を追加 (Java 版 MOTD の保存形式エンコード判定用)。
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
    """``MinecraftServer`` レコードから適切なサブクラスのプロセスを new する。
    router の start_server() と整合する構成。
    """
    if server.server_type == "bedrock":
        # [改修①] サーバー単位の起動ファイル名を Bedrock プロセスへ渡す。
        return BedrockProcess(
            server_id=server.id,
            server_dir=server.directory,
            launch_file=(getattr(server, "launch_file", "") or "").strip(),
        )

    java_path = await ensure_java(server.mc_version, server_type=server.server_type)

    # [改修①-2] 起動ファイル名を全タイプのプロセスへ統一的に渡すため共通化。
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
        # [改修①-2] バグ修正: 旧実装は NeoForge を汎用 MinecraftProcess で生成していたため、
        # argfile (libraries/net/neoforged/...) / run.sh 経由の起動が一切使われず、
        # 常に `-jar <jar_file>` で起動されていた (プレビューとの食い違いの一因)。
        # HTTP ルータ (routers/servers.py) と同じ NeoForgeProcess を使うよう統一する。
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
        # [改修①-2] バグ修正: 旧実装は Vanilla/Paper の MinecraftProcess に
        # launch_file を渡していなかったため、スケジューラ経由の起動では
        # 設定された起動ファイル名が無視されて常に jar_file で起動されていた。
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
    if not server.eula_accepted and (server.server_type or "").lower() not in ("velocity", "bungeecord"):
        return None, server, "eula_not_accepted"
    if not _check_jar_ready(server):
        # [改修①-2] ユーザーへ原因を正確に伝えるため、
        # 「設定された起動ファイル名が実在しない」ケースを区別する。
        # (Forge/NeoForge は argfile / run.sh があれば jar 不在でも起動可能なため、
        #  ここに到達した時点で起動手段が存在しない = ファイル未配置が原因)
        lf = (getattr(server, "launch_file", "") or "").strip()
        if not launch_file_exists(server.directory or "", server.server_type or "", lf, server.jar_file or ""):
            return None, server, "launch_file_not_found"
        return None, server, "jar_not_ready"

    # [改修①] 起動直前ポート同期。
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
            # [今回追加] スケジューラ経由の起動でも最終起動日時を記録する。
            server.last_started_at = datetime.now(timezone.utc)
            if server.server_type != "bedrock":
                server.java_version = str(get_required_java(server.mc_version, server_type=server.server_type))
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
    """サーバー再起動。 stop → start。プロセス未登録でも起動できる。"""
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
            # [今回追加] 再起動成功時も最終起動日時を更新する。
            server.last_started_at = datetime.now(timezone.utc)
            if server.server_type != "bedrock":
                server.java_version = str(get_required_java(server.mc_version, server_type=server.server_type))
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
    """強制再起動: force_kill → start。プロセス未登録でも起動できる。"""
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
            # [今回追加] 強制再起動成功時も最終起動日時を更新する。
            server.last_started_at = datetime.now(timezone.utc)
            if server.server_type != "bedrock":
                server.java_version = str(get_required_java(server.mc_version, server_type=server.server_type))
            await db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("server_force_restart: DB status update failed: %s", exc)

    return ServerControlResult(
        ok=started,
        message="force_restarted" if started else "start_failed",
        detail=detail,
    )
