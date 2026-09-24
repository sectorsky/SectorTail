"""
Metrics Collector - periodically collects server metrics

[Phase0 維持 + 今回拡張: 監査 Phase1 / ダッシュボード改修3, 4, 5]
  8. ホスト指標 (ホスト CPU/メモリ、ディスク使用率・空き容量、ディスク I/O、
     ネットワーク送受信、IO wait) を services.metrics_probe.probe_host_metrics
     経由で収集する。プラットフォーム上で取得できない指標は
     NULL + 各 *_status ('not_supported') として保存し、値を捏造しない。
  9. ワールド指標 (エンティティ数、ワールドサイズ) を
     metrics_world_probe_interval_samples 周回に 1 回の間引きで収集する
     (コンソールコマンド発行・ディスク走査の負荷を常時かけないため)。
     tile entity 数・ロード済みチャンク数・ロード時間はコンソールから
     取得不能のため常に NULL。理由は capabilities API 経由で公開する。
 10. list 応答の最大接続数 (player_max) も併せて保存する (C-13)。

[Phase0 から維持している仕様]
  1. TPS 固定値 20.0 廃止。実測または tps=NULL + tps_status。
  2. player_count は nullable。失敗は 0 ではなく NULL + status/error_code。
  3. sampled_at / collected_at / duration_ms を UTC で分離保存。
  4. (server_id, sampled_at) 一意制約違反はスキップ。
  5. asyncio.gather + Semaphore による並行計測、設定は app_settings 経由。
  6. 停止/未起動/到達不能の状態サンプルを記録 (プロセス API は呼ばない)。
  7. 保持削除は metrics_retention 日次ジョブへ分離済み (0 日 = 無期限保持)。
"""
import asyncio
import logging
import os
import sqlite3
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError

from services.app_settings_helper import (
    get_app_setting,
    get_app_setting_bool,
    get_app_setting_int,
)
from services.metrics_probe import (
    STATUS_FAILED,
    STATUS_NOT_RUNNING,
    STATUS_OK,
    STATUS_PARTIAL,
    STATUS_UNREACHABLE,
    TPS_NOT_MEASURED,
    ERR_PROCESS_MISSING,
    ERR_PROCESS_NOT_RUNNING,
    get_probe_for_server,
    probe_host_metrics,
    probe_jvm_metrics,
    probe_jvm_metrics_local,
    probe_world_size_mb,
    safe_error_message,
)
from services.minecraft import MinecraftManager

logger = logging.getLogger(__name__)

# DB 設定キーと既定値 (app_settings で上書き可能)
DEFAULT_INTERVAL_SECONDS = 10
DEFAULT_MAX_CONCURRENCY = 4        # metrics_max_concurrency
DEFAULT_SAMPLE_TIMEOUT_SECONDS = 5  # metrics_sample_timeout_seconds
DEFAULT_RETRY_MAX = 1              # metrics_retry_max (初回 + 最大1回の再試行)
DEFAULT_RETRY_BACKOFF_MS = 500     # metrics_retry_backoff_ms (指数バックオフ基数)
# [今回追加] ワールド指標 (entity list / ディスク走査) は負荷軽減のため
# N 周回に 1 回だけ実行する (既定 6 = 10 秒間隔なら約 1 分毎)。
DEFAULT_WORLD_PROBE_EVERY = 6      # metrics_world_probe_interval_samples


def _read_properties_sync(server_dir: str) -> dict:
    """server.properties を key=value dict で読む (存在しなければ空 dict)。"""
    props: dict = {}
    path = os.path.join(server_dir, "server.properties")
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#") or line.startswith("!"):
                    continue
                if "=" not in line:
                    continue
                key, _, value = line.partition("=")
                props[key.strip()] = value.strip()
    except OSError:
        return {}
    return props


async def resolve_rcon_config(server_dir: str, server=None):
    """[第7回追加: F-16 / TSK-06 拡張] RCON 連携設定を解決する。無効・未設定なら None。

    - 全体設定 metrics_rcon_enabled (既定 true) で連携自体を無効化できる。
    - [TSK-06] server (MinecraftServer) が渡された場合は DB 値 (rcon_enabled /
      rcon_port / rcon_password) を優先し、未設定時のみ server.properties へ
      フォールバックする (再起動前のズレを DB 優先で吸収)。
    - server 未指定時は従来通り server.properties のみを読む (後方互換)。
    - パスワードは app 設定 metrics_rcon_password で上書き可能
      (server.properties に平文を置きたくない運用向け)。
    - 接続先は同一ホストのサーバープロセスを前提とし 127.0.0.1 に限定する。
    - パスワードはログ・DB・エラーメッセージへ一切出力しない。
    """
    enabled = await get_app_setting_bool("metrics_rcon_enabled", True)
    if not enabled:
        return None

    # [TSK-06] DB 値優先 (server 指定時)
    if server is not None:
        from services.server_properties import read_rcon_config_from_server
        db_cfg = read_rcon_config_from_server(server)
        if db_cfg is not None:
            override = (await get_app_setting("metrics_rcon_password") or "").strip()
            if override:
                return (db_cfg[0], db_cfg[1], override)
            return db_cfg
        # DB に無ければ properties フォールバックへ進む

    if not server_dir:
        return None
    props = await asyncio.to_thread(_read_properties_sync, server_dir)
    if (props.get("enable-rcon") or "").strip().lower() != "true":
        return None
    try:
        port = int(props.get("rcon.port") or "0")
    except (TypeError, ValueError):
        return None
    password = props.get("rcon.password") or ""
    override = (await get_app_setting("metrics_rcon_password") or "").strip()
    if override:
        password = override
    if not (1 <= port <= 65535) or not password:
        return None
    return ("127.0.0.1", port, password)


async def resolve_jmx_url(server_id: str) -> str:
    """[第7回追加: F-14] JMX 連携 URL を解決する。未設定なら空文字。

    - 全体設定 metrics_jmx_enabled (既定 false) で有効化。
    - metrics_jmx_url_{server_id} でサーバー個別の URL を優先設定でき、
      未設定時は共通の metrics_jmx_url を使う。
    - 接続先の loopback 制限は probe 側 (_is_loopback_url) で強制する。
    """
    enabled = await get_app_setting_bool("metrics_jmx_enabled", False)
    if not enabled:
        return ""
    per_server = (await get_app_setting(f"metrics_jmx_url_{server_id}") or "").strip()
    if per_server:
        return per_server
    return (await get_app_setting("metrics_jmx_url") or "").strip()

# proc.status → server_state への写像 (分析での稼働状態判定用)
_PROC_STATE_MAP = {
    "running": "running",
    "starting": "starting",
    "stopping": "stopping",
    "stopped": "stopped",
    "crashed": "crashed",
}


class MetricsCollector:
    def __init__(self):
        self._running = False
        self._task = None
        # [今回追加] サーバーごとのワールド指標間引きカウンタ
        self._world_counters: dict = {}

    async def start(self):
        self._running = True
        while self._running:
            # 収集間隔は毎周回 DB 設定を参照する (UI での変更が再起動なしに反映される)。
            interval = await get_app_setting_int(
                "metrics_interval_seconds", DEFAULT_INTERVAL_SECONDS
            )
            interval = max(1, interval)
            try:
                await self._collect()
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Metrics collection error: {e}")
            await asyncio.sleep(interval)

    def stop(self):
        self._running = False

    async def _collect(self):
        from database import AsyncSessionLocal
        from models import MinecraftServer
        from sqlalchemy import select

        # 収集パラメータを毎周回 DB 設定から読む (再起動不要)。
        max_concurrency = max(
            1, await get_app_setting_int("metrics_max_concurrency", DEFAULT_MAX_CONCURRENCY)
        )
        sample_timeout = max(
            1, await get_app_setting_int(
                "metrics_sample_timeout_seconds", DEFAULT_SAMPLE_TIMEOUT_SECONDS
            )
        )
        retry_max = max(
            0, await get_app_setting_int("metrics_retry_max", DEFAULT_RETRY_MAX)
        )
        backoff_ms = max(
            0, await get_app_setting_int("metrics_retry_backoff_ms", DEFAULT_RETRY_BACKOFF_MS)
        )
        world_every = max(
            1, await get_app_setting_int(
                "metrics_world_probe_interval_samples", DEFAULT_WORLD_PROBE_EVERY
            )
        )

        async with AsyncSessionLocal() as db:
            result = await db.execute(select(MinecraftServer))
            servers = result.scalars().all()
            server_meta = {s.id: s.status for s in servers}

        # セマフォで最大同時実行数を制限しつつ、サーバー単位で並行計測する。
        semaphore = asyncio.Semaphore(max_concurrency)

        async def _run(server):
            async with semaphore:
                try:
                    await self._collect_one(
                        server_id=server.id,
                        server_type=getattr(server, "server_type", "vanilla"),
                        db_status=server_meta.get(server.id, "stopped"),
                        server_dir=getattr(server, "directory", "") or "",
                        sample_timeout=float(sample_timeout),
                        retry_max=retry_max,
                        backoff_ms=backoff_ms,
                        world_every=world_every,
                        # [TSK-06] RCON 解決の DB 優先化のためサーバーレコードを渡す
                        server=server,
                    )
                except Exception as exc:  # noqa: BLE001
                    # 1 サーバーの失敗で周回全体を止めない。
                    logger.warning("metrics sample failed for %s: %s", server.id, exc)

        if servers:
            await asyncio.gather(*(_run(s) for s in servers))

    async def _collect_one(
        self,
        server_id: str,
        server_type: str,
        db_status: str,
        server_dir: str,
        sample_timeout: float,
        retry_max: int,
        backoff_ms: int,
        world_every: int,
        server=None,
    ):
        """1 サーバー分のサンプルを計測して保存する。"""
        from models import ServerMetric

        sampled_at = datetime.now(timezone.utc)
        started = asyncio.get_event_loop().time()

        cpu_percent = None
        memory_mb = None
        player_count = None
        player_max = None
        tps = None
        mspt = None
        tick_lag_ms = None
        tps_status = TPS_NOT_MEASURED
        error_code = None
        # [今回追加] ホスト / ワールド指標 (既定は全て NULL + not_measured)
        host = None
        entity_count = None
        world_size_mb = None
        world_probe_status = "not_measured"
        # [第7回追加: F-14/F-16] JVM / ワールド高度指標 (既定は NULL + not_measured)
        tile_entity_count = None
        loaded_chunks_count = None
        world_load_time_ms = None
        jvm_heap_used_mb = None
        jvm_heap_max_mb = None
        gc_time_ms = None
        jvm_status = "not_measured"
        jvm_error_code = None
        names_snapshot: List[str] = []

        proc = MinecraftManager.get(server_id)

        if proc is None:
            # プロセスを管理下に持たない場合はプロセス API を呼ばない。
            # DB 上 running 系なのにプロセスが無い = 到達不能として記録する。
            if db_status in ("running", "starting", "stopping"):
                server_state = "unreachable"
                collection_status = STATUS_UNREACHABLE
                error_code = ERR_PROCESS_MISSING
            else:
                server_state = "stopped"
                collection_status = STATUS_NOT_RUNNING
                error_code = ERR_PROCESS_NOT_RUNNING
        elif proc.status != "running":
            # 停止/起動中/停止中/クラッシュも状態サンプルとして記録する。
            server_state = _PROC_STATE_MAP.get(proc.status, proc.status or "unknown")
            collection_status = STATUS_NOT_RUNNING
            error_code = ERR_PROCESS_NOT_RUNNING
        else:
            server_state = "running"
            # CPU/メモリは既存の psutil ベースの実測値を使う。
            try:
                usage = proc.get_resource_usage()
                cpu_percent = usage.get("cpu")
                memory_mb = usage.get("memory_mb")
            except Exception as exc:  # noqa: BLE001
                logger.debug("resource usage failed for %s: %s", server_id, exc)

            probe = get_probe_for_server(server_type)

            # プレイヤー数は再試行 + 指数バックオフ付きで取得する。
            # 失敗時は 0 ではなく NULL + error_code で記録する。
            attempt = 0
            while True:
                count, maxp, p_status, p_err = await probe.probe_player_count_ex(
                    proc, timeout=sample_timeout
                )
                if p_err is None:
                    player_count = count
                    player_max = maxp
                    error_code = None
                    break
                error_code = p_err
                if attempt >= retry_max:
                    break
                attempt += 1
                await asyncio.sleep((backoff_ms / 1000.0) * (2 ** (attempt - 1)))

            # TPS / MSPT / tick lag を実測する (非対応なら not_supported)。
            tps, mspt, tick_lag_ms, tps_status, _tps_err = await probe.probe_tps(
                proc, timeout=sample_timeout
            )

            # [第3回追加: 改修1] プレイヤー名スナップショットの保持。
            # list 応答から名前だけを抽出し、ハッシュ化せず生のまま保持する。
            # 保持方針 (同意・保持・匿名化) は改修レポート §2 改修1 を参照。
            # [第3回追加: 改修1 / 第8回拡張: F-17, F-42] プレイヤー在席の記録。
            # list 応答から名前を抽出し、メモリ内一時スナップショットを更新。
            # 管理者が同意・有効化している場合のみ、後続のトランザクションで
            # ソルト付き SHA-256 ハッシュとして永続化する (平文は一切保存しない)。
            if player_count is not None:
                try:
                    names = await probe.probe_player_names(proc, timeout=sample_timeout)
                    names_snapshot = names or []
                    from services import player_presence
                    player_presence.record_names(server_id, names)
                except Exception as exc:  # noqa: BLE001
                    logger.debug("player presence snapshot failed for %s: %s", server_id, exc)

            # [今回追加: 改修3, 4] ホスト/ディスク/ネットワーク指標。
            # 計測は別スレッドで行い、失敗しても None + status で表現する。
            host = await probe_host_metrics(server_dir or None)

            # [今回追加: 改修5] ワールド指標は間引き実行 (負荷軽減)。
            counter = self._world_counters.get(server_id, 0) + 1
            self._world_counters[server_id] = counter
            # [第7回追加: F-16 / TSK-06 拡張] RCON 連携設定を解決し、拡張ワールドプローブで
            # Tile Entity / チャンク / ロード時間の取得を試みる。
            # [TSK-06] DB 値 (rcon_enabled / rcon_port / rcon_password) を優先し、
            # 未設定時のみ server.properties へフォールバックする。
            # 未設定時は値を捏造せず not_supported + 理由コードで記録する。
            rcon_cfg = await resolve_rcon_config(server_dir or "", server=server)
            if (counter - 1) % world_every == 0:
                (
                    entity_count,
                    tile_entity_count,
                    loaded_chunks_count,
                    world_load_time_ms,
                    world_probe_status,
                    _w_err,
                ) = await probe.probe_world_metrics_ex(
                    proc, timeout=sample_timeout, rcon=rcon_cfg
                )
                world_size_mb = await probe_world_size_mb(server_dir or None)

            # [第7回追加: F-14 / TSK-05 拡張] JVM Heap / GC 指標。
            # JMX (Jolokia / Prometheus) が設定済みなら従来経路を優先する。
            # 未設定時は [TSK-05] ローカル計測 (jcmd) をデフォルト経路として試みる
            # (ゼロコンフィグ)。Bedrock / プロセス未稼働 / jcmd 不在は従来通り
            # not_supported + 理由コードで記録する (値は捏造しない)。
            jmx_url = await resolve_jmx_url(server_id)
            if jmx_url:
                (
                    jvm_heap_used_mb,
                    jvm_heap_max_mb,
                    gc_time_ms,
                    jvm_status,
                    jvm_error_code,
                ) = await probe_jvm_metrics(jmx_url, timeout=sample_timeout)
            else:
                # [TSK-05] ローカル計測フォールバック (jcmd)。
                # Bedrock は JVM を持たないため対象外。プロセス稼働中かつ
                # java_path が解決できる場合のみ試みる。
                _is_bedrock = (server_type or "").lower() == "bedrock"
                _proc_running = proc is not None and getattr(proc, "status", "") == "running"
                _pid = getattr(proc, "pid", None) if _proc_running else None
                _java_hint = getattr(proc, "java_path", "") if _proc_running else ""
                if _is_bedrock or not _proc_running or _pid is None:
                    # 停止中は not_measured のまま (エラーにしない)
                    jvm_status = "not_measured" if not _proc_running else jvm_status
                    jvm_error_code = None if not _proc_running else jvm_error_code
                else:
                    (
                        jvm_heap_used_mb,
                        jvm_heap_max_mb,
                        gc_time_ms,
                        jvm_status,
                        jvm_error_code,
                    ) = await probe_jvm_metrics_local(
                        _pid, java_path_hint=_java_hint, timeout=sample_timeout
                    )

            if player_count is not None and cpu_percent is not None:
                collection_status = STATUS_OK
            elif player_count is None and cpu_percent is None:
                collection_status = STATUS_FAILED
            else:
                collection_status = STATUS_PARTIAL

        collected_at = datetime.now(timezone.utc)
        duration_ms = int((asyncio.get_event_loop().time() - started) * 1000)

        metric = ServerMetric(
            server_id=server_id,
            timestamp=sampled_at,
            sampled_at=sampled_at,
            collected_at=collected_at,
            duration_ms=duration_ms,
            cpu_percent=cpu_percent,
            memory_mb=memory_mb,
            player_count=player_count,
            player_max=player_max,
            tps=tps,
            mspt=mspt,
            tick_lag_ms=tick_lag_ms,
            host_cpu_percent=host.host_cpu_percent if host else None,
            host_memory_percent=host.host_memory_percent if host else None,
            disk_used_percent=host.disk_used_percent if host else None,
            disk_free_mb=host.disk_free_mb if host else None,
            disk_read_kbps=host.disk_read_kbps if host else None,
            disk_write_kbps=host.disk_write_kbps if host else None,
            net_sent_kbps=host.net_sent_kbps if host else None,
            net_recv_kbps=host.net_recv_kbps if host else None,
            io_wait_percent=host.io_wait_percent if host else None,
            entity_count=entity_count,
            tile_entity_count=tile_entity_count,
            world_size_mb=world_size_mb,
            loaded_chunks_count=loaded_chunks_count,
            # [第7回追加: F-14/F-16] JVM / ワールド高度指標。
            world_load_time_ms=world_load_time_ms,
            jvm_heap_used_mb=jvm_heap_used_mb,
            jvm_heap_max_mb=jvm_heap_max_mb,
            gc_time_ms=gc_time_ms,
            jvm_status=jvm_status,
            jvm_error_code=jvm_error_code,
            host_status=host.host_status if host else "not_measured",
            disk_status=host.disk_status if host else "not_measured",
            io_status=host.io_status if host else "not_measured",
            net_status=host.net_status if host else "not_measured",
            iowait_status=host.iowait_status if host else "not_measured",
            world_probe_status=world_probe_status,
            server_state=server_state,
            collection_status=collection_status,
            error_code=error_code,
            error_message=safe_error_message(error_code),
            tps_status=tps_status,
        )

        # (server_id, sampled_at) 一意制約に抵触した重複サンプルはスキップする。
        from database import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            try:
                db.add(metric)
                await db.commit()
            except IntegrityError:
                await db.rollback()
                logger.debug(
                    "duplicate metric sample skipped: server=%s sampled_at=%s",
                    server_id,
                    sampled_at.isoformat(),
                )
            except sqlite3.OperationalError as exc:
                await db.rollback()
                logger.warning("metric insert failed for %s: %s", server_id, exc)

            # [第8回追加: F-17/F-42] 同意が有効な場合のみソルト付き SHA-256 ハッシュを一時保存
            if names_snapshot:
                try:
                    from services import player_presence
                    await player_presence.record_names_persistent(
                        db, server_id, names_snapshot, sampled_at
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.debug("persistent player session hash recording failed for %s: %s", server_id, exc)
