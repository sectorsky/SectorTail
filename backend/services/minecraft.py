"""
Minecraft Process Management Service
Controls server start/stop/restart, reads logs via WebSocket

[Fix②] 文字化けとエラーポップアップの修正:
  - _read_output() でマルチエンコーディング対応
    (utf-8 → cp932 → latin-1 の順で試行)
  - _watch_process() で正常終了 (stopped/stopping) 時は
    クラッシュメッセージを出さないよう修正
  - プロセス終了コード 0 はクラッシュではなく正常終了として扱う
[Fix④] 幽霊プロセス対策:
  - get_resource_usage() 呼び出し時に psutil.pid_exists で生存確認を行い、
    死んでいれば status を 'stopped' にリセットする。
[AUDIT-04 修正] クラッシュ時の自動再起動:
  サーバー設定の「クラッシュ時に自動再起動」トグル (minecraft_servers.auto_restart)
  や全体設定の auto_restart_on_crash を立てても、プロセス監視ループ
  (_watch_process) は status を crashed に変えて終わるだけで、再起動する
  ロジックが存在しなかった。本修正で _watch_process のクラッシュ検出直後に
  実効フラグを評価し、有効なら猶予 (5 秒) を置いて start() を再呼び出しする。
  優先順位は「サーバー個別設定 (DB) → 全体設定 (app_settings)」で、
  どちらも取得不能なら安全側 (再起動しない) に倒す。
"""

import asyncio
import glob
import os
import platform
import re
import stat
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set

import psutil
from core.config import settings
from core.logging import get_instance_log_path, get_logger
from core.platform_utils import is_termux, process_cpu_percent_safe

from services.java_manager import ensure_java

# [改修①-2] 起動コマンド生成を単一ソース (services/launch_command.py) へ集約。
# 実起動と設定画面プレビューが同じロジックを使うため両者は常に一致する。
from services.launch_command import build_launch_argv, find_modded_argfile
from services.neoforge_version import derive_mc_version as _neoforge_derive_mc_version

logger = get_logger("app.minecraft")


# [改修①-2/i18n] コンソールへ配信するユーザー向けシステムメッセージは
# ハードコードせず ``[i18n:<key>?param=value]`` 形式で送る。
# フロントエンド (ConsoleViewer) がこの形式を検出して現在言語 (ja/en) に翻訳する。
def _i18n_msg(key: str, **params) -> str:
    from urllib.parse import quote

    qs = ""
    if params:
        qs = "?" + "&".join(f"{k}={quote(str(v))}" for k, v in params.items())
    return f"[{settings.APP_NAME}] [i18n:{key}{qs}]"


def _decode_line(raw: bytes) -> str:
    """
    [Fix②] バイト列をデコードする。
    Java / Windows サーバー (Forge 等) は cp932 / Shift-JIS を出力することがあるため、
    utf-8 → cp932 → latin-1 の順で試行する。
    """
    for enc in ("utf-8", "cp932", "latin-1"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    # 全て失敗した場合は utf-8 で errors='replace' にフォールバック
    return raw.decode("utf-8", errors="replace")


# [TSK-04] exec 系 API へ渡す実行ファイルパスの絶対パス化ガード (防御的・二重防御)。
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
    ):
        self.server_id = server_id
        self.server_dir = server_dir
        self.jar_file = jar_file
        self.server_type = (server_type or "vanilla").strip().lower()
        # [改修①] サーバー単位の起動ファイル名。未指定 (None/空) は jar_file にフォールバック。
        # 実際の起動コマンド (-jar の引数) にはこちらを使用する。
        self.launch_file = (launch_file or "").strip() or jar_file
        self.java_path = java_path
        self.min_mem = min_mem
        self.max_mem = max_mem
        self.jvm_args = jvm_args

        self.process: Optional[asyncio.subprocess.Process] = None
        self.pid: Optional[int] = None
        self.log_buffer: List[str] = []
        self.log_subscribers: Set[asyncio.Queue] = set()
        self.started_at: Optional[datetime] = None
        self._reading = False
        self.status = "stopped"
        self.restart_count = 0

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self.log_subscribers.add(q)
        # 過去ログは history イベントとして別途送信するため、ここではキューに入れない
        return q

    def unsubscribe(self, q: asyncio.Queue):
        self.log_subscribers.discard(q)

    async def _broadcast(self, line: str):
        self.log_buffer.append(line)
        if len(self.log_buffer) > 2000:
            self.log_buffer = self.log_buffer[-2000:]
        for q in list(self.log_subscribers):
            try:
                q.put_nowait(line)
            except asyncio.QueueFull:
                pass

    def _open_instance_log_stream(self):
        """プロセスの stdout/stderr ストリーミング出力先 (<LOG_DIR>/instances/<server_id>.log) を開く。

        システムロガー (core/logging.py) には流し込まず、インスタンス専用ファイルへ UTF-8 で分離追記する。
        起動時に LOG_MAX_BYTES を超過していた場合は日付付きファイル (<server_id>_YYYY-MM-DD.log) へ退避する。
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
            stream.write(
                f"--- [{started_iso}] Server {self.server_id} session started (PID={self.pid}) ---\n"
            )
            return stream
        except OSError as exc:
            logger.warning("Instance log file open failed for %s: %s", self.server_id, exc)
            return None

    async def _read_output(self):
        """[Fix②] プロセスの標準出力・エラー出力を読み取り、ログバッファおよび
        <LOG_DIR>/instances/<server_id>.log にストリーミング追記する。
        マルチエンコーディング対応 (_decode_line) で文字化けを防ぐ。
        """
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
            "Failed to open",
        ]
        try:
            while self._reading and self.process and self.process.stdout:
                try:
                    raw = await asyncio.wait_for(self.process.stdout.readline(), timeout=1.0)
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

                        if self.status == "running":
                            for kw in crash_keywords:
                                if kw in decoded:
                                    logger.warning(f"Server {self.server_id} crashed (keyword detected: {kw})")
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

    async def start(self) -> bool:
        if self.process and self.process.returncode is None:
            return False

        # [改修①-2] 起動コマンドは単一ソース (build_launch_argv) から生成する。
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
        # [TSK-04] 起動 argv 先頭トークン (java_path) の防御的絶対パス化。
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
            )
            self.pid = self.process.pid
            self.started_at = datetime.now(timezone.utc)
            self.status = "running"
            asyncio.create_task(self._read_output())
            asyncio.create_task(self._watch_process())
            logger.info(f"Server {self.server_id} started (PID={self.pid})")
            return True
        except Exception as e:  # noqa: BLE001
            # [TSK-04] 診断性向上: 解決済み argv と cwd を ERROR ログに含める。
            logger.error(f"Failed to start server {self.server_id}: {e} (cmd={cmd!r}, cwd={self.server_dir})")
            self.status = "crashed"
            return False

    async def _watch_process(self):
        """
        [Fix②] プロセス終了を監視する。
        - status が 'running' のまま終了した場合のみクラッシュとして扱う
        - stop() / force_kill() から呼ばれた場合 (status == 'stopping'/'stopped') は
          クラッシュメッセージを出さない
        - 終了コード 0 は正常終了として扱う
        """
        if not self.process:
            return
        returncode = await self.process.wait()

        if self.status in ("stopped", "stopping"):
            self.status = "stopped"
            return

        if self.status == "crashed":
            return

        if returncode == 0:
            logger.info(f"Server {self.server_id} exited normally (code=0)")
            self.status = "stopped"
            return

        if self.status == "running":
            self.status = "crashed"
            logger.warning(f"Server {self.server_id} crashed (code={returncode})")
            await self._broadcast(_i18n_msg("console.crash_exit_code", code=returncode))
            # [AUDIT-04] クラッシュ時自動再起動。DB の個別フラグ → 全体設定の順で
            # 実効値を解決し、有効ならバックグラウンドで再起動を試みる。
            asyncio.create_task(self._auto_restart_after_crash(returncode))

    async def _get_effective_auto_restart(self) -> bool:
        """[AUDIT-04] 自動再起動の実効フラグを解決する。

        優先順位: サーバー個別 (minecraft_servers.auto_restart)
                  → 全体設定 (app_settings.auto_restart_on_crash)
        いずれの取得にも失敗した場合は False (再起動しない = 安全側)。
        イベントループ内で同期的に動くため DB アクセスは AsyncSessionLocal を使う。
        """
        try:
            from database import AsyncSessionLocal
            from models import MinecraftServer
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(MinecraftServer.auto_restart).where(MinecraftServer.id == self.server_id)
                )
                value = result.scalar_one_or_none()
                if value is not None:
                    return bool(value)
        except Exception as exc:  # noqa: BLE001
            logger.debug(f"auto_restart flag read failed for {self.server_id}: {exc}")
        # 個別設定が取れない場合は全体設定にフォールバック
        try:
            from services.app_settings_helper import get_app_setting_bool

            return await get_app_setting_bool("auto_restart_on_crash", False)
        except Exception:  # noqa: BLE001
            return False

    async def _auto_restart_after_crash(self, returncode: int) -> None:
        """[AUDIT-04] クラッシュ検出後の自動再起動ワーカー。

        再起動ループ防止のため 5 秒の猶予を置き、その間に手動停止等で
        状態が変わっていないか (status が 'crashed' のままか) を確認してから
        start() を呼ぶ。start() 自体は既に二重起動ガードを持つ。
        """
        try:
            if not await self._get_effective_auto_restart():
                return
            await asyncio.sleep(5)
            if self.status != "crashed":
                return  # 手動で停止/再起動された等
            logger.warning(f"Server {self.server_id} auto-restarting after crash (code={returncode})")
            await self._broadcast(_i18n_msg("console.auto_restarting", seconds=5))
            self.status = "starting"
            ok = await self.start()
            if not ok:
                logger.error(f"Server {self.server_id} auto-restart failed")
                await self._broadcast(_i18n_msg("console.auto_restart_failed"))
        except Exception as exc:  # noqa: BLE001
            logger.error(f"Auto-restart error for {self.server_id}: {exc}")

    async def send_command(self, command: str) -> bool:
        if not self.process or self.process.stdin is None:
            return False
        try:
            self.process.stdin.write((command + "\n").encode())
            await self.process.stdin.drain()
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Command send error: {e}")
            return False

    async def get_online_player_names(self, timeout: float = 3.0):
        response = await self._send_and_capture("list", timeout=timeout, pattern=re.compile(r"players online", re.I))
        if not response:
            return None
        tail = response.split(":", 1)[-1].replace("\n", ",").strip()
        return [x.strip() for x in tail.split(",") if x.strip() and not x.strip().isdigit()]

    async def get_online_player_count(self, timeout: float = 5.0) -> Optional[int]:
        """[改修⑥] 現在の参加プレイヤー数を取得する。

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
        before = len(self.log_buffer)
        if not await self.send_command("list"):
            return None
        pattern_java = re.compile(r"There are (\d+) of a max of (\d+) players online")
        pattern_bedrock = re.compile(r"There are (\d+)/(\d+) players online")
        attempts = max(1, int(timeout / 0.2))
        for _ in range(attempts):
            for line in self.log_buffer[before:]:
                m = pattern_java.search(line) or pattern_bedrock.search(line)
                if m:
                    return int(m.group(1))
            await asyncio.sleep(0.2)
        return None

    async def stop(self) -> bool:
        self.status = "stopping"
        stype = (self.server_type or "").lower()
        if stype == "bungeecord":
            stop_cmd = "end"
        elif stype == "velocity":
            stop_cmd = "shutdown"
        else:
            stop_cmd = "stop"
        await self.send_command(stop_cmd)
        try:
            # Forge は world 保存に時間がかかるため 60 秒待機する
            await asyncio.wait_for(self.process.wait(), timeout=60)
        except asyncio.TimeoutError:
            logger.warning(f"Server {self.server_id} did not stop within 60s, force killing")
            await self.force_kill()
        self.status = "stopped"
        self.started_at = None
        return True

    async def force_kill(self):
        if self.process:
            try:
                self.process.kill()
            except Exception:  # noqa: BLE001
                pass
        self.status = "stopped"

    def get_resource_usage(self) -> dict:
        """
        [Fix④] リソース取得時にプロセスの生存確認を行う。
        プロセスが死んでいればステータスを 'stopped' にリセットする。
        """
        if not self.pid:
            return {"cpu": 0.0, "memory_mb": 0.0}

        # 生存確認
        if not psutil.pid_exists(self.pid):
            if self.status in ("running", "starting", "stopping"):
                logger.warning(f"Process {self.pid} for server {self.server_id} is dead. Resetting status to stopped.")
                self.status = "stopped"
                self.pid = None
                self.process = None
            return {"cpu": 0.0, "memory_mb": 0.0}

        try:
            proc = psutil.Process(self.pid)
            mem_mb = proc.memory_info().rss / 1024 / 1024
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            if self.status in ("running", "starting", "stopping"):
                self.status = "stopped"
                self.pid = None
                self.process = None
            return {"cpu": 0.0, "memory_mb": 0.0}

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

    def __init__(self, server_id: str, server_dir: str, launch_file: str = ""):
        super().__init__(
            server_id=server_id,
            server_dir=server_dir,
            jar_file="",
            java_path="",
            min_mem="",
            max_mem="",
            jvm_args="",
            launch_file=launch_file,
        )

    def _get_executable(self) -> str:
        # [改修①] サーバー単位の起動ファイル名 (launch_file) が指定されていれば優先使用。
        # 未指定時は OS 既定の実行ファイル名 (従来挙動) を使う。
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

    async def start(self) -> bool:
        if self.process and self.process.returncode is None:
            return False

        # [今回追加] Termux (Android) 対応:
        #   公式 Bedrock Dedicated Server は x86_64 / glibc 前提の Linux バイナリ
        #   のみ配布されており、ARM + bionic libc の Termux では実行できない。
        #   そのまま spawn すると不可解な Exec format error 等になるため、
        #   ここで明示的に起動を拒否し、理由をコンソールへ通知する。
        if is_termux():
            logger.error(f"Server {self.server_id}: Bedrock Dedicated Server is not supported on Termux")
            # [改修①-2/i18n] ハードコード日本語を廃止し i18n キーで配信する。
            await self._broadcast(_i18n_msg("console.bedrock_not_supported_termux"))
            self.status = "crashed"
            return False

        exe = self._get_executable()
        if not os.path.exists(exe):
            logger.error(f"Bedrock executable not found: {exe}")
            # [改修①-2] 実行ファイル不在時もユーザーへ理由を通知する。
            await self._broadcast(_i18n_msg("console.launch_file_not_found", file=os.path.basename(exe)))
            self.status = "crashed"
            return False

        self._ensure_executable(exe)

        env = os.environ.copy()
        if platform.system().lower() == "linux":
            existing = env.get("LD_LIBRARY_PATH", "")
            env["LD_LIBRARY_PATH"] = f"{self.server_dir}:{existing}" if existing else self.server_dir

        # [TSK-04] Bedrock 実行ファイルも絶対パス化してから spawn する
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
            )
            self.pid = self.process.pid
            self.started_at = datetime.now(timezone.utc)
            self.status = "running"
            asyncio.create_task(self._read_output())
            asyncio.create_task(self._watch_process())
            logger.info(f"Bedrock server {self.server_id} started (PID={self.pid})")
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to start Bedrock server {self.server_id}: {e} (exe={exe}, cwd={self.server_dir})")
            self.status = "crashed"
            return False

    async def send_command(self, command: str) -> bool:
        if not self.process or self.process.stdin is None:
            return False
        try:
            self.process.stdin.write((command + "\n").encode())
            await self.process.stdin.drain()
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Bedrock command send error: {e}")
            return False

    async def stop(self) -> bool:
        self.status = "stopping"
        stype = (self.server_type or "").lower()
        if stype == "bungeecord":
            stop_cmd = "end"
        elif stype == "velocity":
            stop_cmd = "shutdown"
        else:
            stop_cmd = "stop"
        await self.send_command(stop_cmd)
        try:
            # Forge は world 保存に時間がかかるため 60 秒待機する
            await asyncio.wait_for(self.process.wait(), timeout=60)
        except asyncio.TimeoutError:
            logger.warning(f"Server {self.server_id} did not stop within 60s, force killing")
            await self.force_kill()
        self.status = "stopped"
        self.started_at = None
        return True


class FabricProcess(MinecraftProcess):
    """
    Fabric サーバー専用プロセス管理。
    """

    # メタ情報プレフィックス (これらは JVM に渡さない)
    _META_PREFIXES = ("fabric_loader=", "fabric_installer=")

    def _clean_jvm_args(self) -> list[str]:
        """jvm_args から Fabric メタトークンを除いた JVM オプションリストを返す"""
        result = []
        for token in (self.jvm_args or "").split():
            if not any(token.startswith(p) for p in self._META_PREFIXES):
                result.append(token)
        return result

    async def start(self) -> bool:
        if self.process and self.process.returncode is None:
            return False

        # [改修①-2] 起動コマンドは単一ソース (build_launch_argv) から生成する。
        # fabric_loader= / fabric_installer= 等のメタ情報プレフィックスは
        # build_launch_argv 側で除外される (FabricProcess._clean_jvm_args と同一規則)。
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
        # [TSK-04] 起動 argv 先頭トークン (java_path) の防御的絶対パス化。
        if cmd:
            cmd[0] = _absolutize_executable_path(cmd[0])

        try:
            self.process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=self.server_dir,
            )
            self.pid = self.process.pid
            self.started_at = datetime.now(timezone.utc)
            self.status = "running"
            asyncio.create_task(self._read_output())
            asyncio.create_task(self._watch_process())
            logger.info(f"Fabric server {self.server_id} started (PID={self.pid}) cmd={cmd!r}")
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to start Fabric server {self.server_id}: {e} (cmd={cmd!r}, cwd={self.server_dir})")
            self.status = "crashed"
            return False


class ForgeProcess(MinecraftProcess):
    """Forge サーバー専用プロセス: argfile を優先して直接 Java を起動する。"""

    def _detect_forge_runtime_version(self) -> str:
        """
        Forge 1.17+ のランタイム識別子 (例: ``26.1.2-64.0.1``) を返す。
        まず jar_file 名から推定し、取れなければ libraries 以下を走査する。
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
        # [改修①-2] 検出ロジックは services/launch_command.find_modded_argfile に委譲する。
        # これにより「実起動の argfile 選択」と「プレビュー表示の argfile 選択」が
        # 完全に一致する (ランタイム識別子優先 → glob フォールバックは同一)。
        return find_modded_argfile("forge", self.server_dir, self.jar_file)

    def _build_direct_launch_cmd(self, argfile_path: str) -> list[str]:
        """
        Forge 1.17+ の推奨起動形式。
        run.bat / run.sh を経由せず、Java を直接起動することで
        Windows の .bat 実行差異やシェル依存を回避する。
        """
        cmd = [
            self.java_path,
            f"-Xms{self.min_mem}",
            f"-Xmx{self.max_mem}",
        ]
        if self.jvm_args:
            cmd.extend(self.jvm_args.split())

        user_jvm_args = os.path.join(self.server_dir, "user_jvm_args.txt")
        if os.path.isfile(user_jvm_args):
            cmd.append(f"@{self._to_rel_argfile(user_jvm_args)}")

        cmd.append(f"@{self._to_rel_argfile(argfile_path)}")
        cmd.append("nogui")
        return cmd

    async def start(self) -> bool:
        if self.process and self.process.returncode is None:
            return False

        mc_version = self._detect_mc_version()
        if mc_version.startswith("26."):
            logger.info(f"Forge runtime {mc_version} detected, ensuring Java 25...")
            self.java_path = await ensure_java("26.1")

        argfile_path = self._find_forge_argfile()

        # [改修①-2] バグ修正 + 単一ソース化:
        #   旧実装では `cmd.extend(["-jar", self.launch_file, "--nogui"])` が
        #   パッチ適用時のインデント崩れで if/else の外に出てしまい、
        #   argfile / run.sh 経由の起動コマンド末尾にも -jar が重複追記されていた。
        #   さらにプレビュー表示とは別ロジックだったため両者が食い違っていた。
        #   build_launch_argv に一本化し、argfile → run.sh → jar 直起動の
        #   分岐を単一ソースから取得する。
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
        # [TSK-04] 起動 argv 先頭トークン (java_path) の防御的絶対パス化。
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
            )
            self.pid = self.process.pid
            self.started_at = datetime.now(timezone.utc)
            self.status = "running"
            asyncio.create_task(self._read_output())
            asyncio.create_task(self._watch_process())
            logger.info(f"Forge server {self.server_id} started (PID={self.pid}) mode={launch_mode} cmd={cmd!r}")
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to start Forge server {self.server_id}: {e} (cmd={cmd!r}, cwd={self.server_dir})")
            self.status = "crashed"
            return False


class NeoForgeProcess(ForgeProcess):
    """
    NeoForge サーバー専用プロセス。

    NeoForge は Forge 1.17+ と同じように ``run.sh`` / ``run.bat`` や
    ``user_jvm_args.txt`` / ``libraries/.../unix_args.txt`` を生成するが、
    libraries 下のパスが::

        libraries/net/neoforged/neoforge/<version>/...

    と Forge (``net/minecraftforge/forge``) と異なるため、argfile / runtime
    バージョン検出部分のみオーバーライドする。
    起動コマンド組み立てや Java 解決、run.sh フォールバックは親クラスの
    振る舞いをそのまま再利用する。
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
        """NeoForge の argfile は libraries/net/neoforged/neoforge/<ver>/ 下にある。

        [改修①-2] 検出ロジックは services/launch_command.find_modded_argfile に委譲し、
        実起動とプレビュー表示で同一の argfile が選ばれることを保証する。
        """
        return find_modded_argfile("neoforge", self.server_dir, self.jar_file)

    async def start(self) -> bool:
        if self.process and self.process.returncode is None:
            return False

        # NeoForge は Minecraft 1.20.2+ / Java 21+ 要求だが、Forge 1.21+ と仕様が近いため
        # Java 25 取得ロジックを ForgeProcess.start と揃えておく。
        mc_version = self._detect_mc_version()
        if mc_version.startswith("26."):
            logger.info(f"NeoForge runtime mc={mc_version} detected, ensuring Java 25...")
            self.java_path = await ensure_java("26.1")

        argfile_path = self._find_forge_argfile()

        # [改修①-2] ForgeProcess と同様に、パッチ適用時のインデント崩れで
        # argfile / run.sh 経由のコマンド末尾にも -jar が重複追記されていたバグを修正し、
        # コマンド生成を単一ソース (build_launch_argv) に統一する。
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
        # [TSK-04] 起動 argv 先頭トークン (java_path) の防御的絶対パス化。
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
            )
            self.pid = self.process.pid
            self.started_at = datetime.now(timezone.utc)
            self.status = "running"
            asyncio.create_task(self._read_output())
            asyncio.create_task(self._watch_process())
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
    def remove(cls, server_id: str):
        cls._processes.pop(server_id, None)

    @classmethod
    def all(cls) -> Dict[str, MinecraftProcess]:
        return cls._processes
