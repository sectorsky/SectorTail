# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft process management service handling process lifecycle, output encoding, and status polling.
JA: プロセスライフサイクル、出力エンコーディング、および状態監視を管理する Minecraft プロセス管理サービス。
"""

import asyncio
import glob
import inspect
import json
import os
import platform
import re
import stat
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set

import psutil
from core.config import settings
from core.i18n_helper import _i18n_param
from core.logging import get_instance_log_path, get_logger
from core.platform_utils import (
    apply_process_cpu_quota,
    is_termux,
    process_cpu_percent_safe,
    release_process_cpu_quota,
)

from services.java_manager import ensure_java

# 起動コマンド生成を単一ソース (services/launch_command.py) へ集約。
# 実起動と設定画面プレビューが同じロジックを使うため両者は常に一致する。
from services.launch_command import build_launch_argv, find_modded_argfile
from services.neoforge_version import derive_mc_version as _neoforge_derive_mc_version

logger = get_logger("app.minecraft")


# コンソールへ配信するユーザー向けシステムメッセージは
# ハードコードせず ``[i18n:<key>?param=value]`` 形式で送る。
# フロントエンド (ConsoleViewer) がこの形式を検出して現在言語 (ja/en) に翻訳する。
def _i18n_msg(key: str, **params) -> str:
    from urllib.parse import quote

    qs = ""
    if params:
        qs = "?" + "&".join(f"{k}={quote(str(v))}" for k, v in params.items())
    return f"[{settings.APP_NAME}] [i18n:{key}{qs}]"


_CONSOLE_LOG_LINE_RE = re.compile(
    r"^(?:\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?::\d+)?\s+[A-Z]+\]|"
    r"\[\d{2}:\d{2}:\d{2}(?:\.\d+)?[^\]]*\]|"
    r"---\s*\[\d{4}-|"
    r"\[(?:INFO|WARN|WARNING|ERROR|FATAL)\b)"
)


def _is_console_log_header_line(line: str) -> bool:
    """
    EN: Detect whether a console line carries a standard timestamp/level prefix rather than continuation text.
    JA: コンソール行が継続本文ではなくタイムスタンプやログレベルのヘッダを持つログ行であるかを判定する。
    """
    return bool(_CONSOLE_LOG_LINE_RE.match((line or "").lstrip()))


def _decode_line(raw: bytes) -> str:
    """
    EN: Decode raw process output bytes trying UTF-8, CP932, and Latin-1 encodings in order.
    JA: UTF-8、CP932、および Latin-1 の順で試行してプロセス標準出力バイト列を安全にデコードする。
    """
    for enc in ("utf-8", "cp932", "latin-1"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    # 全て失敗した場合は utf-8 で errors='replace' にフォールバック
    return raw.decode("utf-8", errors="replace")


# exec 系 API へ渡す実行ファイルパスの絶対パス化ガード (防御的・二重防御)。
# java_path がパス区切り文字を含みかつ絶対パスでない場合のみ abspath 化する。
# "java" のような裸のコマンド名 (PATH 解決に委ねる特殊値) は変換しない。
# 純粋関数として実装し単体テスト可能とする。OS 非依存 (Windows / Ubuntu / Termux 共通)。
def _absolutize_executable_path(exe_path: str) -> str:
    if not exe_path:
        return exe_path
    if os.path.isabs(exe_path):
        return exe_path
    # パス区切り (/ または \\) を含まない裸のコマンド名 ("java" 等) は PATH 解決に委ねる
    if os.sep not in exe_path and (os.altsep is None or os.altsep not in exe_path):
        return exe_path
    return os.path.abspath(exe_path)


def _kill_process_descendants(pid: Optional[int]) -> None:
    """
    EN: Terminate descendant OS processes before killing the root process so wrapper children release ports.
    JA: ラッパー経由起動の子孫プロセスによるポート残存を防ぐため、ルート強制終了前に子孫プロセス群を停止する。
    """
    if not pid:
        return
    try:
        root = psutil.Process(int(pid))
        for child in reversed(root.children(recursive=True)):
            try:
                child.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                pass
    except (psutil.NoSuchProcess, psutil.AccessDenied, ValueError, OSError):
        pass


async def _resolve_server_label(db, server_id: str) -> str:
    """
    EN: Resolve human-friendly display name or server name for notifications, falling back to server_id.
    JA: 通知向けにサーバーの表示名または識別名を取得し、未取得時はサーバー ID へフォールバックする。
    """
    if not server_id:
        return ""
    try:
        from models import MinecraftServer
        from sqlalchemy import select

        res = await db.execute(select(MinecraftServer.display_name, MinecraftServer.name).where(MinecraftServer.id == server_id))
        row = res.first()
        if row:
            return (row[0] or row[1] or server_id).strip() or server_id
    except Exception:  # noqa: BLE001
        pass
    return server_id


# EN: The server prints this after writing a crash report and then saves its worlds, so the process must not be killed.
# JA: サーバーはクラッシュレポートの作成後にこの行を出力し、続けてワールドを保存するため、強制終了してはならない。
_CRASH_REPORT_SAVED_TEXT = "This crash report has been saved to"
# EN: An exit within this time after the message belongs to the crash, even if the exit code is 0.
# JA: この行から指定時間内の終了は、終了コードが 0 でもクラッシュによるものとみなす。
_CRASH_REPORT_EXIT_SECONDS = 120.0
_OUTPUT_DRAIN_SECONDS = 3.0
_CRASH_RECORD_WAIT_SECONDS = 45.0

_SUBPROCESS_STREAM_LIMIT = 1024 * 1024
_OVERSIZED_LINE_PREVIEW_BYTES = 4096


async def _read_stdout_line(stream, pending: bytearray, *, server_id: str) -> Optional[bytes]:
    """
    EN: Read a single line from subprocess stdout while safely truncating oversized lines instead of stopping the reader.
    JA: サブプロセス標準出力から 1 行を読み取り、上限超過行でもリーダーを停止せず安全に切り詰めて継続する。
    """
    if pending:
        nl_idx = pending.find(b"\n")
        if nl_idx != -1:
            line = bytes(pending[: nl_idx + 1])
            del pending[: nl_idx + 1]
            return line
        prefix_pending = bytes(pending)
        pending.clear()
    else:
        prefix_pending = b""

    if isinstance(stream, asyncio.StreamReader):
        try:
            raw = await asyncio.wait_for(stream.readuntil(b"\n"), timeout=1.0)
            return prefix_pending + raw
        except asyncio.TimeoutError:
            if prefix_pending:
                pending[:0] = prefix_pending
            raise
        except asyncio.IncompleteReadError as exc:
            return prefix_pending + exc.partial
        except asyncio.LimitOverrunError:
            logger.warning("Oversized console line truncated [%s]", server_id)
            preview = bytearray(prefix_pending[:_OVERSIZED_LINE_PREVIEW_BYTES])
            while True:
                try:
                    chunk = await asyncio.wait_for(stream.read(65536), timeout=1.0)
                except asyncio.TimeoutError:
                    return bytes(preview) + (b" ... [truncated]\n" if preview else b"")
                if not chunk:
                    return bytes(preview) + (b" ... [truncated]\n" if preview else b"")
                nl_idx = chunk.find(b"\n")
                if nl_idx != -1:
                    rem = _OVERSIZED_LINE_PREVIEW_BYTES - len(preview)
                    if rem > 0:
                        preview.extend(chunk[: min(nl_idx, rem)])
                    pending.extend(chunk[nl_idx + 1 :])
                    return bytes(preview) + b" ... [truncated]\n"
                rem = _OVERSIZED_LINE_PREVIEW_BYTES - len(preview)
                if rem > 0:
                    preview.extend(chunk[:rem])

    try:
        raw = await asyncio.wait_for(stream.readline(), timeout=1.0)
        return (prefix_pending + raw) if (prefix_pending or raw) else b""
    except asyncio.TimeoutError:
        if prefix_pending:
            pending[:0] = prefix_pending
        raise
    except ValueError:
        logger.warning("Oversized console line skipped [%s]", server_id)
        return None


class MinecraftProcess:
    """Java版サーバーのプロセス管理"""

    def __init__(
        self,
        server_id: str,
        server_dir: str,
        jar_file: str,
        java_path: str,
        min_mem: str,
        max_mem: str,
        jvm_args: str,
        launch_file: Optional[str] = None,
        server_type: str = "vanilla",
        memory_max_mb: Optional[int] = None,
        cpu_quota_percent: Optional[int] = None,
    ):
        self.server_id = server_id
        self.server_dir = server_dir
        self.jar_file = jar_file
        self.server_type = (server_type or "vanilla").strip().lower()
        # サーバー単位の起動ファイル名。未指定 (None/空) は jar_file にフォールバック。
        # 実際の起動コマンド (-jar の引数) にはこちらを使用する。
        self.launch_file = (launch_file or "").strip() or jar_file
        self.java_path = java_path
        self.min_mem = min_mem
        self.max_mem = max_mem
        self.jvm_args = jvm_args
        self.memory_max_mb = memory_max_mb
        self.cpu_quota_percent = cpu_quota_percent

        self.process: Optional[asyncio.subprocess.Process] = None
        self.pid: Optional[int] = None
        self.log_buffer: List[str] = []
        self._total_log_lines: int = 0
        self.log_subscribers: Set[asyncio.Queue] = set()
        self.started_at: Optional[datetime] = None
        self._reading = False
        self._stop_requested = False
        self._crash_detected_by_log = False
        self.status = "stopped"
        self.last_exit_code: Optional[int] = None
        self.last_start_error = ""
        self.restart_count = 0
        self.consecutive_crashes: int = 0
        self._reader_task: Optional[asyncio.Task] = None
        self._watch_task: Optional[asyncio.Task] = None
        self._crash_report_logged_at: Optional[float] = None
        self._run_log_cursor: tuple[int, int] = (0, 0)
        self._auto_restart_task: Optional[asyncio.Task] = None
        self._stability_task: Optional[asyncio.Task] = None
        self._resource_watchdog_task: Optional[asyncio.Task] = None
        self._online_names_lock = asyncio.Lock()
        self._cached_online_names: Optional[List[str]] = None
        self._cached_online_names_time: float = 0.0

    def _reset_lifecycle_flags(self) -> None:
        """
        EN: Reset intentional stop, log-crash, log scanner cursor, and tracked players before starting.
        JA: サーバー起動前に停止フラグ・クラッシュフラグ・ログ走査カーソル・追跡プレイヤー状態を初期化する。
        """
        self._stop_requested = False
        self._crash_detected_by_log = False
        self._crash_report_logged_at = None
        self._run_log_cursor = self._snapshot_log_cursor()
        self._cancel_lifecycle_tasks()
        try:
            from services.automation_engine.log_event_bridge import reset_log_index
            from services.automation_engine.state_tracker import AutomationStateTracker

            reset_log_index(self.server_id)
            AutomationStateTracker.instance().clear_tracked_online_players(self.server_id)
        except Exception:  # noqa: BLE001
            pass

    def _clear_tracked_players_safe(self) -> None:
        """
        EN: Clear tracked online player names cleanly on process stop or crash exit.
        JA: サーバープロセス停止時またはクラッシュ終了時に追跡オンラインプレイヤー集合を安全に初期化する。
        """
        try:
            from services.automation_engine.state_tracker import AutomationStateTracker

            AutomationStateTracker.instance().clear_tracked_online_players(self.server_id)
        except Exception:  # noqa: BLE001
            pass

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self.log_subscribers.add(q)
        # 過去ログは history イベントとして別途送信するため、ここではキューに入れない
        return q

    def unsubscribe(self, q: asyncio.Queue):
        self.log_subscribers.discard(q)

    async def _record_runtime_pid(self) -> None:
        """
        EN: Record current OS PID and creation timestamp in DB for post-crash orphan recovery.
        JA: 強制終了時の残存プロセス回収に備え、現在稼働中の PID と生成時刻を DB へ保存する。
        """
        from services.server_orphan_recovery import persist_server_runtime_pid

        await persist_server_runtime_pid(self.server_id, self.pid)

    async def _clear_runtime_pid(self) -> None:
        """
        EN: Clear persisted runtime PID metadata once the managed child process exits.
        JA: 管理子プロセスの停止または終了完了時に DB へ保存された稼働 PID 情報を消去する。
        """
        from services.server_orphan_recovery import clear_server_runtime_pid

        await clear_server_runtime_pid(self.server_id)

    async def _broadcast(self, line: str):
        self.log_buffer.append(line)
        self._total_log_lines += 1
        if len(self.log_buffer) > 2000:
            self.log_buffer = self.log_buffer[-2000:]
        for q in list(self.log_subscribers):
            try:
                q.put_nowait(line)
            except asyncio.QueueFull:
                pass

    def _snapshot_log_cursor(self) -> tuple[int, int]:
        """
        EN: Capture current monotonic log line sequence and buffer length before sending a console query.
        JA: コンソールクエリ送信前の単調増加ログ行数とバッファ長のスナップショットを取得する。
        """
        return (getattr(self, "_total_log_lines", 0), len(self.log_buffer))

    def _get_new_log_lines(self, cursor: tuple[int, int]) -> List[str]:
        """
        EN: Return log lines appended since cursor, remaining safe across 2000-line ring buffer trimming.
        JA: カーソル取得以降に追記されたログ行一覧を返す（2000行リングバッファローテーション対応）。
        """
        before_seq, before_len = cursor
        cur_seq = getattr(self, "_total_log_lines", 0)
        if cur_seq > before_seq:
            added = cur_seq - before_seq
            if not self.log_buffer:
                return []
            return list(self.log_buffer[-min(added, len(self.log_buffer)) :])
        if len(self.log_buffer) > before_len:
            return list(self.log_buffer[before_len:])
        return []

    def _open_instance_log_stream(self):
        """
        EN: Open instance append-only log file stream (<LOG_DIR>/instances/<server_id>.log).
        JA: インスタンス追記専用ログファイルストリーム (<LOG_DIR>/instances/<server_id>.log) を開く。
        """
        try:
            log_path = get_instance_log_path(self.server_id)
            max_bytes = getattr(settings, "LOG_MAX_BYTES", 0) or 0
            if max_bytes > 0 and log_path.is_file() and log_path.stat().st_size >= max_bytes:
                date_tag = datetime.now().strftime("%Y-%m-%d")
                rotated = log_path.with_name(f"{log_path.stem}_{date_tag}.log")
                suffix_idx = 1
                while rotated.exists():
                    rotated = log_path.with_name(f"{log_path.stem}_{date_tag}.log.{suffix_idx}")
                    suffix_idx += 1
                try:
                    log_path.replace(rotated)
                except OSError:
                    pass

            stream = open(log_path, "a", encoding="utf-8", errors="replace", buffering=1)
            started_iso = datetime.now(timezone.utc).isoformat()
            stream.write(f"--- [{started_iso}] Server {self.server_id} session started (PID={self.pid}) ---\n")
            return stream
        except OSError as exc:
            logger.warning("Instance log file open failed for %s: %s", self.server_id, exc)
            return None

    async def _read_output(self):
        """
        EN: Stream process stdout/stderr into memory ring buffer and instance log file with multi-encoding support.
        JA: マルチエンコーディング対応でプロセス出力をメモリリングバッファおよびインスタンスログファイルへ追記する。
        """
        from services.crash_analysis_service import is_server_diagnostic_line

        self._reading = True
        instance_stream = self._open_instance_log_stream()
        crash_keywords = [
            "java.lang.UnsupportedClassVersionError",
            'Exception in thread "main"',
            "Crash report saved to",
            "A fatal error has been detected by the Java Runtime Environment",
            "Failed to start the minecraft server",
            "Could not load provided class",
            "Segmentation fault",
        ]
        pending_stdout = bytearray()
        try:
            while self._reading and self.process and self.process.stdout:
                try:
                    raw = await _read_stdout_line(self.process.stdout, pending_stdout, server_id=self.server_id)
                    if raw is None:
                        continue
                    if not raw:
                        break
                    decoded = _decode_line(raw).rstrip()
                    if decoded:
                        if instance_stream is not None:
                            try:
                                instance_stream.write(decoded + "\n")
                            except OSError:
                                pass
                        await self._broadcast(decoded)

                        if (
                            self.status == "running"
                            and not getattr(self, "_stop_requested", False)
                            and not getattr(self, "_crash_detected_by_log", False)
                        ):
                            try:
                                from services.discord_service import extract_mc_chat_message, get_discord_service

                                parsed_chat = extract_mc_chat_message(decoded, server_type=self.server_type)
                                if parsed_chat is not None:
                                    chat_player, chat_text = parsed_chat
                                    asyncio.create_task(
                                        get_discord_service().relay_mc_chat_to_discord(
                                            self.server_id,
                                            chat_player,
                                            chat_text,
                                        )
                                    )
                            except Exception:  # noqa: BLE001
                                pass

                            # EN: Players control the text of chat lines, so only server diagnostics may signal a crash.
                            # JA: チャット行の内容はプレイヤーが決められるため、サーバー自身の診断出力だけを判定対象とする。
                            is_diagnostic = is_server_diagnostic_line(decoded)
                            if is_diagnostic and _CRASH_REPORT_SAVED_TEXT in decoded:
                                self._crash_report_logged_at = time.monotonic()

                            for kw in crash_keywords:
                                if is_diagnostic and kw in decoded:
                                    logger.warning(f"Server {self.server_id} crashed (keyword detected: {kw})")
                                    self._crash_detected_by_log = True
                                    self.status = "crashed"
                                    await self._broadcast(_i18n_msg("console.crash_keyword", kw=kw))
                                    try:
                                        self.process.kill()
                                    except Exception:  # noqa: BLE001
                                        pass
                                    break
                except asyncio.TimeoutError:
                    continue
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"Log read error [{self.server_id}]: {e}")
                    break
        finally:
            self._reading = False
            if instance_stream is not None:
                try:
                    instance_stream.flush()
                    instance_stream.close()
                except OSError:
                    pass

    def _cancel_lifecycle_tasks(self) -> None:
        """
        EN: Cancel pending auto-restart and stability evaluation background tasks.
        JA: 待機中の自動再起動タスクおよび安定稼働評価タスクをキャンセルする。
        """
        # EN: The restart and watchdog tasks call start() and stop() themselves; cancelling the running task
        #     here would abort the very operation it is performing.
        # JA: 再起動タスクと監視タスクは自ら start() や stop() を呼び出す。実行中のタスク自身をここで
        #     キャンセルすると、そのタスクが行っている処理が中断されてしまう。
        try:
            current = asyncio.current_task()
        except RuntimeError:
            current = None
        for task in (self._auto_restart_task, self._stability_task, self._resource_watchdog_task):
            if task is not None and task is not current and not task.done():
                task.cancel()
        self._auto_restart_task = None
        self._stability_task = None
        self._resource_watchdog_task = None

    async def _monitor_stability(self, seconds: int = 180) -> None:
        """
        EN: Reset consecutive crash counter after continuous stable execution for specified duration.
        JA: 指定秒数以上安定稼働を継続した場合に連続クラッシュ回数カウンターを 0 にリセットする。
        """
        try:
            await asyncio.sleep(seconds)
            if self.status == "running":
                logger.info("Server %s reached stable runtime; reset consecutive crash counter", self.server_id)
                self.consecutive_crashes = 0
                from services import crash_guard_service

                await crash_guard_service.mark_stable(self.server_id)
        except asyncio.CancelledError:
            pass

    def _sample_process_tree_cpu(self, main_proc, cached_procs: dict) -> float:
        """
        EN: Measure combined un-normalized CPU% across the server process and its descendants using cached psutil handles.
        JA: キャッシュ済み psutil ハンドルを用いて親プロセスと全子孫プロセスの合算 CPU 使用率 (%) を計測する。
        """
        import psutil

        targets = [main_proc]
        try:
            if hasattr(main_proc, "children") and callable(main_proc.children):
                targets.extend(main_proc.children(recursive=True) or [])
        except Exception:  # noqa: BLE001
            pass

        active_pids: set[int] = set()
        total_cpu = 0.0
        for proc in targets:
            pid_val = getattr(proc, "pid", None)
            pid_key = pid_val if isinstance(pid_val, int) else id(proc)
            active_pids.add(pid_key)
            tracked = cached_procs.get(pid_key)
            if tracked is None:
                tracked = proc
                cached_procs[pid_key] = tracked
            try:
                val = tracked.cpu_percent(interval=None)
                if isinstance(val, (int, float)):
                    total_cpu += max(0.0, float(val))
            except (psutil.NoSuchProcess, psutil.AccessDenied, PermissionError, OSError):
                cached_procs.pop(pid_key, None)

        for stale_key in [k for k in cached_procs if k not in active_pids]:
            cached_procs.pop(stale_key, None)
        return total_cpu

    async def _emit_cpu_quota_exceeded_alert(self, total_cpu_pct: float, over_quota_seconds: float) -> None:
        """
        EN: Emit warning logs, console banner, panel notification, metric timeline event, and automation state event on sustained CPU quota excess.
        JA: CPU 上限の連続超過時に警告ログ、コンソール通知、パネル通知、時系列イベント、およびオートメーションイベントを発行する。
        """
        cpu_int = int(round(total_cpu_pct))
        sec_int = int(round(over_quota_seconds))
        quota = int(self.cpu_quota_percent or 0)
        logger.warning(
            "Server %s exceeded CPU quota (%.1f%% > %d%%) continuously for %ds.",
            self.server_id,
            total_cpu_pct,
            quota,
            sec_int,
        )
        await self._broadcast(
            _i18n_msg(
                "console.watchdog_cpu_exceeded",
                cpu=cpu_int,
                quota=quota,
                seconds=sec_int,
            )
        )
        try:
            from services.automation_engine.state_tracker import AutomationStateTracker

            AutomationStateTracker.instance().record_event(self.server_id, "server_state.cpu_quota_exceeded")
        except Exception:  # noqa: BLE001
            pass
        try:
            from services import alert_events

            await alert_events.emit_event(
                "watchdog.cpu_quota_exceeded",
                server_id=self.server_id,
                label=f"CPU quota exceeded ({cpu_int}% > {quota}%)",
                detail={
                    "cpu_percent": round(total_cpu_pct, 1),
                    "cpu_quota_percent": quota,
                    "duration_seconds": sec_int,
                },
            )
        except Exception:  # noqa: BLE001
            pass
        try:
            from database import AsyncSessionLocal

            from services.notification_service import NotificationService

            async with AsyncSessionLocal() as db:
                server_label = await _resolve_server_label(db, self.server_id)
                await NotificationService.create(
                    db,
                    type="alert",
                    title=f"i18n:notifications.cpu_quota_exceeded_title?server={_i18n_param(server_label)}",
                    message=(
                        f"i18n:notifications.cpu_quota_exceeded_body"
                        f"?server={_i18n_param(server_label)}&cpu={cpu_int}&quota={quota}&seconds={sec_int}"
                    ),
                    detail=json.dumps(
                        {
                            "server_name": server_label,
                            "cpu_percent": round(total_cpu_pct, 1),
                            "cpu_quota_percent": quota,
                            "duration_seconds": sec_int,
                        },
                        ensure_ascii=False,
                    ),
                    server_id=self.server_id,
                    status="failed",
                    progress=100,
                )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Failed to persist CPU quota alert notification for %s: %s", self.server_id, exc)

    async def _monitor_resource_limits(self) -> None:
        """
        EN: Enforce OS CPU quota when configured and continuously monitor RSS memory and sustained CPU usage.
        JA: 設定された OS CPU 上限を適用しつつ、物理メモリ (RSS) 上限と連続 CPU 超過を監視して安全な停止や警告を実行する。
        """
        import psutil

        monitored_pid = self.pid
        cached_procs: dict = {}
        over_quota_seconds = 0.0
        last_cpu_alert_ts: Optional[float] = None
        cooldown_seconds = 300.0
        poll_interval = 5.0

        if monitored_pid and self.cpu_quota_percent and self.cpu_quota_percent > 0:
            applied_mode = apply_process_cpu_quota(monitored_pid, self.cpu_quota_percent)
            logger.info(
                "Applied CPU quota (%d%%) to server %s (PID=%d) via mode=%s",
                self.cpu_quota_percent,
                self.server_id,
                monitored_pid,
                applied_mode,
            )

        if monitored_pid:
            try:
                p_init = psutil.Process(monitored_pid)
                self._sample_process_tree_cpu(p_init, cached_procs)
            except (psutil.NoSuchProcess, psutil.AccessDenied, PermissionError, OSError):
                pass

        try:
            while self.status == "running" and self.pid:
                await asyncio.sleep(poll_interval)
                if not self.pid or self.status != "running":
                    break
                try:
                    p = psutil.Process(self.pid)
                    if not p.is_running():
                        break
                    if self.memory_max_mb:
                        rss_mb = p.memory_info().rss / (1024 * 1024)
                        if rss_mb > self.memory_max_mb:
                            logger.warning(
                                "Server %s exceeded physical RSS memory limit (%.1f MB > %d MB). Stopping safely.",
                                self.server_id,
                                rss_mb,
                                self.memory_max_mb,
                            )
                            await self._broadcast(
                                f"[SectorTail Watchdog] Memory limit exceeded ({int(rss_mb)} MB > {self.memory_max_mb} MB). Stopping server."
                            )
                            try:
                                from services.automation_engine.state_tracker import AutomationStateTracker

                                AutomationStateTracker.instance().record_event(
                                    self.server_id, "server_state.watchdog_kill"
                                )
                            except Exception:  # noqa: BLE001
                                pass
                            await self.stop(timeout=15)
                            break

                    if self.cpu_quota_percent and self.cpu_quota_percent > 0:
                        total_cpu_pct = self._sample_process_tree_cpu(p, cached_procs)
                        if total_cpu_pct > float(self.cpu_quota_percent):
                            over_quota_seconds += poll_interval
                        else:
                            over_quota_seconds = 0.0

                        if over_quota_seconds >= 60.0:
                            now_ts = time.monotonic()
                            if last_cpu_alert_ts is None or (now_ts - last_cpu_alert_ts) >= cooldown_seconds:
                                last_cpu_alert_ts = now_ts
                                await self._emit_cpu_quota_exceeded_alert(total_cpu_pct, over_quota_seconds)
                except (psutil.NoSuchProcess, psutil.AccessDenied, PermissionError, OSError):
                    break
        except asyncio.CancelledError:
            pass
        finally:
            release_process_cpu_quota(monitored_pid)

    async def start(self, *, crash_recovery: bool = False) -> bool:
        """
        EN: Launch the server. Every launch passes through here, so a reserved world reset runs right before it.
            When the launch is refused, last_start_error holds the reason and no process is created.
        JA: サーバーを起動する。すべての起動がここを通るため、予約済みのワールドリセットは必ず起動直前に行われる。
            起動を断った場合は last_start_error に理由を設定し、プロセスは生成しない。
        """
        from services.world_reset import service as world_reset

        self.last_start_error = ""
        if self.process and self.process.returncode is None:
            return False
        lock = world_reset.world_lock(self.server_id)
        if lock.locked():
            # EN: Another launch of this same process may hold the lock, so its status must not be overwritten.
            # JA: 同じプロセスの別の起動処理がロックを保持している場合があるため、その状態表示を上書きしない。
            self.last_start_error = world_reset.START_WORLD_BUSY
            if crash_recovery:
                self.status = "stopped"
        else:
            async with lock:
                try:
                    self.last_start_error = await world_reset.prepare_start(self, crash_recovery=crash_recovery)
                except Exception as exc:  # noqa: BLE001
                    logger.error("World preparation of server %s failed: %s", self.server_id, str(exc))
                    self.last_start_error = world_reset.START_RESET_FAILED
                if not self.last_start_error:
                    return await self._launch()
                self.status = "stopped"
        logger.warning("Start of server %s refused: %s", self.server_id, self.last_start_error)
        await self._broadcast(_i18n_msg(f"api.world_reset.start.{self.last_start_error}"))
        return False

    async def _launch(self) -> bool:
        """
        EN: Spawn the server process; subclasses override this for their own launch commands.
        JA: サーバープロセスを生成する。種別ごとの起動方法はサブクラスで上書きする。
        """
        self._reset_lifecycle_flags()

        # 起動コマンドは単一ソース (build_launch_argv) から生成する。
        # 設定画面のプレビューと実起動で同じコマンドが使われることを保証する。
        cmd = build_launch_argv(
            self.server_type,
            self.launch_file,
            self.min_mem,
            self.max_mem,
            self.jvm_args,
            jar_file=self.jar_file,
            java_path=self.java_path,
            server_dir=self.server_dir,
        )
        # 起動 argv 先頭トークン (java_path) の防御的絶対パス化。
        # cwd=server_dir 指定の子プロセスは相対パスを子の cwd 基準で解決するため、
        # 相対パスが混入すると [Errno 2] で起動不能となる (Ubuntu / Termux で顕在)。
        if cmd:
            cmd[0] = _absolutize_executable_path(cmd[0])

        try:
            self.process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=self.server_dir,
                limit=_SUBPROCESS_STREAM_LIMIT,
            )
            self.pid = self.process.pid
            await self._record_runtime_pid()
            self.started_at = datetime.now(timezone.utc)
            self.status = "running"
            self._reader_task = asyncio.create_task(self._read_output())
            self._watch_task = asyncio.create_task(self._watch_process())
            self._stability_task = asyncio.create_task(self._monitor_stability(180))
            if self.memory_max_mb or self.cpu_quota_percent:
                self._resource_watchdog_task = asyncio.create_task(self._monitor_resource_limits())
            logger.info(f"Server {self.server_id} started (PID={self.pid})")
            return True
        except Exception as e:  # noqa: BLE001
            # 診断性向上: 解決済み argv と cwd を ERROR ログに含める。
            logger.error(f"Failed to start server {self.server_id}: {e} (cmd={cmd!r}, cwd={self.server_dir})")
            self.status = "crashed"
            return False

    async def _watch_process(self):
        """
        EN: Monitor process exit code and update server status, alerting on crashes while ignoring normal shutdowns.
        JA: プロセス終了コードを監視してサーバー状態を更新し、正常停止を除外してクラッシュ時のみ検知する。
        """
        if not self.process:
            return
        reader = self._reader_task
        returncode = await self.process.wait()
        self.last_exit_code = returncode
        if reader is not None and not reader.done():
            # EN: The last lines often explain the exit. The wait is bounded because a child process may keep stdout open.
            # JA: 終了理由は最後の数行に出力されることが多い。子プロセスが標準出力を保持し続ける場合があるため、待機時間を制限する。
            await asyncio.wait({reader}, timeout=_OUTPUT_DRAIN_SECONDS)
        release_process_cpu_quota(self.pid)
        await self._clear_runtime_pid()
        self._clear_tracked_players_safe()
        try:
            from services.automation_engine.state_tracker import AutomationStateTracker

            AutomationStateTracker.instance().record_event(self.server_id, "server_state.exit_code_eq")
        except Exception:  # noqa: BLE001
            pass

        if getattr(self, "_stop_requested", False) or self.status in ("stopped", "stopping"):
            self.status = "stopped"
            return

        if getattr(self, "_crash_detected_by_log", False):
            self._crash_detected_by_log = False
            self.status = "crashed"
            await self._conclude_crash(returncode, killed_by_scanner=True)
            return

        if self.status == "crashed":
            return

        reported_at = self._crash_report_logged_at
        crash_reported = reported_at is not None and time.monotonic() - reported_at <= _CRASH_REPORT_EXIT_SECONDS
        if returncode == 0 and not crash_reported:
            logger.info(f"Server {self.server_id} exited normally (code=0)")
            self.status = "stopped"
            return

        if self.status == "running":
            self.status = "crashed"
            logger.warning(f"Server {self.server_id} crashed (code={returncode})")
            await self._broadcast(_i18n_msg("console.crash_exit_code", code=returncode))
            await self._conclude_crash(returncode)

    async def _conclude_crash(self, returncode: int, *, killed_by_scanner: bool = False) -> None:
        """
        EN: Record a crash, notify Discord, and schedule the delayed restart unless the crash guard blocks it.
        JA: クラッシュを記録して Discord へ通知し、クラッシュガードが遮断しない限り遅延再起動を予約する。
        """
        from services import crash_guard_service

        self._cancel_lifecycle_tasks()
        # EN: The exit code after a scanner kill only reflects that kill, so it is not evidence.
        # JA: ログ監視による強制終了後の終了コードは強制終了の結果にすぎないため、手がかりとして扱わない。
        exit_code = None if killed_by_scanner else returncode
        outcome = await crash_guard_service.register_crash(
            self.server_id,
            console_lines=self._get_new_log_lines(self._run_log_cursor),
            started_at=self.started_at,
            exit_code=exit_code,
        )
        try:
            from services.discord_service import get_discord_service

            detail = await crash_guard_service.build_discord_detail(outcome, exit_code)
            asyncio.create_task(
                get_discord_service().notify_server_event(self.server_id, event="crash", detail=detail)
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Crash notification to Discord skipped for %s: %s", self.server_id, str(exc))
        if outcome.blocked:
            await self._broadcast(_i18n_msg("console.crash_guard_open"))
        elif not self._stop_requested:
            self._auto_restart_task = asyncio.create_task(self._auto_restart_after_crash(returncode))

    async def _get_crash_restart_policy(self) -> tuple[bool, int, int]:
        """
        EN: Resolve effective crash restart policy, maximum retry count, and delay seconds from DB.
        JA: データベースから実効的なクラッシュ再起動ポリシー、最大再試行回数、および待機秒数を取得する。
        """
        enabled = False
        max_restarts = 3
        delay_sec = 10
        try:
            from database import AsyncSessionLocal
            from models import MinecraftServer
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(
                        MinecraftServer.auto_restart_on_crash,
                        MinecraftServer.auto_restart,
                        MinecraftServer.max_crash_restarts,
                        MinecraftServer.crash_restart_delay_sec,
                    ).where(MinecraftServer.id == self.server_id)
                )
                row = result.first()
                if row:
                    on_crash, legacy_restart, m_restarts, d_sec = row
                    enabled = bool(on_crash or legacy_restart)
                    if m_restarts is not None:
                        max_restarts = int(m_restarts)
                    if d_sec is not None:
                        delay_sec = int(d_sec)
                    return enabled, max_restarts, delay_sec
        except Exception as exc:  # noqa: BLE001
            logger.debug(f"Crash restart policy read failed for {self.server_id}: {exc}")

        try:
            from services.app_settings_helper import get_app_setting_bool

            enabled = await get_app_setting_bool("auto_restart_on_crash", False)
        except Exception:  # noqa: BLE001
            enabled = False
        return enabled, max_restarts, delay_sec

    async def _get_effective_auto_restart(self) -> bool:
        """
        EN: Resolve effective auto-restart policy comparing per-server preferences with global app settings.
        JA: サーバー個別設定と全体設定を比較し、クラッシュ後の実効的な自動再起動ポリシーを解決する。
        """
        enabled, _, _ = await self._get_crash_restart_policy()
        return enabled

    async def _auto_restart_after_crash(self, returncode: int) -> None:
        """
        EN: Background worker executing delayed automatic restart following unexpected server crash.
        JA: 予期せぬクラッシュ発生後に遅延を設けて自動再起動を実行するバックグラウンドワーカー。
        """
        from services import crash_guard_service

        try:
            if getattr(self, "_stop_requested", False):
                return
            enabled, max_restarts, delay_sec = await self._get_crash_restart_policy()
            if not enabled or getattr(self, "_stop_requested", False):
                return

            self.consecutive_crashes += 1
            if self.consecutive_crashes > max_restarts:
                logger.error(
                    "Server %s exceeded max crash restart attempts (%d/%d); auto-restart suspended",
                    self.server_id,
                    self.consecutive_crashes,
                    max_restarts,
                )
                await self._broadcast(_i18n_msg("console.auto_restart_failed"))
                await crash_guard_service.trip(
                    self.server_id,
                    crash_guard_service.REASON_CONSECUTIVE_LIMIT,
                    crash_count=self.consecutive_crashes,
                    max_restarts=max_restarts,
                )
                return

            logger.warning(
                "Server %s auto-restarting after crash (attempt %d/%d, code=%d) in %d seconds",
                self.server_id,
                self.consecutive_crashes,
                max_restarts,
                returncode,
                delay_sec,
            )
            await self._broadcast(_i18n_msg("console.auto_restarting", seconds=delay_sec))
            await asyncio.sleep(delay_sec)
            if getattr(self, "_stop_requested", False) or self.status != "crashed":
                return
            # EN: A launch during the delay registers a new process object; starting this one too would run two servers.
            # JA: 待機中に別の起動が行われると新しいプロセスが登録される。ここでも起動すると二重に稼働してしまう。
            if MinecraftManager.get(self.server_id) not in (None, self):
                return
            self.status = "starting"
            ok = await self.start(crash_recovery=True)
            if not ok and self.last_start_error:
                return
            if not ok:
                logger.error(f"Server {self.server_id} auto-restart failed")
                await self._broadcast(_i18n_msg("console.auto_restart_failed"))
                await crash_guard_service.trip(
                    self.server_id,
                    crash_guard_service.REASON_RESTART_FAILED,
                    crash_count=self.consecutive_crashes,
                    max_restarts=max_restarts,
                )
        except asyncio.CancelledError:
            pass
        except Exception as exc:  # noqa: BLE001
            logger.error(f"Auto-restart error for {self.server_id}: {exc}")

    async def send_command(self, command: str) -> bool:
        """
        EN: Send server command to process standard input stream stripping embedded newlines.
        JA: 改行文字を単一スペースへ置換してコマンドインジェクションを防止し、標準入力へ送信する。
        """
        if not self.process or self.process.stdin is None:
            return False
        safe_command = (command or "").replace("\r", " ").replace("\n", " ").strip()
        if not safe_command:
            return False
        try:
            self.process.stdin.write((safe_command + "\n").encode())
            await self.process.stdin.drain()
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Command send error: {e}")
            return False

    async def _send_and_capture(
        self, command: str, timeout: float = 3.0, pattern: Optional[re.Pattern] = None
    ) -> Optional[str]:
        """
        EN: Send command to server stdin and capture matching response line from output buffer.
        JA: 標準入力へコマンドを送信し、ログバッファの新規出力行からパターン一致行を待機取得する。
        """
        if self.status != "running" or not self.process:
            return None
        cursor = self._snapshot_log_cursor()
        if not await self.send_command(command):
            return None

        attempts = max(1, int(timeout / 0.1))
        for _ in range(attempts):
            for line in self._get_new_log_lines(cursor):
                if pattern is None or pattern.search(line):
                    return line
            await asyncio.sleep(0.1)
        return None

    async def get_online_player_names(self, timeout: float = 3.0) -> Optional[List[str]]:
        """
        EN: Query online player list via 'list' supporting both single-line Java and multi-line Bedrock output.
        JA: 'list' コマンドを送信して応答を解析し、Java版1行形式・統合版複数行形式の両方からプレイヤー名一覧を取得する。
        """
        if self.status != "running" or not self.process:
            return None
        from services.server_capabilities import get_server_capabilities

        if not get_server_capabilities(self.server_type).supports_console_list:
            return None
        now = time.monotonic()
        if self._cached_online_names is not None and (now - self._cached_online_names_time) < 2.0:
            return list(self._cached_online_names)

        async with self._online_names_lock:
            now = time.monotonic()
            if self._cached_online_names is not None and (now - self._cached_online_names_time) < 2.0:
                return list(self._cached_online_names)

            if self.status != "running" or not self.process:
                return None

            cursor = self._snapshot_log_cursor()
            if not await self.send_command("list"):
                return None

            pattern = re.compile(r"players online", re.I)
            count_re = re.compile(
                r"There are (\d+)(?:\s+of a max of\s+\d+|/\d+)?\s+players online:?\s*(.*)",
                re.I,
            )

            deadline = time.monotonic() + max(0.2, float(timeout))
            header_idx: Optional[int] = None
            header_match: Optional[re.Match[str]] = None

            while time.monotonic() < deadline:
                new_lines = self._get_new_log_lines(cursor)
                if header_idx is None:
                    for idx, line in enumerate(new_lines):
                        if pattern.search(line):
                            header_idx = idx
                            header_match = count_re.search(line)
                            break

                if header_idx is not None:
                    if header_match:
                        count = int(header_match.group(1))
                        if count == 0:
                            names: List[str] = []
                            self._cached_online_names = names
                            self._cached_online_names_time = time.monotonic()
                            return list(names)

                        tail = header_match.group(2).strip()
                        if tail:
                            names = [x.strip() for x in tail.split(",") if x.strip() and not x.strip().isdigit()]
                            self._cached_online_names = names
                            self._cached_online_names_time = time.monotonic()
                            return list(names)

                        # EN: Bedrock Dedicated Server prints online player names on the line following 'There are X/Y players online:'.
                        # JA: Bedrock Dedicated Server はヘッダ行 'There are X/Y players online:' の次行にプレイヤー名一覧を出力する。
                        for cand in new_lines[header_idx + 1 :]:
                            stripped = cand.strip()
                            if not stripped or _is_console_log_header_line(stripped):
                                continue
                            names = [x.strip() for x in stripped.split(",") if x.strip() and not x.strip().isdigit()]
                            self._cached_online_names = names
                            self._cached_online_names_time = time.monotonic()
                            return list(names)
                    else:
                        tail = new_lines[header_idx].split("players online", 1)[-1].lstrip(":").strip()
                        names = [x.strip() for x in tail.split(",") if x.strip() and not x.strip().isdigit()]
                        self._cached_online_names = names
                        self._cached_online_names_time = time.monotonic()
                        return list(names)

                await asyncio.sleep(0.05)

            return None

    async def get_online_player_count(self, timeout: float = 5.0) -> Optional[int]:
        """現在の参加プレイヤー数を取得する。

        コンソールコマンド ``list`` を送信し、ログバッファに新たに出力される
        "There are X of a max of Y players online" (Java 版) /
        "There are X/Y players online" (Bedrock 版) の行から人数をパースする。

        - プロセス非稼働 / コマンド送信失敗 / タイムアウト / パース失敗時は
          None を返す (呼び出し側は「取得不可」として表示をフォールバック)。
        - 既存のログ購読 (WebSocket コンソール等) には影響しない。
        - ログ解析のみで完結するため、RCON 等の追加設定は不要。
          Windows / Ubuntu / Termux の全環境で同一コードパスで動作する。
        """
        if self.status != "running" or not self.process:
            return None
        from services.server_capabilities import get_server_capabilities

        if not get_server_capabilities(self.server_type).supports_console_list:
            return None
        async with self._online_names_lock:
            cursor = self._snapshot_log_cursor()
            if not await self.send_command("list"):
                return None
            pattern_java = re.compile(r"There are (\d+) of a max of (\d+) players online")
            pattern_bedrock = re.compile(r"There are (\d+)/(\d+) players online")
            attempts = max(1, int(timeout / 0.2))
            for _ in range(attempts):
                for line in self._get_new_log_lines(cursor):
                    m = pattern_java.search(line) or pattern_bedrock.search(line)
                    if m:
                        return int(m.group(1))
                await asyncio.sleep(0.2)
            return None

    async def stop(self, timeout: Optional[float] = None) -> bool:
        self._stop_requested = True
        self._cancel_lifecycle_tasks()
        old_pid = self.pid
        self.status = "stopping"
        stype = (self.server_type or "").lower()
        if stype in ("bungeecord", "waterdogpe"):
            stop_cmd = "end"
        elif stype == "velocity":
            stop_cmd = "shutdown"
        elif stype == "mc_xbox_broadcast":
            stop_cmd = "exit"
        else:
            stop_cmd = "stop"
        await self.send_command(stop_cmd)
        if stype == "mc_xbox_broadcast":
            await self.send_command("stop")

        try:
            if stype in ("bedrock_connect", "mc_xbox_broadcast", "viaproxy"):
                try:
                    await asyncio.wait_for(self.process.wait(), timeout=timeout or 2.5)
                except asyncio.TimeoutError:
                    if self.process and self.process.returncode is None:
                        try:
                            self.process.terminate()
                        except Exception:  # noqa: BLE001
                            pass
                        await asyncio.wait_for(self.process.wait(), timeout=3.0)
            elif stype in ("waterdogpe", "geyser_standalone", "velocity", "bungeecord"):
                await asyncio.wait_for(self.process.wait(), timeout=timeout or 15)
            else:
                # Forge 等は world 保存に時間がかかるため 60 秒待機する
                await asyncio.wait_for(self.process.wait(), timeout=timeout or 60)
        except asyncio.TimeoutError:
            logger.warning(f"Server {self.server_id} did not stop within timeout, force killing")
            await self.force_kill()
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Server {self.server_id} stop wait encountered exception: {exc}")
            await self.force_kill()

        release_process_cpu_quota(old_pid)
        await self._clear_runtime_pid()
        self._clear_tracked_players_safe()
        self.status = "stopped"
        self.started_at = None
        return True

    async def force_kill(self):
        """
        EN: Forcefully terminate the process and await child process exit so held sockets are released promptly.
        JA: プロセスを強制終了し、保持しているソケットが確実に解放されるよう子プロセスの終了を待機する。
        """
        self._stop_requested = True
        self._cancel_lifecycle_tasks()
        try:
            from services.automation_engine.state_tracker import AutomationStateTracker

            AutomationStateTracker.instance().record_event(self.server_id, "server_state.force_killed")
        except Exception:  # noqa: BLE001
            pass
        _kill_process_descendants(self.pid)
        proc = self.process
        if proc:
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass
            if getattr(proc, "returncode", None) is None and callable(getattr(proc, "wait", None)):
                try:
                    wait_res = proc.wait()
                    if inspect.isawaitable(wait_res):
                        await asyncio.wait_for(wait_res, timeout=5.0)
                except Exception:  # noqa: BLE001
                    pass
        old_pid = self.pid
        self.status = "stopped"
        self.pid = None
        self.started_at = None
        release_process_cpu_quota(old_pid)
        await self._clear_runtime_pid()

    def get_resource_usage(self) -> dict:
        """
        EN: Sample CPU and memory telemetry, verifying process liveness and resetting status if deceased.
        JA: CPU およびメモリ使用率テレメトリを計測し、プロセスの生存を確認して異常終了時は stopped へリセットする。
        """
        if not self.pid:
            return {"cpu": 0.0, "memory_mb": 0.0}

        # EN: Verify process liveness while treating OS permission denials on restricted platforms safely.
        # JA: プロセス生存確認を行い、OS 権限制限（Termux 等）で /proc 参照が拒否された場合は生存状態を維持する。
        try:
            alive = psutil.pid_exists(self.pid)
        except (PermissionError, OSError):
            alive = self.process is not None and self.process.returncode is None
        if not alive:
            if self.status in ("running", "starting", "stopping"):
                logger.warning(f"Process {self.pid} for server {self.server_id} is dead. Resetting status to stopped.")
                self.status = "stopped"
                self.pid = None
                self.process = None
            return {"cpu": 0.0, "memory_mb": 0.0}

        try:
            proc = psutil.Process(self.pid)
            mem_mb = proc.memory_info().rss / 1024 / 1024
        except psutil.NoSuchProcess:
            if self.status in ("running", "starting", "stopping"):
                self.status = "stopped"
                self.pid = None
                self.process = None
            return {"cpu": 0.0, "memory_mb": 0.0}
        except (psutil.AccessDenied, PermissionError, OSError):
            mem_mb = 0.0

        # CPU% はプラットフォーム共通ヘルパで取得 (0-100 に正規化+クランプ)。
        # - Windows / Ubuntu : psutil 経由 + コア数正規化
        # - Termux          : 自プロセス % で代用 (子 PID は権限不足のため)
        cpu = 0.0
        try:
            cpu = process_cpu_percent_safe(self.pid, interval=0.1)
        except Exception:  # noqa: BLE001
            cpu = 0.0
        return {"cpu": cpu, "memory_mb": mem_mb}


class BedrockProcess(MinecraftProcess):
    """
    Bedrock Dedicated Server 専用プロセス管理
    """

    def __init__(
        self,
        server_id: str,
        server_dir: str,
        launch_file: str = "",
        memory_max_mb: Optional[int] = None,
        cpu_quota_percent: Optional[int] = None,
    ):
        super().__init__(
            server_id=server_id,
            server_dir=server_dir,
            jar_file="",
            java_path="",
            min_mem="",
            max_mem="",
            jvm_args="",
            launch_file=launch_file,
            server_type="bedrock",
            memory_max_mb=memory_max_mb,
            cpu_quota_percent=cpu_quota_percent,
        )

    def _get_executable(self) -> str:
        # EN: Resolve Bedrock executable path using configured launch_file or OS default filename.
        # JA: サーバー単位の launch_file を優先し、未指定時は OS 既定の実行ファイルパスを使用する。
        custom = (self.launch_file or "").strip()
        if custom:
            return os.path.join(self.server_dir, custom)
        if platform.system().lower() == "windows":
            exe = os.path.join(self.server_dir, "bedrock_server.exe")
        else:
            exe = os.path.join(self.server_dir, "bedrock_server")
        return exe

    def _ensure_executable(self, exe_path: str):
        if platform.system().lower() != "windows" and os.path.exists(exe_path):
            st = os.stat(exe_path)
            if not (st.st_mode & stat.S_IEXEC):
                os.chmod(exe_path, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
                logger.info(f"chmod +x applied to {exe_path}")

    async def _launch(self) -> bool:
        self._reset_lifecycle_flags()
        #   公式 Bedrock Dedicated Server は x86_64 / glibc 前提の Linux バイナリ
        #   のみ配布されており、ARM + bionic libc の Termux では実行できない。
        #   そのまま spawn すると不可解な Exec format error 等になるため、
        #   ここで明示的に起動を拒否し、理由をコンソールへ通知する。
        if is_termux():
            logger.error(f"Server {self.server_id}: Bedrock Dedicated Server is not supported on Termux")
            # EN: Broadcast localized console notice explaining Termux platform restriction.
            # JA: i18n キー形式のメッセージで Termux プラットフォーム制約をコンソールへ通知する。
            await self._broadcast(_i18n_msg("console.bedrock_not_supported_termux"))
            self.status = "crashed"
            return False

        exe = self._get_executable()
        if not os.path.exists(exe):
            logger.error(f"Bedrock executable not found: {exe}")
            # 実行ファイル不在時もユーザーへ理由を通知する。
            await self._broadcast(_i18n_msg("console.launch_file_not_found", file=os.path.basename(exe)))
            self.status = "crashed"
            return False

        self._ensure_executable(exe)

        env = os.environ.copy()
        if platform.system().lower() == "linux":
            existing = env.get("LD_LIBRARY_PATH", "")
            env["LD_LIBRARY_PATH"] = f"{self.server_dir}:{existing}" if existing else self.server_dir

        # Bedrock 実行ファイルも絶対パス化してから spawn する
        # (cwd=server_dir 基準の相対解決を防ぐ横断適用)。
        exe = _absolutize_executable_path(exe)

        try:
            self.process = await asyncio.create_subprocess_exec(
                exe,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=self.server_dir,
                env=env,
                limit=_SUBPROCESS_STREAM_LIMIT,
            )
            self.pid = self.process.pid
            await self._record_runtime_pid()
            self.started_at = datetime.now(timezone.utc)
            self.status = "running"
            self._reader_task = asyncio.create_task(self._read_output())
            self._watch_task = asyncio.create_task(self._watch_process())
            self._stability_task = asyncio.create_task(self._monitor_stability(180))
            if self.memory_max_mb or self.cpu_quota_percent:
                self._resource_watchdog_task = asyncio.create_task(self._monitor_resource_limits())
            logger.info(f"Bedrock server {self.server_id} started (PID={self.pid})")
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to start Bedrock server {self.server_id}: {e} (exe={exe}, cwd={self.server_dir})")
            self.status = "crashed"
            return False

    async def send_command(self, command: str) -> bool:
        """
        EN: Send server command to Bedrock process standard input stripping embedded newlines.
        JA: 改行文字を単一スペースへ置換してコマンドインジェクションを防止し、標準入力へ送信する。
        """
        if not self.process or self.process.stdin is None:
            return False
        safe_command = (command or "").replace("\r", " ").replace("\n", " ").strip()
        if not safe_command:
            return False
        try:
            self.process.stdin.write((safe_command + "\n").encode())
            await self.process.stdin.drain()
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Bedrock command send error: {e}")
            return False

    async def stop(self, timeout: Optional[float] = None) -> bool:
        self._stop_requested = True
        self._cancel_lifecycle_tasks()
        old_pid = self.pid
        self.status = "stopping"
        stype = (self.server_type or "").lower()
        if stype in ("bungeecord", "waterdogpe"):
            stop_cmd = "end"
        elif stype == "velocity":
            stop_cmd = "shutdown"
        elif stype == "mc_xbox_broadcast":
            stop_cmd = "exit"
        else:
            stop_cmd = "stop"
        await self.send_command(stop_cmd)
        if stype == "mc_xbox_broadcast":
            await self.send_command("stop")

        try:
            if stype in ("bedrock_connect", "mc_xbox_broadcast", "viaproxy"):
                try:
                    await asyncio.wait_for(self.process.wait(), timeout=timeout or 2.5)
                except asyncio.TimeoutError:
                    if self.process and self.process.returncode is None:
                        try:
                            self.process.terminate()
                        except Exception:  # noqa: BLE001
                            pass
                        await asyncio.wait_for(self.process.wait(), timeout=3.0)
            elif stype in ("waterdogpe", "geyser_standalone", "velocity", "bungeecord"):
                await asyncio.wait_for(self.process.wait(), timeout=timeout or 15)
            else:
                # Forge 等は world 保存に時間がかかるため 60 秒待機する
                await asyncio.wait_for(self.process.wait(), timeout=timeout or 60)
        except asyncio.TimeoutError:
            logger.warning(f"Server {self.server_id} did not stop within timeout, force killing")
            await self.force_kill()
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Server {self.server_id} stop wait encountered exception: {exc}")
            await self.force_kill()

        release_process_cpu_quota(old_pid)
        await self._clear_runtime_pid()
        self._clear_tracked_players_safe()
        self.status = "stopped"
        self.started_at = None
        return True


class FabricProcess(MinecraftProcess):
    """
    Fabric サーバー専用プロセス管理。
    """

    async def _launch(self) -> bool:
        self._reset_lifecycle_flags()

        # EN: Delegate launch argv construction (filtering internal meta-tokens) to build_launch_argv.
        # JA: 起動コマンドは単一ソース (build_launch_argv) から生成し、メタ情報プレフィックスも同側で除外する。
        cmd = build_launch_argv(
            "fabric",
            self.launch_file,
            self.min_mem,
            self.max_mem,
            self.jvm_args,
            jar_file=self.jar_file,
            java_path=self.java_path,
            server_dir=self.server_dir,
        )
        # 起動 argv 先頭トークン (java_path) の防御的絶対パス化。
        if cmd:
            cmd[0] = _absolutize_executable_path(cmd[0])

        try:
            self.process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=self.server_dir,
                limit=_SUBPROCESS_STREAM_LIMIT,
            )
            self.pid = self.process.pid
            await self._record_runtime_pid()
            self.started_at = datetime.now(timezone.utc)
            self.status = "running"
            self._reader_task = asyncio.create_task(self._read_output())
            self._watch_task = asyncio.create_task(self._watch_process())
            self._stability_task = asyncio.create_task(self._monitor_stability(180))
            if self.memory_max_mb or self.cpu_quota_percent:
                self._resource_watchdog_task = asyncio.create_task(self._monitor_resource_limits())
            logger.info(f"Fabric server {self.server_id} started (PID={self.pid}) cmd={cmd!r}")
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to start Fabric server {self.server_id}: {e} (cmd={cmd!r}, cwd={self.server_dir})")
            self.status = "crashed"
            return False


class ForgeProcess(MinecraftProcess):
    """
    EN: Minecraft server process subclass specialized for Forge loaders prioritizing direct argfile execution.
    JA: argfile を優先して直接 Java を起動する Forge ローダー専用プロセスサブクラス。
    """

    def _detect_forge_runtime_version(self) -> str:
        """
        EN: Resolve Forge 1.17+ runtime version identifier from server filesystem structure.
        JA: サーバーディレクトリ構造から Forge 1.17+ のランタイムバージョン識別子を解決する。
        """
        m = re.search(r"(?:neo)?forge-([\d.]+-[\d.]+(?:\.[\d.]+)*)-installer\.jar", self.jar_file or "")
        if m:
            return m.group(1)

        matches = sorted(
            p
            for p in glob.glob(os.path.join(self.server_dir, "libraries", "net", "minecraftforge", "forge", "*"))
            if os.path.isdir(p)
        )
        if matches:
            return os.path.basename(matches[-1])
        return ""

    def _detect_mc_version(self) -> str:
        runtime_version = self._detect_forge_runtime_version()
        if not runtime_version:
            return ""
        return runtime_version.split("-", 1)[0]

    def _to_rel_argfile(self, path: str) -> str:
        rel = os.path.relpath(path, self.server_dir)
        return rel.replace(os.sep, "/")

    def _find_forge_argfile(self) -> Optional[str]:
        # 検出ロジックは services/launch_command.find_modded_argfile に委譲する。
        # これにより「実起動の argfile 選択」と「プレビュー表示の argfile 選択」が
        # 完全に一致する (ランタイム識別子優先 → glob フォールバックは同一)。
        return find_modded_argfile("forge", self.server_dir, self.jar_file)

    async def _launch(self) -> bool:
        self._reset_lifecycle_flags()

        mc_version = self._detect_mc_version()
        if mc_version.startswith("26."):
            logger.info(f"Forge runtime {mc_version} detected, ensuring Java 25...")
            self.java_path = await ensure_java("26.1")

        argfile_path = self._find_forge_argfile()

        # 起動 argv の生成は build_launch_argv に集約し、
        # argfile → run スクリプト → jar 直起動の分岐を単一ソースから取得する。
        run_script = "run.bat" if platform.system().lower() == "windows" else "run.sh"
        run_script_path = os.path.join(self.server_dir, run_script)
        if not argfile_path and os.path.isfile(run_script_path) and platform.system().lower() != "windows":
            st = os.stat(run_script_path)
            os.chmod(run_script_path, st.st_mode | stat.S_IEXEC)

        cmd = build_launch_argv(
            "forge",
            self.launch_file,
            self.min_mem,
            self.max_mem,
            self.jvm_args,
            jar_file=self.jar_file,
            java_path=self.java_path,
            server_dir=self.server_dir,
        )
        # 起動 argv 先頭トークン (java_path) の防御的絶対パス化。
        # run.sh / argfile 経由起動でも先頭は java 実行ファイルのため共通適用。
        if cmd:
            cmd[0] = _absolutize_executable_path(cmd[0])
        launch_mode = "argfile" if argfile_path else ("run_script" if os.path.isfile(run_script_path) else "jar_direct")

        env = os.environ.copy()
        if self.java_path and self.java_path != "java":
            java_bin_dir = os.path.dirname(self.java_path)
            java_home_dir = os.path.dirname(java_bin_dir)
            env["JAVA_HOME"] = java_home_dir

            path_key = "PATH"
            for k in env.keys():
                if k.upper() == "PATH":
                    path_key = k
                    break
            env[path_key] = f"{java_bin_dir}{os.pathsep}{env.get(path_key, '')}"

        try:
            self.process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=self.server_dir,
                env=env,
                limit=_SUBPROCESS_STREAM_LIMIT,
            )
            self.pid = self.process.pid
            await self._record_runtime_pid()
            self.started_at = datetime.now(timezone.utc)
            self.status = "running"
            self._reader_task = asyncio.create_task(self._read_output())
            self._watch_task = asyncio.create_task(self._watch_process())
            self._stability_task = asyncio.create_task(self._monitor_stability(180))
            if self.memory_max_mb or self.cpu_quota_percent:
                self._resource_watchdog_task = asyncio.create_task(self._monitor_resource_limits())
            logger.info(f"Forge server {self.server_id} started (PID={self.pid}) mode={launch_mode} cmd={cmd!r}")
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to start Forge server {self.server_id}: {e} (cmd={cmd!r}, cwd={self.server_dir})")
            self.status = "crashed"
            return False


class NeoForgeProcess(ForgeProcess):
    """
    EN: Minecraft server process subclass specialized for modern NeoForge launch specifications.
    JA: モダン NeoForge 起動仕様に対応した NeoForge サーバー専用プロセスサブクラス。
    """

    def _detect_forge_runtime_version(self) -> str:
        # jar_file 名から NeoForge バージョンを拾う (例: neoforge-21.1.95-installer.jar)
        m = re.search(
            r"neoforge-([\d.]+(?:-[A-Za-z0-9.]+)?)-installer\.jar",
            self.jar_file or "",
        )
        if m:
            return m.group(1)

        # フォールバック: libraries/net/neoforged/neoforge/* を走査
        matches = sorted(
            p
            for p in glob.glob(
                os.path.join(
                    self.server_dir,
                    "libraries",
                    "net",
                    "neoforged",
                    "neoforge",
                    "*",
                )
            )
            if os.path.isdir(p)
        )
        if matches:
            return os.path.basename(matches[-1])
        return ""

    def _detect_mc_version(self) -> str:
        """
        NeoForge runtime version から Minecraft バージョンを導出する。

        NeoForge の version 規則は新旧系列で規則が分かれるため、
        詳細は services/neoforge_version.py の docstring を参照。
            旧系列 (NF major < 26):  21.1.95       -> 1.21.1
            新系列 (NF major >= 26): 26.1.0.5-beta -> 26.1 / 26.1.2.71 -> 26.1.2
        規則不一致や既存呼び出し側との下位互換性を保つため、None は空文字列へ正規化する。
        """
        runtime_version = self._detect_forge_runtime_version()
        if not runtime_version:
            return ""
        return _neoforge_derive_mc_version(runtime_version) or ""

    def _find_forge_argfile(self) -> Optional[str]:
        """
        EN: Locate Forge or NeoForge argfile path under libraries directory structure.
        JA: libraries ディレクトリ配下の Forge または NeoForge argfile パスを探索する。
        """
        return find_modded_argfile("neoforge", self.server_dir, self.jar_file)

    async def _launch(self) -> bool:
        self._reset_lifecycle_flags()

        # NeoForge は Minecraft 1.20.2+ / Java 21+ 要求だが、Forge 1.21+ と仕様が近いため
        # Java 25 取得ロジックを ForgeProcess._launch と揃えておく。
        mc_version = self._detect_mc_version()
        if mc_version.startswith("26."):
            logger.info(f"NeoForge runtime mc={mc_version} detected, ensuring Java 25...")
            self.java_path = await ensure_java("26.1")

        argfile_path = self._find_forge_argfile()

        # EN: Unify command construction through build_launch_argv to ensure consistent execution.
        # JA: 実行コマンドの整合性を保証するため build_launch_argv による生成に統一する。
        run_script = "run.bat" if platform.system().lower() == "windows" else "run.sh"
        run_script_path = os.path.join(self.server_dir, run_script)
        if not argfile_path and os.path.isfile(run_script_path) and platform.system().lower() != "windows":
            st = os.stat(run_script_path)
            os.chmod(run_script_path, st.st_mode | stat.S_IEXEC)

        cmd = build_launch_argv(
            "neoforge",
            self.launch_file,
            self.min_mem,
            self.max_mem,
            self.jvm_args,
            jar_file=self.jar_file,
            java_path=self.java_path,
            server_dir=self.server_dir,
        )
        # 起動 argv 先頭トークン (java_path) の防御的絶対パス化。
        if cmd:
            cmd[0] = _absolutize_executable_path(cmd[0])
        launch_mode = "argfile" if argfile_path else ("run_script" if os.path.isfile(run_script_path) else "jar_direct")

        env = os.environ.copy()
        if self.java_path and self.java_path != "java":
            java_bin_dir = os.path.dirname(self.java_path)
            java_home_dir = os.path.dirname(java_bin_dir)
            env["JAVA_HOME"] = java_home_dir

            path_key = "PATH"
            for k in env.keys():
                if k.upper() == "PATH":
                    path_key = k
                    break
            env[path_key] = f"{java_bin_dir}{os.pathsep}{env.get(path_key, '')}"

        try:
            self.process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=self.server_dir,
                env=env,
                limit=_SUBPROCESS_STREAM_LIMIT,
            )
            self.pid = self.process.pid
            await self._record_runtime_pid()
            self.started_at = datetime.now(timezone.utc)
            self.status = "running"
            self._reader_task = asyncio.create_task(self._read_output())
            self._watch_task = asyncio.create_task(self._watch_process())
            self._stability_task = asyncio.create_task(self._monitor_stability(180))
            if self.memory_max_mb or self.cpu_quota_percent:
                self._resource_watchdog_task = asyncio.create_task(self._monitor_resource_limits())
            logger.info(f"NeoForge server {self.server_id} started (PID={self.pid}) mode={launch_mode} cmd={cmd!r}")
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to start NeoForge server {self.server_id}: {e} (cmd={cmd!r}, cwd={self.server_dir})")
            self.status = "crashed"
            return False


class MinecraftManager:
    """全サーバーのプロセスを一元管理"""

    _processes: Dict[str, MinecraftProcess] = {}

    @classmethod
    def get(cls, server_id: str) -> Optional[MinecraftProcess]:
        return cls._processes.get(server_id)

    @classmethod
    def set(cls, server_id: str, proc: MinecraftProcess):
        cls._processes[server_id] = proc

    @classmethod
    async def wait_crash_recorded(cls, server_id: str) -> None:
        """
        EN: Wait until a crash in progress has been recorded, so that a launch reacting to it sees the guard state.
        JA: 処理中のクラッシュの記録完了を待つ。クラッシュに反応した起動が、最新のガード状態を参照できるようにする。
        """
        proc = cls._processes.get(server_id)
        if not isinstance(proc, MinecraftProcess) or proc.status != "crashed":
            return
        task = proc._watch_task
        if task is not None and not task.done():
            await asyncio.wait({task}, timeout=_CRASH_RECORD_WAIT_SECONDS)

    @classmethod
    def cancel_pending_restart(cls, server_id: str) -> None:
        """
        EN: Drop the delayed restart of a crashed process before another launch path takes over.
        JA: 別の経路で起動する前に、クラッシュしたプロセスの待機中の再起動を取り消す。
        """
        proc = cls._processes.get(server_id)
        if isinstance(proc, MinecraftProcess) and proc.status == "crashed":
            proc._cancel_lifecycle_tasks()

    @classmethod
    def remove(cls, server_id: str):
        cls._processes.pop(server_id, None)

    @classmethod
    def all(cls) -> Dict[str, MinecraftProcess]:
        return cls._processes
