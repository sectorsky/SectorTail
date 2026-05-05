"""
評価エンジンに渡す runtime 情報を組み立てるヘルパー。

- 対象サーバーのプロセス状態 (running / stopped / crashed 等)
- プレイヤー数 (ベストエフォート: ログから取れる場合のみ)
- ホスト負荷 (psutil)
- 最新メトリクス
- 最近のログ行 (ConsoleViewer 等のキャッシュがあれば取得)

[Fix ⑥] host_power_state を psutil から取得 (利用不可なら "unknown")。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


def build_runtime_state(server_id: Optional[str]) -> dict[str, Any]:
    """条件評価で参照する runtime 辞書を返す。"""
    state: dict[str, Any] = {"server_id": server_id or "", "metrics": {}, "recent_logs": []}

    metrics: dict[str, Any] = {}

    # ホスト負荷 (psutil 利用可)
    try:
        import psutil  # type: ignore

        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        disk = psutil.disk_usage("/")
        loadavg = (0.0, 0.0, 0.0)
        try:
            loadavg = psutil.getloadavg()  # type: ignore[attr-defined]
        except Exception:
            pass
        metrics.update({
            "host_cpu_percent": float(cpu or 0.0),
            "host_ram_percent": float(mem.percent or 0.0),
            "host_ram_free_mb": float(mem.available / (1024 * 1024)),
            "host_swap_percent": float(swap.percent or 0.0),
            "host_disk_percent": float(disk.percent or 0.0),
            "host_disk_free_gb": float(disk.free / (1024 ** 3)),
            "host_load_average": float(loadavg[0]) if loadavg else 0.0,
            "host_process_count": float(len(psutil.pids())),
            "host_uptime_minutes": _host_uptime_minutes(),
            "host_power_state": _power_state(),
        })
    except Exception as exc:  # noqa: BLE001
        logger.debug("psutil-based host metrics unavailable: %s", exc)

    # サーバー単位メトリクス
    if server_id:
        try:
            from services.minecraft import MinecraftManager  # 既存サービス

            proc = MinecraftManager.get(server_id)
            if proc:
                metrics["server_status"] = proc.status
                usage = proc.get_resource_usage() or {}
                metrics["mc_cpu_percent"] = float(usage.get("cpu") or 0.0)
                metrics["mc_memory_mb"] = float(usage.get("memory_mb") or 0.0)
                # TPS / MSPT などは将来 minecraft.py 側で実値が取れるようになったら入る。
                # 現時点では簡易デフォルトを 20.0 / 0.0 とする。
                metrics.setdefault("mc_tps", 20.0)
                metrics.setdefault("mc_mspt", 0.0)
                metrics.setdefault("mc_tick_lag_ms", 0.0)
                metrics.setdefault("mc_entity_count", 0)
                metrics.setdefault("mc_tile_entity_count", 0)
                metrics.setdefault("mc_world_size_gb", 0.0)
                # 最近のログ行 (read-only コピー)
                try:
                    logs = list(getattr(proc, "log_buffer", []) or [])[-50:]
                    if logs:
                        state["recent_logs"] = logs
                except Exception:
                    pass
                # オンラインプレイヤー数 (ログ末尾を簡易解析する場合のフォールバック)
                metrics.setdefault("player_count", _guess_player_count(state["recent_logs"]))
        except Exception as exc:  # noqa: BLE001
            logger.debug("server metrics resolve failed: %s", exc)

    state["metrics"] = metrics
    return state


def _host_uptime_minutes() -> float:
    try:
        import psutil  # type: ignore

        boot = psutil.boot_time()
        import time

        return max(0.0, (time.time() - boot) / 60.0)
    except Exception:
        return 0.0


def _power_state() -> str:
    """ホストの電源状態を psutil から推測する。

    Returns: "ac" | "battery" | "charging" | "low_power" | "unknown"
    """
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
    except Exception:
        return "unknown"


def _guess_player_count(logs: list[str]) -> int:
    """ベストエフォート: ログから「There are X of a max」的な行を拾う。"""
    if not logs:
        return 0
    import re

    pattern = re.compile(r"There are (\d+) of a max")
    for line in reversed(logs):
        m = pattern.search(line or "")
        if m:
            try:
                return int(m.group(1))
            except Exception:
                pass
    return 0


def resolve_target_servers(
    targets: dict[str, Any],
    profile_server_id: Optional[str],
    all_servers: list[Any],
) -> list[str]:
    """TargetSelector の dict 表現と全サーバー一覧から対象 server_id 群を解決する。"""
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
    """MinecraftServer に tags カラムが無い場合は server_type / status をタグとして扱う。"""
    tags: set[str] = set()
    for attr in ("server_type", "status"):
        v = getattr(server, attr, "")
        if v:
            tags.add(str(v))
    return tags
