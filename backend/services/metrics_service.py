# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Core metrics collection daemon polling server telemetry, writing database records, and triggering alerts.
JA: サーバーテレメトリを定期計測し、DB レコード保存およびアラート評価を統括するメトリクス基盤サービス。
"""

import asyncio
import os
import sqlite3
from datetime import datetime, timezone

from core.logging import get_logger
from sqlalchemy.exc import IntegrityError

from services.app_settings_helper import (
    get_app_setting,
    get_app_setting_bool,
    get_app_setting_int,
)
from services.metrics_probe import (
    ERR_PROCESS_MISSING,
    ERR_PROCESS_NOT_RUNNING,
    STATUS_FAILED,
    STATUS_NOT_RUNNING,
    STATUS_OK,
    STATUS_PARTIAL,
    STATUS_UNREACHABLE,
    TPS_NOT_MEASURED,
    get_probe_for_server,
    probe_host_metrics,
    probe_jvm_metrics,
    probe_jvm_metrics_local,
    probe_world_size_mb,
    safe_error_message,
)
from services.minecraft import MinecraftManager

logger = get_logger("tasks.metrics")

# DB 設定キーと既定値 (app_settings で上書き可能)
DEFAULT_INTERVAL_SECONDS = 10
DEFAULT_MAX_CONCURRENCY = 4  # metrics_max_concurrency
DEFAULT_SAMPLE_TIMEOUT_SECONDS = 5  # metrics_sample_timeout_seconds
DEFAULT_RETRY_MAX = 1  # metrics_retry_max (初回 + 最大1回の再試行)
DEFAULT_RETRY_BACKOFF_MS = 500  # metrics_retry_backoff_ms (指数バックオフ基数)
# EN: Throttle heavy world telemetry (entity listing / disk scan) to run once every N collection cycles.
# JA: 負荷抑制のためエンティティ走査・ディスク集計などの重いワールド指標を N 周回に 1 回へ間引く既定間隔。
DEFAULT_WORLD_PROBE_EVERY = 6  # metrics_world_probe_interval_samples

# EN: Volatile in-memory cache of the most recent telemetry sample per server for synchronous condition evaluation.
# JA: 条件評価層が同期的に参照できるよう各サーバーの最新テレメトリサンプルを保持する揮発性インメモリキャッシュ。
_LATEST_METRICS: dict[str, dict] = {}
_PREV_WORLD_SIZE_MB: dict[str, float] = {}


def get_latest_metrics(server_id: str) -> dict:
    """
    EN: Return a shallow copy of the most recently collected metrics snapshot for a server.
    JA: 指定サーバーの直近収集済みメトリクススナップショットの浅いコピーを返す。
    """
    if not server_id:
        return {}
    return dict(_LATEST_METRICS.get(server_id) or {})


def clear_latest_metrics(server_id: str) -> None:
    """
    EN: Clear cached telemetry snapshot for a server (used on process stop or test reset).
    JA: 指定サーバーのキャッシュ済みテレメトリスナップショットを消去する（停止時またはテスト初期化用）。
    """
    _LATEST_METRICS.pop(server_id, None)
    _PREV_WORLD_SIZE_MB.pop(server_id, None)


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
    """
    EN: Resolve RCON connection credentials for server, returning None if disabled or unconfigured.
    JA: サーバーの RCON 接続設定を解決し、無効または未設定の場合は None を返す。
    """
    enabled = await get_app_setting_bool("metrics_rcon_enabled", True)
    if not enabled:
        return None

    # EN: Prioritize server DB record values when resolving RCON settings.
    # JA: RCON設定の解決において、サーバーDBレコードの値を優先する。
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
    """
    EN: Resolve JMX connection endpoint URL for server, returning empty string if unconfigured.
    JA: サーバーの JMX 接続エンドポイント URL を解決し、未設定の場合は空文字を返す。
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
        # EN: Per-server cycle counters controlling world probe throttling interval.
        # JA: サーバー単位のワールド指標取得間引きカウンタ。
        self._world_counters: dict = {}

    async def start(self):
        self._running = True
        while self._running:
            # 収集間隔は毎周回 DB 設定を参照する (UI での変更が再起動なしに反映される)。
            interval = await get_app_setting_int("metrics_interval_seconds", DEFAULT_INTERVAL_SECONDS)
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

        from services.host_telemetry_buffer import record_host_sample

        try:
            await record_host_sample()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Host telemetry sampling failed: %s", exc)

        # 収集パラメータを毎周回 DB 設定から読む (再起動不要)。
        max_concurrency = max(1, await get_app_setting_int("metrics_max_concurrency", DEFAULT_MAX_CONCURRENCY))
        sample_timeout = max(
            1, await get_app_setting_int("metrics_sample_timeout_seconds", DEFAULT_SAMPLE_TIMEOUT_SECONDS)
        )
        retry_max = max(0, await get_app_setting_int("metrics_retry_max", DEFAULT_RETRY_MAX))
        backoff_ms = max(0, await get_app_setting_int("metrics_retry_backoff_ms", DEFAULT_RETRY_BACKOFF_MS))
        world_every = max(
            1, await get_app_setting_int("metrics_world_probe_interval_samples", DEFAULT_WORLD_PROBE_EVERY)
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
                        # EN: Pass server record to prioritize DB RCON settings.
                        # JA: DB上のRCON設定を優先解決するためサーバーレコードを渡す。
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
        """
        EN: Measure telemetry metrics for single server and persist record to database.
        JA: 単一サーバー分のテレメトリ指標を計測し、データベースへレコードを保存する。
        """
        from models import ServerMetric

        sampled_at = datetime.now(timezone.utc)
        started = asyncio.get_running_loop().time()

        cpu_percent = None
        memory_mb = None
        player_count = None
        player_max = None
        tps = None
        mspt = None
        tick_lag_ms = None
        tps_status = TPS_NOT_MEASURED
        error_code = None
        # EN: Default unset host/world telemetry fields until respective probes complete.
        # JA: ホスト/ワールド指標の既定値（未計測時 NULL / not_measured）。
        host = None
        entity_count = None
        world_size_mb = None
        world_probe_status = "not_measured"
        #  JVM / ワールド高度指標 (既定は NULL + not_measured)
        tile_entity_count = None
        loaded_chunks_count = None
        world_load_time_ms = None
        jvm_heap_used_mb = None
        jvm_heap_max_mb = None
        gc_time_ms = None
        jvm_status = "not_measured"
        jvm_error_code = None
        names_snapshot: List[str] = []  # noqa: F821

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
                count, maxp, p_status, p_err = await probe.probe_player_count_ex(proc, timeout=sample_timeout)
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
            tps, mspt, tick_lag_ms, tps_status, _tps_err = await probe.probe_tps(proc, timeout=sample_timeout)

            #  プレイヤー名スナップショットの保持。
            # list 応答から名前だけを抽出し、ハッシュ化せず生のまま保持する。
            # 保持方針 (同意・保持・匿名化) はプライバシー設定および保持ポリシー定義を参照。
            #  プレイヤー在席の記録。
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

            # ホスト/ディスク/ネットワーク指標。
            # 計測は別スレッドで行い、失敗しても None + status で表現する。
            host = await probe_host_metrics(server_dir or None)

            # ワールド指標は間引き実行 (負荷軽減)。
            counter = self._world_counters.get(server_id, 0) + 1
            self._world_counters[server_id] = counter
            # EN: Prioritize DB settings (rcon_enabled / rcon_port / rcon_password) falling back to server.properties.
            # JA: DB設定を優先し、未設定時のみ server.properties へフォールバックして取得を試みる。
            rcon_cfg = await resolve_rcon_config(server_dir or "", server=server)
            if (counter - 1) % world_every == 0:
                (
                    entity_count,
                    tile_entity_count,
                    loaded_chunks_count,
                    world_load_time_ms,
                    world_probe_status,
                    _w_err,
                ) = await probe.probe_world_metrics_ex(proc, timeout=sample_timeout, rcon=rcon_cfg)
                world_size_mb = await probe_world_size_mb(server_dir or None)

            # EN: JVM Heap and GC telemetry via JMX, or zero-config local jcmd probe fallback when unconfigured.
            # JA: JMX設定時はJMX経由、未設定時はゼロコンフィグのローカルjcmdプローブでヒープ・GC指標を取得する。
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
                # EN: Local JVM measurement probe fallback (jcmd) for active Java processes.
                # JA: 稼働中Javaプロセスに対するローカル計測（jcmd）フォールバック。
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
                    ) = await probe_jvm_metrics_local(_pid, java_path_hint=_java_hint, timeout=sample_timeout)

            if player_count is not None and cpu_percent is not None:
                collection_status = STATUS_OK
            elif player_count is None and cpu_percent is None:
                collection_status = STATUS_FAILED
            else:
                collection_status = STATUS_PARTIAL

        collected_at = datetime.now(timezone.utc)
        duration_ms = int((asyncio.get_running_loop().time() - started) * 1000)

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
            #  JVM / ワールド高度指標。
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

        # EN: Publish real measured telemetry (leaving unmeasured fields absent rather than fabricating defaults)
        # EN: so scheduler mc_perf and world condition rules inspect actual server state.
        # JA: スケジューラの mc_perf / ワールド条件評価が擬似値ではなく実測値のみを参照できるよう最新スナップショットを更新する。
        snapshot: dict = {
            "server_state": server_state,
            "tps_status": tps_status,
            "world_probe_status": world_probe_status,
        }
        if player_count is not None:
            snapshot["player_count"] = player_count
        if tps is not None:
            snapshot["mc_tps"] = tps
        if mspt is not None:
            snapshot["mc_mspt"] = mspt
        if tick_lag_ms is not None:
            snapshot["mc_tick_lag_ms"] = tick_lag_ms
        if entity_count is not None:
            snapshot["mc_entity_count"] = entity_count
        if tile_entity_count is not None:
            snapshot["mc_tile_entity_count"] = tile_entity_count
        if world_size_mb is not None:
            snapshot["world_size_mb"] = world_size_mb
            snapshot["world_size_gb"] = round(float(world_size_mb) / 1024.0, 4)
            prev_mb = _PREV_WORLD_SIZE_MB.get(server_id)
            if prev_mb is not None:
                growth_mb = max(0.0, float(world_size_mb) - prev_mb)
                snapshot["world_growth_mb"] = growth_mb
                snapshot["dimension_size_growth_mb"] = growth_mb
            _PREV_WORLD_SIZE_MB[server_id] = float(world_size_mb)
        _LATEST_METRICS[server_id] = snapshot

        # EN: Emit player transition events when player count drops to 0 or rises from 0.
        # JA: プレイヤー在席数が 0 との間で増減した際にスケジューライベントを発火する。
        if player_count is not None:
            try:
                from services.scheduler_engine.state_tracker import SchedulerStateTracker

                tr = SchedulerStateTracker.instance()
                prev_cnt = _LATEST_METRICS.get(f"__prev_players_{server_id}")
                prev_num = prev_cnt.get("count") if isinstance(prev_cnt, dict) else None
                if prev_num is not None:
                    if prev_num == 0 and player_count > 0:
                        tr.record_event(server_id, "player.join_from_empty")
                    elif prev_num > 0 and player_count == 0:
                        tr.record_event(server_id, "player.last_left")
                    if prev_num != player_count:
                        tr.record_event(server_id, "player.count_change")
                        try:
                            from services.event_bus import event_bus

                            event_bus.publish_sync(
                                "server_status",
                                "server.players_changed",
                                server_id=server_id,
                                payload={"player_count": player_count},
                            )
                        except Exception:  # noqa: BLE001
                            pass
                _LATEST_METRICS[f"__prev_players_{server_id}"] = {"count": player_count}
            except Exception:  # noqa: BLE001
                pass

        # (server_id, sampled_at) 一意制約に抵触した重複サンプルはスキップする。
        from database import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            try:
                db.add(metric)
                await db.commit()
                try:
                    from services.event_bus import event_bus

                    event_bus.publish_sync(
                        "metrics",
                        "metrics.sample",
                        server_id=server_id,
                        payload={
                            "cpu_percent": metric.cpu_percent,
                            "memory_mb": metric.memory_mb,
                            "player_count": player_count,
                            "tps": metric.tps,
                            "sampled_at": sampled_at.isoformat(),
                        },
                    )
                except Exception:  # noqa: BLE001
                    pass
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

            #  同意が有効な場合のみソルト付き SHA-256 ハッシュを一時保存
            if names_snapshot:
                try:
                    from services import player_presence

                    await player_presence.record_names_persistent(db, server_id, names_snapshot, sampled_at)
                except Exception as exc:  # noqa: BLE001
                    logger.debug("persistent player session hash recording failed for %s: %s", server_id, exc)
