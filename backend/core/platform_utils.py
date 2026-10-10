"""
プラットフォーム検出ユーティリティ
=====================================

[今回追加] Android Termux 対応。

Sector-Tail は元々 Windows / Ubuntu (汎用 Linux) 向けに作られており、
``platform.system().lower()`` が ``"windows"`` か否か、だけで分岐していた。

Termux (Android 上の Linux 互換環境) でも ``platform.system()`` は
``"Linux"`` を返すため、そのままでは Ubuntu 向けのコードパスに流れる。
しかし Termux には以下のような Ubuntu と異なる制約がある:

  1. **OS は Android**:
     一般 Linux ディストリビューションと異なり、``/etc`` や ``/usr`` は
     ``/data/data/com.termux/files/usr`` (``$PREFIX``) 配下に仮想的に配置される。
     また root 権限なしでは ``/`` (デバイスルート) の一部にアクセスできず、
     ``psutil.disk_usage("/")`` 等で権限エラーになり得る。

  2. **CPU アーキテクチャが ARM (aarch64 / armv7l 等)**:
     Adoptium API は Termux (Android) 用の JDK バイナリを配布していない。
     そのため、Termux 上で Java が必要な場合は ``pkg install openjdk-21``
     などで導入した ``$PREFIX/lib/jvm/...`` 配下の java を使う必要がある。

  3. **Bedrock Dedicated Server (公式) は動作しない**:
     公式 BDS は ``x86_64`` の Linux バイナリのみ配布されており、
     Android ARM 環境では実行できない。

  4. **psutil の一部 API が例外を投げやすい**:
     ``sensors_battery()`` / ``boot_time()`` / ``getloadavg()`` 等は
     Android カーネルの制約で情報が取れないことがある。
     さらに Android 10+ では SELinux によって ``/proc/stat`` / ``/proc/meminfo``
     など他プロセスの proc エントリの読み取りが root なしでは拒否され、
     ``psutil.cpu_percent()`` / ``psutil.virtual_memory()`` /
     ``psutil.disk_io_counters()`` / ``psutil.net_io_counters()`` 等が
     ``PermissionError: [Errno 13] Permission denied: '/proc/stat'``
     を投げて 500 エラーの原因になる。

本モジュールは「今 Termux 上で動いているか」を 1 箇所で判定する
``is_termux()`` を提供し、既存コードに Ubuntu と Termux の分岐を
混ぜることなく、後者だけを安全に差し替えられるようにする。

既存の Windows / Ubuntu 判定ロジックには一切変更を加えていない。
``is_termux()`` が False を返す限り、呼び出し側は従来通り
Ubuntu (汎用 Linux) として扱えばよい。
"""

from __future__ import annotations

import os
import platform


def is_termux() -> bool:
    """
    現在の実行環境が Android Termux かどうかを返す。

    判定方針:
      - Termux 固有の環境変数 ``TERMUX_VERSION`` があれば確実に Termux。
      - ``PREFIX`` 環境変数が ``/data/data/com.termux/files/usr`` を
        指している場合も Termux とみなす (bashrc 読み込み前のプロセス等)。
      - 上記が取れない場合の補助として、``platform.system()`` が Linux で
        ``os.uname()`` の ``release`` に ``android`` を含むかを見る。
        (WSL 等の誤検出を避けるため、あくまで補助条件)

    Returns:
        True  : Termux 環境
        False : Windows / 通常の Linux (Ubuntu 等) / macOS
    """
    # 1) Termux 公式が立てる環境変数
    if os.environ.get("TERMUX_VERSION"):
        return True

    # 2) $PREFIX が Termux の標準パスを指している
    prefix = os.environ.get("PREFIX", "")
    if prefix and "com.termux" in prefix:
        return True

    # 3) 補助: uname ベース
    try:
        if platform.system().lower() == "linux":
            release = platform.release().lower()
            if "android" in release:
                return True
    except Exception:  # noqa: BLE001
        pass

    return False


def is_windows() -> bool:
    """Windows かどうか (既存コードの可読性向上のためのショートカット)。"""
    return platform.system().lower() == "windows"


def is_linux() -> bool:
    """(Termux を含む) Linux 系かどうか。"""
    return platform.system().lower() == "linux"


def psutil_disk_root() -> str:
    """
    ``psutil.disk_usage()`` に渡す基準パスを返す。

    Windows / Ubuntu では従来通り ``/`` を返す。
    Termux ではデバイスルート ``/`` が権限エラーになり得るため、
    実際に読み書きが保証されている ``$PREFIX`` (= ``/data/data/com.termux/files/usr``)
    または ``$HOME`` を返す。

    Returns:
        str: ``psutil.disk_usage()`` の引数に使うパス
    """
    if is_termux():
        # $PREFIX があればそこ、なければ $HOME、それも無ければ "/"
        prefix = os.environ.get("PREFIX")
        if prefix and os.path.isdir(prefix):
            return prefix
        home = os.environ.get("HOME")
        if home and os.path.isdir(home):
            return home
        return "/"
    return "/"


# ---------------------------------------------------------------------------
# [不具合1 修正] Termux 安全版のシステムメトリクス取得
# ---------------------------------------------------------------------------
#
# Termux (Android 10+) では非 root 環境で /proc/stat / /proc/meminfo /
# /proc/diskstats / /proc/net/dev などの読み取りが SELinux で拒否される。
# その結果、psutil.cpu_percent() / psutil.virtual_memory() 等が
# PermissionError を投げて FastAPI 側で 500 が返る。
#
# 以下のヘルパーは Termux のときだけ「取れる範囲」で値を返し、
# 取れなければ 0.0 を返す (無理に取ろうとしない)。
# Windows / Ubuntu の呼び出し元は本ヘルパーを使わないため
# 従来の挙動 (psutil を直接叩く) は完全に維持される。
# ---------------------------------------------------------------------------


def _read_first_line(path: str) -> str | None:
    """/proc 系ファイルを 1 行だけ読む (失敗時 None)。"""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.readline()
    except (PermissionError, FileNotFoundError, OSError):
        return None


def _read_text_safe(path: str) -> str | None:
    """テキスト全量を読む (失敗時 None)。"""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except (PermissionError, FileNotFoundError, OSError):
        return None


# CPU 使用率算出用の前回値キャッシュ (自プロセス基準)
_LAST_SELF_CPU: dict[str, float] = {"ts": 0.0, "utime": 0.0, "stime": 0.0}


# ---------------------------------------------------------------------------
# [不具合② 修正] CPU 使用率を 0–100 に正規化する共通ヘルパー
# ---------------------------------------------------------------------------
#
# これまで psutil の生値 /proc/stat 合計 / Termux ユーティリティがそれぞれ
# 独立して値を返していたため:
#   - /proc/stat の cpu_total は全コア合算 → 100% を簡単に超える
#   - psutil.Process.cpu_percent() は「1 コア = 100%」基準で返すため
#     マルチコア環境では 100*ncpu を超え得る
#   - Termux は元から 0–100 で返しているが、共通クランプが無い
#
# 本ヘルパーで「取得 → コア数正規化 → 0–100 クランプ」を一箇所に集約し、
# OS 判定 (is_termux / is_windows / is_linux) は内部で完結する。
# Termux 分岐の既存挙動は変えず、Windows/Ubuntu の呼び出し元も
# これまで通り psutil を直接、あるいは新ヘルパー経由で得る。


def _cpu_count_safe() -> int:
    """論理 CPU コア数を安全に取得する (Termux でも 1 以上)。"""
    try:
        n = os.cpu_count()
    except Exception:  # noqa: BLE001
        n = None
    if not n or n < 1:
        n = 1
    return int(n)


def clamp_cpu_percent(raw: float | int | None, *, ncpu: int | None = None) -> float:
    """
    任意の CPU% を 0.0–100.0 にクランプする。

    引数 ``raw`` は:
      - ``/proc/stat`` 由来の **コア合算値** (100*ncpu を超えることがある)
      - ``psutil.cpu_percent()`` のシステム全体値 (通常 0–100)
      - ``psutil.Process.cpu_percent()`` のプロセス単体値 (1 コア=100% 基準)
    いずれのケースでも、最終的に [0, 100] に収める。

    ``ncpu`` を明示すると「コア合算値」をコア数で割って 0–100 に正規化する。
    指定しない場合はクランプのみ適用 (psutil 由来を想定)。
    """
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return 0.0
    if v < 0.0:
        return 0.0
    if ncpu and ncpu > 1 and v > 100.0:
        # コア合算値とみなしてコア数で正規化
        v = v / float(ncpu)
    if v > 100.0:
        return 100.0
    return round(v, 2)


def cpu_percent_safe(interval: float = 0.1) -> float:
    """
    プラットフォーム横断で「ノード全体の CPU 使用率 (0.0–100.0)」を返す共通ヘルパー。

    - Windows / Ubuntu (Linux) : psutil.cpu_percent() を interval 付きで実行
      (初回呼び出しが 0 を返す問題を避けるため、明示的に interval を渡す)
    - Termux : 自プロセス /proc/self/stat を使う termux_cpu_percent()

    どちらの経路も 0–100 に収める (Termux 側は元から + psutil 側もコア正規化 +
    クランプ適用)。例外・権限エラー時は 0.0 を返す。
    """
    try:
        if is_termux():
            return clamp_cpu_percent(termux_cpu_percent())
        # Windows / Ubuntu (通常 Linux)
        try:
            import psutil  # type: ignore
        except Exception:  # noqa: BLE001
            return 0.0
        # interval を必ず指定 (未指定時は初回 0 で表示が乱れる)
        try:
            val = psutil.cpu_percent(interval=max(0.0, float(interval)))
        except TypeError:
            # 古い psutil 互換
            val = psutil.cpu_percent()
        # psutil の値はマシン全体平均 (0-100) なので基本そのままクランプで十分
        return clamp_cpu_percent(val, ncpu=_cpu_count_safe())
    except Exception:  # noqa: BLE001
        return 0.0


def process_cpu_percent_safe(pid: int, interval: float = 0.1) -> float:
    """
    プロセス単位の CPU 使用率を 0–100 で返す安全実装。

    - Termux: psutil が権限拒否で死ぬため、自プロセスの値しか取れない
      (``termux_cpu_percent()`` の 0–100 をそのまま返す。サーバー子プロセス
      の値は Termux では原理的に取得不可なので、その代わりとして表示する)
    - Windows / Ubuntu: psutil.Process(pid).cpu_percent(interval) をコア数で
      正規化して 0–100 にクランプ。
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
        # psutil.Process.cpu_percent は 1 コア = 100% 基準。
        # これをコア数で正規化しないまま 100 でクランプすると、
        # 例えば 4 コア機で 350% を返すケースで 100% に張り付くため、
        # コア数で割って 0–100 の「マシン全体基準」に揃える。
        ncpu = _cpu_count_safe()
        if ncpu > 1:
            raw = raw / float(ncpu)
        return clamp_cpu_percent(raw)
    except Exception:  # noqa: BLE001
        return 0.0


def termux_cpu_percent() -> float:
    """
    Termux で安全に取得できる範囲の CPU 使用率 (0.0-100.0) を返す。

    /proc/stat は非 root では読めないため、代わりに自プロセスの
    /proc/self/stat の utime + stime をサンプリング間差分で計測し、
    CPU コア数で正規化した「本アプリの CPU 占有率」を返す。
    これで少なくとも 0 固定表示は避けられる。

    値が取れない場合は 0.0 を返し、例外は発生させない。
    """
    stat_text = _read_first_line("/proc/self/stat")
    if not stat_text:
        return 0.0
    try:
        # comm フィールドに空白が含まれ得るため ')' の後ろから解析
        rparen = stat_text.rfind(")")
        if rparen < 0:
            return 0.0
        rest = stat_text[rparen + 2 :].split()
        # utime = field 14, stime = field 15 (0-indexed だと rest[11], rest[12])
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
        # 初回は差分が取れないので 0 を返す (次回以降計算可能)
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
    Termux で安全に取得できる範囲のメモリ情報を返す。

    Returns:
        {
            "total_mb": float,
            "used_mb": float,
            "available_mb": float,
            "percent": float,
        }

    /proc/meminfo が読めない場合は全 0.0 を返し、例外は発生させない。
    Android ではプロセス自身の /proc/meminfo は通常読み取り可能。
    """
    empty = {"total_mb": 0.0, "used_mb": 0.0, "available_mb": 0.0, "percent": 0.0}
    text = _read_text_safe("/proc/meminfo")
    if not text:
        return empty

    fields: dict[str, float] = {}
    for line in text.splitlines():
        # 例: "MemTotal:       3865120 kB"
        parts = line.split(":", 1)
        if len(parts) != 2:
            continue
        key = parts[0].strip()
        val = parts[1].strip().split()
        if not val:
            continue
        try:
            fields[key] = float(val[0])  # kB 単位
        except ValueError:
            continue

    total_kb = fields.get("MemTotal", 0.0)
    if total_kb <= 0:
        return empty
    avail_kb = fields.get("MemAvailable")
    if avail_kb is None:
        # 古いカーネル用フォールバック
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
    Termux で安全に取得できる範囲のディスク使用量を返す。

    ``os.statvfs($PREFIX)`` を利用する (psutil.disk_usage() と違って
    Python 標準ライブラリで、Termux では権限問題が起きない)。

    Returns:
        {
            "total_gb": float,
            "used_gb": float,
            "free_gb": float,
            "percent": float,
        }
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
