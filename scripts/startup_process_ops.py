#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Cross-platform process spawning, termination, and build execution helpers for SectorTail supervisor.
JA: SectorTail スーパーバイザー向けのクロスプラットフォーム子プロセス起動・停止・ビルド実行ヘルパー。
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Optional

try:
    from scripts.startup_gate_server import StartupGateServer
except ImportError:
    from startup_gate_server import StartupGateServer


def stop_process_tree(proc: Optional[subprocess.Popen[Any]], *, timeout: float = 20.0) -> None:
    """
    EN: Terminate a managed process tree cleanly across POSIX and Windows before forced kill escalation.
    JA: POSIX / Windows 環境を問わず管理対象プロセスグループへ通常停止を送り、十分待機してから必要時のみ強制終了します。
    """
    if proc is None or proc.poll() is not None:
        return
    wait_seconds = max(0.2, float(timeout))
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            win_deadline = time.monotonic() + min(wait_seconds, 12.0)
            while time.monotonic() < win_deadline:
                if proc.poll() is not None:
                    return
                time.sleep(0.2)
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            deadline = time.monotonic() + wait_seconds
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    return
                time.sleep(0.2)
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception:  # noqa: BLE001
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:  # noqa: BLE001
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass


def run_frontend_build(project_root: Path, env: dict[str, str]) -> int:
    """
    EN: Execute Next.js production bundle compilation (`npm run build`) inside frontend directory.
    JA: frontend ディレクトリ内で Next.js 本番ビルド (`npm run build`) を実行します。
    """
    npm_bin = shutil.which("npm.cmd" if os.name == "nt" else "npm") or "npm"
    build_env = dict(env)
    build_env["NODE_ENV"] = "production"
    build_env["NEXT_TELEMETRY_DISABLED"] = "1"
    res = subprocess.run(
        [npm_bin, "run", "build"],
        cwd=str(project_root / "frontend"),
        env=build_env,
        check=False,
    )
    return int(res.returncode)


def run_action_behind_gate(
    gate: StartupGateServer,
    phase: str,
    action: Any,
    *,
    retry_count: int = 0,
    max_retries: int = 3,
    detail: str = "",
) -> int:
    """
    EN: Serve the temporary startup waiting screen while running a synchronous blocking recovery step.
    JA: 待機用 HTTP サーバーで「起動中 / 復旧中」画面を配信しながら同期的な構築・復旧処理を実行します。
    """
    gate.update_status(phase, retry_count=retry_count, max_retries=max_retries, detail=detail)
    gate.start()
    try:
        return int(action())
    finally:
        gate.stop()


def spawn_production_services(
    project_root: Path,
    env: dict[str, str],
    backend_host: str,
    backend_port: int,
    next_log_file: Path,
) -> tuple[subprocess.Popen[Any], subprocess.Popen[Any]]:
    """
    EN: Spawn production Next.js frontend and Uvicorn FastAPI backend processes and write PID files.
    JA: 本番 Next.js フロントエンドおよび Uvicorn バックエンドを起動し、PID ファイルを記録します。
    """
    npm_bin = shutil.which("npm.cmd" if os.name == "nt" else "npm") or "npm"
    fe_env = dict(env)
    fe_env["NODE_ENV"] = "production"
    fe_env["SECTOR_TAIL_NEXT_LOG_REDIRECTED"] = "1"
    fe_env["SECTOR_TAIL_NEXT_LOG_FILE"] = str(next_log_file)
    next_log_file.parent.mkdir(parents=True, exist_ok=True)
    kwargs: dict[str, Any] = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        kwargs["start_new_session"] = True

    with next_log_file.open("a", encoding="utf-8") as nlog:
        fe_proc = subprocess.Popen(
            [npm_bin, "run", "start"],
            cwd=str(project_root / "frontend"),
            env=fe_env,
            stdout=nlog,
            stderr=subprocess.STDOUT,
            **kwargs,
        )
    be_env = dict(env)
    be_env["APP_DEBUG"] = be_env.get("APP_DEBUG", "false")
    be_env["PYTHONPATH"] = be_env.get("PYTHONPATH") or f"{project_root}{os.pathsep}{project_root / 'backend'}"
    be_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--no-proxy-headers",
            "--host",
            backend_host,
            "--port",
            str(backend_port),
            "--workers",
            "1",
        ],
        cwd=str(project_root),
        env=be_env,
        **kwargs,
    )
    (project_root / "sectortail-frontend.pid").write_text(str(fe_proc.pid), encoding="utf-8")
    (project_root / "sectortail.pid").write_text(str(be_proc.pid), encoding="utf-8")
    return fe_proc, be_proc


def cleanup_pid_files(project_root: Path) -> None:
    """
    EN: Remove stale PID tracking files left by stopped frontend or backend processes.
    JA: 終了したフロントエンドおよびバックエンドプロセスの PID ファイルを削除します。
    """
    for name in ("sectortail.pid", "sectortail-frontend.pid", "sector-tail.pid", "sector-tail-frontend.pid"):
        try:
            (project_root / name).unlink(missing_ok=True)
        except OSError:
            pass
