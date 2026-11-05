"""
EN: Platform detection and environment adaptation utilities across Windows, generic Linux, and Android Termux.
JA: Windows、汎用Linux、およびAndroid Termux環境を跨ぐプラットフォーム検出・環境適応ユーティリティ。
"""

from __future__ import annotations

import os
import platform


def is_termux() -> bool:
    """
    EN: Check whether the current execution environment is Android Termux.
    JA: 現在の実行環境が Android Termux かどうかを判定する。
    """
    # EN: 1) Official environment variable set by Termux
    # JA: 1) Termux公式が設定する固有の環境変数
    if os.environ.get("TERMUX_VERSION"):
        return True

    # EN: 2) PREFIX environment variable points to Termux standard directory
    # JA: 2) PREFIX環境変数がTermuxの標準パスを指しているか
    prefix = os.environ.get("PREFIX", "")
    if prefix and "com.termux" in prefix:
        return True

    # EN: 3) Auxiliary check based on kernel release containing android
    # JA: 3) 補助判定: カーネルリリース名に android を含むか確認
    try:
        if platform.system().lower() == "linux":
            release = platform.release().lower()
            if "android" in release:
                return True
    except Exception:  # noqa: BLE001
        pass

    return False


def is_windows() -> bool:
    """
    EN: Check whether the host operating system is Windows.
    JA: ホストオペレーティングシステムが Windows かどうかを判定する。
    """
    return platform.system().lower() == "windows"


def is_linux() -> bool:
    """
    EN: Check whether the host operating system is Linux-based (including Termux).
    JA: ホストオペレーティングシステムが Linux 系 (Termux 含む) かどうかを判定する。
    """
    return platform.system().lower() == "linux"


def psutil_disk_root() -> str:
    """
    EN: Return the appropriate base directory path for psutil.disk_usage() queries.
    JA: psutil.disk_usage() に渡す基準ディレクトリパスを返す。
    """
    if is_termux():
        prefix = os.environ.get("PREFIX")
        if prefix and os.path.isdir(prefix):
            return prefix
        home = os.environ.get("HOME")
        if home and os.path.isdir(home):
            return home
        return "/"
    return "/"


# ────────────────────────────────────────────────────────────
# EN: Safe system metrics acquisition for Termux environments
# JA: Termux環境向けの安全なシステムメトリクス取得
# ────────────────────────────────────────────────────────────


def _read_first_line(path: str) -> str | None:
    """
    EN: Read the first line of a proc filesystem file, returning None on failure.
    JA: procファイルシステムの1行目を読み込み、失敗時は None を返す。
    """
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.readline()
    except (PermissionError, FileNotFoundError, OSError):
        return None


def _read_text_safe(path: str) -> str | None:
    """
    EN: Safely read the entire text of a file, returning None on failure.
    JA: ファイル全体のテキストを安全に読み込み、失敗時は None を返す。
    """
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except (PermissionError, FileNotFoundError, OSError):
        return None


# EN: Cached CPU metrics from the previous sample for self-process calculation.
# JA: 自プロセス基準のCPU使用率算出用前回サンプリング値キャッシュ。
_LAST_SELF_CPU: dict[str, float] = {"ts": 0.0, "utime": 0.0, "stime": 0.0}


# ────────────────────────────────────────────────────────────
# EN: Cross-platform CPU percentage normalization and clamping
# JA: プラットフォーム横断のCPU使用率正規化およびクランプ処理
# ────────────────────────────────────────────────────────────


def _cpu_count_safe() -> int:
    """
    EN: Safely retrieve the count of logical CPU cores (minimum 1 even under restricted environments).
    JA: 論理CPUコア数を安全に取得する (制限された環境下でも最低1を保証)。
    """
    try:
        n = os.cpu_count()
    except Exception:  # noqa: BLE001
        n = None
    if not n or n < 1:
        n = 1
    return int(n)


def clamp_cpu_percent(raw: float | int | None, *, ncpu: int | None = None) -> float:
    """
    EN: Normalize and clamp arbitrary CPU percentage values to the range [0.0, 100.0].
    JA: 任意のCPU使用率数値を [0.0, 100.0] の範囲に正規化およびクランプする。
    """
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return 0.0
    if v < 0.0:
        return 0.0
    if ncpu and ncpu > 1 and v > 100.0:
        v = v / float(ncpu)
    if v > 100.0:
        return 100.0
    return round(v, 2)


def cpu_percent_safe(interval: float = 0.1) -> float:
    """
    EN: Retrieve overall system-wide CPU utilization percentage across all platforms (0.0-100.0).
    JA: プラットフォーム横断でノード全体のCPU使用率 (0.0-100.0) を安全に取得する共通ヘルパー。
    """
    try:
        if is_termux():
            return clamp_cpu_percent(termux_cpu_percent())
        try:
            import psutil  # type: ignore
        except Exception:  # noqa: BLE001
            return 0.0
        try:
            val = psutil.cpu_percent(interval=max(0.0, float(interval)))
        except TypeError:
            val = psutil.cpu_percent()
        return clamp_cpu_percent(val, ncpu=_cpu_count_safe())
    except Exception:  # noqa: BLE001
        return 0.0


def process_cpu_percent_safe(pid: int, interval: float = 0.1) -> float:
    """
    EN: Retrieve per-process CPU utilization normalized against core count (0.0-100.0).
    JA: コア数に対して正規化されたプロセス単位のCPU使用率 (0.0-100.0) を安全に取得する。
    """
    if not pid:
        return 0.0
    try:
        if is_termux():
            return clamp_cpu_percent(termux_cpu_percent())
        try:
            import psutil  # type: ignore
        except Exception:  # noqa: BLE001
            return 0.0
        p = psutil.Process(pid)
        raw = p.cpu_percent(interval=max(0.0, float(interval)))
        ncpu = _cpu_count_safe()
        if ncpu > 1:
            raw = raw / float(ncpu)
        return clamp_cpu_percent(raw)
    except Exception:  # noqa: BLE001
        return 0.0


def termux_cpu_percent() -> float:
    """
    EN: Safely compute self-process CPU percentage under Android Termux using /proc/self/stat.
    JA: Android Termux 環境下で /proc/self/stat を用いて自プロセスのCPU使用率を安全に算出する。
    """
    stat_text = _read_first_line("/proc/self/stat")
    if not stat_text:
        return 0.0
    try:
        rparen = stat_text.rfind(")")
        if rparen < 0:
            return 0.0
        rest = stat_text[rparen + 2 :].split()
        utime = float(rest[11])
        stime = float(rest[12])
    except (ValueError, IndexError):
        return 0.0

    try:
        clk_tck = os.sysconf("SC_CLK_TCK") or 100
    except (ValueError, OSError):
        clk_tck = 100

    import time as _time

    now = _time.time()
    last_ts = _LAST_SELF_CPU.get("ts", 0.0)
    last_u = _LAST_SELF_CPU.get("utime", 0.0)
    last_s = _LAST_SELF_CPU.get("stime", 0.0)

    _LAST_SELF_CPU["ts"] = now
    _LAST_SELF_CPU["utime"] = utime
    _LAST_SELF_CPU["stime"] = stime

    if last_ts <= 0:
        return 0.0

    delta = max(0.001, now - last_ts)
    used_sec = ((utime - last_u) + (stime - last_s)) / float(clk_tck)
    try:
        ncpu = os.cpu_count() or 1
    except Exception:  # noqa: BLE001
        ncpu = 1
    percent = (used_sec / delta) / max(1, ncpu) * 100.0
    if percent < 0.0:
        return 0.0
    if percent > 100.0:
        return 100.0
    return round(percent, 2)


def termux_memory_info() -> dict[str, float]:
    """
    EN: Safely parse memory usage metrics from /proc/meminfo in Android Termux environments.
    JA: Android Termux 環境において /proc/meminfo から安全にメモリ使用状況を解析して返却する。
    """
    empty = {"total_mb": 0.0, "used_mb": 0.0, "available_mb": 0.0, "percent": 0.0}
    text = _read_text_safe("/proc/meminfo")
    if not text:
        return empty

    fields: dict[str, float] = {}
    for line in text.splitlines():
        parts = line.split(":", 1)
        if len(parts) != 2:
            continue
        key = parts[0].strip()
        val = parts[1].strip().split()
        if not val:
            continue
        try:
            fields[key] = float(val[0])
        except ValueError:
            continue

    total_kb = fields.get("MemTotal", 0.0)
    if total_kb <= 0:
        return empty
    avail_kb = fields.get("MemAvailable")
    if avail_kb is None:
        avail_kb = fields.get("MemFree", 0.0) + fields.get("Buffers", 0.0) + fields.get("Cached", 0.0)
    used_kb = max(0.0, total_kb - avail_kb)
    percent = (used_kb / total_kb) * 100.0 if total_kb > 0 else 0.0

    return {
        "total_mb": total_kb / 1024.0,
        "used_mb": used_kb / 1024.0,
        "available_mb": avail_kb / 1024.0,
        "percent": round(percent, 2),
    }


def termux_disk_usage() -> dict[str, float]:
    """
    EN: Safely compute storage disk usage metrics for Termux using os.statvfs.
    JA: os.statvfs を用いて Termux 環境向けのストレージディスク使用量を安全に算出する。
    """
    empty = {"total_gb": 0.0, "used_gb": 0.0, "free_gb": 0.0, "percent": 0.0}
    path = psutil_disk_root()
    try:
        st = os.statvfs(path)
    except (OSError, AttributeError):
        return empty

    block = st.f_frsize or st.f_bsize or 4096
    total = st.f_blocks * block
    free = st.f_bavail * block
    used = max(0, total - free)
    total_gb = total / (1024**3)
    used_gb = used / (1024**3)
    free_gb = free / (1024**3)
    percent = (used / total) * 100.0 if total > 0 else 0.0
    return {
        "total_gb": total_gb,
        "used_gb": used_gb,
        "free_gb": free_gb,
        "percent": round(percent, 2),
    }
