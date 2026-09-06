"""
[Phase0 維持 + 今回拡張: 監査 Phase1 / ダッシュボード改修] メトリクス取得アダプター層。

Phase0 の責務 (実測 TPS / 欠測と 0 の分離 / 秘密情報を含まない安全なエラー文言) を
維持しつつ、今回以下を拡張する:

  1. ホスト指標 (改修3, 4): ホスト CPU / ホストメモリ / ディスク使用率・空き容量 /
     ディスク読み書き I/O / ネットワーク送受信帯域 / IO wait を psutil + shutil
     (標準ライブラリ) で収集する。取得できないプラットフォーム
     (Termux のブロックデバイスカウンタ、Windows の iowait 等) では
     値を捏造せず None + not_supported + error_code を返す。
  2. ワールド指標 (改修5): Forge/NeoForge では `forge entity list` 応答から
     エンティティ数を取得する。コンソールコマンドから原理的に取得できない指標
     (tile entity 数、ロード済みチャンク数、ワールドロード時間) は
     edition_capabilities() が理由コード付きの not_supported として公開し、
     UI が「なぜ表示できないか」をユーザーへ説明できるようにする。
  3. ワールドサイズはサーバーディレクトリ配下のファイルサイズ合計を
     別スレッド (asyncio.to_thread) で計測し、イベントループをブロックしない。

互換性:
  全ての計測は標準ライブラリ + psutil + stdin/stdout テキスト入出力のみで構成し、
  WMI・/proc 直接参照・シグナル等の OS 依存 API は使用しない。
  そのため Windows / Ubuntu / Termux の全環境で同一コードパスで動作する。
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
from typing import Any, Callable, Dict, Optional, Tuple

import psutil

# ── collection_status / 各種ステータスの値 ──────────────────
STATUS_OK = "ok"                    # 全指標を取得できた
STATUS_PARTIAL = "partial"          # 一部指標のみ取得できた
STATUS_FAILED = "failed"            # 指標を取得できなかった (一時的失敗)
STATUS_NOT_RUNNING = "not_running"  # プロセス非稼働のため計測しない (状態サンプル)
STATUS_UNREACHABLE = "unreachable"  # 稼働中のはずだがプロセスへ到達不能
# [今回追加] 指標がプラットフォーム / エディション上で取得不能な場合の状態。
#   failed (一時的失敗) と区別し、UI で「未対応」として理由付き表示する。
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
# [今回追加] ホスト/ワールド指標用のエラーコード
ERR_IO_UNSUPPORTED = "io_unsupported"            # Termux 等で I/O カウンタを読めない
ERR_PLATFORM_UNSUPPORTED = "platform_unsupported"  # OS が指標を提供しない (例: Windows の iowait)
ERR_MEASURE_FAILED = "measure_failed"
# [第7回追加: 監査 F-14/F-16] JMX / RCON / プラグイン連携用エラーコード。
ERR_JMX_NOT_CONFIGURED = "jmx_not_configured"    # JMX 連携が無効・未設定
ERR_JMX_HOST_NOT_ALLOWED = "jmx_host_not_allowed"  # SSRF 防止: localhost 以外を拒否
ERR_RCON_NOT_CONFIGURED = "rcon_not_configured"  # RCON が無効・未設定
# [TSK-05] JMX 未設定時のローカル計測 (jcmd) が利用できない環境 (Termux 等)。
ERR_JCMD_UNAVAILABLE = "jcmd_unavailable"
ERR_CONNECTION_FAILED = "connection_failed"      # 連携先への TCP 接続失敗
ERR_AUTH_FAILED = "auth_failed"                  # RCON 認証失敗
ERR_PLUGIN_MISSING = "plugin_missing"            # 対応プラグイン/MOD 未導入
ERR_PROTOCOL_ERROR = "protocol_error"            # 連携応答の解釈失敗            # psutil / ファイルシステム計測の失敗

# ── tps_status の値 (Phase0 維持) ─────────────────────────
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
    # [第7回追加] いずれも秘密情報 (パスワード・URL 内トークン) を含まない固定文言。
    ERR_JMX_NOT_CONFIGURED: "jmx integration is not configured",
    ERR_JMX_HOST_NOT_ALLOWED: "jmx endpoint must be on localhost",
    ERR_RCON_NOT_CONFIGURED: "rcon is not configured for this server",
    # [TSK-05] jcmd が見つからない環境 (Termux の openjdk パッケージ等)。
    ERR_JCMD_UNAVAILABLE: "the local JVM measurement tool (jcmd) is not available",
    ERR_CONNECTION_FAILED: "could not connect to the integration endpoint",
    ERR_AUTH_FAILED: "integration authentication failed",
    ERR_PLUGIN_MISSING: "a supporting plugin or mod is not installed",
    ERR_PROTOCOL_ERROR: "integration protocol error",
}


def safe_error_message(code: Optional[str]) -> str:
    """error_code から秘密情報を含まない固定文言を返す。"""
    if not code:
        return ""
    return SAFE_ERROR_MESSAGES.get(code, "metric collection failed")


def running_on_termux() -> bool:
    """Termux 環境かどうかを環境変数 PREFIX で判定する (OS 依存 API 不使用)。"""
    return "com.termux" in (os.environ.get("PREFIX") or "")


@dataclass
class ProbeResult:
    """1 サンプル分の計測結果。値が取れない指標は None (欠測) とする。"""
    player_count: Optional[int] = None
    player_max: Optional[int] = None          # [今回追加] list 応答の最大接続数 (C-13)
    tps: Optional[float] = None
    mspt: Optional[float] = None
    tick_lag_ms: Optional[float] = None
    # [今回追加: 改修5] ワールド指標
    entity_count: Optional[int] = None
    tile_entity_count: Optional[int] = None   # 現行コンソール経由では常に None
    loaded_chunks_count: Optional[int] = None  # 同上 (capabilities で理由を公開)
    # [第7回追加: F-14/F-16] JVM / ワールド高度指標 (JMX / RCON / プラグイン連携)。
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
    """[今回追加: 改修3, 4] ホスト/ディスク/ネットワーク指標の計測結果。"""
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


# ── ログ応答パターン ─────────────────────────────────────
_RE_PLAYERS_JAVA = re.compile(r"There are (\d+) of a max of (\d+) players online")
_RE_PLAYERS_BEDROCK = re.compile(r"There are (\d+)/(\d+) players online")
# Paper/Spigot: "TPS from last 1m, 5m, 15m: 19.98, 20.0, 20.0" (遅延時は *付き)
_RE_TPS_PAPER = re.compile(r"TPS from last 1m, 5m, 15m:\s*\*?([\d.]+)")
# 旧 Spigot/Bukkit: "Current TPS = 19.98"
_RE_TPS_LEGACY = re.compile(r"Current TPS = \*?([\d.]+)")
# Forge/NeoForge: "Overall: Mean tick time: 1.234 ms. Mean TPS: 20.0"
_RE_TPS_FORGE_OVERALL = re.compile(
    r"Overall\s*:\s*Mean tick time:\s*([\d.]+)\s*ms\.\s*Mean TPS:\s*([\d.]+)", re.I
)
_RE_TPS_FORGE_DIM = re.compile(
    r"Mean tick time:\s*([\d.]+)\s*ms\.\s*Mean TPS:\s*([\d.]+)", re.I
)
# [今回追加] Forge/NeoForge `forge entity list` の合計行: "Total: 123"
_RE_FORGE_ENTITY_TOTAL = re.compile(r"Total:\s*(\d+)\s*$", re.I)
# [第3回追加: 改修1] list 応答の名前列 (コロン以降のカンマ区切り) を抽出する。
_RE_PLAYER_NAMES = re.compile(r"players online\s*:?\s*(.*)$", re.I)
_RE_UNKNOWN_COMMAND = re.compile(
    r"Unknown or incomplete command|Unknown command|Incorrect argument", re.I
)

# [第7回追加] spark プラグインの /spark tps 応答:
#   "TPS from last 5s, 10s, 1m, 5m, 15m: 20.0, 20.0, ..." (Paper 形式と別期間構成)
_RE_TPS_SPARK = re.compile(r"TPS from last [0-9a-z, ]*:\s*\*?([\d.]+)", re.I)
# [第7回追加] RCON/プラグイン連携応答の解析パターン (複数フォーマットを許容)。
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
    コマンドを送信し、ログバッファに現れる応答を matcher で拾う。

    戻り値: (match結果 or None, error_code or None)
      - 送信失敗: (None, ERR_COMMAND_FAILED)
      - タイムアウト: (None, ERR_TIMEOUT)
    """
    before = len(proc.log_buffer)
    if not await proc.send_command(command):
        return None, ERR_COMMAND_FAILED
    deadline = time.monotonic() + max(0.2, timeout)
    while time.monotonic() < deadline:
        for line in proc.log_buffer[before:]:
            matched = matcher(line)
            if matched is not None:
                return matched, None
        await asyncio.sleep(poll_interval)
    return None, ERR_TIMEOUT


# ── [今回追加: 改修3, 4] ホスト指標の収集 ──────────────────

def _sample_host_sync(server_dir: Optional[str]) -> HostMetrics:
    """
    ホスト指標を同期的に計測する (asyncio.to_thread のワーカー内で実行)。

    - CPU は interval=0.2 のブロッキング計測 (スレッド内のためループを阻害しない)。
    - ディスク I/O とネットワークは 0.5 秒間隔のカウンタ差分で KB/s を算出する。
    - Termux では /proc 上のブロックデバイスカウンタを読めず
      psutil.disk_io_counters() が PermissionError となるため、
      None 扱いとして not_supported + ERR_IO_UNSUPPORTED を返す (捏造しない)。
    - iowait は Linux 系 (かつ Termux 以外) のみ。Windows では指標自体が
      存在しないため not_supported + ERR_PLATFORM_UNSUPPORTED とする。
    """
    out = HostMetrics()

    # ホスト CPU / メモリ (psutil は Windows / Ubuntu / Termux で共通動作)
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
        out.disk_used_percent = (
            round(usage.used / usage.total * 100.0, 2) if usage.total else None
        )
        out.disk_free_mb = round(usage.free / 1024 / 1024, 1)
    except Exception:  # noqa: BLE001
        out.disk_status = STATUS_FAILED

    # ディスク I/O / ネットワークカウンタ (0.5 秒の差分でレート化)
    termux = running_on_termux()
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
        out.net_status = STATUS_FAILED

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
                out.io_status = STATUS_FAILED
        if net1 is not None:
            try:
                net2 = psutil.net_io_counters()
                if net2 is None:
                    raise RuntimeError("net counters unavailable")
                out.net_sent_kbps = round(max(0, net2.bytes_sent - net1.bytes_sent) / 1024 / 0.5, 1)
                out.net_recv_kbps = round(max(0, net2.bytes_recv - net1.bytes_recv) / 1024 / 0.5, 1)
            except Exception:  # noqa: BLE001
                out.net_status = STATUS_FAILED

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
    """ホスト指標を別スレッドで計測する。失敗しても例外は投げない。"""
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


# ── [今回追加: 改修5] ワールドサイズ (ファイルシステム計測) ──

def _dir_size_mb_sync(root: str) -> Optional[float]:
    """ディレクトリ配下の合計サイズ (MB)。シンボリックリンクは辿らない。"""
    total = 0
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, name))
            except OSError:
                continue
    return round(total / 1024 / 1024, 1)


async def probe_world_size_mb(server_dir: Optional[str]) -> Optional[float]:
    """ワールドサイズを別スレッドで計測する。失敗・未設定時は None。"""
    if not server_dir:
        return None
    try:
        return await asyncio.to_thread(_dir_size_mb_sync, server_dir)
    except Exception:  # noqa: BLE001
        return None



# ══════════════════════════════════════════════════════════════
# [第7回追加: 監査 F-14/F-16] RCON / JMX / プラグイン連携アダプター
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
    """RCON で 1 コマンドを実行する (同期)。例外は投げず (応答, error_code) を返す。

    戻り値: (応答テキスト or None, error_code or None)
      - 認証失敗: ERR_AUTH_FAILED / 接続失敗: ERR_CONNECTION_FAILED /
        タイムアウト: ERR_TIMEOUT / フレーム異常: ERR_PROTOCOL_ERROR
    """
    try:
        with socket.create_connection((host, port), timeout=max(0.5, timeout)) as sock:
            sock.settimeout(max(0.5, timeout))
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
    """RCON 実行の非同期ラッパー (イベントループをブロックしない)。"""
    return await asyncio.to_thread(
        rcon_execute_sync, host, int(port), password, command, float(timeout)
    )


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
    """JMX 接続先が loopback アドレスか判定する (SSRF 防止)。"""
    try:
        host = urllib.parse.urlparse(url).hostname or ""
    except Exception:  # noqa: BLE001
        return False
    return host.lower() in _JMX_LOOPBACK_HOSTS


def _http_get_sync(url: str, timeout: float) -> Tuple[Optional[str], Optional[str]]:
    """HTTP GET (同期)。応答は 1MB に制限し、例外は投げない。"""
    try:
        req = urllib.request.Request(
            url, headers={"Accept": "application/json, text/plain"}
        )
        with urllib.request.urlopen(req, timeout=max(0.5, timeout)) as resp:
            data = resp.read(_JMX_MAX_RESPONSE_BYTES)
        return data.decode("utf-8", errors="replace"), None
    except urllib.error.URLError:
        return None, ERR_CONNECTION_FAILED
    except Exception:  # noqa: BLE001
        return None, ERR_PROTOCOL_ERROR


def parse_jolokia_memory(payload: str) -> Dict[str, Optional[float]]:
    """Jolokia の java.lang:type=Memory 応答から Heap 使用量 (MB) を抽出する。"""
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
    """Jolokia の GarbageCollector 応答から全コレクタの CollectionTime 合計 (ms)。"""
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


# ── [TSK-05] jcmd ローカル計測プローブ ──────────────────────────
# JMX (Jolokia / Prometheus) 未設定時のデフォルト経路として、
# SectorTail が spawn した管理対象 JVM に対して jcmd <pid> PerfCounter.print
# を実行し、ヒープ使用量 / ヒープ最大 / GC 累積時間をパースする。
# 追加インストール・ポート開放・認証設定は一切不要 (ゼロコンフィグ)。
# 実行は読み取り専用 (PerfCounter.print) のみ許可し、他サブコマンドは使わない。


def _resolve_jcmd(java_path_hint: str = "") -> Optional[str]:
    """同梱 JDK の bin ディレクトリまたは PATH から jcmd 実行ファイルを解決する。

    java_path_hint (= ensure_java が返した java 実行ファイル) から
    <java_dir>/bin/jcmd[.exe] を導出する。見つからなければ shutil.which にフォールバック。
    どちらも無ければ None (Termux 等)。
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
        if re.search(r"sun\.gc\..*\.capacity\.used$", key) or \
           re.search(r"sun\.gc\..*\.used$", key):
            used_total += num
        if re.search(r"sun\.gc\..*\.maxCapacity$", key) or \
           re.search(r"sun\.gc\..*\.capacity\.max$", key):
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
    """[TSK-05] jcmd <pid> PerfCounter.print によるローカル JVM 計測。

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
            jcmd, str(pid), "PerfCounter.print",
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
    """[TSK-05] ローカル計測 (jcmd) が利用可能かを返す (capabilities 判定用)。"""
    return _resolve_jcmd(java_path_hint) is not None


async def probe_jvm_metrics(jmx_url: str, timeout: float):
    """JMX 連携 (Jolokia / Prometheus) から JVM 指標を取得する。

    戻り値: (jvm_heap_used_mb, jvm_heap_max_mb, gc_time_ms, status, error_code)
      - 未設定: not_supported + ERR_JMX_NOT_CONFIGURED (値は捏造しない)
      - localhost 以外の URL: not_supported + ERR_JMX_HOST_NOT_ALLOWED (SSRF 防止)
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
        mem_payload, err = await asyncio.to_thread(
            _http_get_sync, f"{base}/read/java.lang:type=Memory", float(timeout)
        )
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
    """エディション差を吸収するメトリクスプローブの基底クラス。"""

    #: TPS 計測に使用するコマンド。None = TPS 非対応エディション。
    tps_command: Optional[str] = None
    #: [今回追加] エンティティ数取得コマンド。None = 非対応 (理由は capabilities で公開)。
    entity_command: Optional[str] = None

    def _match_player(self, line: str):
        """(player_count, player_max) を抽出する。"""
        m = _RE_PLAYERS_JAVA.search(line) or _RE_PLAYERS_BEDROCK.search(line)
        if m:
            return int(m.group(1)), int(m.group(2))
        return None

    async def probe_player_count_ex(self, proc, timeout: float):
        """(player_count, player_max, status, error_code) を返す。0 人は 0 を返す。"""
        result, err = await _capture_response(proc, "list", timeout, self._match_player)
        if err is None:
            count, maxp = result
            return count, maxp, STATUS_OK, None
        status = STATUS_FAILED if err == ERR_COMMAND_FAILED else STATUS_PARTIAL
        return None, None, status, err

    async def probe_player_count(self, proc, timeout: float):
        """(player_count or None, status, error_code) を返す (Phase0 互換シグネチャ)。"""
        count, _maxp, status, err = await self.probe_player_count_ex(proc, timeout)
        return count, status, err

    def _match_tps(self, line: str):
        """応答行から (tps, mspt) を抽出する。未対応と判明したら 'UNSUPPORTED'。"""
        if _RE_UNKNOWN_COMMAND.search(line):
            return "UNSUPPORTED"
        m = (
            _RE_TPS_PAPER.search(line)
            or _RE_TPS_LEGACY.search(line)
            or _RE_TPS_SPARK.search(line)
        )
        if m:
            return (_clamp_tps(float(m.group(1))), None)
        m = _RE_TPS_FORGE_OVERALL.search(line) or _RE_TPS_FORGE_DIM.search(line)
        if m:
            mspt = float(m.group(1))
            return (_clamp_tps(float(m.group(2))), mspt)
        return None

    def _match_player_names(self, line: str):
        """list 応答からプレイヤー名リストを抽出する (存在しなければ None)。"""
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

    async def probe_player_names(self, proc, timeout: float):
        """[第3回追加: 改修1] list 応答からプレイヤー名の配列を返す。

        取得不能・0人の場合は空配列を返す (例外は投げない)。
        """
        result, err = await _capture_response(proc, "list", timeout, self._match_player_names)
        if err is not None or result is None:
            return []
        return result

    async def probe_tps(self, proc, timeout: float):
        """
        (tps, mspt, tick_lag_ms, tps_status, tps_error_code) を返す。
        未対応エディションでは値を捏造せず not_supported を返す。
        """
        if self.tps_command is None:
            return None, None, None, TPS_NOT_SUPPORTED, ERR_NOT_SUPPORTED
        result, err = await _capture_response(
            proc, self.tps_command, timeout, self._match_tps
        )
        if result == "UNSUPPORTED":
            return None, None, None, TPS_NOT_SUPPORTED, ERR_NOT_SUPPORTED
        if err is not None or result is None:
            status = TPS_TIMEOUT if err == ERR_TIMEOUT else TPS_ERROR
            return None, None, None, status, err or ERR_COMMAND_FAILED
        tps, mspt = result
        return tps, mspt, _tick_lag_from_mspt(mspt), TPS_MEASURED, None

    def _match_entity_total(self, line: str):
        if _RE_UNKNOWN_COMMAND.search(line):
            return "UNSUPPORTED"
        m = _RE_FORGE_ENTITY_TOTAL.search(line)
        if m:
            return int(m.group(1))
        return None

    async def probe_world_metrics(self, proc, timeout: float):
        """
        [今回追加: 改修5] (entity_count, world_probe_status, error_code) を返す。
        非対応エディションでは値を捏造せず not_supported を返す。
        """
        if self.entity_command is None:
            return None, STATUS_NOT_SUPPORTED, ERR_NOT_SUPPORTED
        result, err = await _capture_response(
            proc, self.entity_command, timeout, self._match_entity_total
        )
        if result == "UNSUPPORTED":
            return None, STATUS_NOT_SUPPORTED, ERR_NOT_SUPPORTED
        if err is not None or result is None:
            status = STATUS_FAILED if err == ERR_COMMAND_FAILED else STATUS_PARTIAL
            return None, status, err or ERR_COMMAND_FAILED
        return result, STATUS_OK, None

    async def probe_world_metrics_ex(self, proc, timeout: float, rcon=None):
        """[第7回追加: F-16] ワールド高度指標を含む拡張ワールドプローブ。

        戻り値: (entity_count, tile_entity_count, loaded_chunks_count,
                 world_load_time_ms, world_probe_status, error_code)

        取得経路の優先順位:
          1. RCON (rcon=(host, port, password) 指定時): spark 等の計測
             プラグイン応答から Tile Entity 数・チャンク数・ロード時間を解析。
             プラグイン未導入なら not_supported + plugin_missing。
          2. コンソール (従来): entity_command によるエンティティ数のみ。
          3. いずれも不可: 値を捏造せず None + 理由コード。
        """
        entity_count, status, _err = await self.probe_world_metrics(proc, timeout)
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
        """稼働中プロセスからプレイヤー数と TPS 系指標を取得する。"""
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
    """バニラ: tps / entity コマンドが存在しないため非対応 (捏造しない)。"""


class PaperMetricsProbe(MetricsProbe):
    """Paper/Spigot 系: /tps で 1 分平均 TPS を取得する。エンティティ数の
    コンソールコマンドは存在しないため entity は非対応。"""
    tps_command = "tps"


class ForgeMetricsProbe(MetricsProbe):
    """Forge/NeoForge: /forge tps (MSPT+TPS) と /forge entity list (エンティティ数)。"""
    tps_command = "forge tps"
    entity_command = "forge entity list"


class FabricMetricsProbe(MetricsProbe):
    """Fabric: Carpet MOD 等があれば /tps、無ければ not_supported を返す。"""
    tps_command = "tps"


class BedrockMetricsProbe(MetricsProbe):
    """Bedrock: 公式に TPS / エンティティ取得コマンドが無いため非対応 (捏造しない)。"""


_PROBE_BY_SERVER_TYPE = {
    "vanilla": VanillaMetricsProbe,
    "paper": PaperMetricsProbe,
    "spigot": PaperMetricsProbe,
    "purpur": PaperMetricsProbe,
    "forge": ForgeMetricsProbe,
    "neoforge": ForgeMetricsProbe,
    "fabric": FabricMetricsProbe,
    "bedrock": BedrockMetricsProbe,
}


def get_probe_for_server(server_type: str) -> MetricsProbe:
    """server_type に対応するプローブを返す。未知の種別はバニラ相当 (安全側)。"""
    cls = _PROBE_BY_SERVER_TYPE.get((server_type or "").lower(), VanillaMetricsProbe)
    return cls()


def edition_capabilities(
    server_type: str,
    rcon_configured: bool = False,
    jmx_configured: bool = False,
    # [TSK-05] JMX 未設定時のローカル計測 (jcmd) フォールバックの利用可否。
    # 既存呼び出しとの互換のため既定 False (追加のみ・既存コード値の改名なし)。
    jvm_local_available: bool = False,
    jvm_local_reason: Optional[str] = None,
) -> Dict[str, object]:
    """
    エディション × プラットフォーム × 連携設定の計測能力情報。

    [第7回拡張: 監査 F-14/F-16]
      - JVM 指標 (jvm_heap / gc_time) は JMX 連携 (Jolokia / Prometheus) が
        設定済みの場合のみ supported。未設定なら reason=jmx_not_configured。
      - Tile Entity 数 / ロード済みチャンク数 / ワールドロード時間は
        RCON 連携が設定済みの場合のみ supported (実行時に spark 等の
        プラグイン未導入が判明した場合は plugin_missing で欠測記録)。
      - integrations セクションで Console / RCON / JMX / Plugin の
        連携方式ごとの対応状態を明示する。
    理由コードの翻訳は data/lang/*.json の analytics.cap_reason_* キーで行う。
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

    plugin_note = "requires_spark_plugin" if rcon_configured else None
    # [TSK-03] RCON をサポートしないエディション (Bedrock 等) の判定。
    # 将来のエディション追加に備え集合で管理する。
    # 非対応エディションでは RCON 依存指標の理由コードを "rcon_not_configured"
    # ではなく "edition_not_supported" で返す (Bedrock には RCON 自体が存在せず、
    # 「RCON が未設定です」という案内は誤導となるため)。
    rcon_capable = st not in ("bedrock",)
    rcon_reason = "rcon_not_configured" if rcon_capable else "edition_not_supported"
    rcon_note = plugin_note if rcon_capable else None
    return {
        "platform": "termux" if termux else platform.system().lower(),
        "edition": st,
        "metrics": {
            "process_cpu_memory": _cap(True),
            "player_count": _cap(True),
            "tps_mspt_ticklag": _cap(
                tps_supported,
                reason="edition_not_supported",
                note="requires_carpet_mod" if st == "fabric" else None,
            ),
            "host_cpu_memory": _cap(True),
            "disk_usage": _cap(True),
            "disk_io": _cap(
                not termux, reason="termux_no_block_counters"
            ),
            "network_io": _cap(True),
            "io_wait": _cap(
                is_linux and not termux, reason="platform_not_supported"
            ),
            "entity_count": _cap(
                entity_supported, reason="requires_forge_or_neoforge"
            ),
            # [第7回: F-14 / TSK-05 拡張] JVM Heap / GC は JMX (Jolokia / Prometheus)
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
            # [第7回: F-16] Tile Entity / チャンク / ロード時間は
            # RCON + 計測プラグイン連携経由 (未設定なら理由コードを返す)。
            # [TSK-03] Bedrock 等の RCON 非対応エディションは edition_not_supported。
            "tile_entity_count": _cap(
                rcon_capable and rcon_configured, reason=rcon_reason, note=rcon_note
            ),
            "loaded_chunks_count": _cap(
                rcon_capable and rcon_configured, reason=rcon_reason, note=rcon_note
            ),
            "world_load_time": _cap(
                rcon_capable and rcon_configured, reason=rcon_reason, note=rcon_note
            ),
            "world_size_mb": _cap(True),
            "player_analysis": _cap(True),
        },
        # [第7回追加] 連携方式 (Console / RCON / JMX / Plugin) ごとの対応状態。
        "integrations": {
            "console": _cap(True),
            "rcon": _cap(rcon_capable and rcon_configured, reason=rcon_reason),
            "jmx": _cap(jmx_configured, reason="jmx_not_configured"),
            # [TSK-05] ローカル計測 (jcmd) 連携の対応状態を追加 (既存キーは不変更)。
            "jcmd": _cap(
                jvm_local_available,
                reason=(jvm_local_reason or "jcmd_unavailable"),
            ),
            "plugin": _cap(rcon_capable and rcon_configured, reason=rcon_reason, note=rcon_note),
        },
    }
