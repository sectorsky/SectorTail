# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Telemetry probe adapter layer gathering CPU, memory, TPS, and world statistics across platforms.
JA: 各プラットフォームから CPU、メモリ、TPS、およびワールド指標を安全に収集するプローブアダプター層。
"""

import asyncio
import json
import os
import platform
import re
import shutil
import socket
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable, Dict, Optional, Sequence, Tuple

import psutil
from core.platform_utils import cpu_percent_safe, is_termux, memory_percent_safe

# ── collection_status / 各種ステータスの値 ──────────────────
STATUS_OK = "ok"  # 全指標を取得できた
STATUS_PARTIAL = "partial"  # 一部指標のみ取得できた
STATUS_FAILED = "failed"  # 指標を取得できなかった (一時的失敗)
STATUS_NOT_RUNNING = "not_running"  # プロセス非稼働のため計測しない (状態サンプル)
STATUS_UNREACHABLE = "unreachable"  # 稼働中のはずだがプロセスへ到達不能
# EN: Status when a metric is unsupported on the host OS or server edition (distinct from transient failures).
# JA: プラットフォームやエディション仕様上取得不能な場合のステータス（一時的失敗 failed と区別し理由付きで表示する）。
STATUS_NOT_SUPPORTED = "not_supported"
STATUS_NOT_MEASURED = "not_measured"  # 計測サイクル対象外 (例: ワールド指標の間引き周回)

# ── error_code の値 ───────────────────────────────────────
ERR_NONE = None
ERR_TIMEOUT = "timeout"
ERR_COMMAND_FAILED = "command_failed"
ERR_NOT_SUPPORTED = "not_supported"
ERR_PERMISSION_DENIED = "permission_denied"  # 将来の RCON アダプター等用
ERR_PROCESS_NOT_RUNNING = "process_not_running"
ERR_PROCESS_MISSING = "process_missing"
# EN: Error codes for host/world resource measurement constraints.
# JA: ホスト/ワールド指標計測制約向けのエラーコード群。
ERR_IO_UNSUPPORTED = "io_unsupported"  # Termux 等で I/O カウンタを読めない
ERR_PLATFORM_UNSUPPORTED = "platform_unsupported"  # OS が指標を提供しない (例: Windows の iowait)
ERR_MEASURE_FAILED = "measure_failed"
#  JMX / RCON / プラグイン連携用エラーコード。
ERR_JMX_NOT_CONFIGURED = "jmx_not_configured"  # JMX 連携が無効・未設定
ERR_JMX_HOST_NOT_ALLOWED = "jmx_host_not_allowed"  # SSRF 防止: localhost 以外を拒否
ERR_RCON_NOT_CONFIGURED = "rcon_not_configured"  # RCON が無効・未設定
# EN: Local JVM measurement tool (jcmd) is unavailable in environments like Termux without full JDK.
# JA: JMX未設定時のローカル計測（jcmd）が利用できない環境（Termux等）。
ERR_JCMD_UNAVAILABLE = "jcmd_unavailable"
ERR_CONNECTION_FAILED = "connection_failed"  # 連携先への TCP 接続失敗
ERR_AUTH_FAILED = "auth_failed"  # RCON 認証失敗
ERR_PLUGIN_MISSING = "plugin_missing"  # 対応プラグイン/MOD 未導入
ERR_PROTOCOL_ERROR = "protocol_error"  # 連携応答の解釈失敗            # psutil / ファイルシステム計測の失敗

# ── tps_status の値 (telemetry probe pipeline 維持) ─────────────────────────
TPS_MEASURED = "measured"
TPS_NOT_SUPPORTED = "not_supported"
TPS_TIMEOUT = "timeout"
TPS_ERROR = "error"
TPS_NOT_MEASURED = "not_measured"

# エラーメッセージはこの固定文言のみを使用する (秘密情報を含まない)。
# 例外文字列やコマンド出力 (パス・トークンを含み得る) をそのまま保存しない。
SAFE_ERROR_MESSAGES = {
    ERR_TIMEOUT: "metric collection timed out",
    ERR_COMMAND_FAILED: "failed to send command to server process",
    ERR_NOT_SUPPORTED: "metric is not supported on this server edition",
    ERR_PERMISSION_DENIED: "permission denied while collecting metric",
    ERR_PROCESS_NOT_RUNNING: "server process is not running",
    ERR_PROCESS_MISSING: "server process is not managed by this backend",
    ERR_IO_UNSUPPORTED: "io counters are not readable on this platform",
    ERR_PLATFORM_UNSUPPORTED: "metric is not provided by this operating system",
    ERR_MEASURE_FAILED: "failed to measure host metric",
    #  いずれも秘密情報 (パスワード・URL 内トークン) を含まない固定文言。
    ERR_JMX_NOT_CONFIGURED: "jmx integration is not configured",
    ERR_JMX_HOST_NOT_ALLOWED: "jmx endpoint must be on localhost",
    ERR_RCON_NOT_CONFIGURED: "rcon is not configured for this server",
    # EN: jcmd executable is not found in the environment.
    # JA: jcmd 実行ファイルが環境内に見つからない。
    ERR_JCMD_UNAVAILABLE: "the local JVM measurement tool (jcmd) is not available",
    ERR_CONNECTION_FAILED: "could not connect to the integration endpoint",
    ERR_AUTH_FAILED: "integration authentication failed",
    ERR_PLUGIN_MISSING: "a supporting plugin or mod is not installed",
    ERR_PROTOCOL_ERROR: "integration protocol error",
}


def safe_error_message(code: Optional[str]) -> str:
    """
    EN: Return sanitized fixed error message without secret information based on error code.
    JA: エラーコードから機密情報を含まない安全な固定エラー文言を返す。
    """
    if not code:
        return ""
    return SAFE_ERROR_MESSAGES.get(code, "metric collection failed")


def running_on_termux() -> bool:
    """
    EN: Check whether running in an Android Termux environment using unified platform detection.
    JA: 共通プラットフォーム判定ユーティリティを用いて Android Termux 環境で動作しているかを判定する。
    """
    return is_termux()


@dataclass
class ProbeResult:
    """
    EN: Single sample measurement result container where unavailable metrics are stored as None.
    JA: 1サンプル分の計測結果コンテナ。取得できない指標はNone（欠測）として保持する。
    """

    player_count: Optional[int] = None
    player_max: Optional[int] = None  # EN: Max connections from list response. / JA: list応答の最大接続数。
    tps: Optional[float] = None
    mspt: Optional[float] = None
    tick_lag_ms: Optional[float] = None
    # EN: World metrics indicators. / JA: ワールド指標。
    entity_count: Optional[int] = None
    tile_entity_count: Optional[int] = None  # 現行コンソール経由では常に None
    loaded_chunks_count: Optional[int] = None  # 同上 (capabilities で理由を公開)
    #  JVM / ワールド高度指標 (JMX / RCON / プラグイン連携)。
    jvm_heap_used_mb: Optional[float] = None
    jvm_heap_max_mb: Optional[float] = None
    gc_time_ms: Optional[float] = None
    world_load_time_ms: Optional[float] = None
    jvm_status: str = STATUS_NOT_MEASURED
    jvm_error_code: Optional[str] = None
    world_probe_status: str = STATUS_NOT_MEASURED
    player_status: str = STATUS_OK
    error_code: Optional[str] = None
    tps_status: str = TPS_NOT_MEASURED
    tps_error_code: Optional[str] = None


@dataclass
class HostMetrics:
    """
    EN: Host, disk, and network metrics measurement result container.
    JA: ホスト・ディスク・ネットワーク指標の計測結果コンテナ。
    """

    host_cpu_percent: Optional[float] = None
    host_memory_percent: Optional[float] = None
    disk_used_percent: Optional[float] = None
    disk_free_mb: Optional[float] = None
    disk_read_kbps: Optional[float] = None
    disk_write_kbps: Optional[float] = None
    net_sent_kbps: Optional[float] = None
    net_recv_kbps: Optional[float] = None
    io_wait_percent: Optional[float] = None
    host_status: str = STATUS_OK
    disk_status: str = STATUS_OK
    io_status: str = STATUS_OK
    net_status: str = STATUS_OK
    iowait_status: str = STATUS_OK


# ── コンソール出力の装飾除去 / Console Formatting Stripper ──────────
_RE_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b[@-Z\\-_]")
_RE_MC_SECTION = re.compile(r"§[0-9a-fk-orxA-FK-ORX]")


def strip_console_formatting(text: str) -> str:
    """
    EN: Strip ANSI terminal escape sequences and Minecraft section color codes from console text.
    JA: コンソール出力文字列から ANSI エスケープシーケンスおよび Minecraft カラーコード（§）を除去する。
    """
    if not text:
        return ""
    cleaned = _RE_ANSI_ESCAPE.sub("", text)
    return _RE_MC_SECTION.sub("", cleaned)


# ── ログ応答パターン ─────────────────────────────────────
_RE_PLAYERS_JAVA = re.compile(r"There are (\d+) of a max of (\d+) players online")
_RE_PLAYERS_BEDROCK = re.compile(r"There are (\d+)/(\d+) players online")
# Paper/Spigot: "TPS from last 1m, 5m, 15m: 19.98, 20.0, 20.0" (遅延時は *付き)
_RE_TPS_PAPER = re.compile(r"TPS from last 1m, 5m, 15m:\s*\*?([\d.]+)")
# 旧 Spigot/Bukkit: "Current TPS = 19.98"
_RE_TPS_LEGACY = re.compile(r"Current TPS = \*?([\d.]+)")
# Forge/NeoForge: "Overall: Mean tick time: 1.234 ms. Mean TPS: 20.0"
_RE_TPS_FORGE_OVERALL = re.compile(r"Overall\s*:\s*Mean tick time:\s*([\d.]+)\s*ms\.\s*Mean TPS:\s*([\d.]+)", re.I)
_RE_TPS_FORGE_DIM = re.compile(r"Mean tick time:\s*([\d.]+)\s*ms\.\s*Mean TPS:\s*([\d.]+)", re.I)
# EN: Match summary total line from Forge/NeoForge `forge entity list` output (e.g. "Total: 123").
# JA: Forge/NeoForge `forge entity list` 出力の合計行 ("Total: 123") に一致する正規表現。
_RE_FORGE_ENTITY_TOTAL = re.compile(r"Total:\s*(\d+)\s*$", re.I)
#  list 応答の名前列 (コロン以降のカンマ区切り) を抽出する。
_RE_PLAYER_NAMES = re.compile(r"players online\s*:?\s*(.*)$", re.I)
_RE_UNKNOWN_COMMAND = re.compile(r"Unknown or incomplete command|Unknown command|Incorrect argument", re.I)

#  spark プラグインの /spark tps 応答:
#   "TPS from last 5s, 10s, 1m, 5m, 15m: 20.0, 20.0, ..." (Paper 形式と別期間構成)
_RE_TPS_SPARK = re.compile(r"TPS from last [0-9a-z, ]*:\s*\*?([\d.]+)", re.I)
# EN: Match Paper/Purpur/Folia `/mspt` command responses (average MSPT across 5s, 1m, 5m triplets).
# JA: Paper/Purpur/Folia の `/mspt` コマンド応答（5秒/1分/5分の avg/min/max 3組形式）から平均 MSPT を抽出する。
_RE_MSPT_PAPER = re.compile(r"(?:◴|tick times[^:]*:)\s*([\d.]+)\s*/\s*[\d.]+\s*/\s*[\d.]+", re.I)
_RE_MSPT_TRIPLETS = re.compile(
    r"(?:^|[\s\]:◴])([\d.]+)\s*/\s*[\d.]+\s*/\s*[\d.]+\s*,\s*[\d.]+\s*/\s*[\d.]+\s*/\s*[\d.]+"
)
#  RCON/プラグイン連携応答の解析パターン (複数フォーマットを許容)。
#   spark 系: "Tile entities: 1,234" / "Loaded chunks: 567" / "World load time: 890 ms"
_RE_TE = re.compile(r"tile\s*entities\s*:\s*([\d,]+)", re.I)
_RE_CHUNKS = re.compile(r"loaded\s*chunks\s*:\s*([\d,]+)", re.I)
_RE_WLOAD = re.compile(r"world\s*load\s*time\s*:\s*([\d.]+)\s*ms", re.I)
#   Forge 系: "Dimension minecraft:overworld: 1234 chunks" (次元ごと → 合計)
_RE_FORGE_CHUNKS = re.compile(r"Dimension\s+\S+\s*:\s*([\d,]+)\s+chunks?", re.I)

MAX_TPS = 20.0
NOMINAL_TICK_MS = 50.0  # 20 TPS = 1 tick あたり 50ms


def _clamp_tps(value: float) -> float:
    return max(0.0, min(MAX_TPS, value))


_RE_LOG_HEADER_LINE = re.compile(r"^\[(?:\d{2}:\d{2}:\d{2}|\d{4}-\d{2}-\d{2})")


def parse_list_lines(lines: Sequence[str]) -> tuple[Optional[int], Optional[int], list[str]]:
    """
    EN: Parse online count, max players, and player names from Java single-line or Bedrock two-line `list` output.
    JA: Java 版 1 行形式および Bedrock 版 2 行形式の `list` コマンド出力から人数・最大人数・名前一覧を解析する。
    """
    cleaned_lines = [strip_console_formatting(str(ln or "")).strip() for ln in lines]
    for idx, line in enumerate(cleaned_lines):
        if not line:
            continue
        m = _RE_PLAYERS_JAVA.search(line) or _RE_PLAYERS_BEDROCK.search(line)
        if not m:
            continue
        count = int(m.group(1))
        maxp = int(m.group(2))
        if count == 0:
            return count, maxp, []
        nm = _RE_PLAYER_NAMES.search(line)
        if nm:
            tail = nm.group(1).strip()
            if tail:
                names = [n.strip() for n in tail.split(",") if n.strip() and not n.strip().isdigit()]
                return count, maxp, names
        for cand in cleaned_lines[idx + 1 :]:
            if not cand or _RE_LOG_HEADER_LINE.match(cand):
                continue
            names = [n.strip() for n in cand.split(",") if n.strip() and not n.strip().isdigit()]
            return count, maxp, names
        return count, maxp, []
    return None, None, []


def _tick_lag_from_mspt(mspt: Optional[float]) -> Optional[float]:
    """MSPT から tick lag (50ms 超過分) を算出する。"""
    if mspt is None:
        return None
    return max(0.0, mspt - NOMINAL_TICK_MS)


async def _capture_response(
    proc,
    command: str,
    timeout: float,
    matcher: Callable[[str], Optional[object]],
    poll_interval: float = 0.2,
):
    """
    EN: Send command to process and capture response matching matcher cleanly even past ring-buffer rotation.
    JA: プロセスにコマンドを送信し、2000行リングバッファローテーション後も漏れなくログバッファ応答を抽出する。
    """
    snapshot_fn = getattr(proc, "_snapshot_log_cursor", None)
    new_lines_fn = getattr(proc, "_get_new_log_lines", None)
    use_cursor = callable(snapshot_fn) and callable(new_lines_fn)
    cursor = snapshot_fn() if use_cursor else None
    before = len(proc.log_buffer)
    if not await proc.send_command(command):
        return None, ERR_COMMAND_FAILED
    deadline = time.monotonic() + max(0.2, timeout)
    while time.monotonic() < deadline:
        candidates = new_lines_fn(cursor) if use_cursor else proc.log_buffer[before:]
        for line in candidates:
            matched = matcher(strip_console_formatting(line))
            if matched is not None:
                return matched, None
        await asyncio.sleep(poll_interval)
    return None, ERR_TIMEOUT


# ── ホスト指標の収集 ──────────────────


def _sample_host_sync(server_dir: Optional[str]) -> HostMetrics:
    """
    EN: Synchronously sample host, disk, and network metrics within a worker thread.
    JA: ワーカースレッド内でホスト、ディスク、およびネットワーク指標を同期的に計測する。
    """
    out = HostMetrics()
    termux = running_on_termux()

    # EN: Acquire host CPU/memory via /proc helpers on Termux and via psutil elsewhere while isolating permission errors.
    # JA: Termux では /proc 系安全ヘルパー、他 OS では psutil を用い、権限エラーで計測全体が落ちないよう保護する。
    if termux:
        try:
            out.host_cpu_percent = cpu_percent_safe(interval=0.2)
        except Exception:  # noqa: BLE001
            out.host_cpu_percent = None
        try:
            out.host_memory_percent = memory_percent_safe()
        except Exception:  # noqa: BLE001
            out.host_memory_percent = None
    else:
        try:
            out.host_cpu_percent = float(psutil.cpu_percent(interval=0.2))
        except Exception:  # noqa: BLE001
            out.host_cpu_percent = None
        try:
            out.host_memory_percent = float(psutil.virtual_memory().percent)
        except Exception:  # noqa: BLE001
            out.host_memory_percent = None
    if out.host_cpu_percent is None and out.host_memory_percent is None:
        out.host_status = STATUS_FAILED

    # ディスク使用率 / 空き容量 (サーバーディレクトリ基準。shutil は全 OS 共通)
    try:
        usage = shutil.disk_usage(server_dir or ".")
        out.disk_used_percent = round(usage.used / usage.total * 100.0, 2) if usage.total else None
        out.disk_free_mb = round(usage.free / 1024 / 1024, 1)
    except Exception:  # noqa: BLE001
        out.disk_status = STATUS_FAILED

    # ディスク I/O / ネットワークカウンタ (0.5 秒の差分でレート化)
    io1 = net1 = None
    try:
        io1 = psutil.disk_io_counters()
    except Exception:  # noqa: BLE001  (Termux: PermissionError 等)
        io1 = None
    if io1 is None:
        out.io_status = STATUS_NOT_SUPPORTED if termux else STATUS_FAILED
    try:
        net1 = psutil.net_io_counters()
    except Exception:  # noqa: BLE001
        net1 = None
    if net1 is None:
        out.net_status = STATUS_NOT_SUPPORTED if termux else STATUS_FAILED

    if io1 is not None or net1 is not None:
        time.sleep(0.5)
        if io1 is not None:
            try:
                io2 = psutil.disk_io_counters()
                if io2 is None:
                    raise RuntimeError("disk counters unavailable")
                out.disk_read_kbps = round(max(0, io2.read_bytes - io1.read_bytes) / 1024 / 0.5, 1)
                out.disk_write_kbps = round(max(0, io2.write_bytes - io1.write_bytes) / 1024 / 0.5, 1)
            except Exception:  # noqa: BLE001
                out.io_status = STATUS_NOT_SUPPORTED if termux else STATUS_FAILED
        if net1 is not None:
            try:
                net2 = psutil.net_io_counters()
                if net2 is None:
                    raise RuntimeError("net counters unavailable")
                out.net_sent_kbps = round(max(0, net2.bytes_sent - net1.bytes_sent) / 1024 / 0.5, 1)
                out.net_recv_kbps = round(max(0, net2.bytes_recv - net1.bytes_recv) / 1024 / 0.5, 1)
            except Exception:  # noqa: BLE001
                out.net_status = STATUS_NOT_SUPPORTED if termux else STATUS_FAILED

    # IO wait (Linux 系のみ。Windows / Termux では指標自体が存在しない)
    if platform.system().lower() == "linux" and not termux:
        try:
            out.io_wait_percent = float(psutil.cpu_times_percent().iowait)
        except Exception:  # noqa: BLE001
            out.io_wait_percent = None
            out.iowait_status = STATUS_FAILED
    else:
        out.io_wait_percent = None
        out.iowait_status = STATUS_NOT_SUPPORTED

    return out


async def probe_host_metrics(server_dir: Optional[str]) -> HostMetrics:
    """
    EN: Probe host metrics asynchronously in a worker thread without raising exceptions on failure.
    JA: ワーカースレッドでホスト指標を非同期計測し、失敗時も例外をスローせずステータスとして返す。
    """
    try:
        return await asyncio.to_thread(_sample_host_sync, server_dir)
    except Exception:  # noqa: BLE001
        out = HostMetrics()
        out.host_status = STATUS_FAILED
        out.disk_status = STATUS_FAILED
        out.io_status = STATUS_FAILED
        out.net_status = STATUS_FAILED
        out.iowait_status = STATUS_FAILED
        return out


# ── ワールドサイズ (ファイルシステム計測) ──


def _dir_size_mb_sync(root: str) -> Optional[float]:
    """
    EN: Calculate total directory size in megabytes synchronously without following symbolic links.
    JA: シンボリックリンクを辿らずにディレクトリ配下の合計バイトサイズ（MB）を同期計算する。
    """
    total = 0
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, name))
            except OSError:
                continue
    return round(total / 1024 / 1024, 1)


async def probe_world_size_mb(server_dir: Optional[str]) -> Optional[float]:
    """
    EN: Sample world directory byte size in background thread, returning None on error.
    JA: 別スレッドでワールドディレクトリサイズ（MB）を計測し、失敗または未設定時は None を返す。
    """
    if not server_dir:
        return None
    try:
        return await asyncio.to_thread(_dir_size_mb_sync, server_dir)
    except Exception:  # noqa: BLE001
        return None


# ══════════════════════════════════════════════════════════════
#  RCON / JMX / プラグイン連携アダプター
#
# 設計方針:
#   - すべて標準ライブラリ (socket / struct / urllib) のみで実装し、
#     Windows / Ubuntu / Termux で同一コードパスを維持する (追加依存なし)。
#   - RCON は Source RCON プロトコル (little-endian int32 フレーム) を
#     直接実装する。パスワードはログ・DB・エラーメッセージへ一切出力しない。
#   - JMX は Jolokia (HTTP/JSON) または Prometheus エクスポータの
#     テキスト形式を loopback アドレス限定で読む (SSRF 防止)。
#   - 接続不能・未設定・プラグイン未導入では値を捏造せず、
#     None + 理由コード (error_code) を返す。
# ══════════════════════════════════════════════════════════════

_RCON_TYPE_AUTH = 3
_RCON_TYPE_COMMAND = 2
_RCON_MAX_PACKET_BYTES = 4096
_JMX_MAX_RESPONSE_BYTES = 1024 * 1024
_JMX_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _rcon_packet(req_id: int, ptype: int, payload: str) -> bytes:
    """Source RCON パケット (長さ + id + type + payload + 終端) を組み立てる。"""
    body = struct.pack("<ii", req_id, ptype) + payload.encode("utf-8") + b"\x00\x00"
    return struct.pack("<i", len(body)) + body


def _rcon_recv_exact(sock: socket.socket, nbytes: int) -> bytes:
    data = b""
    while len(data) < nbytes:
        chunk = sock.recv(nbytes - len(data))
        if not chunk:
            raise ConnectionError("rcon connection closed")
        data += chunk
    return data


def rcon_execute_sync(
    host: str, port: int, password: str, command: str, timeout: float
) -> Tuple[Optional[str], Optional[str]]:
    """
    EN: Execute single RCON console command synchronously returning response string and error code.
    JA: RCON 経由で単一コマンドを同期実行し、例外を送出せず (応答, エラーコード) を返す。
    """
    io_timeout = max(0.5, timeout)
    # EN: Map any TCP handshake error (including Windows SYN retransmit timeouts) to connection failure, reserving ERR_TIMEOUT for post-connect I/O waits.
    # JA: Windows の SYN 再送タイムアウトを含む TCP 接続確立失敗は接続エラーとし、確立後の送受信遅延のみをタイムアウトとして区別する。
    try:
        sock = socket.create_connection((host, port), timeout=io_timeout)
    except OSError:
        return None, ERR_CONNECTION_FAILED

    try:
        with sock:
            sock.settimeout(io_timeout)
            sock.sendall(_rcon_packet(1, _RCON_TYPE_AUTH, password))
            (length,) = struct.unpack("<i", _rcon_recv_exact(sock, 4))
            if length < 10 or length > _RCON_MAX_PACKET_BYTES:
                return None, ERR_PROTOCOL_ERROR
            body = _rcon_recv_exact(sock, length)
            if struct.unpack("<i", body[:4])[0] == -1:
                return None, ERR_AUTH_FAILED
            sock.sendall(_rcon_packet(2, _RCON_TYPE_COMMAND, command))
            (length,) = struct.unpack("<i", _rcon_recv_exact(sock, 4))
            if length < 10 or length > _RCON_MAX_PACKET_BYTES:
                return None, ERR_PROTOCOL_ERROR
            body = _rcon_recv_exact(sock, length)
            if struct.unpack("<i", body[:4])[0] == -1:
                return None, ERR_AUTH_FAILED
            return body[8:-2].decode("utf-8", errors="replace"), None
    except socket.timeout:
        return None, ERR_TIMEOUT
    except (ConnectionRefusedError, ConnectionError, OSError):
        return None, ERR_CONNECTION_FAILED
    except Exception:  # noqa: BLE001
        return None, ERR_PROTOCOL_ERROR


async def rcon_execute(
    host: str, port: int, password: str, command: str, timeout: float
) -> Tuple[Optional[str], Optional[str]]:
    """
    EN: Asynchronous wrapper executing RCON command without blocking asyncio event loop.
    JA: イベントループをブロックせずに RCON コマンドを実行する非同期ラッパー関数。
    """
    return await asyncio.to_thread(rcon_execute_sync, host, int(port), password, command, float(timeout))


def parse_advanced_metrics(text: str) -> Dict[str, Optional[float]]:
    """RCON/プラグイン応答テキストから高度ワールド指標を抽出する純粋関数。

    対応フォーマット:
      - spark 系: "Tile entities: 1,234" / "Loaded chunks: 567" /
        "World load time: 890 ms"
      - Forge 系: "Dimension minecraft:overworld: 1234 chunks" (次元合計)
    見つからない指標は None のまま (捏造しない)。
    """
    out: Dict[str, Optional[float]] = {
        "tile_entity_count": None,
        "loaded_chunks_count": None,
        "world_load_time_ms": None,
    }
    text = strip_console_formatting(text)
    if not text:
        return out
    m = _RE_TE.search(text)
    if m:
        out["tile_entity_count"] = float(m.group(1).replace(",", ""))
    m = _RE_CHUNKS.search(text)
    if m:
        out["loaded_chunks_count"] = float(m.group(1).replace(",", ""))
    m = _RE_WLOAD.search(text)
    if m:
        out["world_load_time_ms"] = float(m.group(1))
    if out["loaded_chunks_count"] is None:
        chunks = [float(x.replace(",", "")) for x in _RE_FORGE_CHUNKS.findall(text)]
        if chunks:
            out["loaded_chunks_count"] = float(sum(chunks))
    return out


def _is_loopback_url(url: str) -> bool:
    """
    EN: Verify whether destination JMX URL resolves strictly to loopback address preventing SSRF.
    JA: SSRF 攻撃を防止するため、JMX 接続先 URL がループバックアドレスに解決されるかを検証する。
    """
    try:
        host = urllib.parse.urlparse(url).hostname or ""
    except Exception:  # noqa: BLE001
        return False
    return host.lower() in _JMX_LOOPBACK_HOSTS


def _http_get_sync(url: str, timeout: float) -> Tuple[Optional[str], Optional[str]]:
    """HTTP GET (同期)。応答は 1MB に制限し、例外は投げない。"""
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json, text/plain"})
        with urllib.request.urlopen(req, timeout=max(0.5, timeout)) as resp:
            data = resp.read(_JMX_MAX_RESPONSE_BYTES)
        return data.decode("utf-8", errors="replace"), None
    except urllib.error.URLError:
        return None, ERR_CONNECTION_FAILED
    except Exception:  # noqa: BLE001
        return None, ERR_PROTOCOL_ERROR


def parse_jolokia_memory(payload: str) -> Dict[str, Optional[float]]:
    """
    EN: Extract heap memory usage in megabytes from Jolokia java.lang:type=Memory response.
    JA: Jolokia の java.lang:type=Memory MBean 応答から Heap 使用量（MB）を抽出する。
    """
    out: Dict[str, Optional[float]] = {"jvm_heap_used_mb": None, "jvm_heap_max_mb": None}
    try:
        usage = (json.loads(payload).get("value") or {}).get("HeapMemoryUsage") or {}
        used, mx = usage.get("used"), usage.get("max")
        if isinstance(used, (int, float)):
            out["jvm_heap_used_mb"] = round(used / 1024 / 1024, 1)
        if isinstance(mx, (int, float)):
            out["jvm_heap_max_mb"] = round(mx / 1024 / 1024, 1)
    except Exception:  # noqa: BLE001
        pass
    return out


def parse_jolokia_gc_time(payload: str) -> Optional[float]:
    """
    EN: Sum total collection time in milliseconds across all collectors from Jolokia GC response.
    JA: Jolokia の GarbageCollector 応答から全コレクタの CollectionTime 合計時間（ms）を算出する。
    """
    try:
        value = json.loads(payload).get("value") or {}
        total, found = 0.0, False
        for _name, attrs in value.items():
            ct = (attrs or {}).get("CollectionTime")
            if isinstance(ct, (int, float)):
                total += float(ct)
                found = True
        return total if found else None
    except Exception:  # noqa: BLE001
        return None


def parse_prometheus_jvm(text: str) -> Dict[str, Optional[float]]:
    """Prometheus JMX エクスポータ形式から JVM 指標を抽出する純粋関数。

    jvm_memory_used_bytes{area="heap"} / jvm_memory_max_bytes{area="heap"} /
    jvm_gc_collection_seconds_sum を解釈する (gc_time_ms は累積ミリ秒)。
    """
    used = mx = gc = None
    try:
        for line in text.splitlines():
            if not line or line.startswith("#"):
                continue
            if line.startswith("jvm_memory_used_bytes") and 'area="heap"' in line:
                used = (used or 0.0) + float(line.rsplit(" ", 1)[1])
            elif line.startswith("jvm_memory_max_bytes") and 'area="heap"' in line:
                mx = (mx or 0.0) + float(line.rsplit(" ", 1)[1])
            elif line.startswith("jvm_gc_collection_seconds_sum"):
                gc = (gc or 0.0) + float(line.rsplit(" ", 1)[1]) * 1000.0
    except Exception:  # noqa: BLE001
        return {"jvm_heap_used_mb": None, "jvm_heap_max_mb": None, "gc_time_ms": None}
    conv = lambda v: round(v / 1024 / 1024, 1) if v is not None else None  # noqa: E731
    return {
        "jvm_heap_used_mb": conv(used),
        "jvm_heap_max_mb": conv(mx),
        "gc_time_ms": round(gc, 1) if gc is not None else None,
    }


# ── jcmd ローカル計測プローブ / jcmd Local JVM Telemetry Probe ──────────────────────────
# EN: Zero-config fallback to query running JVM via jcmd <pid> PerfCounter.print for heap and GC metrics.
# JA: JMX未設定時のゼロコンフィグ計測として、起動中のJVMに対して jcmd <pid> PerfCounter.print を実行しヒープとGC情報を取得する。
# 追加インストール・ポート開放・認証設定は一切不要 (ゼロコンフィグ)。
# 実行は読み取り専用 (PerfCounter.print) のみ許可し、他サブコマンドは使わない。


def _resolve_jcmd(java_path_hint: str = "") -> Optional[str]:
    """
    EN: Locate jcmd diagnostic binary path in bundled JDK directory or system PATH.
    JA: 同梱 JDK の bin ディレクトリまたはシステム PATH から jcmd 実行バイナリを解決する。
    """
    is_win = platform.system().lower() == "windows"
    jcmd_name = "jcmd.exe" if is_win else "jcmd"
    if java_path_hint and os.path.isfile(java_path_hint):
        candidate = os.path.join(os.path.dirname(os.path.abspath(java_path_hint)), jcmd_name)
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)
    found = shutil.which(jcmd_name)
    if found:
        return os.path.abspath(found)
    return None


def _parse_jcmd_perf_counter(text: str) -> Dict[str, Optional[float]]:
    """jcmd PerfCounter.print の出力から JVM 指標を抽出する純粋パーサ。

    抽出対象:
      - ヒープ使用量 (MB): sun.gc.generation.*.space.*.capacity.used 等の合算
      - ヒープ最大 (MB): sun.gc.generation.*.space.*.maxCapacity 等の合算
      - GC 累積時間 (ms): sun.gc.collector.*.invocations × 各 collector の time
        を sun.os.hrt.ticksPerSecond / sun.os.hrt.frequency で秒換算
    見つからない指標は None のまま (捏造しない)。
    """
    out: Dict[str, Optional[float]] = {
        "jvm_heap_used_mb": None,
        "jvm_heap_max_mb": None,
        "gc_time_ms": None,
    }
    if not text:
        return out

    used_total = 0.0
    max_total = 0.0
    gc_tick_total = 0.0
    ticks_per_sec: Optional[float] = None

    # key=value 行を走査
    for line in text.splitlines():
        line = line.strip()
        if not line or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"')
        try:
            num = float(value)
        except (TypeError, ValueError):
            continue

        # ヒープ使用量 / 最大 (各 generation/space の合算)
        if re.search(r"sun\.gc\..*\.capacity\.used$", key) or re.search(r"sun\.gc\..*\.used$", key):
            used_total += num
        if re.search(r"sun\.gc\..*\.maxCapacity$", key) or re.search(r"sun\.gc\..*\.capacity\.max$", key):
            max_total += num
        # メタスペースもヒープに含める
        if re.search(r"sun\.gc\.metaspace\.capacity\.used$", key):
            pass  # 上の used 正規表現で拾われる
        if re.search(r"sun\.gc\.metaspace\.maxCapacity$", key):
            pass  # 上の maxCapacity 正規表現で拾われる

        # GC 累積時間 (tick 単位)
        if re.search(r"sun\.gc\.collector\..*\.time$", key):
            gc_tick_total += num

        # 1秒あたりの tick 数 (環境により ticksPerSecond / frequency のどちらか)
        if key in ("sun.os.hrt.ticksPerSecond", "sun.os.hrt.frequency"):
            ticks_per_sec = num

    if used_total > 0:
        out["jvm_heap_used_mb"] = round(used_total / 1024 / 1024, 1)
    if max_total > 0:
        out["jvm_heap_max_mb"] = round(max_total / 1024 / 1024, 1)
    if gc_tick_total > 0 and ticks_per_sec and ticks_per_sec > 0:
        out["gc_time_ms"] = round(gc_tick_total / ticks_per_sec * 1000.0, 1)
    return out


async def probe_jvm_metrics_local(
    pid: int,
    java_path_hint: str = "",
    timeout: float = 3.0,
):
    """EN: Local JVM measurement via jcmd PerfCounter.print.
    JA: jcmd PerfCounter.print によるローカル JVM 計測。

    JMX 未設定時のデフォルト経路。対象は SectorTail が spawn した PID のみ
    (外部からの PID 指定・パス指定は API 引数にしない)。

    戻り値: (jvm_heap_used_mb, jvm_heap_max_mb, gc_time_ms, status, error_code)
      - jcmd 不在: not_supported + ERR_JCMD_UNAVAILABLE
      - タイムアウト / プロセス不在 / exit code != 0: STATUS_FAILED + 各 error_code
      - 成功: STATUS_OK + None
    """
    jcmd = _resolve_jcmd(java_path_hint)
    if not jcmd:
        return None, None, None, STATUS_NOT_SUPPORTED, ERR_JCMD_UNAVAILABLE

    try:
        proc = await asyncio.create_subprocess_exec(
            jcmd,
            str(pid),
            "PerfCounter.print",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _stderr = await asyncio.wait_for(proc.communicate(), timeout=max(0.5, timeout))
        if proc.returncode != 0:
            return None, None, None, STATUS_FAILED, ERR_COMMAND_FAILED
        vals = _parse_jcmd_perf_counter(stdout.decode("utf-8", errors="replace"))
        if all(v is None for v in vals.values()):
            return None, None, None, STATUS_FAILED, ERR_PROTOCOL_ERROR
        return (
            vals["jvm_heap_used_mb"],
            vals["jvm_heap_max_mb"],
            vals["gc_time_ms"],
            STATUS_OK,
            None,
        )
    except asyncio.TimeoutError:
        return None, None, None, STATUS_FAILED, ERR_TIMEOUT
    except (OSError, ProcessLookupError):
        return None, None, None, STATUS_FAILED, ERR_PROCESS_NOT_RUNNING
    except Exception:  # noqa: BLE001
        return None, None, None, STATUS_FAILED, ERR_MEASURE_FAILED


def jcmd_local_available(java_path_hint: str = "") -> bool:
    """
    EN: Determine whether local JVM diagnostics (jcmd) is available on current host system.
    JA: 現在のホスト環境においてローカル JVM 計測（jcmd）が利用可能であるかを判定する。
    """
    return _resolve_jcmd(java_path_hint) is not None


async def probe_jvm_metrics(jmx_url: str, timeout: float):
    """
    EN: Sample JVM telemetry metrics (heap memory, GC duration) via configured JMX bridge.
    JA: 設定された JMX 連携ブリッジ経由で JVM テレメトリ指標（Heap メモリ、GC 時間）を取得する。
    """
    if not jmx_url:
        return None, None, None, STATUS_NOT_SUPPORTED, ERR_JMX_NOT_CONFIGURED
    if not _is_loopback_url(jmx_url):
        return None, None, None, STATUS_NOT_SUPPORTED, ERR_JMX_HOST_NOT_ALLOWED
    if jmx_url.rstrip("/").endswith("/metrics") or "prometheus" in jmx_url:
        text, err = await asyncio.to_thread(_http_get_sync, jmx_url, float(timeout))
        if err is not None:
            return None, None, None, STATUS_FAILED, err
        vals = parse_prometheus_jvm(text or "")
    else:
        base = jmx_url.rstrip("/")
        mem_payload, err = await asyncio.to_thread(_http_get_sync, f"{base}/read/java.lang:type=Memory", float(timeout))
        if err is not None:
            return None, None, None, STATUS_FAILED, err
        vals = parse_jolokia_memory(mem_payload or "")
        gc_payload, gc_err = await asyncio.to_thread(
            _http_get_sync, f"{base}/read/java.lang:type=GarbageCollector,name=*", float(timeout)
        )
        if gc_err is None:
            vals["gc_time_ms"] = parse_jolokia_gc_time(gc_payload or "")
    if all(v is None for v in vals.values()):
        return None, None, None, STATUS_FAILED, ERR_PROTOCOL_ERROR
    return (
        vals["jvm_heap_used_mb"],
        vals["jvm_heap_max_mb"],
        vals["gc_time_ms"],
        STATUS_OK,
        None,
    )


class MetricsProbe:
    """
    EN: Abstract base metrics probe class encapsulating edition-specific telemetry collection logic.
    JA: エディション固有のテレメトリ収集仕様をカプセル化するメトリクスプローブの基底抽象クラス。
    """

    #: TPS 計測に使用するコマンド。None = TPS 非対応エディション。
    tps_command: Optional[str] = None
    #: EN: Secondary TPS command to try if primary tps_command is unknown on that build.
    #: JA: 既定の TPS コマンドが不明と応答された場合に試みるフォールバックコマンド。
    fallback_tps_command: Optional[str] = None
    #: EN: Optional command queried to collect MSPT when tps_command reports only TPS.
    #: JA: tps_command 応答に MSPT が含まれない場合に追加で MSPT を取得するコマンド。
    mspt_command: Optional[str] = None
    #: EN: Command used to query active entity count, or None when unsupported.
    #: JA: エンティティ数取得に使用するコマンド。非対応エディションでは None。
    entity_command: Optional[str] = None

    def _match_player(self, line: str):
        """
        EN: Extract active player count and maximum player slots from list command output.
        JA: list コマンド出力から在席プレイヤー数および最大参加スロット数を抽出する。
        """
        line = strip_console_formatting(line)
        m = _RE_PLAYERS_JAVA.search(line) or _RE_PLAYERS_BEDROCK.search(line)
        if m:
            return int(m.group(1)), int(m.group(2))
        return None

    async def probe_player_count_ex(self, proc, timeout: float, *, rcon=None):
        """
        EN: Return tuple of player count, max players, probe status, and error code (preferring RCON when configured).
        JA: プレイヤー数、最大プレイヤー数、プローブステータス、およびエラーコードのタプルを返す（RCON設定時は優先）。
        """
        if rcon is not None:
            host, port, password = rcon
            text, rerr = await rcon_execute(host, port, password, "list", timeout)
            if rerr is None and text:
                count, maxp, _names = parse_list_lines(text.splitlines())
                if count is not None:
                    return count, maxp, STATUS_OK, None
        result, err = await _capture_response(proc, "list", timeout, self._match_player)
        if err is None:
            count, maxp = result
            return count, maxp, STATUS_OK, None
        status = STATUS_FAILED if err == ERR_COMMAND_FAILED else STATUS_PARTIAL
        return None, None, status, err

    async def probe_player_count(self, proc, timeout: float):
        """
        EN: Return player count tuple with backwards compatibility for legacy probe callers.
        JA: 以前のプローブ呼び出し元との後方互換性を保ち、プレイヤー数タプルを返す。
        """
        count, _maxp, status, err = await self.probe_player_count_ex(proc, timeout)
        return count, status, err

    def _match_tps(self, line: str):
        """
        EN: Extract TPS and MSPT metrics from server response line string.
        JA: サーバーコンソール応答文字列から TPS および MSPT 指標数値を抽出する。
        """
        line = strip_console_formatting(line)
        if _RE_UNKNOWN_COMMAND.search(line):
            return "UNSUPPORTED"
        m = _RE_TPS_PAPER.search(line) or _RE_TPS_LEGACY.search(line) or _RE_TPS_SPARK.search(line)
        if m:
            return (_clamp_tps(float(m.group(1))), None)
        m = _RE_TPS_FORGE_OVERALL.search(line) or _RE_TPS_FORGE_DIM.search(line)
        if m:
            mspt = float(m.group(1))
            return (_clamp_tps(float(m.group(2))), mspt)
        return None

    def _match_mspt(self, line: str):
        """
        EN: Extract average MSPT in milliseconds from Paper-style `/mspt` console output.
        JA: Paper 系の `/mspt` コンソール応答から平均 MSPT（ミリ秒）を抽出する。
        """
        line = strip_console_formatting(line)
        if _RE_UNKNOWN_COMMAND.search(line):
            return "UNSUPPORTED"
        m = _RE_MSPT_PAPER.search(line) or _RE_MSPT_TRIPLETS.search(line)
        if m:
            return float(m.group(1))
        return None

    def _match_player_names(self, line: str):
        """
        EN: Extract active player usernames list from list command response string.
        JA: list コマンド応答文字列から在席プレイヤー名リストを抽出する。
        """
        line = strip_console_formatting(line)
        m = self._match_player(line)
        if m is None:
            return None
        nm = _RE_PLAYER_NAMES.search(line)
        if not nm:
            return []
        raw = nm.group(1).strip()
        if not raw:
            return []
        return [n.strip() for n in raw.split(",") if n.strip()]

    async def probe_player_names(self, proc, timeout: float, *, rcon=None):
        """
        EN: Return list of active player names preferring RCON `list`, supporting both Java 1-line and Bedrock 2-line output.
        JA: RCON `list` を優先しつつ、Java 1行形式・Bedrock 2行形式の双方に対応して在席プレイヤー名配列を返す。
        """
        if rcon is not None:
            host, port, password = rcon
            text, rerr = await rcon_execute(host, port, password, "list", timeout)
            if rerr is None and text:
                count, _maxp, names = parse_list_lines(text.splitlines())
                if count is not None:
                    return names
        getter = getattr(proc, "get_online_player_names", None)
        if callable(getter):
            names = await getter(timeout=timeout)
            return list(names) if names is not None else []
        result, err = await _capture_response(proc, "list", timeout, self._match_player_names)
        if err is not None or result is None:
            return []
        return result

    async def probe_mspt(self, proc, timeout: float, *, rcon=None) -> Optional[float]:
        """
        EN: Query MSPT when supported (preferring RCON when configured), caching unsupported status per process.
        JA: 対応サーバーに対して `/mspt` で MSPT を計測し（RCON設定時は優先）、非対応や連続タイムアウトを記憶する。
        """
        if self.mspt_command is None or getattr(proc, "_mspt_unsupported", False):
            return None
        if rcon is not None:
            host, port, password = rcon
            text, rerr = await rcon_execute(host, port, password, self.mspt_command, min(timeout, 2.0))
            if rerr is None and text:
                for line in text.splitlines():
                    parsed = self._match_mspt(line)
                    if parsed == "UNSUPPORTED":
                        try:
                            proc._mspt_unsupported = True
                        except (AttributeError, TypeError):
                            pass
                        return None
                    if isinstance(parsed, (int, float)):
                        return float(parsed)
        result, err = await _capture_response(
            proc,
            self.mspt_command,
            min(timeout, 1.0),
            self._match_mspt,
            poll_interval=0.1,
        )
        if result == "UNSUPPORTED":
            try:
                proc._mspt_unsupported = True
            except (AttributeError, TypeError):
                pass
            return None
        if err == ERR_TIMEOUT:
            timeouts = int(getattr(proc, "_mspt_timeout_count", 0) or 0) + 1
            try:
                proc._mspt_timeout_count = timeouts
                if timeouts >= 3:
                    proc._mspt_unsupported = True
            except (AttributeError, TypeError):
                pass
            return None
        if err is not None or result is None:
            return None
        try:
            proc._mspt_timeout_count = 0
        except (AttributeError, TypeError):
            pass
        return float(result)

    async def probe_tps(self, proc, timeout: float, *, rcon=None):
        """
        EN: Probe TPS, MSPT, and tick lag metrics preferring RCON when configured.
        JA: RCON 設定時は RCON を優先して稼働中サーバーから TPS、MSPT、Tick 遅延指標を取得する。
        """
        if self.tps_command is None:
            return None, None, None, TPS_NOT_SUPPORTED, ERR_NOT_SUPPORTED
        cmd = getattr(proc, "_resolved_tps_command", None) or self.tps_command
        if rcon is not None:
            host, port, password = rcon
            text, rerr = await rcon_execute(host, port, password, cmd, timeout)
            if rerr is None and text:
                parsed_rcon = None
                for line in text.splitlines():
                    val = self._match_tps(line)
                    if val is not None:
                        parsed_rcon = val
                        break
                if parsed_rcon == "UNSUPPORTED" and self.fallback_tps_command and cmd != self.fallback_tps_command:
                    text2, rerr2 = await rcon_execute(host, port, password, self.fallback_tps_command, timeout)
                    if rerr2 is None and text2:
                        for line in text2.splitlines():
                            val = self._match_tps(line)
                            if val is not None and val != "UNSUPPORTED":
                                parsed_rcon = val
                                try:
                                    proc._resolved_tps_command = self.fallback_tps_command
                                except (AttributeError, TypeError):
                                    pass
                                break
                if parsed_rcon == "UNSUPPORTED":
                    return None, None, None, TPS_NOT_SUPPORTED, ERR_NOT_SUPPORTED
                if isinstance(parsed_rcon, tuple):
                    tps, mspt = parsed_rcon
                    if mspt is None and self.mspt_command is not None:
                        mspt = await self.probe_mspt(proc, timeout=min(timeout, 1.0), rcon=rcon)
                    return tps, mspt, _tick_lag_from_mspt(mspt), TPS_MEASURED, None
        result, err = await _capture_response(proc, cmd, timeout, self._match_tps)
        if result == "UNSUPPORTED" and self.fallback_tps_command and cmd != self.fallback_tps_command:
            result, err = await _capture_response(proc, self.fallback_tps_command, timeout, self._match_tps)
            if err is None and result not in (None, "UNSUPPORTED"):
                try:
                    proc._resolved_tps_command = self.fallback_tps_command
                except (AttributeError, TypeError):
                    pass
        if result == "UNSUPPORTED":
            return None, None, None, TPS_NOT_SUPPORTED, ERR_NOT_SUPPORTED
        if err is not None or result is None:
            status = TPS_TIMEOUT if err == ERR_TIMEOUT else TPS_ERROR
            return None, None, None, status, err or ERR_COMMAND_FAILED
        tps, mspt = result
        if mspt is None and self.mspt_command is not None:
            mspt = await self.probe_mspt(proc, timeout=min(timeout, 1.0), rcon=rcon)
        return tps, mspt, _tick_lag_from_mspt(mspt), TPS_MEASURED, None

    def _match_entity_total(self, line: str):
        line = strip_console_formatting(line)
        if _RE_UNKNOWN_COMMAND.search(line):
            return "UNSUPPORTED"
        m = _RE_FORGE_ENTITY_TOTAL.search(line)
        if m:
            return int(m.group(1))
        return None

    async def probe_world_metrics(self, proc, timeout: float, *, rcon=None):
        """
        EN: Probe active entity count preferring RCON when configured before falling back to console commands.
        JA: RCON 設定時は RCON を優先し、未設定・失敗時のみコンソールコマンドでエンティティ数を取得する。
        """
        if self.entity_command is None:
            return None, STATUS_NOT_SUPPORTED, ERR_NOT_SUPPORTED
        if rcon is not None:
            host, port, password = rcon
            text, rerr = await rcon_execute(host, port, password, self.entity_command, timeout)
            if rerr is None and text:
                for line in text.splitlines():
                    parsed = self._match_entity_total(line)
                    if parsed == "UNSUPPORTED":
                        return None, STATUS_NOT_SUPPORTED, ERR_NOT_SUPPORTED
                    if isinstance(parsed, int):
                        return parsed, STATUS_OK, None
        result, err = await _capture_response(proc, self.entity_command, timeout, self._match_entity_total)
        if result == "UNSUPPORTED":
            return None, STATUS_NOT_SUPPORTED, ERR_NOT_SUPPORTED
        if err is not None or result is None:
            status = STATUS_FAILED if err == ERR_COMMAND_FAILED else STATUS_PARTIAL
            return None, status, err or ERR_COMMAND_FAILED
        return result, STATUS_OK, None

    async def probe_world_metrics_ex(self, proc, timeout: float, rcon=None):
        """
        EN: Probe extended world metrics including tile entities, chunk counts, and load times via RCON or console fallback.
        JA: RCON連携またはコンソールフォールバックを介してタイルエンティティ数、チャンク数、ワールドロード時間を含む拡張ワールド指標をプローブする。
        """
        entity_count, status, _err = await self.probe_world_metrics(proc, timeout, rcon=rcon)
        if rcon is None:
            combined = STATUS_PARTIAL if entity_count is not None else status
            return entity_count, None, None, None, combined, ERR_RCON_NOT_CONFIGURED
        host, port, password = rcon
        text, rerr = await rcon_execute(host, port, password, "spark tps", timeout)
        if rerr is not None:
            combined = STATUS_FAILED if entity_count is None else STATUS_PARTIAL
            return entity_count, None, None, None, combined, rerr
        adv = parse_advanced_metrics(text or "")
        if all(v is None for v in adv.values()):
            combined = STATUS_NOT_SUPPORTED if entity_count is None else STATUS_PARTIAL
            return entity_count, None, None, None, combined, ERR_PLUGIN_MISSING
        tile = int(adv["tile_entity_count"]) if adv["tile_entity_count"] is not None else None
        chunks = int(adv["loaded_chunks_count"]) if adv["loaded_chunks_count"] is not None else None
        combined = STATUS_OK if entity_count is not None else STATUS_PARTIAL
        return entity_count, tile, chunks, adv["world_load_time_ms"], combined, None

    async def probe(self, proc, timeout: float) -> ProbeResult:
        """
        EN: Execute full telemetry probe pass sampling player counts, TPS, and server state.
        JA: 稼働中プロセスからプレイヤー数、TPS、およびサーバー状態を総合計測する。
        """
        out = ProbeResult()
        count, maxp, p_status, p_err = await self.probe_player_count_ex(proc, timeout)
        out.player_count = count
        out.player_max = maxp
        out.player_status = p_status
        out.error_code = p_err
        tps, mspt, lag, t_status, t_err = await self.probe_tps(proc, timeout)
        out.tps = tps
        out.mspt = mspt
        out.tick_lag_ms = lag
        out.tps_status = t_status
        out.tps_error_code = t_err
        return out


class VanillaMetricsProbe(MetricsProbe):
    """
    EN: Telemetry probe for vanilla Minecraft servers reporting unmeasured status for TPS commands.
    JA: バニラ Minecraft サーバー向けプローブ（非対応コマンドは捏造せず未計測ステータスを報告）。
    """


class PaperMetricsProbe(MetricsProbe):
    """
    EN: Telemetry probe for Paper, Spigot, Purpur, Folia, and Youer servers parsing `/tps` and `/mspt` responses.
    JA: /tps と /mspt コマンド応答を解析して指標を取得する Paper、Spigot、Purpur、Folia、および Youer 向けプローブ。
    """

    tps_command = "tps"
    mspt_command = "mspt"


class ForgeMetricsProbe(MetricsProbe):
    """Forge/NeoForge: /forge tps (MSPT+TPS) と /forge entity list (エンティティ数)。"""

    tps_command = "forge tps"
    entity_command = "forge entity list"


class NeoForgeMetricsProbe(ForgeMetricsProbe):
    """
    EN: Telemetry probe for NeoForge servers querying `/neoforge tps` with fallback to `/forge tps`.
    JA: `/neoforge tps` を優先し、非対応時は `/forge tps` へフォールバックする NeoForge 向けプローブ。
    """

    tps_command = "neoforge tps"
    fallback_tps_command = "forge tps"


class FabricMetricsProbe(MetricsProbe):
    """Fabric: Carpet MOD 等があれば /tps、無ければ not_supported を返す。"""

    tps_command = "tps"


class BedrockMetricsProbe(MetricsProbe):
    """
    EN: Telemetry probe for Bedrock Dedicated Server reporting unmeasured status for Java-only probes.
    JA: Bedrock Dedicated Server 向けプローブ（Java 専用指標は捏造せず未計測ステータスを報告）。
    """


class ProxyMetricsProbe(MetricsProbe):
    """
    EN: Telemetry probe for proxy and network auxiliary servers without world simulation or console `list`.
    JA: ワールドシミュレーションおよびコンソール `list` を持たないプロキシ/補助アプリ向けプローブ。
    """

    async def probe_player_count_ex(self, proc, timeout: float, *, rcon=None):
        return None, None, STATUS_NOT_SUPPORTED, ERR_NOT_SUPPORTED

    async def probe_player_names(self, proc, timeout: float, *, rcon=None):
        return []


_PROXY_EDITIONS: tuple[str, ...] = (
    "velocity",
    "bungeecord",
    "waterdogpe",
    "geyser_standalone",
    "bedrock_connect",
    "mc_xbox_broadcast",
    "viaproxy",
)

_PROBE_BY_SERVER_TYPE = {
    "vanilla": VanillaMetricsProbe,
    "paper": PaperMetricsProbe,
    "spigot": PaperMetricsProbe,
    "purpur": PaperMetricsProbe,
    "folia": PaperMetricsProbe,
    "youer": PaperMetricsProbe,
    "forge": ForgeMetricsProbe,
    "neoforge": NeoForgeMetricsProbe,
    "fabric": FabricMetricsProbe,
    "bedrock": BedrockMetricsProbe,
    "velocity": ProxyMetricsProbe,
    "bungeecord": ProxyMetricsProbe,
    "waterdogpe": ProxyMetricsProbe,
    "geyser_standalone": ProxyMetricsProbe,
    "bedrock_connect": ProxyMetricsProbe,
    "mc_xbox_broadcast": ProxyMetricsProbe,
    "viaproxy": ProxyMetricsProbe,
}


def get_probe_for_server(server_type: str) -> MetricsProbe:
    """
    EN: Return appropriate MetricsProbe instance for server type, defaulting safely to Vanilla probe.
    JA: サーバー種別に対応するプローブインスタンスを返し、未知の種別は安全側にバニラプローブを返す。
    """
    cls = _PROBE_BY_SERVER_TYPE.get((server_type or "").lower(), VanillaMetricsProbe)
    return cls()


def edition_capabilities(
    server_type: str,
    rcon_configured: bool = False,
    jmx_configured: bool = False,
    jvm_local_available: bool = False,
    jvm_local_reason: Optional[str] = None,
) -> Dict[str, object]:
    """
    EN: Return measurement capability matrix across server editions, platforms, and configured integrations.
    JA: サーバーエディション、プラットフォーム、および設定済み連携方式に基づく計測能力マトリクスを返す。
    """
    st = (server_type or "vanilla").lower()
    probe_cls = _PROBE_BY_SERVER_TYPE.get(st, VanillaMetricsProbe)
    tps_supported = probe_cls.tps_command is not None
    entity_supported = probe_cls.entity_command is not None
    termux = running_on_termux()
    is_linux = platform.system().lower() == "linux"

    def _cap(supported: bool, reason: Optional[str] = None, note: Optional[str] = None):
        return {
            "supported": supported,
            "reason": None if supported else reason,
            "note": note,
        }

    from services.server_capabilities import get_server_capabilities

    caps = get_server_capabilities(st)
    plugin_note = "requires_spark_plugin" if rcon_configured else None
    # EN: For editions lacking RCON entirely (such as Bedrock or proxies), mark capability as edition_not_supported.
    # JA: Bedrock やプロキシ等の RCON 非対応エディションでは理由コードを edition_not_supported とする。
    rcon_capable = caps.supports_rcon
    rcon_reason = "rcon_not_configured" if rcon_capable else "edition_not_supported"
    rcon_note = plugin_note if rcon_capable else None
    return {
        "platform": "termux" if termux else platform.system().lower(),
        "edition": st,
        "metrics": {
            "process_cpu_memory": _cap(True),
            "player_count": _cap(caps.supports_player_tracking, reason="edition_not_supported"),
            "tps_mspt_ticklag": _cap(
                tps_supported,
                reason="edition_not_supported",
                note="requires_carpet_mod" if st == "fabric" else None,
            ),
            "host_cpu_memory": _cap(True),
            "disk_usage": _cap(True),
            "disk_io": _cap(not termux, reason="termux_no_block_counters"),
            "network_io": _cap(True),
            "io_wait": _cap(is_linux and not termux, reason="platform_not_supported"),
            "entity_count": _cap(entity_supported, reason="requires_forge_or_neoforge"),
            #  JVM Heap / GC は JMX (Jolokia / Prometheus)
            # 連携、または JMX 未設定時はローカル計測 (jcmd) フォールバックで計測可能。
            # どちらも利用不能なら理由コード (jmx_not_configured / jcmd_unavailable 等) を返す。
            "jvm_heap": _cap(
                jmx_configured or jvm_local_available,
                reason=(jvm_local_reason or "jmx_not_configured"),
                note="local_jcmd" if (jvm_local_available and not jmx_configured) else None,
            ),
            "gc_time": _cap(
                jmx_configured or jvm_local_available,
                reason=(jvm_local_reason or "jmx_not_configured"),
                note="local_jcmd" if (jvm_local_available and not jmx_configured) else None,
            ),
            # EN: Tile entities, chunks, and world load times collected via RCON + plugin integration.
            # JA: Tile Entity・チャンク・ロード時間は RCON + 計測プラグイン経由で取得（非対応エディションは edition_not_supported）。
            "tile_entity_count": _cap(rcon_capable and rcon_configured, reason=rcon_reason, note=rcon_note),
            "loaded_chunks_count": _cap(rcon_capable and rcon_configured, reason=rcon_reason, note=rcon_note),
            "world_load_time": _cap(rcon_capable and rcon_configured, reason=rcon_reason, note=rcon_note),
            "world_size_mb": _cap(caps.supports_world_metrics, reason="edition_not_supported"),
            "player_analysis": _cap(caps.supports_player_tracking, reason="edition_not_supported"),
        },
        #  連携方式 (Console / RCON / JMX / Plugin) ごとの対応状態。
        "integrations": {
            "console": _cap(True),
            "rcon": _cap(rcon_capable and rcon_configured, reason=rcon_reason),
            "jmx": _cap(jmx_configured, reason="jmx_not_configured"),
            # EN: Local JVM measurement (jcmd) capability status.
            # JA: ローカル計測（jcmd）連携の対応状態。
            "jcmd": _cap(
                jvm_local_available,
                reason=(jvm_local_reason or "jcmd_unavailable"),
            ),
            "plugin": _cap(rcon_capable and rcon_configured, reason=rcon_reason, note=rcon_note),
        },
    }
