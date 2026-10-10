"""
評価エンジンに渡す runtime 情報を組み立てるヘルパー。

- 対象サーバーのプロセス状態 (running / stopped / crashed 等)
- プレイヤー数 (ベストエフォート: ログから取れる場合のみ)
- ホスト負荷 (psutil)
- 最新メトリクス
- 最近のログ行 (ConsoleViewer 等のキャッシュがあれば取得)

[Fix ⑥] host_power_state を psutil から取得 (利用不可なら "unknown")。

[追加修正]
  ・disk_io_mbps / net_bandwidth_mbps をサンプル間差分で算出。
  ・mc_chunk_loads_per_sec はログ末尾の "Chunks loaded" 系出力から算出。
  ・mc_world_growth_mb は前回サンプル時のフォルダサイズとの差分。
  ・player_count_change は state_tracker の継続値との差分。
  ・依存条件 (dependency.*) 用に runtime["dependencies"] を空マップで初期化し、
    呼び出し元 (scheduler_service) から差し替え可能にする。

[今回修正]
  ・resolve_target_servers の tags モードで使う _server_tags() を
    server_status_bridge.server_tags() に委譲し、ユーザー定義タグ (ServerTag)
    も対象にできるようにする。これにより、サーバー設定画面で手動追加した
    タグを「対象サーバー解決」「対象/除外サーバータグ評価」の両方で共通利用できる。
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


def build_runtime_state(server_id: Optional[str]) -> dict[str, Any]:
    """条件評価で参照する runtime 辞書を返す。"""
    state: dict[str, Any] = {
        "server_id": server_id or "",
        "metrics": {},
        "recent_logs": [],
        "dependencies": {},
    }

    metrics: dict[str, Any] = {}

    # ホスト負荷 (psutil 利用可)
    #
    # [不具合1 修正] Termux (Android) では /proc/stat / /proc/meminfo /
    #   /proc/diskstats / /proc/net/dev などの非 root 読み取りが SELinux で
    #   拒否され、psutil.cpu_percent() / virtual_memory() / disk_io_counters() /
    #   net_io_counters() が PermissionError を投げる。従来コードは外側の
    #   try/except Exception で拾ってはいたが、cpu_percent() の内部では
    #   ERROR ログが大量に出るので、Termux 判定時はそもそも psutil を呼ばず
    #   platform_utils.py の Termux 安全版ヘルパーを使う。
    #   Windows / Ubuntu では従来通り psutil を直接呼ぶため、挙動は完全に変わらない。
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

            # [不具合② 修正] 初回呼び出しが 0 を返す psutil の挙動を避けるため
            # interval を明示し、コア合算 / 100 超えが起きても 0–100 に正規化する。
            cpu = cpu_percent_safe(interval=0.1)
            mem = psutil.virtual_memory()
            swap = psutil.swap_memory()
            # [今回修正] Termux (Android) 対応:
            #   デバイスルート "/" は root 権限なしでは statvfs できない場合があり、
            #   disk_usage("/") が PermissionError/OSError を投げることがある。
            #   psutil_disk_root() は Termux では $PREFIX / $HOME を返すため、
            #   Windows / Ubuntu では従来通り "/" が使われ、挙動は変わらない。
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
            # 追加: disk I/O / ネット帯域 (サンプル間差分)
            metrics.update(_sample_disk_io())
            metrics.update(_sample_net_io())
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
                except Exception:  # noqa: BLE001
                    pass
                # オンラインプレイヤー数 (ログ末尾を簡易解析する場合のフォールバック)
                pc = _guess_player_count(state["recent_logs"])
                metrics.setdefault("player_count", pc)
                # プレイヤー数変化量 (前回値との差分)
                last_pc = _LAST_PLAYER_COUNT.get(server_id, pc)
                metrics["player_count_change"] = pc - last_pc
                _LAST_PLAYER_COUNT[server_id] = pc
                # ワールドフォルダのサイズ / 増加量
                ws_gb, wg_mb = _sample_world_size(server_id, getattr(proc, "server_dir", ""))
                if ws_gb is not None:
                    metrics["mc_world_size_gb"] = ws_gb
                if wg_mb is not None:
                    metrics["mc_world_growth_mb"] = wg_mb
                # ログから chunk loads/sec を推定
                clps = _guess_chunk_loads_per_sec(state["recent_logs"])
                if clps is not None:
                    metrics["mc_chunk_loads_per_sec"] = clps
        except Exception as exc:  # noqa: BLE001
            logger.debug("server metrics resolve failed: %s", exc)

    state["metrics"] = metrics
    return state


def _host_uptime_minutes() -> float:
    # [不具合1 修正] Termux では psutil.boot_time() が /proc/stat を参照して
    #   PermissionError になるため、/proc/uptime を直接読み (こちらは Android でも
    #   一般に読み取り可)、失敗時は 0.0 を返す。
    #   Windows / Ubuntu では従来通り psutil を使う。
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
    """ホストの電源状態を psutil から推測する。

    Returns: "ac" | "battery" | "charging" | "low_power" | "unknown"
    """
    # [不具合1 修正] Termux では psutil.sensors_battery() は未実装・例外になり
    #   やすい。termux-api のコマンドを直接呼べばバッテリ状態も取れるが、
    #   依存を増やさない方針のため Termux では "unknown" を返す。
    #   Windows / Ubuntu では従来通り psutil を使う (挙動変化なし)。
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


def _sample_disk_io() -> dict[str, float]:
    """psutil.disk_io_counters() からサンプル間差分で MB/s を算出する。"""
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
        _LAST_DISK_IO.update(ts=now, read_bytes=c.read_bytes, write_bytes=c.write_bytes)
        return {"host_disk_io_mbps": max(0.0, bps / (1024 * 1024))}
    except Exception:  # noqa: BLE001
        return {}


def _sample_net_io() -> dict[str, float]:
    """psutil.net_io_counters() からサンプル間差分で Mbps / err 増分を算出する。"""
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


def _sample_world_size(server_id: str, server_dir: str) -> tuple[float | None, float | None]:
    """ワールドフォルダのサイズを定期サンプリングし、GB と前回からの増加量(MB) を返す。"""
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
        _LAST_WORLD_SIZE[server_id] = {"ts": time.time(), "bytes": total}
        return gb, growth_mb
    except Exception:  # noqa: BLE001
        return None, None


def _guess_player_count(logs: list[str]) -> int:
    """ベストエフォート: ログから「There are X of a max」的な行を拾う。"""
    if not logs:
        return 0
    pattern = re.compile(r"There are (\d+) of a max")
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
    """サーバーに紐づくタグ集合 (自動 + ユーザー定義) を返す。

    [今回修正] server_status_bridge.server_tags() に委譲し、ServerTag テーブルの
    ユーザー定義タグも対象にする。タグの真実の出所を 1 箇所にまとめることで、
    含意ロジックの重複定義を防ぐ。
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
