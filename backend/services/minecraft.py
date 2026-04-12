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
"""
import asyncio
import logging
import os
import platform
import stat
import signal
import sys
import re
from datetime import datetime, timezone
from typing import Dict, Optional, List, Set
import psutil

from core.config import settings
from services.java_manager import ensure_java

logger = logging.getLogger(__name__)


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


class MinecraftProcess:
    """Java版サーバーのプロセス管理"""

    def __init__(self, server_id: str, server_dir: str, jar_file: str,
                 java_path: str, min_mem: str, max_mem: str, jvm_args: str):
        self.server_id = server_id
        self.server_dir = server_dir
        self.jar_file = jar_file
        self.java_path = java_path
        self.min_mem = min_mem
        self.max_mem = max_mem
        self.jvm_args = jvm_args

        self.process: Optional[asyncio.subprocess.Process] = None
        self.pid: Optional[int] = None
        self.log_buffer: List[str] =[]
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

    async def _read_output(self):
        """[Fix②] プロセスの標準出力を読み取り、ログバッファに追記する。
        マルチエンコーディング対応 (_decode_line) で文字化けを防ぐ。
        """
        self._reading = True
        crash_keywords =[
            "java.lang.UnsupportedClassVersionError",
            "Exception in thread \"main\"",
            "Crash report saved to",
            "A fatal error has been detected by the Java Runtime Environment",
            "Failed to start the minecraft server",
            "Could not load provided class",
            "Segmentation fault",
            "Failed to open",
        ]
        while self._reading and self.process and self.process.stdout:
            try:
                raw = await asyncio.wait_for(
                    self.process.stdout.readline(), timeout=1.0
                )
                if not raw:
                    break
                decoded = _decode_line(raw).rstrip()
                if decoded:
                    await self._broadcast(decoded)
                    
                    if self.status == "running":
                        for kw in crash_keywords:
                            if kw in decoded:
                                logger.warning(f"Server {self.server_id} crashed (keyword detected: {kw})")
                                self.status = "crashed"
                                await self._broadcast(f"[Sector-Tail] ⚠️ Server crashed (keyword detected: {kw})")
                                try:
                                    self.process.kill()
                                except Exception:
                                    pass
                                break
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.warning(f"Log read error [{self.server_id}]: {e}")
                break
        self._reading = False

    async def start(self) -> bool:
        if self.process and self.process.returncode is None:
            return False

        cmd =[
            self.java_path,
            f"-Xms{self.min_mem}",
            f"-Xmx{self.max_mem}",
        ]
        if self.jvm_args:
            cmd.extend(self.jvm_args.split())
        cmd.extend(["-jar", self.jar_file, "--nogui"])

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
        except Exception as e:
            logger.error(f"Failed to start server {self.server_id}: {e}")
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
            await self._broadcast(f"[Sector-Tail] ⚠️ Server crashed (exit code: {returncode})")

    async def send_command(self, command: str) -> bool:
        if not self.process or self.process.stdin is None:
            return False
        try:
            self.process.stdin.write((command + "\n").encode())
            await self.process.stdin.drain()
            return True
        except Exception as e:
            logger.error(f"Command send error: {e}")
            return False

    async def stop(self) -> bool:
        self.status = "stopping"
        await self.send_command("stop")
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
            except Exception:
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
            return {
                "cpu": proc.cpu_percent(interval=0.1),
                "memory_mb": proc.memory_info().rss / 1024 / 1024,
            }
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            if self.status in ("running", "starting", "stopping"):
                self.status = "stopped"
                self.pid = None
                self.process = None
            return {"cpu": 0.0, "memory_mb": 0.0}


class BedrockProcess(MinecraftProcess):
    """
    Bedrock Dedicated Server 専用プロセス管理
    - Java不要、bedrock_server バイナリを直接実行
    - Linux: chmod +x が必要、LD_LIBRARY_PATH の設定が必要
    - Windows: bedrock_server.exe を実行
    """

    def __init__(self, server_id: str, server_dir: str):
        super().__init__(
            server_id=server_id,
            server_dir=server_dir,
            jar_file="",
            java_path="",
            min_mem="",
            max_mem="",
            jvm_args="",
        )

    def _get_executable(self) -> str:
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

        exe = self._get_executable()
        if not os.path.exists(exe):
            logger.error(f"Bedrock executable not found: {exe}")
            self.status = "crashed"
            return False

        self._ensure_executable(exe)

        env = os.environ.copy()
        if platform.system().lower() == "linux":
            existing = env.get("LD_LIBRARY_PATH", "")
            env["LD_LIBRARY_PATH"] = f"{self.server_dir}:{existing}" if existing else self.server_dir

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
        except Exception as e:
            logger.error(f"Failed to start Bedrock server {self.server_id}: {e}")
            self.status = "crashed"
            return False

    async def send_command(self, command: str) -> bool:
        if not self.process or self.process.stdin is None:
            return False
        try:
            self.process.stdin.write((command + "\n").encode())
            await self.process.stdin.drain()
            return True
        except Exception as e:
            logger.error(f"Bedrock command send error: {e}")
            return False

    async def stop(self) -> bool:
        self.status = "stopping"
        await self.send_command("stop")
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

    [Fix①] ClassNotFoundException の根本修正:
      MinecraftProcess は jvm_args をそのまま split() して
        java -Xms... -Xmx... [jvm_args...] -jar server.jar --nogui
      の形で展開する。
      Fabric は jvm_args に "fabric_loader=0.18.4 fabric_installer=1.0.1" という
      メタ情報を保存しているため、それが -jar の前に展開されると
      Java がこれをクラス名として解釈して ClassNotFoundException が発生する。

      修正: start() をオーバーライドし、
        1. jvm_args から fabric_loader=X / fabric_installer=Y トークンを除外
        2. 残った通常の JVM オプションだけを展開する
    """

    # メタ情報プレフィックス (これらは JVM に渡さない)
    _META_PREFIXES = ("fabric_loader=", "fabric_installer=")

    def _clean_jvm_args(self) -> list[str]:
        """jvm_args から Fabric メタトークンを除いた JVM オプションリストを返す"""
        result =[]
        for token in (self.jvm_args or "").split():
            if not any(token.startswith(p) for p in self._META_PREFIXES):
                result.append(token)
        return result

    async def start(self) -> bool:
        if self.process and self.process.returncode is None:
            return False

        # Fabric server jar は直接 -jar で起動できる (インストーラー不要)
        cmd =[
            self.java_path,
            f"-Xms{self.min_mem}",
            f"-Xmx{self.max_mem}",
        ]

        # fabric_loader= / fabric_installer= を除いた JVM オプションのみ追加
        clean_args = self._clean_jvm_args()
        if clean_args:
            cmd.extend(clean_args)

        cmd.extend(["-jar", self.jar_file, "--nogui"])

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
            logger.info(
                f"Fabric server {self.server_id} started (PID={self.pid}) "
                f"cmd={cmd!r}"
            )
            return True
        except Exception as e:
            logger.error(f"Failed to start Fabric server {self.server_id}: {e}")
            self.status = "crashed"
            return False


class ForgeProcess(MinecraftProcess):
    """Forge サーバー専用プロセス: run.sh / @argfile 対応"""

    async def start(self) -> bool:
        if self.process and self.process.returncode is None:
            return False

        # Forge 26.1+ requires Java 25
        # Extract mc_version from jar_file (e.g., forge-26.1.1-51.0.33-installer.jar or neoforge-26.1-installer.jar)
        mc_version = ""
        m = re.search(r"(?:neo)?forge-([\d.]+)(?:-(.+?))?-installer\.jar", self.jar_file or "")
        if m:
            mc_version = m.group(1)
        
        if mc_version and (mc_version.startswith("26.1") or mc_version.startswith("26.")):
            logger.info(f"Minecraft version {mc_version} detected for Forge, ensuring Java 25...")
            self.java_path = await ensure_java(mc_version)

        # Forge 1.17+ は run.sh (Linux) / run.bat (Windows) を生成する
        if platform.system().lower() == "windows":
            run_script = os.path.join(self.server_dir, "run.bat")
        else:
            run_script = os.path.join(self.server_dir, "run.sh")

        if os.path.isfile(run_script):
            # run スクリプトに実行権限を付与
            if platform.system().lower() != "windows":
                st = os.stat(run_script)
                os.chmod(run_script, st.st_mode | stat.S_IEXEC)

            # nogui オプションを付けて実行
            if platform.system().lower() == "windows":
                cmd =[run_script, "nogui"]
            else:
                cmd = ["bash", run_script, "nogui"]
        else:
            # 旧形式: java -jar forge-xxx.jar
            cmd =[
                self.java_path,
                f"-Xms{self.min_mem}", f"-Xmx{self.max_mem}",
            ]
            if self.jvm_args:
                cmd.extend(self.jvm_args.split())
            cmd.extend(["-jar", self.jar_file, "--nogui"])

        # 環境変数を設定して、run.sh/run.bat 内の java コマンドが指定の Java を使うようにする
        env = os.environ.copy()
        if self.java_path and self.java_path != "java":
            java_bin_dir = os.path.dirname(self.java_path)
            java_home_dir = os.path.dirname(java_bin_dir)
            env["JAVA_HOME"] = java_home_dir
            
            # WindowsのPATH大文字小文字問題に対応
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
            self.pid        = self.process.pid
            self.started_at = datetime.now(timezone.utc)
            self.status = "running"
            asyncio.create_task(self._read_output())
            asyncio.create_task(self._watch_process())
            logger.info(f"Forge server {self.server_id} started (PID={self.pid})")
            return True
        except Exception as e:
            logger.error(f"Failed to start Forge server {self.server_id}: {e}")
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
