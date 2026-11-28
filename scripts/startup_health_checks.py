#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Health probing, build validation, rollback detection, and recovery decision logic for startup supervisor.
JA: 起動スーパーバイザー向けのヘルス検査・ビルド整合性判定・スナップショット確認・復旧分岐ロジック。
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def load_env_file(project_root: Path) -> dict[str, str]:
    """
    EN: Read KEY=VALUE entries from root .env without overwriting existing process environment variables.
    JA: ルート .env から KEY=VALUE を読み込み、既存のプロセス環境変数を上書きせずに返却します。
    """
    merged = dict(os.environ)
    env_path = project_root / ".env"
    if not env_path.is_file():
        return merged
    try:
        for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in merged:
                merged[key] = val
    except OSError:
        pass
    return merged


def _connect_host(bind_host: str) -> str:
    cleaned = (bind_host or "").strip()
    return "127.0.0.1" if cleaned in ("", "0.0.0.0", "::", "::0") else cleaned


def resolve_app_version(project_root: Path) -> str:
    """
    EN: Read current application version string from data/app-info.json.
    JA: アプリケーション正本ファイル (data/app-info.json) からバージョン文字列を取得します。
    """
    app_info = project_root / "data" / "app-info.json"
    try:
        if app_info.is_file():
            data = json.loads(app_info.read_text(encoding="utf-8-sig"))
            return str(data.get("version") or "0.0.1")
    except Exception:  # noqa: BLE001
        pass
    return "0.0.1"


def log_supervisor_event(level: str, message: str, project_root: Path, log_dir: str = "logs") -> None:
    """
    EN: Emit structured supervisor log events to logs/app/api_YYYY-MM-DD.log and console streams.
    JA: スーパーバイザーの状態変化・復旧アクションを日別システムログと標準出力/エラー出力へ記録します。
    """
    now = datetime.now(timezone.utc)
    upper_level = level.upper()
    line = f"{now.strftime('%Y-%m-%d %H:%M:%S')} | {upper_level:<8} | supervisor | {message}"
    stream = sys.stderr if upper_level in ("ERROR", "FATAL", "CRITICAL") else sys.stdout
    try:
        stream.write(line + "\n")
        stream.flush()
    except OSError:
        pass

    base_dir = Path(log_dir)
    if not base_dir.is_absolute():
        base_dir = project_root / base_dir
    try:
        app_log_dir = base_dir / "app"
        app_log_dir.mkdir(parents=True, exist_ok=True)
        with (app_log_dir / f"api_{now.strftime('%Y-%m-%d')}.log").open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def probe_backend_health(port: int, host: str = "127.0.0.1", timeout: float = 3.0) -> tuple[bool, str]:
    """
    EN: Probe FastAPI /api/system/health endpoint and report readiness and startup phase.
    JA: バックエンドの /api/system/health を検査し、準備完了可否と現在フェーズを返します。
    """
    url = f"http://{_connect_host(host)}:{port}/api/system/health"
    req = urllib.request.Request(url, headers={"Cache-Control": "no-store"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return False, f"http_{resp.status}"
            data = json.loads(resp.read().decode("utf-8"))
            is_ready = data.get("status") == "ok" and data.get("ready", True) is True
            phase = str(data.get("phase") or data.get("status") or "unknown")
            return is_ready, phase
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError) as exc:
        return False, type(exc).__name__


def probe_frontend_health(port: int, host: str = "127.0.0.1", timeout: float = 3.0) -> bool:
    """
    EN: Probe the Next.js server root URL to confirm the frontend responds with a non-5xx HTTP status.
    JA: フロントエンド HTTP サーバーが 5xx 未満の正常ステータスを返すか疎通検証します。
    """
    url = f"http://{_connect_host(host)}:{port}/"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 500
    except urllib.error.HTTPError as err:
        return err.code < 500
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def is_frontend_build_valid(project_root: Path) -> bool:
    """
    EN: Check whether frontend/.next contains a valid BUILD_ID and compiled server output directory.
    JA: frontend/.next 配下に有効な BUILD_ID と server ビルド成果物が存在するか検証します。
    """
    next_dir = project_root / "frontend" / ".next"
    return (next_dir / "BUILD_ID").is_file() and (next_dir / "server").is_dir()


def has_rollback_snapshot(project_root: Path) -> bool:
    """
    EN: Verify whether a valid rollback snapshot exists in data/update_backups for emergency recovery.
    JA: 自動ロールバック可能な更新前スナップショットが data/update_backups に存在するか判定します。
    """
    backups_root = (project_root / "data" / "update_backups").resolve()
    latest_file = backups_root / "latest_backup.json"
    if not latest_file.is_file() or latest_file.is_symlink():
        return False
    try:
        manifest = json.loads(latest_file.read_text(encoding="utf-8"))
        bdir_name = str(manifest.get("backup_dir") or manifest.get("backup_id") or "").strip()
        zip_name = str(manifest.get("app_code_zip") or "app_code.zip").strip()
        if not bdir_name or "/" in bdir_name or "\\" in bdir_name:
            return False
        bdir = (backups_root / bdir_name).resolve()
        zip_path = (bdir / zip_name).resolve()
        return bdir.is_relative_to(backups_root) and zip_path.is_relative_to(bdir) and zip_path.is_file()
    except Exception:  # noqa: BLE001
        return False


def decide_recovery_action(
    *,
    retry_count: int,
    max_retries: int,
    frontend_ok: bool,
    build_valid: bool,
    rebuild_attempted: bool,
    rollback_available: bool,
    rollback_attempted: bool,
) -> str:
    """
    EN: Determine the next staged recovery action given retry counts, build state, and rollback availability.
    JA: 再試行回数・フロントエンドビルド状態・スナップショット有無から次の自動復旧手段を決定します。
    """
    if (not build_valid or (retry_count >= 1 and not frontend_ok)) and not rebuild_attempted:
        return "rebuild_frontend"
    if retry_count < max_retries:
        return "restart"
    if rollback_available and not rollback_attempted:
        return "rollback"
    return "fatal_abort"
