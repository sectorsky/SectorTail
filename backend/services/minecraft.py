"""
Minecraft Process Management Service
Controls server start/stop/restart, reads logs via WebSocket
"""
import asyncio
import logging
import os
import signal
import subprocess
import sys
from datetime import datetime, timezone
from typing import Dict, Optional, List, Set
import psutil

from core.config import settings

logger = logging.getLogger(__name__)


class MinecraftProcess:
    """個別サーバーのプロセス管理"""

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
        self.log_buffer: List[str] = []
        self.log_subscribers: Set[asyncio.Queue] = set()
        self.started_at: Optional[datetime] = None
        self._reading = False
        self.status = "stopped"
        self.restart_count = 0

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self.log_subscribers.add(q)
        # 過去のバッファを流す
        for line in self.log_buffer[-200:]:
            q.put_nowait(line)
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
        self._reading = True
        while self._reading and self.process and self.process.stdout:
            try:
                line = await asyncio.wait_for(
                    self.process.stdout.readline(), timeout=1.0
                )
                if not line:
                    break
                decoded = line.decode("utf-8", errors="replace").rstrip()
                await self._broadcast(decoded)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.warning(f"Log read error: {e}")
                break
        self._reading = False

    async def start(self) -> bool:
        if self.process and self.process.returncode is None:
            return False

        cmd = [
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
        """プロセス終了監視"""
        if self.process:
            await self.process.wait()
            if self.status == "running":
                self.status = "crashed"
                await self._broadcast(f"[Sector-Tail] ⚠️ サーバーが異常終了しました")
            elif self.status not in ("stopped", "stopping"):
                self.status = "crashed"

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
            await asyncio.wait_for(self.process.wait(), timeout=30)
        except asyncio.TimeoutError:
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
        if not self.pid:
            return {"cpu": 0.0, "memory_mb": 0.0}
        try:
            proc = psutil.Process(self.pid)
            return {
                "cpu": proc.cpu_percent(interval=0.1),
                "memory_mb": proc.memory_info().rss / 1024 / 1024,
            }
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return {"cpu": 0.0, "memory_mb": 0.0}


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
