#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Cross-platform production startup supervisor performing health checks and staged auto-recovery.
JA: 起動時・稼働中のヘルスチェックおよび段階的自動復旧を実行するクロスプラットフォーム本番監視スーパーバイザー。
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Optional

try:
    from scripts.startup_gate_server import StartupGateServer
    from scripts.startup_health_checks import (
        decide_recovery_action,
        has_rollback_snapshot,
        is_frontend_build_valid,
        load_env_file,
        log_supervisor_event,
        probe_backend_health,
        probe_frontend_health,
        resolve_app_version,
    )
    from scripts.startup_process_ops import (
        cleanup_pid_files,
        run_action_behind_gate,
        run_frontend_build,
        spawn_production_services,
        stop_process_tree,
    )
except ImportError:
    from startup_gate_server import StartupGateServer
    from startup_health_checks import (
        decide_recovery_action,
        has_rollback_snapshot,
        is_frontend_build_valid,
        load_env_file,
        log_supervisor_event,
        probe_backend_health,
        probe_frontend_health,
        resolve_app_version,
    )
    from startup_process_ops import (
        cleanup_pid_files,
        run_action_behind_gate,
        run_frontend_build,
        spawn_production_services,
        stop_process_tree,
    )

RESTART_EXIT_CODE = 42

__all__ = [
    "RESTART_EXIT_CODE",
    "decide_recovery_action",
    "has_rollback_snapshot",
    "is_frontend_build_valid",
    "load_env_file",
    "log_supervisor_event",
    "main",
    "probe_backend_health",
    "probe_frontend_health",
    "run_supervisor",
]


def run_supervisor(
    project_root: Path,
    *,
    ensure_build: bool = False,
    max_retries: int = 3,
    startup_timeout: float = 60.0,
    health_interval: float = 10.0,
) -> int:
    """
    EN: Supervise SectorTail production services with startup health verification and staged auto-recovery.
    JA: ヘルスチェック・自動再起動・フロントエンド再ビルド・緊急ロールバック・安全停止を統括監視します。
    """
    env = load_env_file(project_root)
    backend_host = env.get("HOST") or env.get("APP_HOST") or "0.0.0.0"
    backend_port = int(env.get("PORT") or env.get("APP_PORT") or 11443)
    # EN: Propagate resolved backend host/port into child build/runtime environments so Next.js rewrites match.
    # JA: Next.js の /api/* 転送先を一致させるため、確定した待受ホスト・ポートを子プロセス環境へ明示伝播する。
    env["APP_HOST"] = backend_host
    env["APP_PORT"] = str(backend_port)
    fe_host, fe_port = env.get("FRONTEND_HOST") or "0.0.0.0", int(env.get("FRONTEND_PORT") or 3000)
    log_dir = env.get("LOG_DIR") or "logs"
    raw_container = (env.get("SECTOR_TAIL_CONTAINER") or "").strip().lower()
    if raw_container in {"1", "true", "yes", "on"}:
        container_mode = True
    elif raw_container in {"0", "false", "no", "off"}:
        container_mode = False
    else:
        container_mode = Path("/.dockerenv").exists()
    be_stop_timeout = 60.0 if container_mode else 45.0
    next_log = Path(env.get("SECTOR_TAIL_NEXT_LOG_FILE") or (project_root / log_dir / "server" / "nextjs.log"))
    gate = StartupGateServer(host=fe_host, port=fe_port, version=resolve_app_version(project_root))
    stop_flag = {"requested": False}
    active: dict[str, Optional[subprocess.Popen[Any]]] = {"fe": None, "be": None}

    def _on_signal(_signum: int, _frame: Any) -> None:
        stop_flag["requested"] = True
        stop_process_tree(active["be"], timeout=be_stop_timeout)
        stop_process_tree(active["fe"])

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass

    if ensure_build or not is_frontend_build_valid(project_root):
        log_supervisor_event("INFO", "Building Next.js bundle behind startup waiting page...", project_root, log_dir)
        rc = run_action_behind_gate(gate, "building_frontend", lambda: run_frontend_build(project_root, env))
        if rc != 0:
            log_supervisor_event("ERROR", f"Initial frontend build exited with code {rc}.", project_root, log_dir)

    retry_count, rebuild_attempted, rollback_attempted = 0, False, False
    while not stop_flag["requested"]:
        log_supervisor_event("INFO", f"Starting production services (attempt {retry_count + 1}).", project_root, log_dir)
        fe_proc, be_proc = spawn_production_services(project_root, env, backend_host, backend_port, next_log)
        active["fe"], active["be"] = fe_proc, be_proc

        deadline = time.monotonic() + startup_timeout
        be_ok, fe_ok = False, False
        while not stop_flag["requested"] and time.monotonic() < deadline:
            if be_proc.poll() is not None or fe_proc.poll() is not None:
                break
            be_ok, _ = probe_backend_health(backend_port, backend_host, timeout=2.0)
            fe_ok = probe_frontend_health(fe_port, fe_host, timeout=2.0)
            if be_ok and fe_ok:
                break
            time.sleep(1.5)

        unhealthy_exit = False
        if be_ok and fe_ok:
            log_supervisor_event("INFO", "Startup health check passed; monitoring runtime.", project_root, log_dir)
            retry_count, fail_streak = 0, 0
            while not stop_flag["requested"]:
                if be_proc.poll() is not None or fe_proc.poll() is not None:
                    break
                b_ok, _ = probe_backend_health(backend_port, backend_host, timeout=3.0)
                f_ok = probe_frontend_health(fe_port, fe_host, timeout=3.0)
                fail_streak = 0 if (b_ok and f_ok) else fail_streak + 1
                if fail_streak >= 2:
                    log_supervisor_event("WARN", "Runtime health check failed; initiating recovery.", project_root, log_dir)
                    unhealthy_exit = True
                    break
                time.sleep(health_interval)

        be_code = be_proc.poll()
        stop_process_tree(be_proc, timeout=be_stop_timeout)
        stop_process_tree(fe_proc)
        active["be"], active["fe"] = None, None
        cleanup_pid_files(project_root)

        if stop_flag["requested"]:
            log_supervisor_event("INFO", "Supervisor stopped cleanly by shutdown signal.", project_root, log_dir)
            return 0
        if be_code == RESTART_EXIT_CODE and not unhealthy_exit:
            log_supervisor_event("INFO", "Update/rollback restart requested (exit code 42). Restarting.", project_root, log_dir)
            retry_count, rebuild_attempted, rollback_attempted = 0, False, False
            time.sleep(1.0)
            continue

        action = decide_recovery_action(
            retry_count=retry_count,
            max_retries=max_retries,
            frontend_ok=fe_ok or probe_frontend_health(fe_port, fe_host, timeout=1.0),
            build_valid=is_frontend_build_valid(project_root),
            rebuild_attempted=True if container_mode else rebuild_attempted,
            rollback_available=False if container_mode else has_rollback_snapshot(project_root),
            rollback_attempted=rollback_attempted,
        )
        if action == "rebuild_frontend":
            rebuild_attempted = True
            log_supervisor_event("WARN", "Executing staged recovery: rebuilding frontend bundle.", project_root, log_dir)
            run_action_behind_gate(
                gate,
                "rebuilding_frontend",
                lambda: run_frontend_build(project_root, env),
                retry_count=retry_count,
                max_retries=max_retries,
            )
            continue
        if action == "restart":
            retry_count += 1
            delay = min(2 * retry_count, 6)
            log_supervisor_event(
                "WARN", f"Executing staged recovery: restart retry {retry_count}/{max_retries}.", project_root, log_dir
            )
            run_action_behind_gate(
                gate,
                "restarting",
                lambda d=delay: (time.sleep(d) or 0),
                retry_count=retry_count,
                max_retries=max_retries,
            )
            continue
        if action == "rollback":
            rollback_attempted, retry_count = True, 0
            log_supervisor_event(
                "ERROR", "Restart retries exhausted; rolling back to previous snapshot.", project_root, log_dir
            )
            rb_cmd = [
                sys.executable,
                str(project_root / "scripts" / "rollback_update.py"),
                "--project-root",
                str(project_root),
            ]
            run_action_behind_gate(
                gate,
                "rolling_back",
                lambda cmd=rb_cmd: subprocess.run(cmd, cwd=str(project_root), check=False).returncode,
                retry_count=max_retries,
                max_retries=max_retries,
            )
            continue

        log_supervisor_event("FATAL", "All recovery stages exhausted; stopping services safely.", project_root, log_dir)
        return 1
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    """
    EN: Parse supervisor CLI flags and run the monitored production lifecycle.
    JA: スーパーバイザー CLI 引数を解析して監視付き本番プロセス制御を開始します。
    """
    parser = argparse.ArgumentParser(description="SectorTail Production Startup & Health Supervisor")
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--ensure-build", action="store_true")
    parser.add_argument("--max-retries", type=int, default=3)
    args = parser.parse_args(argv)
    os.chdir(args.project_root.resolve())
    return run_supervisor(args.project_root.resolve(), ensure_build=args.ensure_build, max_retries=args.max_retries)


if __name__ == "__main__":
    sys.exit(main())
