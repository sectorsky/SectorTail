# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Runtime state resolver collecting server process status, player counts, host loads, and target scopes.
JA: サーバープロセス状態、プレイヤー数、ホスト負荷、および対象スコープを収集するランタイム状態解決モジュール。
"""

from __future__ import annotations

import logging
import os
import re
import time
from typing import Any, Optional

logger = logging.getLogger(__name__)


# ----------------------------------------------------------------------------
# サンプル間差分を取るための前回値キャッシュ
# (プロセス内シングルトンとして保持。並行呼び出しは想定しない。)
# ----------------------------------------------------------------------------
_LAST_DISK_IO: dict[str, Any] = {"ts": 0.0, "read_bytes": 0, "write_bytes": 0}
_LAST_NET_IO: dict[str, Any] = {
    "ts": 0.0,
    "bytes_sent": 0,
    "bytes_recv": 0,
    "errin": 0,
    "errout": 0,
    "dropin": 0,
    "dropout": 0,
}
_LAST_WORLD_SIZE: dict[str, dict[str, Any]] = {}  # server_id -> {"ts", "bytes"}
_LAST_PLAYER_COUNT: dict[str, int] = {}  # server_id -> last count


def build_runtime_state(server_id: Optional[str], *, read_only: bool = False) -> dict[str, Any]:
    """
    EN: Build dictionary of runtime state metrics used during automation condition evaluation.
    JA: オートメーション条件評価時に参照するランタイムメトリクス状態辞書を構築する。
    """
    state: dict[str, Any] = {
        "server_id": server_id or "",
        "metrics": {},
        "recent_logs": [],
        "online_players": [],
        "dependencies": {},
    }

    metrics: dict[str, Any] = {}

    # EN: Host metrics collection; bypass raw psutil calls on SELinux-restricted Termux using platform_utils fallbacks.
    # JA: ホスト負荷計測。Termux 等 SELinux 制限環境では platform_utils 側の代替手段を使用し、通常 OS では psutil を使用する。
    from core.platform_utils import (
        cpu_percent_safe,
        is_termux,
        psutil_disk_root,
        termux_disk_usage,
        termux_memory_info,
    )

    if is_termux():
        try:
            cpu_pct = cpu_percent_safe(interval=0.0)  # Termux 経路 (内部で termux_cpu_percent)
            mem_t = termux_memory_info()
            disk_t = termux_disk_usage()
            # プロセス数: /proc の他プロセスエントリ読み取りが拒否されるため 0.0 とする。
            metrics.update(
                {
                    "host_cpu_percent": float(cpu_pct),
                    "host_ram_percent": float(mem_t["percent"]),
                    "host_ram_free_mb": float(mem_t["available_mb"]),
                    "host_swap_percent": 0.0,
                    "host_disk_percent": float(disk_t["percent"]),
                    "host_disk_free_gb": float(disk_t["free_gb"]),
                    "host_load_average": 0.0,
                    "host_process_count": 0.0,
                    "host_uptime_minutes": _host_uptime_minutes(),
                    "host_power_state": _power_state(),
                }
            )
            # disk I/O / ネット帯域は /proc/diskstats / /proc/net/dev が
            # 非 root で読めないため Termux では取得しない。
        except Exception as exc:  # noqa: BLE001
            logger.debug("termux host metrics unavailable: %s", exc)
    else:
        try:
            import psutil  # type: ignore

            #  初回呼び出しが 0 を返す psutil の挙動を避けるため
            # interval を明示し、コア合算 / 100 超えが起きても 0–100 に正規化する。
            cpu = cpu_percent_safe(interval=0.1)
            mem = psutil.virtual_memory()
            swap = psutil.swap_memory()
            # EN: Resolve writable filesystem mount root cleanly across OSes (e.g. $PREFIX/$HOME on Termux, "/" otherwise).
            # JA: OS ごとの権限境界に応じて psutil_disk_root() で安全なディスク統計取得先パスを決定する。
            disk = psutil.disk_usage(psutil_disk_root())
            loadavg = (0.0, 0.0, 0.0)
            try:
                loadavg = psutil.getloadavg()  # type: ignore[attr-defined]
            except Exception:  # noqa: BLE001
                pass
            metrics.update(
                {
                    "host_cpu_percent": float(cpu or 0.0),
                    "host_ram_percent": float(mem.percent or 0.0),
                    "host_ram_free_mb": float(mem.available / (1024 * 1024)),
                    "host_swap_percent": float(swap.percent or 0.0),
                    "host_disk_percent": float(disk.percent or 0.0),
                    "host_disk_free_gb": float(disk.free / (1024**3)),
                    "host_load_average": float(loadavg[0]) if loadavg else 0.0,
                    "host_process_count": float(len(psutil.pids())),
                    "host_uptime_minutes": _host_uptime_minutes(),
                    "host_power_state": _power_state(),
                }
            )
            # EN: Skip mutating module-global differential counters when collecting read-only snapshots.
            # JA: 読み取り専用スナップショット収集時はモジュールグローバルな前回値キャッシュを更新しない。
            metrics.update(_sample_disk_io(read_only=read_only))
            metrics.update(_sample_net_io(read_only=read_only))
        except Exception as exc:  # noqa: BLE001
            logger.debug("psutil-based host metrics unavailable: %s", exc)

    # サーバー単位メトリクス
    if server_id:
        try:
            from services.minecraft import MinecraftManager  # 既存サービス

            proc = MinecraftManager.get(server_id)
            if proc:
                metrics["server_status"] = proc.status
                is_running = proc.status == "running"
                if getattr(proc, "last_exit_code", None) is not None:
                    metrics["last_exit_code"] = proc.last_exit_code

                # EN: Read real measured runtime telemetry from metrics cache only when active;
                # EN: omit unmeasured fields so missing-metric conditions evaluate to False cleanly.
                # JA: 稼働中サーバーのみ実測メトリクスキャッシュを参照し、未計測項目は欠測として扱い False 評価させる。
                if is_running:
                    usage = proc.get_resource_usage() or {}
                    metrics["mc_cpu_percent"] = float(usage.get("cpu") or 0.0)
                    metrics["mc_memory_mb"] = float(usage.get("memory_mb") or 0.0)
                    try:
                        from services.metrics_service import get_latest_metrics

                        live = get_latest_metrics(server_id)
                        for mk in (
                            "mc_tps",
                            "mc_mspt",
                            "mc_tick_lag_ms",
                            "mc_entity_count",
                            "mc_tile_entity_count",
                            "player_count",
                        ):
                            if live.get(mk) is not None:
                                metrics.setdefault(mk, live[mk])
                        metrics["player_count_measured"] = live.get("player_count") is not None
                        if live.get("world_size_gb") is not None:
                            metrics.setdefault("mc_world_size_gb", live["world_size_gb"])
                        if live.get("world_growth_mb") is not None:
                            metrics.setdefault("mc_world_growth_mb", live["world_growth_mb"])
                    except Exception:  # noqa: BLE001
                        pass

                # 最近のログ行 (read-only コピー)
                try:
                    logs = list(getattr(proc, "log_buffer", []) or [])[-50:]
                    if logs:
                        state["recent_logs"] = logs
                except Exception:  # noqa: BLE001
                    pass
                if is_running:
                    # オンラインプレイヤー数 (ログ末尾を簡易解析する場合のフォールバック)
                    if "player_count" not in metrics:
                        pc = _guess_player_count(state["recent_logs"])
                        metrics.setdefault("player_count", pc)
                    else:
                        pc = int(metrics["player_count"])
                    # EN: Prefer shared live player snapshot and log join/leave tracking without stale disconnected names.
                    # JA: 退出済みプレイヤーの残留を防ぐため共有ライブ状態と入退室ログ追跡を優先参照する。
                    tracked_players: set[str] = set()
                    try:
                        from services import player_presence
                        from services.automation_engine.state_tracker import AutomationStateTracker
                        from services.metrics_service import get_cached_player_snapshot

                        snap = get_cached_player_snapshot(server_id)
                        tracked = AutomationStateTracker.instance().get_tracked_online_players(server_id)
                        if snap is not None:
                            if pc == 0 or snap.get("count") == 0:
                                tracked_players = set()
                            else:
                                tracked_players = set(snap.get("names") or []) | tracked
                        else:
                            tracked_players = set(tracked)
                        if not tracked_players and pc > 0:
                            tracked_players = set(player_presence.get_recent_names(server_id))
                    except Exception:  # noqa: BLE001
                        pass
                    state["online_players"] = sorted(tracked_players)
                    # プレイヤー数変化量 (前回値との差分)
                    last_pc = _LAST_PLAYER_COUNT.get(server_id, pc)
                    metrics["player_count_change"] = pc - last_pc
                    if not read_only:
                        _LAST_PLAYER_COUNT[server_id] = pc
                    # ログから chunk loads/sec を推定
                    clps = _guess_chunk_loads_per_sec(state["recent_logs"])
                    if clps is not None:
                        metrics["mc_chunk_loads_per_sec"] = clps
                # ワールドフォルダのサイズ / 増加量
                ws_gb, wg_mb = _sample_world_size(server_id, getattr(proc, "server_dir", ""), read_only=read_only)
                if ws_gb is not None:
                    metrics["mc_world_size_gb"] = ws_gb
                if wg_mb is not None:
                    metrics["mc_world_growth_mb"] = wg_mb
        except Exception as exc:  # noqa: BLE001
            logger.debug("server metrics resolve failed: %s", exc)

    if "server_status" in metrics:
        state["server_status"] = metrics["server_status"]
    state["metrics"] = metrics
    return state


def _host_uptime_minutes() -> float:
    # EN: Read /proc/uptime directly on Termux where psutil.boot_time() triggers SELinux /proc/stat denials; use psutil elsewhere.
    # JA: Termux 環境では /proc/uptime から稼働時間を取得し、その他の環境では psutil.boot_time() を使用する。
    from core.platform_utils import is_termux

    if is_termux():
        try:
            with open("/proc/uptime", "r", encoding="utf-8") as f:
                first = f.readline().split()
            if first:
                return max(0.0, float(first[0]) / 60.0)
        except Exception:  # noqa: BLE001
            pass
        return 0.0

    try:
        import psutil  # type: ignore

        boot = psutil.boot_time()
        import time as _time

        return max(0.0, (_time.time() - boot) / 60.0)
    except Exception:  # noqa: BLE001
        return 0.0


def _power_state() -> str:
    """
    EN: Infer host power source state (ac, battery, charging, low_power, or unknown).
    JA: ホストの電源供給状態（ac、battery、charging、low_power、またはunknown）を推測する。
    """
    # EN: Termux lacks clean unprivileged battery introspection without external tools; return "unknown" there and use psutil elsewhere.
    # JA: Termux 環境では外部依存を避け "unknown" を返し、通常 OS では psutil で電源状態を判定する。
    from core.platform_utils import is_termux

    if is_termux():
        return "unknown"

    try:
        import psutil  # type: ignore

        battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
        if battery is None:
            # バッテリーなし = デスクトップ等 → AC 給電とみなす
            return "ac"
        if battery.power_plugged:
            return "charging" if battery.percent < 100 else "ac"
        if battery.percent <= 20:
            return "low_power"
        return "battery"
    except Exception:  # noqa: BLE001
        return "unknown"


def _sample_disk_io(*, read_only: bool = False) -> dict[str, float]:
    """
    EN: Sample disk I/O throughput in MB/s via counter differences over short sampling interval.
    JA: 短時間のサンプリング間隔におけるカウンタ差分からディスクI/Oスループット（MB/s）を計測する。
    """
    try:
        import psutil  # type: ignore

        c = psutil.disk_io_counters()
        if c is None:
            return {}
        now = time.time()
        last_ts = _LAST_DISK_IO.get("ts", 0.0)
        last_r = _LAST_DISK_IO.get("read_bytes", 0)
        last_w = _LAST_DISK_IO.get("write_bytes", 0)
        delta = max(0.001, now - last_ts) if last_ts > 0 else 1.0
        bps = ((c.read_bytes - last_r) + (c.write_bytes - last_w)) / delta if last_ts > 0 else 0.0
        if not read_only:
            _LAST_DISK_IO.update(ts=now, read_bytes=c.read_bytes, write_bytes=c.write_bytes)
        return {"host_disk_io_mbps": max(0.0, bps / (1024 * 1024))}
    except Exception:  # noqa: BLE001
        return {}


def _sample_net_io(*, read_only: bool = False) -> dict[str, float]:
    """
    EN: Sample network bandwidth throughput in Mbps via counter differences over short interval.
    JA: 短時間のインターバルにおけるカウンタ差分からネットワーク帯域スループット（Mbps）を計測する。
    """
    try:
        import psutil  # type: ignore

        c = psutil.net_io_counters()
        if c is None:
            return {}
        now = time.time()
        last = _LAST_NET_IO
        last_ts = last.get("ts", 0.0)
        delta = max(0.001, now - last_ts) if last_ts > 0 else 1.0
        if last_ts > 0:
            bps = ((c.bytes_sent - last["bytes_sent"]) + (c.bytes_recv - last["bytes_recv"])) / delta
            err_total = (
                (c.errin - last["errin"])
                + (c.errout - last["errout"])
                + (c.dropin - last["dropin"])
                + (c.dropout - last["dropout"])
            )
        else:
            bps = 0.0
            err_total = 0
        if not read_only:
            _LAST_NET_IO.update(
                ts=now,
                bytes_sent=c.bytes_sent,
                bytes_recv=c.bytes_recv,
                errin=c.errin,
                errout=c.errout,
                dropin=c.dropin,
                dropout=c.dropout,
            )
        # bps は bytes/sec → Mbps (= 8/1e6) に変換
        return {
            "host_net_bandwidth_mbps": max(0.0, bps * 8.0 / 1_000_000.0),
            "host_net_err_increment": float(err_total),
        }
    except Exception:  # noqa: BLE001
        return {}


def _sample_world_size(server_id: str, server_dir: str, *, read_only: bool = False) -> tuple[float | None, float | None]:
    """
    EN: Sample world directory total size in GB and incremental growth in MB since previous sample.
    JA: ワールドディレクトリの合計サイズ（GB）および前回計測からの増加量（MB）をサンプリングする。
    """
    if not server_dir:
        return None, None
    world_dir = os.path.join(server_dir, "world")
    if not os.path.isdir(world_dir):
        return None, None
    try:
        total = 0
        for root, _dirs, files in os.walk(world_dir):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
        gb = total / (1024**3)
        prev = _LAST_WORLD_SIZE.get(server_id)
        growth_mb = None
        if prev is not None:
            growth_mb = max(0.0, (total - prev["bytes"]) / (1024 * 1024))
        if not read_only:
            _LAST_WORLD_SIZE[server_id] = {"ts": time.time(), "bytes": total}
        return gb, growth_mb
    except Exception:  # noqa: BLE001
        return None, None


def _guess_player_count(logs: list[str]) -> int:
    """
    EN: Best-effort fallback parsing online player counts from both Java and Bedrock console list responses.
    JA: Java版 ('There are X of a max') および統合版 ('There are X/Y players online') の双方から在席人数を推定する。
    """
    if not logs:
        return 0
    pattern = re.compile(r"There are (\d+)(?:\s+of a max(?:\s+of\s+\d+)?|/\d+\s+players\s+online)")
    for line in reversed(logs):
        m = pattern.search(line or "")
        if m:
            try:
                return int(m.group(1))
            except Exception:  # noqa: BLE001
                pass
    return 0


_CHUNKS_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*chunks?\s*(?:loaded|/?\s*sec)", re.IGNORECASE)


def _guess_chunk_loads_per_sec(logs: list[str]) -> float | None:
    """直近ログから 'X chunks loaded/sec' 系の出力を拾い、最新の値を返す。"""
    if not logs:
        return None
    for line in reversed(logs):
        m = _CHUNKS_PATTERN.search(line or "")
        if m:
            try:
                return float(m.group(1))
            except Exception:  # noqa: BLE001
                continue
    return None


def resolve_target_servers(
    targets: dict[str, Any],
    profile_server_id: Optional[str],
    all_servers: list[Any],
) -> list[str]:
    """
    EN: Resolve candidate target server IDs matching TargetSelector rules against all active servers.
    JA: 全稼働サーバー一覧に対してTargetSelectorルールに合致する対象サーバーID群を解決する。
    """
    mode = (targets or {}).get("mode") or ("single" if profile_server_id else "all")
    if mode == "single":
        return [profile_server_id] if profile_server_id else []
    if mode == "list":
        return list((targets or {}).get("server_ids") or [])
    if mode == "all":
        return [s.id for s in all_servers]
    if mode == "tags":
        wanted = set((targets or {}).get("tags") or [])
        result: list[str] = []
        for s in all_servers:
            srv_tags = _server_tags(s)
            if wanted.intersection(srv_tags):
                result.append(s.id)
        return result
    if mode == "status":
        wanted = set((targets or {}).get("status") or [])
        return [s.id for s in all_servers if getattr(s, "status", "") in wanted]
    return []


def _server_tags(server: Any) -> set[str]:
    """
    EN: Return combined set of automated system tags and user-defined tags for a server instance.
    JA: サーバーインスタンスに紐づく自動システムタグおよびユーザー定義タグの統合集合を返す。
    """
    try:
        from .server_status_bridge import server_tags as _bridge_tags

        return _bridge_tags(server)
    except Exception:  # noqa: BLE001
        # フォールバック: 自動タグだけ
        tags: set[str] = set()
        for attr in ("server_type", "status"):
            v = getattr(server, attr, "")
            if v:
                tags.add(str(v))
        return tags
