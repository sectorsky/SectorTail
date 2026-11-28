# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Platform detection and environment adaptation utilities across Windows, generic Linux, and Android Termux.
JA: Windows、汎用Linux、およびAndroid Termux環境を跨ぐプラットフォーム検出・環境適応ユーティリティ。
"""

from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional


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


def memory_percent_safe() -> float | None:
    """
    EN: Retrieve overall system-wide memory utilization percentage across platforms safely, returning None if unavailable.
    JA: プラットフォーム横断でノード全体のメモリ使用率 (%) を安全に取得し、取得不能時は None を返す。
    """
    try:
        if is_termux():
            info = termux_memory_info()
            if info.get("total_mb", 0.0) <= 0.0:
                return None
            return float(info["percent"])
        try:
            import psutil  # type: ignore
        except Exception:  # noqa: BLE001
            return None
        return float(psutil.virtual_memory().percent)
    except Exception:  # noqa: BLE001
        return None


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


# ────────────────────────────────────────────────────────────
# EN: Cross-platform process CPU quota enforcement and detection
# JA: プラットフォーム横断のプロセス CPU 上限適用および方式検出
# ────────────────────────────────────────────────────────────

# EN: Track per-PID OS enforcement handles (cpulimit Popen, cgroup v2 leaf, Windows Job handle) for clean release.
# JA: 停止・強制終了時に確実に解放するため、PID ごとの OS 上限ハンドルを保持する。
_ACTIVE_CPU_QUOTA_HANDLES: dict[int, dict[str, Any]] = {}


def _find_writable_cgroup_v2_parent() -> Optional[Path]:
    """
    EN: Locate a writable Linux cgroup v2 parent directory capable of hosting a CPU-throttled leaf cgroup.
    JA: CPU コントローラによる帯域制限リーフを作成可能な書き込み権限付き Linux cgroup v2 親ディレクトリを探索する。
    """
    if not is_linux() or is_termux():
        return None
    cg_root = Path("/sys/fs/cgroup")
    if not (cg_root / "cgroup.controllers").exists():
        return None

    self_cg = cg_root
    cg_proc_text = _read_text_safe("/proc/self/cgroup") or ""
    for line in cg_proc_text.splitlines():
        if line.startswith("0::"):
            rel = line[3:].strip().lstrip("/")
            self_cg = (cg_root / rel) if rel else cg_root
            break

    candidates: list[Path] = []
    for cand in (self_cg.parent, cg_root / "sectortail", cg_root, self_cg):
        if cand not in candidates:
            candidates.append(cand)

    for cand in candidates:
        try:
            if not cand.is_dir() or not os.access(cand, os.W_OK):
                continue
            ctrl_text = _read_text_safe(str(cand / "cgroup.controllers")) or ""
            if "cpu" not in ctrl_text.split():
                continue
            subtree_path = cand / "cgroup.subtree_control"
            subtree_text = _read_text_safe(str(subtree_path)) or ""
            if "cpu" in subtree_text.split():
                return cand
            # EN: Cgroup v2 forbids enabling subtree controllers when the parent itself directly holds live PIDs.
            # JA: cgroup v2 の no-internal-processes 制約により、直接 PID を保持していないディレクトリのみ許可する。
            procs_text = (_read_text_safe(str(cand / "cgroup.procs")) or "").strip()
            if not procs_text and os.access(subtree_path, os.W_OK):
                return cand
        except OSError:
            continue
    return None


def _probe_windows_job_object_available() -> bool:
    """
    EN: Probe whether Win32 Job Object CPU rate hard-cap control is usable on the current Windows host.
    JA: 現在の Windows ホストで Win32 Job Object による CPU 使用率ハード上限 API が利用可能か検証する。
    """
    if not is_windows():
        return False
    windll = getattr(ctypes, "windll", None)
    kernel32 = getattr(windll, "kernel32", None) if windll else None
    if kernel32 is None:
        return False

    class _JobCpuRateInfo(ctypes.Structure):
        _fields_ = [
            ("ControlFlags", ctypes.c_uint32),
            ("CpuRate", ctypes.c_uint32),
        ]

    h_job = None
    try:
        h_job = kernel32.CreateJobObjectW(None, None)
        if not h_job:
            return False
        info = _JobCpuRateInfo(0x5, 10000)
        ok = bool(kernel32.SetInformationJobObject(h_job, 15, ctypes.byref(info), ctypes.sizeof(info)))
        return ok
    except Exception:  # noqa: BLE001
        return False
    finally:
        if h_job:
            try:
                kernel32.CloseHandle(h_job)
            except Exception:  # noqa: BLE001
                pass


def detect_cpu_quota_enforcement_mode() -> str:
    """
    EN: Detect whether this host can enforce hard OS CPU quotas ('os_hard_cap') or falls back to priority + watchdog ('priority_and_watchdog').
    JA: ホストが OS レベルのハード CPU 上限 ('os_hard_cap') を強制できるか、優先度調整+監視 ('priority_and_watchdog') になるかを判定する。
    """
    try:
        if is_windows():
            return "os_hard_cap" if _probe_windows_job_object_available() else "priority_and_watchdog"
        if is_linux() and not is_termux():
            if _find_writable_cgroup_v2_parent() is not None or shutil.which("cpulimit"):
                return "os_hard_cap"
            return "priority_and_watchdog"
        if shutil.which("cpulimit"):
            return "os_hard_cap"
    except Exception:  # noqa: BLE001
        pass
    return "priority_and_watchdog"


def _apply_windows_job_cpu_quota(pid: int, cpu_quota_percent: int) -> Optional[dict[str, Any]]:
    """
    EN: Bind target PID to a Win32 Job Object configured with hard CPU rate cap normalized by host core count.
    JA: 対象 PID を論理コア数で正規化したハード CPU 使用率上限付きの Win32 Job Object へ割り当てる。
    """
    windll = getattr(ctypes, "windll", None)
    kernel32 = getattr(windll, "kernel32", None) if windll else None
    if kernel32 is None:
        return None

    class _JobCpuRateInfo(ctypes.Structure):
        _fields_ = [
            ("ControlFlags", ctypes.c_uint32),
            ("CpuRate", ctypes.c_uint32),
        ]

    # EN: JobObject CpuRate scales across 1..10000 representing 0.01%..100% of total machine CPU capacity.
    # JA: Windows Job Object の CpuRate はマシン全コア合算に対する 0.01% 単位 (1..10000) で指定する。
    ncpu = _cpu_count_safe()
    rate_units = int(round((float(cpu_quota_percent) / float(ncpu)) * 100.0))
    rate_units = max(100, min(10000, rate_units))

    h_job = kernel32.CreateJobObjectW(None, None)
    if not h_job:
        return None
    h_proc = None
    try:
        info = _JobCpuRateInfo(0x5, rate_units)
        if not kernel32.SetInformationJobObject(h_job, 15, ctypes.byref(info), ctypes.sizeof(info)):
            kernel32.CloseHandle(h_job)
            return None
        # PROCESS_SET_QUOTA (0x0100) | PROCESS_TERMINATE (0x0001)
        h_proc = kernel32.OpenProcess(0x0101, False, int(pid))
        if not h_proc:
            kernel32.CloseHandle(h_job)
            return None
        if not kernel32.AssignProcessToJobObject(h_job, h_proc):
            kernel32.CloseHandle(h_proc)
            kernel32.CloseHandle(h_job)
            return None
        kernel32.CloseHandle(h_proc)
        return {"kind": "win_job", "handle": h_job}
    except Exception:  # noqa: BLE001
        if h_proc:
            try:
                kernel32.CloseHandle(h_proc)
            except Exception:  # noqa: BLE001
                pass
        try:
            kernel32.CloseHandle(h_job)
        except Exception:  # noqa: BLE001
            pass
        return None


def _apply_cgroup_v2_cpu_quota(pid: int, cpu_quota_percent: int) -> Optional[dict[str, Any]]:
    """
    EN: Move target PID into an isolated cgroup v2 leaf configured with cpu.max bandwidth throttling.
    JA: 対象 PID を cpu.max 帯域制御を設定した専用の cgroup v2 リーフへ移動して上限を適用する。
    """
    parent = _find_writable_cgroup_v2_parent()
    if parent is None:
        return None
    leaf = parent / f"sectortail-mc-{pid}"
    try:
        subtree_path = parent / "cgroup.subtree_control"
        subtree_text = _read_text_safe(str(subtree_path)) or ""
        if "cpu" not in subtree_text.split():
            subtree_path.write_text("+cpu\n", encoding="utf-8")
        leaf.mkdir(exist_ok=True)
        # EN: 100% equals 100000us per 100000us CFS period; 200% equals 200000us.
        # JA: CFS 基準周期 100000us に対して 100%=100000us、200%=200000us として設定する。
        quota_us = max(1000, int(cpu_quota_percent) * 1000)
        (leaf / "cpu.max").write_text(f"{quota_us} 100000\n", encoding="utf-8")
        (leaf / "cgroup.procs").write_text(f"{pid}\n", encoding="utf-8")
        return {"kind": "cgroup_v2", "path": str(leaf)}
    except OSError:
        try:
            if leaf.exists():
                leaf.rmdir()
        except OSError:
            pass
        return None


def apply_process_cpu_quota(pid: int, cpu_quota_percent: Optional[int]) -> str:
    """
    EN: Apply OS-level CPU quota to the given PID using hard cap primitives or priority lowering fallback.
    JA: 指定 PID に対しハード CPU 制限（またはフォールバックとして OS スケジューリング優先度低下）を適用する。
    """
    if not pid or pid <= 0 or cpu_quota_percent is None or cpu_quota_percent <= 0:
        return "none"

    release_process_cpu_quota(pid)

    if is_windows():
        handle = _apply_windows_job_cpu_quota(pid, int(cpu_quota_percent))
        if handle is not None:
            _ACTIVE_CPU_QUOTA_HANDLES[pid] = handle
            return "os_hard_cap"

    if is_linux() and not is_termux():
        handle = _apply_cgroup_v2_cpu_quota(pid, int(cpu_quota_percent))
        if handle is not None:
            _ACTIVE_CPU_QUOTA_HANDLES[pid] = handle
            return "os_hard_cap"

    cpulimit_bin = shutil.which("cpulimit")
    if cpulimit_bin:
        try:
            kwargs: dict[str, Any] = {
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL,
            }
            if not is_windows():
                kwargs["start_new_session"] = True
            proc = subprocess.Popen(
                [cpulimit_bin, "-p", str(int(pid)), "-l", str(int(cpu_quota_percent)), "-z"],
                **kwargs,
            )
            if proc.poll() is None:
                _ACTIVE_CPU_QUOTA_HANDLES[pid] = {"kind": "cpulimit", "proc": proc}
                return "os_hard_cap"
        except OSError:
            pass

    # EN: Fallback when hard CPU throttling is unavailable: lower scheduling priority alongside watchdog alerts.
    # JA: ハード制限が利用できない環境では OS 優先度低下と Watchdog 連続超過監視を組み合わせる。
    try:
        import psutil  # type: ignore

        p = psutil.Process(int(pid))
        if is_windows():
            p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        else:
            cur = p.nice()
            if isinstance(cur, (int, float)) and cur < 10:
                p.nice(10)
    except Exception:  # noqa: BLE001
        if not is_windows() and hasattr(os, "setpriority") and hasattr(os, "PRIO_PROCESS"):
            try:
                cur_prio = os.getpriority(os.PRIO_PROCESS, int(pid))
                if cur_prio < 10:
                    os.setpriority(os.PRIO_PROCESS, int(pid), 10)
            except OSError:
                pass

    _ACTIVE_CPU_QUOTA_HANDLES[pid] = {"kind": "priority"}
    return "priority_and_watchdog"


def release_process_cpu_quota(pid: Optional[int]) -> None:
    """
    EN: Release any OS CPU quota resources (cpulimit sidecar, cgroup v2 leaf, Windows Job handle) bound to PID.
    JA: 指定 PID に紐づく cpulimit 子プロセス、cgroup v2 リーフ、Windows Job ハンドル等の OS 資源を解放する。
    """
    if not pid or pid <= 0:
        return
    entry = _ACTIVE_CPU_QUOTA_HANDLES.pop(pid, None)
    if not entry:
        return
    kind = entry.get("kind")
    if kind == "cpulimit":
        proc = entry.get("proc")
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:  # noqa: BLE001
                try:
                    proc.kill()
                except Exception:  # noqa: BLE001
                    pass
    elif kind == "cgroup_v2":
        cg_path = entry.get("path")
        if cg_path:
            try:
                Path(cg_path).rmdir()
            except OSError:
                pass
    elif kind == "win_job":
        handle = entry.get("handle")
        if handle:
            windll = getattr(ctypes, "windll", None)
            kernel32 = getattr(windll, "kernel32", None) if windll else None
            if kernel32 is not None:
                try:
                    kernel32.CloseHandle(handle)
                except Exception:  # noqa: BLE001
                    pass
