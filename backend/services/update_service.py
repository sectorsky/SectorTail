# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: System update pipeline service coordinating online/offline updates, preflight checks, and rollback.
JA: オンライン/オフライン更新、事前検証、およびロールバックを統括するシステム更新パイプラインサービス。
"""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
from core.config import APP_VERSION, is_container_environment, settings
from core.logging import get_logger, mask_sensitive_text
from core.platform_utils import is_termux
from database import AsyncSessionLocal
from fastapi import HTTPException, Request, UploadFile, status
from models import ImportSession, MinecraftServer, Notification, User
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only

from services import audit_service, lifecycle_guard, server_group_runner
from services.audit_service import AuditAction
from services.minecraft import MinecraftManager
from services.minecraft_control import perform_server_stop
from services.notification_service import NotificationService
from services.task_manager import TaskManager
from services.update_archive import (
    APP_CODE_DIRS,
    APP_CODE_FILES,
    APP_CODE_TARGETS,
    CLEAN_SYNC_DIRS,
    REQUIRED_ARCHIVE_FILES,
    REQUIRED_BUILT_APP_ROUTES,
    REQUIRED_FRONTEND_ROUTE_FILES,
    UpdateValidationError,
    apply_clean_sync,
    build_release_archive,
    compute_file_sha256,
    compute_manifest_text_sha256,
    compute_node_manifest_deps_sha256,
    create_lightweight_snapshot,
    inspect_archive_file,
    is_custom_lang_file,
    is_protected_rel_path,
    is_release_excluded_rel_path,
    iter_release_archive_files,
    iter_whitelisted_files,
    load_latest_backup_manifest,
    prune_old_backups,
    resolve_sqlite_db_path,
    restore_from_snapshot,
    safe_extract_archive,
)

__all__ = [
    "APP_CODE_DIRS",
    "APP_CODE_FILES",
    "APP_CODE_TARGETS",
    "CLEAN_SYNC_DIRS",
    "REQUIRED_ARCHIVE_FILES",
    "REQUIRED_BUILT_APP_ROUTES",
    "REQUIRED_FRONTEND_ROUTE_FILES",
    "PROJECT_ROOT",
    "RESTART_EXIT_CODE",
    "UpdateValidationError",
    "apply_uploaded_update_zip",
    "build_release_archive",
    "check_for_updates",
    "compare_versions",
    "get_current_version",
    "get_running_server_ids",
    "get_update_job_status",
    "inspect_uploaded_update_zip",
    "invalidate_update_cache",
    "is_container_environment",
    "is_custom_lang_file",
    "is_newer_version",
    "is_protected_rel_path",
    "is_release_excluded_rel_path",
    "iter_release_archive_files",
    "iter_whitelisted_files",
    "normalize_version",
    "prune_old_backups",
    "start_online_update",
    "start_rollback",
    "wait_for_active_job",
]

logger = get_logger(__name__)

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent.parent
MIN_FREE_DISK_BYTES: int = 500 * 1024 * 1024  # 500 MiB
RESTART_EXIT_CODE: int = 42
RESTART_DELAY_SECONDS: float = 3.0
OFFLINE_CACHE_MAX_TTL_SECONDS: int = 60

_UPLOAD_TOKEN_RE = re.compile(r"^[0-9a-f]{32}$")
_SHA256_HEX_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_MAX_SHA256_MANIFEST_BYTES = 64 * 1024
_ACTIVE_IMPORT_STATUSES = ("uploading", "extracting", "processing", "registering")
_HTTP_413 = getattr(status, "HTTP_413_CONTENT_TOO_LARGE", 413)

# EN: Exclusive update lock, preflight start guard, and job status tracking.
# JA: 排他ロック、開始処理中ガード、およびジョブ状態管理。
_update_lock = asyncio.Lock()
_starting_job: bool = False
_active_job_task: Optional[asyncio.Task[Any]] = None
_active_update_state: dict[str, Any] = {
    "status": "idle",  # "idle" | "running" | "completed" | "failed"
    "mode": None,
    "task_id": None,
    "notification_id": None,
    "current_version": None,
    "target_version": None,
    "progress": 0,
    "step": None,
    "detail": "",
    "error": None,
    "rolled_back": False,
    "updated_at": None,
}

# オンライン更新確認キャッシュ
_check_cache: Optional[dict[str, Any]] = None
_check_cache_monotonic: float = 0.0


# ── バージョン取得・SemVer比較ヘルパー ──────────────────────────────────


def _resolve_root(project_root: Optional[Path] = None) -> Path:
    return (project_root or PROJECT_ROOT).resolve()


def get_current_version(project_root: Optional[Path] = None) -> str:
    """
    EN: Read current application version string from SSOT data/app-info.json.
    JA: バージョン情報正本 (data/app-info.json) から現在のアプリケーションバージョンを取得する。
    """
    root = _resolve_root(project_root)
    app_info_path = root / "data" / "app-info.json"
    if app_info_path.is_file():
        try:
            raw = json.loads(app_info_path.read_text(encoding="utf-8-sig"))
            ver = str(raw.get("version") or "").strip()
            if ver:
                return normalize_version(ver)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to read version from %s: %s", app_info_path, exc)
    return normalize_version(APP_VERSION)


def normalize_version(raw: str) -> str:
    """
    EN: Normalize version string stripping leading 'v' prefix and whitespace.
    JA: 先頭の 'v' 接頭辞および前後の空白文字を除去してバージョン文字列を正規化する。
    """
    cleaned = (raw or "").strip()
    if cleaned.startswith(("v", "V")) and len(cleaned) > 1 and cleaned[1].isdigit():
        cleaned = cleaned[1:]
    return cleaned


def _semver_sort_key(raw: str) -> tuple[tuple[int, ...], int, tuple[tuple[int, Any], ...]]:
    norm = normalize_version(raw)
    without_build = norm.split("+", 1)[0]
    if "-" in without_build:
        core_part, pre_part = without_build.split("-", 1)
    else:
        core_part, pre_part = without_build, ""

    nums: list[int] = []
    for seg in core_part.split("."):
        digits = re.match(r"^(\d+)", seg)
        nums.append(int(digits.group(1)) if digits else 0)
    while len(nums) < 3:
        nums.append(0)

    if not pre_part:
        return (tuple(nums), 1, ())

    pre_tokens: list[tuple[int, Any]] = []
    for token in pre_part.split("."):
        if token.isdigit():
            pre_tokens.append((0, int(token)))
        else:
            pre_tokens.append((1, token))
    return (tuple(nums), 0, tuple(pre_tokens))


def compare_versions(candidate: str, current: str) -> int:
    """
    EN: Compare candidate version against current, returning 1 (newer), 0 (equal), or -1 (older).
    JA: 候補バージョンと現在バージョンを比較し、新しいなら 1、等しいなら 0、古いなら -1 を返す。
    """
    k_cand = _semver_sort_key(candidate)
    k_curr = _semver_sort_key(current)
    if k_cand > k_curr:
        return 1
    if k_cand < k_curr:
        return -1
    return 0


def is_newer_version(candidate: str, current: str) -> bool:
    """
    EN: Determine whether candidate version is strictly newer than current version.
    JA: 候補バージョンが現在のバージョンより真に新しいかを判定する。
    """
    return compare_versions(candidate, current) > 0


def invalidate_update_cache() -> None:
    """更新確認キャッシュを破棄する。"""
    global _check_cache, _check_cache_monotonic
    _check_cache = None
    _check_cache_monotonic = 0.0


def get_cached_update_summary() -> Optional[dict[str, Any]]:
    """
    EN: Return cached system update availability summary without issuing outbound network requests.
    JA: 外部通信を伴わずにメモリ内の更新確認キャッシュから最新バージョン概要を返す。
    """
    if _check_cache is None:
        return None
    current_version = get_current_version()
    release_published = bool(_check_cache.get("release_published"))
    latest_version = str(_check_cache.get("latest_version") or current_version)
    has_update = is_newer_version(latest_version, current_version) if release_published else False
    return {
        "has_update": has_update,
        "current_version": current_version,
        "latest_version": latest_version if release_published else current_version,
        "release_url": _check_cache.get("html_url") or "",
        "checked_at": _check_cache.get("checked_at") or "",
    }


def get_update_job_status() -> dict[str, Any]:
    """
    EN: Return status snapshot of active or most recent system update/rollback execution job.
    JA: 現在実行中または直近のシステム更新/ロールバックジョブの状態スナップショットを返す。
    """
    return dict(_active_update_state)


async def wait_for_active_job(timeout: float = 60.0) -> Optional[dict[str, Any]]:
    """
    EN: Await completion of active background update or rollback task if running.
    JA: 実行中の非同期更新またはロールバックタスクがあれば完了まで待機する。
    """
    task = _active_job_task
    if task is not None and not task.done():
        await asyncio.wait_for(asyncio.shield(task), timeout=timeout)
    return get_update_job_status()


def _set_job_state(**updates: Any) -> None:
    _active_update_state.update(updates)
    _active_update_state["updated_at"] = datetime.now(timezone.utc).isoformat()


def _is_update_job_busy() -> bool:
    """
    EN: Check whether a system update or rollback job is currently starting or running.
    JA: システム更新またはロールバックジョブが開始処理中または実行中であるかを判定する。
    """
    if _starting_job or _update_lock.locked():
        return True
    if _active_job_task is not None and not _active_job_task.done():
        try:
            if not _active_job_task.get_loop().is_closed():
                return True
        except Exception:  # noqa: BLE001
            return True
    return False


# ── 稼働中サーバー・競合タスク・環境チェック ────────────────────────────


async def get_running_server_ids(db: Optional[AsyncSession] = None) -> list[str]:
    """
    EN: Return list of Minecraft server IDs currently in active state (running, starting, stopping).
    JA: 現在稼働中（running / starting / stopping）の Minecraft サーバー ID 一覧を返す。
    """
    running_ids: set[str] = set()
    for srv_id, proc in MinecraftManager.all().items():
        if getattr(proc, "status", None) in ("running", "starting", "stopping"):
            running_ids.add(srv_id)

    async def _query_db(session: AsyncSession) -> None:
        res = await session.execute(
            select(MinecraftServer.id).where(MinecraftServer.status.in_(["running", "starting"]))
        )
        for (sid,) in res.all():
            proc = MinecraftManager.get(sid)
            # プロセス管理側に登録済みで明確に stopped の場合は除外
            if proc is not None and getattr(proc, "status", None) == "stopped":
                continue
            running_ids.add(sid)

    try:
        if db is not None:
            await _query_db(db)
        else:
            async with AsyncSessionLocal() as session:
                await _query_db(session)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Could not query running servers from DB: %s", exc)

    return sorted(running_ids)


async def _find_conflicting_tasks(
    db: Optional[AsyncSession] = None,
    *,
    exclude_task_id: Optional[str] = None,
) -> list[str]:
    """
    EN: Check for active background operations that conflict with update execution.
    JA: 更新実行と競合する実行中の重要バックグラウンドタスクやセッションを探索する。
    """
    conflicts: list[str] = []
    for t in TaskManager.list_all():
        if t.id == exclude_task_id:
            continue
        if t.status == "running":
            conflicts.append(f"task:{t.type}({t.label})")

    async def _query_imports(session: AsyncSession) -> None:
        res = await session.execute(
            select(ImportSession.id, ImportSession.status).where(
                ImportSession.deleted_at.is_(None),
                ImportSession.status.in_(_ACTIVE_IMPORT_STATUSES),
            )
        )
        for imp_id, imp_status in res.all():
            conflicts.append(f"import_session:{imp_id}({imp_status})")

    try:
        if db is not None:
            await _query_imports(db)
        else:
            async with AsyncSessionLocal() as session:
                await _query_imports(session)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Could not query ImportSession during preflight: %s", exc)

    return conflicts


def _resolve_build_tools() -> tuple[Optional[str], Optional[str]]:
    """
    EN: Discover node and npm executable binaries on system PATH.
    JA: システム PATH 上の node および npm 実行バイナリを解決する。
    """
    node_bin = shutil.which("node")
    npm_bin = shutil.which("npm")
    return node_bin, npm_bin


def _get_free_disk_bytes(target_dir: Path) -> int:
    """
    EN: Return available free disk space in bytes for specified directory partition.
    JA: 指定ディレクトリパーティションの実空きディスク容量をバイト数で返す。
    """
    check_path = target_dir if target_dir.exists() else target_dir.parent
    usage = shutil.disk_usage(check_path)
    return int(usage.free)


def _build_github_headers(current_version: str, *, accept: str = "application/vnd.github+json") -> dict[str, str]:
    """GitHub API 通信用ヘッダーを組み立てる (GITHUB_TOKEN は設定時のみ付与しログには絶対出力しない)。"""
    headers = {
        "Accept": accept,
        "User-Agent": f"SectorTail/{current_version}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = (settings.GITHUB_TOKEN or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _ensure_not_container_mode() -> None:
    """
    EN: Abort self-modifying update or rollback actions when running inside a container image.
    JA: コンテナイメージ上で稼働している場合に自己書き換え型更新・ロールバック操作を安全に拒否する。
    """
    if is_container_environment():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="i18n:update.container.blocked_error",
        )


def _select_release_assets(
    payload: dict[str, Any],
    latest_version: str,
    raw_tag: str,
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """
    EN: Select release ZIP download URL, archive filename, and accompanying SHA-256 checksum asset URL.
    JA: GitHub Release ペイロードから更新用 ZIP URL・ファイル名・対応する SHA-256 チェックサムアセット URL を解決する。
    """
    assets = payload.get("assets")
    archive_url: Optional[str] = None
    archive_name: Optional[str] = None

    if isinstance(assets, list):
        preferred_names = {
            f"sectortail-v{latest_version.lower()}.zip",
            f"sectortail-{raw_tag.lower()}.zip",
            f"sectortail-{latest_version.lower()}.zip",
        }
        # 第1優先: SectorTail-v{version}.zip
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            raw_name = str(asset.get("name") or "").strip()
            dl_url = str(asset.get("browser_download_url") or "").strip()
            if raw_name.lower() in preferred_names and dl_url:
                archive_url, archive_name = dl_url, raw_name
                break

        # 第2優先: 任意の .zip アセット (.sha256 等は除外)
        if archive_url is None:
            for asset in assets:
                if not isinstance(asset, dict):
                    continue
                raw_name = str(asset.get("name") or "").strip()
                dl_url = str(asset.get("browser_download_url") or "").strip()
                if raw_name.lower().endswith(".zip") and dl_url:
                    archive_url, archive_name = dl_url, raw_name
                    break

    checksum_url: Optional[str] = None
    if archive_name and isinstance(assets, list):
        sidecar_target = f"{archive_name.lower()}.sha256"
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            raw_name = str(asset.get("name") or "").strip().lower()
            dl_url = str(asset.get("browser_download_url") or "").strip()
            if raw_name == sidecar_target and dl_url:
                checksum_url = dl_url
                break

        if checksum_url is None:
            for asset in assets:
                if not isinstance(asset, dict):
                    continue
                raw_name = str(asset.get("name") or "").strip().lower()
                dl_url = str(asset.get("browser_download_url") or "").strip()
                if raw_name in {"sha256sums.txt", "sha256sum.txt"} and dl_url:
                    checksum_url = dl_url
                    break

    if archive_url is not None:
        return archive_url, archive_name, checksum_url

    zipball = str(payload.get("zipball_url") or "").strip()
    return (zipball or None), None, None


def _select_release_archive_url(payload: dict[str, Any], latest_version: str, raw_tag: str) -> Optional[str]:
    """
    EN: Select the update ZIP archive download URL from a GitHub Release payload.
    JA: GitHub Release ペイロードから更新用 ZIP アセットのダウンロード URL を選択する。
    """
    return _select_release_assets(payload, latest_version, raw_tag)[0]


# ── 3. オンライン更新確認＆オフライン耐性 ───────────────────────────────


async def check_for_updates(
    force_refresh: bool = False,
    *,
    db: Optional[AsyncSession] = None,
    project_root: Optional[Path] = None,
) -> dict[str, Any]:
    """GitHub Releases から最新バージョンを確認する。

    - HTTP 404 (リリース未公開): エラーにせず `release_published=False, is_offline=False` を返す。
    - 接続不可 / タイムアウト / DNS失敗 (オフライン): 例外を送出せず `is_offline=True` を返す。
    """
    global _check_cache, _check_cache_monotonic

    root = _resolve_root(project_root)
    current_version = get_current_version(root)
    latest_backup = load_latest_backup_manifest(root)
    running_ids = await get_running_server_ids(db)
    container_mode = is_container_environment()

    local_context = {
        "current_version": current_version,
        "is_container": container_mode,
        "can_rollback": (latest_backup is not None) and not container_mode,
        "last_backup_version": latest_backup.get("version") if latest_backup else None,
        "last_backup_at": latest_backup.get("created_at") if latest_backup else None,
        "running_servers_count": len(running_ids),
    }

    now_mono = time.monotonic()
    ttl = int(settings.UPDATE_CHECK_CACHE_TTL)
    if not force_refresh and _check_cache is not None and ttl > 0:
        effective_ttl = min(ttl, OFFLINE_CACHE_MAX_TTL_SECONDS) if _check_cache.get("is_offline") else ttl
        if (now_mono - _check_cache_monotonic) < effective_ttl:
            cached = dict(_check_cache)
            cached.update(local_context)
            if cached.get("release_published"):
                cached["has_update"] = is_newer_version(str(cached["latest_version"]), current_version)
            else:
                cached["latest_version"] = current_version
                cached["has_update"] = False
            return cached

    api_url = f"{settings.GITHUB_API_BASE_URL.rstrip('/')}/repos/{settings.GITHUB_REPO.strip('/')}/releases/latest"
    headers = _build_github_headers(current_version)
    checked_at = datetime.now(timezone.utc).isoformat()

    result: dict[str, Any]
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(10.0, connect=5.0),
            follow_redirects=True,
        ) as client:
            resp = await client.get(api_url, headers=headers)

        if resp.status_code == 200:
            payload = resp.json()
            raw_tag = str(payload.get("tag_name") or "").strip()
            latest_version = normalize_version(raw_tag) or current_version
            download_url, archive_name, checksum_url = _select_release_assets(payload, latest_version, raw_tag)
            raw_html_url = str(payload.get("html_url") or "").strip()
            safe_html_url = raw_html_url if raw_html_url.lower().startswith(("https://", "http://")) else None
            result = {
                **local_context,
                "latest_version": latest_version,
                "has_update": is_newer_version(latest_version, current_version),
                "release_published": True,
                "is_offline": False,
                "offline_reason": None,
                "release_name": payload.get("name") or raw_tag or f"v{latest_version}",
                "release_notes": payload.get("body") or "",
                "published_at": payload.get("published_at"),
                "html_url": safe_html_url,
                "download_url": download_url,
                "archive_name": archive_name,
                "checksum_url": checksum_url,
                "checked_at": checked_at,
            }
        elif resp.status_code == 404:
            logger.debug("No published GitHub release found for %s (HTTP 404).", settings.GITHUB_REPO)
            result = {
                **local_context,
                "latest_version": current_version,
                "has_update": False,
                "release_published": False,
                "is_offline": False,
                "offline_reason": None,
                "release_name": None,
                "release_notes": "",
                "published_at": None,
                "html_url": None,
                "download_url": None,
                "archive_name": None,
                "checksum_url": None,
                "checked_at": checked_at,
            }
        else:
            reason = f"GitHub API returned HTTP {resp.status_code}"
            logger.warning("Update check received non-200 status from GitHub API: %s", reason)
            result = {
                **local_context,
                "latest_version": current_version,
                "has_update": False,
                "release_published": False,
                "is_offline": True,
                "offline_reason": reason,
                "release_name": None,
                "release_notes": "",
                "published_at": None,
                "html_url": None,
                "download_url": None,
                "archive_name": None,
                "checksum_url": None,
                "checked_at": checked_at,
            }
    except (httpx.RequestError, OSError, ValueError) as exc:
        reason = f"{type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else 'network unreachable'}"
        logger.info("Update check running in offline fallback mode (%s).", reason)
        result = {
            **local_context,
            "latest_version": current_version,
            "has_update": False,
            "release_published": False,
            "is_offline": True,
            "offline_reason": reason[:240],
            "release_name": None,
            "release_notes": "",
            "published_at": None,
            "html_url": None,
            "download_url": None,
            "archive_name": None,
            "checksum_url": None,
            "checked_at": checked_at,
        }

    _check_cache = dict(result)
    _check_cache_monotonic = time.monotonic()
    return result


# ── 4. オフラインZIP手動アップロード＆事前検査 ───────────────────────────


def _cleanup_old_uploaded_zips(staging_dir: Path, *, keep_token: Optional[str] = None) -> None:
    """
    EN: Delete stale uploaded update ZIP archives from update staging directory.
    JA: 更新ステージングディレクトリ内の古い未適用アップロード ZIP ファイルを削除する。
    """
    if not staging_dir.is_dir():
        return
    keep_names = set()
    if keep_token:
        keep_names.add(f"uploaded_{keep_token}.zip")
        keep_names.add(f"uploaded_{keep_token}.meta.json")

    for entry in staging_dir.glob("uploaded_*"):
        if entry.name in keep_names:
            continue
        if entry.is_file():
            try:
                entry.unlink()
            except OSError:
                pass


async def inspect_uploaded_update_zip(
    upload_file: UploadFile,
    *,
    project_root: Optional[Path] = None,
) -> dict[str, Any]:
    """アップロードされた `.zip` をストリーム保存し、破損・Zip Slip・構造・バージョンを事前検査する。"""
    _ensure_not_container_mode()
    if _is_update_job_busy():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another system update or rollback is currently running.",
        )

    root = _resolve_root(project_root)
    staging_dir = root / "data" / "update_staging"
    staging_dir.mkdir(parents=True, exist_ok=True)

    # 古い未適用の uploaded_*.zip を自動クリーンアップ
    _cleanup_old_uploaded_zips(staging_dir)

    upload_token = secrets.token_hex(16)
    zip_path = staging_dir / f"uploaded_{upload_token}.zip"
    meta_path = staging_dir / f"uploaded_{upload_token}.meta.json"
    max_bytes = int(settings.UPDATE_MAX_ZIP_SIZE_MB) * 1024 * 1024

    written_bytes = 0
    try:
        with zip_path.open("wb") as out_f:
            while True:
                chunk = await upload_file.read(65536)
                if not chunk:
                    break
                written_bytes += len(chunk)
                if written_bytes > max_bytes:
                    out_f.close()
                    zip_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=_HTTP_413,
                        detail=f"Update archive exceeds maximum allowed size ({settings.UPDATE_MAX_ZIP_SIZE_MB} MB).",
                    )
                out_f.write(chunk)
    except HTTPException:
        zip_path.unlink(missing_ok=True)
        raise
    except Exception as exc:  # noqa: BLE001
        zip_path.unlink(missing_ok=True)
        logger.error("Failed while saving uploaded update ZIP: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to read uploaded archive stream.",
        ) from exc
    finally:
        await upload_file.close()

    if written_bytes == 0:
        zip_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    try:
        archive_info = await asyncio.to_thread(inspect_archive_file, zip_path)
    except UpdateValidationError as exc:
        zip_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    current_version = get_current_version(root)
    target_version = normalize_version(archive_info["target_version"])
    cmp_val = compare_versions(target_version, current_version)
    inspected_at = datetime.now(timezone.utc).isoformat()
    safe_filename = Path(upload_file.filename or "update.zip").name

    inspection_result = {
        "valid": True,
        "upload_token": upload_token,
        "filename": safe_filename,
        "size_bytes": written_bytes,
        "file_size": written_bytes,
        "current_version": current_version,
        "target_version": target_version,
        "app_name": archive_info["app_name"],
        "entries_count": archive_info["entries_count"],
        "is_newer": cmp_val > 0,
        "is_same_version": cmp_val == 0,
        "is_downgrade": cmp_val < 0,
        "inspected_at": inspected_at,
    }
    meta_path.write_text(json.dumps(inspection_result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    logger.info(
        "Inspected uploaded update archive %s (size=%d bytes, current=%s, target=%s)",
        safe_filename,
        written_bytes,
        current_version,
        target_version,
    )
    return inspection_result


# ── 5. 共通の安全更新パイプライン・コマンド実行ヘルパー ──────────────────


def _run_cmd_sync(
    argv: list[str],
    *,
    cwd: Path,
    extra_env: Optional[dict[str, Optional[str]]] = None,
    timeout: int = 900,
) -> tuple[int, str]:
    env = os.environ.copy()
    if extra_env:
        remove_lower = {k.lower() for k, v in extra_env.items() if v is None}
        if remove_lower:
            for existing_key in [k for k in env if k.lower() in remove_lower]:
                del env[existing_key]
        for k, v in extra_env.items():
            if v is not None:
                env[k] = v

    completed = subprocess.run(
        argv,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    combined_output = ((completed.stdout or "") + "\n" + (completed.stderr or "")).strip()
    return completed.returncode, combined_output


async def _run_cmd(
    argv: list[str],
    *,
    cwd: Path,
    extra_env: Optional[dict[str, Optional[str]]] = None,
    timeout: int = 900,
) -> tuple[int, str]:
    """
    EN: Execute external system command asynchronously returning exit returncode and output.
    JA: 外部システムコマンドを非同期に安全実行し、終了コードと出力を返す。
    """
    return await asyncio.to_thread(
        _run_cmd_sync,
        argv,
        cwd=cwd,
        extra_env=extra_env,
        timeout=timeout,
    )


async def _verify_python_environment(root: Path, req_path: Path) -> tuple[bool, str]:
    """`pip install` 失敗時 (オフライン等) に既存 Python 環境で要件と import が充足されているか検証する。"""
    check_script = (
        "import importlib.metadata as md, pathlib, re, sys\n"
        "req_file = pathlib.Path(sys.argv[1])\n"
        "missing = []\n"
        "if req_file.is_file():\n"
        "    for raw in req_file.read_text(encoding='utf-8').splitlines():\n"
        "        line = raw.split('#', 1)[0].strip()\n"
        "        if not line or line.startswith('-'):\n"
        "            continue\n"
        "        pkg = re.split(r'[<>=!~;\\[]', line, maxsplit=1)[0].strip()\n"
        "        if not pkg:\n"
        "            continue\n"
        "        try:\n"
        "            md.distribution(pkg)\n"
        "        except md.PackageNotFoundError:\n"
        "            missing.append(pkg)\n"
        "if missing:\n"
        "    print('Missing distributions: ' + ', '.join(missing))\n"
        "    sys.exit(1)\n"
        "import main\n"
    )
    py_path = f"{root}{os.pathsep}{root / 'backend'}"
    code, out = await _run_cmd(
        [sys.executable, "-c", check_script, str(req_path)],
        cwd=root / "backend",
        extra_env={"PYTHONPATH": py_path},
        timeout=60,
    )
    return code == 0, out


async def _download_release_zip(url: str, dest_zip: Path, current_version: str) -> None:
    """GitHub Release から更新用 ZIP をサイズ上限付きでストリームダウンロードする。"""
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    max_bytes = int(settings.UPDATE_MAX_ZIP_SIZE_MB) * 1024 * 1024
    headers = _build_github_headers(
        current_version, accept="application/octet-stream, application/vnd.github+json;q=0.9, */*;q=0.8"
    )

    downloaded = 0
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(120.0, connect=10.0),
        follow_redirects=True,
    ) as client:
        async with client.stream("GET", url, headers=headers) as resp:
            if resp.status_code != 200:
                raise RuntimeError(f"Failed to download release archive (HTTP {resp.status_code}).")
            with dest_zip.open("wb") as out_f:
                async for chunk in resp.aiter_bytes(chunk_size=65536):
                    downloaded += len(chunk)
                    if downloaded > max_bytes:
                        raise RuntimeError(
                            f"Downloaded archive exceeds UPDATE_MAX_ZIP_SIZE_MB ({settings.UPDATE_MAX_ZIP_SIZE_MB} MB)."
                        )
                    out_f.write(chunk)

    if downloaded == 0:
        raise RuntimeError("Downloaded release archive was empty.")


def _parse_sha256_manifest(manifest_text: str, expected_filename: Optional[str]) -> Optional[str]:
    """
    EN: Parse a GNU sha256sum sidecar or SHA256SUMS manifest and return the expected lowercase hex digest.
    JA: GNU sha256sum 形式の .sha256 / SHA256SUMS マニフェストを解析し、対象アーカイブの期待ダイジェストを返す。
    """
    lines = [
        line.strip()
        for line in (manifest_text or "").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not lines:
        return None
    if len(lines) == 1 and _SHA256_HEX_RE.fullmatch(lines[0]):
        return lines[0].lower()

    target_lower = expected_filename.strip().lower() if expected_filename else None
    for line in lines:
        matched = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if not matched:
            continue
        digest = matched.group(1).lower()
        raw_name = matched.group(2).strip().lstrip("./")
        base_name = raw_name.rsplit("/", 1)[-1].lower()
        if target_lower is None or base_name == target_lower:
            return digest
    return None


async def _download_and_verify_release_sha256(
    checksum_url: str,
    archive_path: Path,
    expected_filename: Optional[str],
    current_version: str,
) -> str:
    """
    EN: Download the release .sha256 manifest and verify the downloaded archive in constant time.
    JA: リリースの .sha256 ファイルを取得し、ダウンロード済みアーカイブの SHA-256 ダイジェストを定数時間比較で検証する。
    """
    headers = _build_github_headers(current_version, accept="text/plain, application/octet-stream, */*")
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=10.0),
            follow_redirects=True,
        ) as client:
            resp = await client.get(checksum_url, headers=headers)
    except (httpx.RequestError, OSError) as exc:
        archive_path.unlink(missing_ok=True)
        raise UpdateValidationError("i18n:update.checksum_invalid") from exc

    if resp.status_code != 200 or len(resp.content) > _MAX_SHA256_MANIFEST_BYTES:
        archive_path.unlink(missing_ok=True)
        raise UpdateValidationError("i18n:update.checksum_invalid")

    expected_hex = _parse_sha256_manifest(resp.text, expected_filename)
    if not expected_hex:
        archive_path.unlink(missing_ok=True)
        raise UpdateValidationError("i18n:update.checksum_invalid")

    actual_hex = await asyncio.to_thread(compute_file_sha256, archive_path)
    if not actual_hex or not hmac.compare_digest(actual_hex.lower(), expected_hex.lower()):
        archive_path.unlink(missing_ok=True)
        raise UpdateValidationError("i18n:update.checksum_mismatch")

    logger.info("Verified downloaded release archive SHA-256 (%s).", actual_hex[:12])
    return actual_hex


_NPM_INSTALL_ENV_SANITIZE: dict[str, Optional[str]] = {
    "NODE_ENV": None,
    "NPM_CONFIG_PRODUCTION": None,
    "NPM_CONFIG_OMIT": None,
}

_FRONTEND_REQUIRED_BUILD_PACKAGES: tuple[str, ...] = (
    "next",
    "@tailwindcss/postcss",
    "tailwindcss",
    "postcss",
    "typescript",
    "serwist",
)

_HIGH_SIGNAL_ERROR_KEYWORDS: tuple[str, ...] = (
    "error:",
    "cannot find module",
    "module not found",
    "failed to compile",
    "type error",
    "syntaxerror",
    "referenceerror",
    "npm error",
    "npm err!",
    "enoent",
    "eacces",
    "eperm",
    "enomem",
    "missing",
    "build error",
)


def _find_missing_frontend_build_packages(root: Path) -> list[str]:
    """
    EN: Detect missing required frontend build dependencies (e.g. devDependencies pruned under NODE_ENV=production).
    JA: NODE_ENV=production 等で削除されやすい必須フロントエンドビルド依存パッケージの欠損を検出する。
    """
    nm_dir = root / "frontend" / "node_modules"
    if not nm_dir.is_dir():
        return ["node_modules"]

    pkg_json_path = root / "frontend" / "package.json"
    declared: set[str] = set()
    if pkg_json_path.is_file():
        try:
            parsed = json.loads(pkg_json_path.read_text(encoding="utf-8-sig"))
            if isinstance(parsed, dict):
                for section in ("dependencies", "devDependencies"):
                    deps = parsed.get(section)
                    if isinstance(deps, dict):
                        declared.update(str(k) for k in deps.keys())
        except (OSError, UnicodeDecodeError, ValueError):
            pass

    missing: list[str] = []
    for pkg in _FRONTEND_REQUIRED_BUILD_PACKAGES:
        if pkg not in declared:
            continue
        pkg_dir = nm_dir.joinpath(*pkg.split("/"))
        if not (pkg_dir / "package.json").is_file():
            missing.append(pkg)
    return missing


def _build_npm_install_argv(root: Path, npm_bin: str) -> list[str]:
    """
    EN: Construct lockfile-strict npm ci command including devDependencies, falling back to npm install if lockfile is absent.
    JA: devDependencies を含めた厳格な npm ci コマンドを構築し、package-lock.json 不在時は npm install へフォールバックする。
    """
    lock_file = root / "frontend" / "package-lock.json"
    if lock_file.is_file():
        argv = [npm_bin, "ci"]
        if os.name == "nt":
            argv.append("--maxsockets=4")
        argv.extend(["--include=dev", "--prefer-offline", "--no-audit", "--no-fund"])
        return argv
    return [npm_bin, "install", "--include=dev", "--prefer-offline", "--no-audit", "--no-fund"]


def _format_command_failure_summary(output: str, *, max_chars: int = 1000) -> str:
    """
    EN: Summarize command failure output prioritizing root error lines over trailing stack frames.
    JA: コマンド失敗出力からスタックトレース末尾だけでなく根本エラー行を優先抽出して要約する。
    """
    masked = mask_sensitive_text(output or "").strip()
    if not masked:
        return "no output captured"
    if len(masked) <= max_chars:
        return masked

    lines = [ln.rstrip() for ln in masked.splitlines() if ln.strip()]
    signal_lines: list[str] = []
    seen: set[str] = set()
    for ln in lines:
        lower_ln = ln.lower()
        if any(kw in lower_ln for kw in _HIGH_SIGNAL_ERROR_KEYWORDS):
            if ln not in seen:
                seen.add(ln)
                signal_lines.append(ln)
            if len("\n".join(signal_lines)) >= max_chars // 2:
                break

    if not signal_lines:
        return masked[-max_chars:]

    head = "\n".join(signal_lines)
    if len(head) >= max_chars:
        return head[:max_chars]

    tail_budget = max_chars - len(head) - 6
    if tail_budget <= 80:
        return head[:max_chars]

    tail_lines: list[str] = []
    used = 0
    for ln in reversed(lines):
        if ln in seen:
            continue
        cost = len(ln) + 1
        if used + cost > tail_budget:
            break
        tail_lines.append(ln)
        used += cost

    if not tail_lines:
        return head[:max_chars]
    tail_lines.reverse()
    return f"{head}\n...\n" + "\n".join(tail_lines)


def _log_command_failure(label: str, rc: int, output: str) -> str:
    """
    EN: Log masked detailed failure output to backend logger and return concise UI-safe summary.
    JA: マスク済みの詳細エラー出力をバックエンドログへ記録し、UI 表示向けの要約メッセージを返す。
    """
    masked = mask_sensitive_text(output or "").strip()
    if masked:
        if len(masked) > 6000:
            logged_body = f"{masked[:3000]}\n... [truncated] ...\n{masked[-3000:]}"
        else:
            logged_body = masked
        logger.error("Update command '%s' failed (code %d):\n%s", label, rc, logged_body)
    else:
        logger.error("Update command '%s' failed (code %d) with empty output.", label, rc)
    return _format_command_failure_summary(masked)


def _select_python_requirements_rel(root: Path) -> str:
    if is_termux() and (root / "backend" / "requirements-termux.txt").is_file():
        return "backend/requirements-termux.txt"
    return "backend/requirements.txt"


def _verify_frontend_routes_present(root: Path) -> None:
    """
    EN: Abort before next build if any required Next.js App Router entry file is missing.
    JA: 必須の Next.js App Router ページファイルが欠落している場合、ビルド前に更新を中断してロールバックさせる。
    """
    missing = [rel for rel in REQUIRED_FRONTEND_ROUTE_FILES if not (root / rel).is_file()]
    if missing:
        raise RuntimeError(f"Missing required frontend route files before build: {', '.join(missing)}")


def _verify_built_route_manifest(root: Path) -> None:
    """
    EN: Verify compiled Next.js route manifest contains all mandatory routes when generated by a real build.
    JA: 実ビルドで生成された Next.js ルートマニフェストに必須ルートがすべて含まれていることを検証する。
    """
    manifest_path = root / "frontend" / ".next" / "app-path-routes-manifest.json"
    if not manifest_path.is_file():
        return
    try:
        parsed = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise RuntimeError(f"Invalid Next.js route manifest ({manifest_path.name}): {exc}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError(f"Invalid Next.js route manifest format ({manifest_path.name}).")
    built_routes = {str(v) for v in parsed.values()}
    missing = [route for route in REQUIRED_BUILT_APP_ROUTES if route not in built_routes]
    if missing:
        raise RuntimeError(f"Built frontend is missing required routes: {', '.join(missing)}")


async def _run_smart_dependencies_and_build(
    root: Path,
    *,
    node_bin: str,
    npm_bin: str,
    pre_py_hash: Optional[str],
    pre_pkg_lock_hash: Optional[str],
    pre_pkg_json_hash: Optional[str],
    task_id: str,
) -> dict[str, bool]:
    """
    EN: Install dependencies based on lockfile changes and build production frontend assets.
    JA: ロックファイルの変更差分に応じて依存関係をインストールし、フロントエンド本番ビルドを実行する。
    """
    req_rel = _select_python_requirements_rel(root)
    req_abs = root / req_rel
    post_py_hash = compute_manifest_text_sha256(req_abs)

    pip_executed = False
    if post_py_hash is not None and post_py_hash != pre_py_hash:
        TaskManager.update(task_id, 60, "Installing updated Python dependencies...")
        _set_job_state(progress=60, step="pip_install", detail="Installing Python dependencies")
        logger.info("Python requirements (%s) changed; running pip install.", req_rel)
        rc, out = await _run_cmd(
            [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-r", str(req_abs)],
            cwd=root,
            timeout=600,
        )
        pip_executed = True
        if rc != 0:
            logger.warning("pip install exited with code %d; checking existing environment compatibility.", rc)
            ok_env, verify_out = await _verify_python_environment(root, req_abs)
            if not ok_env:
                summary = _log_command_failure("pip_install", rc, out)
                detail_msg = (verify_out or "").strip() or summary
                raise RuntimeError(f"pip install failed (code {rc}) and current environment lacks required packages: {detail_msg}")
            logger.info("Existing Python environment satisfies requirements despite offline pip failure.")
    else:
        logger.info("Python requirements (%s) unchanged; skipping pip install.", req_rel)

    # アプリ基本情報のフロントエンド同期
    sync_script = root / "frontend" / "scripts" / "sync-app-info.js"
    if sync_script.is_file():
        TaskManager.update(task_id, 70, "Synchronizing app-info metadata...")
        _set_job_state(progress=70, step="sync_app_info", detail="Synchronizing app-info.json")
        rc, out = await _run_cmd([node_bin, str(sync_script)], cwd=root, timeout=120)
        if rc != 0:
            summary = _log_command_failure("sync_app_info", rc, out)
            raise RuntimeError(f"sync-app-info.js failed (code {rc}): {summary}")

    # Node 依存関係（app version を除いた定義）と必須ビルド依存の存在比較
    post_pkg_lock_hash = compute_node_manifest_deps_sha256(root / "frontend" / "package-lock.json")
    post_pkg_json_hash = compute_node_manifest_deps_sha256(root / "frontend" / "package.json")
    missing_build_pkgs = _find_missing_frontend_build_packages(root)
    node_deps_unchanged = (post_pkg_lock_hash == pre_pkg_lock_hash) and (post_pkg_json_hash == pre_pkg_json_hash)

    npm_executed = False
    if node_deps_unchanged and not missing_build_pkgs:
        logger.info(
            "Frontend dependency definitions unchanged and required build packages present; skipping npm install."
        )
    else:
        TaskManager.update(task_id, 78, "Installing frontend Node dependencies...")
        _set_job_state(progress=78, step="npm_install", detail="Installing frontend dependencies")
        if missing_build_pkgs:
            logger.info(
                "Frontend missing required build packages (%s) or node_modules missing; installing with devDependencies.",
                ", ".join(missing_build_pkgs),
            )
        else:
            logger.info("Frontend dependency definitions changed; running npm install with devDependencies.")
        npm_argv = _build_npm_install_argv(root, npm_bin)
        rc, out = await _run_cmd(
            npm_argv,
            cwd=root / "frontend",
            extra_env=dict(_NPM_INSTALL_ENV_SANITIZE),
            timeout=900,
        )
        npm_executed = True
        if rc != 0:
            summary = _log_command_failure("frontend_npm_install", rc, out)
            raise RuntimeError(f"Frontend dependency install failed (code {rc}): {summary}")

    # EN: Fail closed before compiling if critical frontend routes were dropped during sync.
    # JA: 同期後に主要フロントエンドページが欠落していた場合、ビルドへ進まず即座にロールバックする。
    _verify_frontend_routes_present(root)

    # Next.js 本番ビルド
    TaskManager.update(task_id, 88, "Building frontend production bundle...")
    _set_job_state(progress=88, step="npm_build", detail="Building frontend production bundle")
    rc, out = await _run_cmd(
        [npm_bin, "run", "build"],
        cwd=root / "frontend",
        extra_env={"NEXT_TELEMETRY_DISABLED": "1", "NODE_ENV": "production"},
        timeout=1200,
    )
    if rc != 0:
        summary = _log_command_failure("frontend_npm_build", rc, out)
        raise RuntimeError(f"Frontend production build failed (code {rc}): {summary}")

    _verify_built_route_manifest(root)

    return {"pip_executed": pip_executed, "npm_executed": npm_executed}


def _trigger_restart_exit(exit_code: int = RESTART_EXIT_CODE) -> None:
    """
    EN: Flush log buffers and terminate backend process with status 42 for supervisor auto-restart.
    JA: ログバッファをフラッシュし、サービスマネージャーの自動再起動用に終了コード 42 でプロセスを終了する。
    """
    logger.info("Triggering SectorTail process exit with code %d for update restart.", exit_code)
    try:
        for handler in logging.getLogger().handlers:
            try:
                handler.flush()
            except Exception:  # noqa: BLE001
                pass
    finally:
        os._exit(exit_code)


async def _record_audit_and_notification_final(
    *,
    actor_id: Optional[str],
    actor_username: Optional[str],
    ip_address: str,
    action: str,
    target: str,
    detail: dict[str, Any],
    notif_id: str,
    notif_type: str,
    notif_title: str,
    notif_status: str,
    notif_message: str,
    notif_progress: int,
) -> None:
    """
    EN: Record final completion or failure audit event and notification using independent database session.
    JA: 独立した DB セッションを用いて完了または失敗の最終監査ログおよび通知を確実に永続化する。
    """
    try:
        async with AsyncSessionLocal() as session:
            actor_obj: Optional[User] = None
            if actor_id:
                # EN: After a rollback with the database, columns added by this version are gone, so read only the
                #     ones that every version has.
                # JA: DB ごとロールバックした後は、この版で追加した列が存在しない。どの版にもある列だけを読む。
                res = await session.execute(
                    select(User).options(load_only(User.id, User.username)).where(User.id == actor_id)
                )
                actor_obj = res.scalar_one_or_none()

            if actor_obj is None and actor_username:
                detail = {**detail, "actor_username": actor_username}

            audit_service.record(
                session,
                action,
                actor=actor_obj,
                target=target,
                detail=detail,
                ip_address=ip_address,
            )
            await session.commit()

            existing_notif = await session.execute(select(Notification.id).where(Notification.id == notif_id))
            if existing_notif.scalar_one_or_none() is not None:
                await NotificationService.update(
                    session,
                    id=notif_id,
                    progress=notif_progress,
                    status=notif_status,
                    message=notif_message,
                )
            else:
                await NotificationService.create(
                    session,
                    type=notif_type,
                    title=notif_title,
                    message=notif_message,
                    user_id=actor_obj.id if actor_obj else None,
                    status=notif_status,
                    progress=notif_progress,
                )
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to record post-update audit/notification: %s", exc)


async def _stop_all_running_servers_gracefully(task_id: str) -> None:
    # EN: A group operation would otherwise keep starting servers while SectorTail is being replaced.
    # JA: SectorTail 本体の入れ替え中に、グループ操作がサーバーを起動し続けることを防ぐ。
    await server_group_runner.cancel_all()
    running_ids = await get_running_server_ids()
    if not running_ids:
        return
    TaskManager.update(task_id, 8, f"Stopping {len(running_ids)} running Minecraft server(s)...")
    _set_job_state(progress=8, step="stop_servers", detail=f"Stopping {len(running_ids)} running server(s)")
    async with AsyncSessionLocal() as session:
        for srv_id in running_ids:
            with lifecycle_guard.ignoring_others():
                res = await perform_server_stop(session, srv_id)
            if not res.ok:
                raise RuntimeError(f"Failed to stop running Minecraft server '{srv_id}': {res.message}")


async def _preflight_validate_or_raise(
    db: AsyncSession,
    root: Path,
    *,
    stop_running_servers: bool,
) -> tuple[str, str]:
    """
    EN: Perform immediate preflight validation checks prior to scheduling update job.
    JA: 更新ジョブのスケジュール前に即時プリフライト事前検証を実行し、不適格時は例外を送出する。
    """
    running_ids = await get_running_server_ids(db)
    if running_ids and not stop_running_servers:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Minecraft server(s) are currently running ({len(running_ids)} active). "
                "Stop them first or set stop_running_servers=true."
            ),
        )

    conflicts = await _find_conflicting_tasks(db)
    if conflicts:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot start update while critical tasks are running: {', '.join(conflicts[:3])}",
        )

    node_bin, npm_bin = _resolve_build_tools()
    if not node_bin or not npm_bin:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Required build tools ('node' and 'npm') were not found in PATH.",
        )

    free_bytes = _get_free_disk_bytes(root)
    if free_bytes < MIN_FREE_DISK_BYTES:
        free_mb = free_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_507_INSUFFICIENT_STORAGE,
            detail=f"Insufficient free disk space ({free_mb} MB available; at least 500 MB required).",
        )

    return node_bin, npm_bin


async def _execute_update_pipeline(
    *,
    mode: str,  # "online" | "manual_zip"
    root: Path,
    current_version: str,
    target_version: str,
    source_zip_path: Optional[Path],
    download_url: Optional[str],
    checksum_url: Optional[str] = None,
    archive_name: Optional[str] = None,
    stop_running_servers: bool,
    node_bin: str,
    npm_bin: str,
    task_id: str,
    notif_id: str,
    actor_id: Optional[str],
    actor_username: Optional[str],
    ip_address: str,
) -> None:
    """
    EN: Asynchronous execution pipeline for online and offline system updates.
    JA: オンラインおよびオフラインのシステム更新を実行する非同期安全更新パイプライン。
    """
    staging_dir = root / "data" / "update_staging"
    snapshot_manifest: Optional[dict[str, Any]] = None
    db_path = resolve_sqlite_db_path(root)

    async with _update_lock:
        try:
            _set_job_state(
                status="running",
                mode=mode,
                task_id=task_id,
                notification_id=notif_id,
                current_version=current_version,
                target_version=target_version,
                progress=5,
                step="preflight",
                detail="Running preflight checks",
                error=None,
                rolled_back=False,
            )

            # pipeline stage: 稼働中サーバーの停止 & 再確認
            if stop_running_servers:
                await _stop_all_running_servers_gracefully(task_id)
            else:
                still_running = await get_running_server_ids()
                if still_running:
                    raise RuntimeError("Minecraft servers started before update lock acquisition; aborting.")

            conflicts = await _find_conflicting_tasks(exclude_task_id=task_id)
            if conflicts:
                raise RuntimeError(f"Conflicting background tasks detected: {', '.join(conflicts)}")

            if _get_free_disk_bytes(root) < MIN_FREE_DISK_BYTES:
                raise RuntimeError("Insufficient free disk space (< 500 MB).")

            # pipeline stage: 軽量スナップショット作成 (直近2世代保持)
            TaskManager.update(task_id, 18, "Creating lightweight snapshot backup...")
            _set_job_state(progress=18, step="snapshot", detail="Creating lightweight backup snapshot")
            snapshot_manifest = await asyncio.to_thread(
                create_lightweight_snapshot,
                root,
                current_version,
                db_path=db_path,
                keep_generations=2,
            )

        except Exception as pre_exc:  # noqa: BLE001
            err_msg = str(pre_exc)
            logger.error("Update aborted before code modification: %s", err_msg)
            TaskManager.error(task_id, err_msg)
            _set_job_state(status="failed", step="aborted", detail=err_msg, error=err_msg, rolled_back=False)
            await _record_audit_and_notification_final(
                actor_id=actor_id,
                actor_username=actor_username,
                ip_address=ip_address,
                action=AuditAction.SYSTEM_UPDATE_FAILED,
                target=f"{current_version}->{target_version}",
                detail={"mode": mode, "stage": "preflight_or_snapshot", "error": err_msg},
                notif_id=notif_id,
                notif_type="system_update",
                notif_title="SectorTail Update",
                notif_status="failed",
                notif_message=err_msg,
                notif_progress=0,
            )
            return

        # pipeline stage〜4: コード展開・適用・ビルド (適用前失敗時はロールバック不要、適用後失敗時は自動ロールバック)
        applied_clean_sync = False
        try:
            req_rel = _select_python_requirements_rel(root)
            pre_py_hash = compute_manifest_text_sha256(root / req_rel)
            pre_pkg_lock_hash = compute_node_manifest_deps_sha256(root / "frontend" / "package-lock.json")
            pre_pkg_json_hash = compute_node_manifest_deps_sha256(root / "frontend" / "package.json")

            staging_dir.mkdir(parents=True, exist_ok=True)
            if mode == "online":
                if not download_url:
                    raise RuntimeError("Missing release download URL for online update.")
                if not checksum_url:
                    raise UpdateValidationError("i18n:update.checksum_missing")
                TaskManager.update(task_id, 32, f"Downloading SectorTail v{target_version}...")
                _set_job_state(progress=32, step="download", detail=f"Downloading v{target_version}")
                archive_path = staging_dir / "downloaded_release.zip"
                await _download_release_zip(download_url, archive_path, current_version)
                TaskManager.update(task_id, 38, "Verifying release SHA-256 checksum...")
                _set_job_state(progress=38, step="verify_checksum", detail="Verifying release SHA-256 checksum")
                await _download_and_verify_release_sha256(
                    checksum_url,
                    archive_path,
                    archive_name,
                    current_version,
                )
            else:
                if source_zip_path is None or not source_zip_path.is_file():
                    raise RuntimeError("Uploaded update ZIP archive is missing.")
                archive_path = source_zip_path

            TaskManager.update(task_id, 44, "Validating and extracting update archive...")
            _set_job_state(progress=44, step="extract", detail="Extracting and verifying archive")
            extracted_dir = staging_dir / "extracted"
            await asyncio.to_thread(safe_extract_archive, archive_path, extracted_dir)

            # pipeline stage: クリーン同期適用
            TaskManager.update(task_id, 52, "Applying clean program file sync...")
            _set_job_state(progress=52, step="apply_sync", detail="Synchronizing application files")
            applied_clean_sync = True
            sync_stats = await asyncio.to_thread(apply_clean_sync, extracted_dir, root)

            # pipeline stage: スマート依存関係更新 & フロントエンド本番ビルド
            build_stats = await _run_smart_dependencies_and_build(
                root,
                node_bin=node_bin,
                npm_bin=npm_bin,
                pre_py_hash=pre_py_hash,
                pre_pkg_lock_hash=pre_pkg_lock_hash,
                pre_pkg_json_hash=pre_pkg_json_hash,
                task_id=task_id,
            )

        except Exception as apply_exc:  # noqa: BLE001
            err_msg = str(apply_exc)
            if not applied_clean_sync:
                logger.error("Update aborted before modifying workspace (%s).", err_msg)
                shutil.rmtree(staging_dir, ignore_errors=True)
                TaskManager.error(task_id, err_msg)
                _set_job_state(
                    status="failed",
                    progress=100,
                    step="failed",
                    detail=err_msg,
                    error=err_msg,
                    rolled_back=False,
                )
                await _record_audit_and_notification_final(
                    actor_id=actor_id,
                    actor_username=actor_username,
                    ip_address=ip_address,
                    action=AuditAction.SYSTEM_UPDATE_FAILED,
                    target=f"{current_version}->{target_version}",
                    detail={
                        "mode": mode,
                        "stage": "download_or_verify",
                        "error": err_msg,
                        "auto_rolled_back": False,
                        "backup_id": snapshot_manifest.get("backup_id"),
                    },
                    notif_id=notif_id,
                    notif_type="system_update",
                    notif_title="SectorTail Update",
                    notif_status="failed",
                    notif_message=err_msg,
                    notif_progress=100,
                )
                return

            logger.error("Update failed (%s); starting automatic rollback to %s.", err_msg, current_version)
            TaskManager.update(task_id, 90, "Update failed; rolling back to previous snapshot...")
            _set_job_state(progress=90, step="auto_rollback", detail="Restoring previous snapshot", error=err_msg)

            rollback_ok = False
            try:
                failed_lock_hash = compute_node_manifest_deps_sha256(root / "frontend" / "package-lock.json")
                failed_pkg_hash = compute_node_manifest_deps_sha256(root / "frontend" / "package.json")
                await asyncio.to_thread(
                    restore_from_snapshot,
                    root,
                    snapshot_manifest,
                    restore_db=True,
                    override_db_path=db_path,
                )
                sync_script = root / "frontend" / "scripts" / "sync-app-info.js"
                if sync_script.is_file():
                    sync_rc, sync_out = await _run_cmd([node_bin, str(sync_script)], cwd=root, timeout=120)
                    if sync_rc != 0:
                        summary = _log_command_failure("auto_rollback_sync_app_info", sync_rc, sync_out)
                        raise RuntimeError(f"sync-app-info.js failed (code {sync_rc}): {summary}")

                rb_lock_hash = compute_node_manifest_deps_sha256(root / "frontend" / "package-lock.json")
                rb_pkg_hash = compute_node_manifest_deps_sha256(root / "frontend" / "package.json")
                rb_missing_pkgs = _find_missing_frontend_build_packages(root)
                rb_deps_changed = (rb_lock_hash != failed_lock_hash) or (rb_pkg_hash != failed_pkg_hash)
                if rb_missing_pkgs or rb_deps_changed:
                    logger.info(
                        "Restoring frontend dependencies during automatic rollback (missing=%s).",
                        ",".join(rb_missing_pkgs) or "none",
                    )
                    rb_npm_rc, rb_npm_out = await _run_cmd(
                        _build_npm_install_argv(root, npm_bin),
                        cwd=root / "frontend",
                        extra_env=dict(_NPM_INSTALL_ENV_SANITIZE),
                        timeout=900,
                    )
                    if rb_npm_rc != 0:
                        summary = _log_command_failure("auto_rollback_npm_install", rb_npm_rc, rb_npm_out)
                        raise RuntimeError(f"Frontend dependency restore failed (code {rb_npm_rc}): {summary}")

                rb_build_rc, rb_build_out = await _run_cmd(
                    [npm_bin, "run", "build"],
                    cwd=root / "frontend",
                    extra_env={"NEXT_TELEMETRY_DISABLED": "1", "NODE_ENV": "production"},
                    timeout=1200,
                )
                if rb_build_rc != 0:
                    summary = _log_command_failure("auto_rollback_npm_build", rb_build_rc, rb_build_out)
                    raise RuntimeError(f"Frontend build during rollback failed (code {rb_build_rc}): {summary}")
                rollback_ok = True
                logger.info("Automatic rollback to %s completed successfully.", current_version)
            except Exception as rb_exc:  # noqa: BLE001
                logger.fatal("Automatic rollback encountered an error: %s", rb_exc)
                err_msg = f"{err_msg} (Auto-rollback error: {rb_exc})"
            finally:
                shutil.rmtree(staging_dir, ignore_errors=True)

            TaskManager.error(task_id, err_msg)
            _set_job_state(
                status="failed",
                progress=100,
                step="failed",
                detail=err_msg,
                error=err_msg,
                rolled_back=rollback_ok,
            )
            await _record_audit_and_notification_final(
                actor_id=actor_id,
                actor_username=actor_username,
                ip_address=ip_address,
                action=AuditAction.SYSTEM_UPDATE_FAILED,
                target=f"{current_version}->{target_version}",
                detail={
                    "mode": mode,
                    "error": err_msg,
                    "auto_rolled_back": rollback_ok,
                    "backup_id": snapshot_manifest.get("backup_id"),
                },
                notif_id=notif_id,
                notif_type="system_update",
                notif_title="SectorTail Update",
                notif_status="failed",
                notif_message=err_msg,
                notif_progress=100,
            )
            return

        # pipeline stage: 完了記録・ステージング削除・3秒待機後に終了コード 42 で再起動
        shutil.rmtree(staging_dir, ignore_errors=True)
        invalidate_update_cache()
        final_version = get_current_version(root)
        done_msg = f"Updated SectorTail from v{current_version} to v{final_version}. Restarting..."

        TaskManager.done(task_id, done_msg)
        _set_job_state(
            status="completed",
            target_version=final_version,
            progress=100,
            step="completed",
            detail=done_msg,
            error=None,
        )
        await _record_audit_and_notification_final(
            actor_id=actor_id,
            actor_username=actor_username,
            ip_address=ip_address,
            action=AuditAction.SYSTEM_UPDATE_COMPLETED,
            target=f"{current_version}->{final_version}",
            detail={
                "mode": mode,
                "from_version": current_version,
                "to_version": final_version,
                "backup_id": snapshot_manifest.get("backup_id"),
                **sync_stats,
                **build_stats,
            },
            notif_id=notif_id,
            notif_type="system_update",
            notif_title="SectorTail Update",
            notif_status="success",
            notif_message=done_msg,
            notif_progress=100,
        )

        await asyncio.sleep(RESTART_DELAY_SECONDS)
        _trigger_restart_exit(RESTART_EXIT_CODE)


async def _execute_rollback_pipeline(
    *,
    root: Path,
    manifest: dict[str, Any],
    restore_db: bool,
    stop_running_servers: bool,
    node_bin: str,
    npm_bin: str,
    task_id: str,
    notif_id: str,
    actor_id: Optional[str],
    actor_username: Optional[str],
    ip_address: str,
) -> None:
    """
    EN: Asynchronous execution pipeline rolling back project files and database to previous snapshot.
    JA: プロジェクトファイルおよびデータベースを直前のスナップショット世代へ復元するロールバックパイプライン。
    """
    current_version = get_current_version(root)
    target_version = str(manifest.get("version") or "unknown")
    db_path = resolve_sqlite_db_path(root)

    async with _update_lock:
        try:
            _set_job_state(
                status="running",
                mode="rollback",
                task_id=task_id,
                notification_id=notif_id,
                current_version=current_version,
                target_version=target_version,
                progress=10,
                step="preflight",
                detail=f"Preparing rollback to v{target_version}",
                error=None,
                rolled_back=False,
            )

            if stop_running_servers:
                await _stop_all_running_servers_gracefully(task_id)
            else:
                still_running = await get_running_server_ids()
                if still_running:
                    raise RuntimeError("Minecraft servers are running; cannot safely rollback.")

            req_rel = _select_python_requirements_rel(root)
            pre_py_hash = compute_manifest_text_sha256(root / req_rel)
            pre_pkg_lock_hash = compute_node_manifest_deps_sha256(root / "frontend" / "package-lock.json")
            pre_pkg_json_hash = compute_node_manifest_deps_sha256(root / "frontend" / "package.json")

            TaskManager.update(task_id, 40, f"Restoring snapshot {manifest.get('backup_id')}...")
            _set_job_state(progress=40, step="restore_snapshot", detail="Restoring program files and database")
            restore_stats = await asyncio.to_thread(
                restore_from_snapshot,
                root,
                manifest,
                restore_db=restore_db,
                override_db_path=db_path,
            )

            build_stats = await _run_smart_dependencies_and_build(
                root,
                node_bin=node_bin,
                npm_bin=npm_bin,
                pre_py_hash=pre_py_hash,
                pre_pkg_lock_hash=pre_pkg_lock_hash,
                pre_pkg_json_hash=pre_pkg_json_hash,
                task_id=task_id,
            )
        except Exception as exc:  # noqa: BLE001
            err_msg = str(exc)
            logger.error("Manual rollback failed: %s", err_msg)
            TaskManager.error(task_id, err_msg)
            _set_job_state(status="failed", progress=100, step="failed", detail=err_msg, error=err_msg)
            await _record_audit_and_notification_final(
                actor_id=actor_id,
                actor_username=actor_username,
                ip_address=ip_address,
                action=AuditAction.SYSTEM_ROLLBACK_FAILED,
                target=f"{current_version}->{target_version}",
                detail={"backup_id": manifest.get("backup_id"), "restore_db": restore_db, "error": err_msg},
                notif_id=notif_id,
                notif_type="system_rollback",
                notif_title="SectorTail Rollback",
                notif_status="failed",
                notif_message=err_msg,
                notif_progress=100,
            )
            return

        invalidate_update_cache()
        restored_ver = get_current_version(root)
        done_msg = f"Rolled back SectorTail to v{restored_ver}. Restarting..."
        TaskManager.done(task_id, done_msg)
        _set_job_state(
            status="completed",
            target_version=restored_ver,
            progress=100,
            step="completed",
            detail=done_msg,
            error=None,
            rolled_back=True,
        )
        await _record_audit_and_notification_final(
            actor_id=actor_id,
            actor_username=actor_username,
            ip_address=ip_address,
            action=AuditAction.SYSTEM_ROLLBACK_COMPLETED,
            target=f"{current_version}->{restored_ver}",
            detail={
                "backup_id": manifest.get("backup_id"),
                "restore_db": restore_db,
                **restore_stats,
                **build_stats,
            },
            notif_id=notif_id,
            notif_type="system_rollback",
            notif_title="SectorTail Rollback",
            notif_status="success",
            notif_message=done_msg,
            notif_progress=100,
        )

        await asyncio.sleep(RESTART_DELAY_SECONDS)
        _trigger_restart_exit(RESTART_EXIT_CODE)


# ── ルーター向け公開エントリーポイント ──────────────────────────────────


async def start_online_update(
    db: AsyncSession,
    *,
    actor: User,
    stop_running_servers: bool = False,
    request: Optional[Request] = None,
    project_root: Optional[Path] = None,
) -> dict[str, Any]:
    """
    EN: Start online system update workflow from GitHub Releases.
    JA: GitHub Releases からのオンライン更新を開始する。
    """
    global _active_job_task, _starting_job
    _ensure_not_container_mode()
    if _is_update_job_busy():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another system update or rollback is already in progress.",
        )

    _starting_job = True
    try:
        root = _resolve_root(project_root)
        check_info = await check_for_updates(force_refresh=True, db=db, project_root=root)
        if check_info.get("is_offline"):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Cannot run online update while offline ({check_info.get('offline_reason')}). Use manual ZIP update instead.",
            )
        if not check_info.get("release_published") or not check_info.get("download_url"):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No published GitHub release archive is available.",
            )
        if not check_info.get("has_update"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="SectorTail is already at the latest version.",
            )
        if not check_info.get("checksum_url"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="i18n:update.checksum_missing",
            )

        node_bin, npm_bin = await _preflight_validate_or_raise(db, root, stop_running_servers=stop_running_servers)
        current_version = str(check_info["current_version"])
        target_version = str(check_info["latest_version"])
        download_url = str(check_info["download_url"])
        checksum_url = str(check_info["checksum_url"])
        archive_name = str(check_info["archive_name"]) if check_info.get("archive_name") else None
        ip_addr = audit_service.client_ip(request)

        audit_service.record(
            db,
            AuditAction.SYSTEM_UPDATE_START,
            actor=actor,
            target=f"{current_version}->{target_version}",
            detail={"mode": "online", "stop_running_servers": stop_running_servers},
            request=request,
        )
        await db.commit()

        notif = await NotificationService.create(
            db,
            type="system_update",
            title="SectorTail Update",
            message=f"Updating SectorTail from v{current_version} to v{target_version}...",
            user_id=actor.id,
            status="running",
            progress=5,
        )
        bg_task = TaskManager.create(
            label=f"SectorTail Update (v{target_version})",
            task_type="system_update",
            detail="Starting online update...",
        )

        # EN: Initialize job state synchronously before returning 202 so first status poll sees 'running'.
        # JA: 202 応答直後の初回ステータス取得で前回状態が見えないよう、同期的に 'running' へ初期化する。
        _set_job_state(
            status="running",
            mode="online",
            task_id=bg_task.id,
            notification_id=notif.id,
            current_version=current_version,
            target_version=target_version,
            progress=5,
            step="preflight",
            detail="Running preflight checks",
            error=None,
            rolled_back=False,
        )
        _active_job_task = asyncio.create_task(
            _execute_update_pipeline(
                mode="online",
                root=root,
                current_version=current_version,
                target_version=target_version,
                source_zip_path=None,
                download_url=download_url,
                checksum_url=checksum_url,
                archive_name=archive_name,
                stop_running_servers=stop_running_servers,
                node_bin=node_bin,
                npm_bin=npm_bin,
                task_id=bg_task.id,
                notif_id=notif.id,
                actor_id=actor.id,
                actor_username=actor.username,
                ip_address=ip_addr,
            )
        )

        return {
            "status": "started",
            "mode": "online",
            "task_id": bg_task.id,
            "notification_id": notif.id,
            "current_version": current_version,
            "target_version": target_version,
        }
    finally:
        _starting_job = False


async def apply_uploaded_update_zip(
    db: AsyncSession,
    *,
    upload_token: str,
    actor: User,
    stop_running_servers: bool = False,
    request: Optional[Request] = None,
    project_root: Optional[Path] = None,
) -> dict[str, Any]:
    """
    EN: Start offline manual update workflow using pre-validated uploaded archive token.
    JA: 事前検証済みのアップロード済みアーカイブトークンを用いてオフライン手動更新を開始する。
    """
    global _active_job_task, _starting_job
    _ensure_not_container_mode()
    if _is_update_job_busy():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another system update or rollback is already in progress.",
        )

    _starting_job = True
    try:
        cleaned_token = (upload_token or "").strip().lower()
        if not _UPLOAD_TOKEN_RE.fullmatch(cleaned_token):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid upload_token format.",
            )

        root = _resolve_root(project_root)
        staging_dir = root / "data" / "update_staging"
        zip_path = (staging_dir / f"uploaded_{cleaned_token}.zip").resolve()
        if not zip_path.is_relative_to(staging_dir.resolve()) or not zip_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inspected update archive was not found or has expired. Please upload the ZIP again.",
            )

        try:
            archive_meta = await asyncio.to_thread(inspect_archive_file, zip_path)
        except UpdateValidationError as exc:
            zip_path.unlink(missing_ok=True)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        node_bin, npm_bin = await _preflight_validate_or_raise(db, root, stop_running_servers=stop_running_servers)
        current_version = get_current_version(root)
        target_version = normalize_version(archive_meta["target_version"])
        ip_addr = audit_service.client_ip(request)

        audit_service.record(
            db,
            AuditAction.SYSTEM_UPDATE_START,
            actor=actor,
            target=f"{current_version}->{target_version}",
            detail={"mode": "manual_zip", "stop_running_servers": stop_running_servers},
            request=request,
        )
        await db.commit()

        notif = await NotificationService.create(
            db,
            type="system_update",
            title="SectorTail Manual ZIP Update",
            message=f"Applying manual ZIP update (v{current_version} -> v{target_version})...",
            user_id=actor.id,
            status="running",
            progress=5,
        )
        bg_task = TaskManager.create(
            label=f"SectorTail ZIP Update (v{target_version})",
            task_type="system_update",
            detail="Starting manual ZIP update...",
        )

        # EN: Initialize job state synchronously before returning 202 so first status poll sees 'running'.
        # JA: 202 応答直後の初回ステータス取得で前回状態が見えないよう、同期的に 'running' へ初期化する。
        _set_job_state(
            status="running",
            mode="manual_zip",
            task_id=bg_task.id,
            notification_id=notif.id,
            current_version=current_version,
            target_version=target_version,
            progress=5,
            step="preflight",
            detail="Running preflight checks",
            error=None,
            rolled_back=False,
        )
        _active_job_task = asyncio.create_task(
            _execute_update_pipeline(
                mode="manual_zip",
                root=root,
                current_version=current_version,
                target_version=target_version,
                source_zip_path=zip_path,
                download_url=None,
                stop_running_servers=stop_running_servers,
                node_bin=node_bin,
                npm_bin=npm_bin,
                task_id=bg_task.id,
                notif_id=notif.id,
                actor_id=actor.id,
                actor_username=actor.username,
                ip_address=ip_addr,
            )
        )

        return {
            "status": "started",
            "mode": "manual_zip",
            "task_id": bg_task.id,
            "notification_id": notif.id,
            "current_version": current_version,
            "target_version": target_version,
        }
    finally:
        _starting_job = False


async def start_rollback(
    db: AsyncSession,
    *,
    actor: User,
    restore_db: bool = True,
    stop_running_servers: bool = True,
    request: Optional[Request] = None,
    project_root: Optional[Path] = None,
) -> dict[str, Any]:
    """
    EN: Start system rollback workflow to restore preceding lightweight snapshot generation.
    JA: 直前の軽量バックアップ世代へのシステムロールバックワークフローを開始する。
    """
    global _active_job_task, _starting_job
    _ensure_not_container_mode()
    if _is_update_job_busy():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another system update or rollback is already in progress.",
        )

    _starting_job = True
    try:
        root = _resolve_root(project_root)
        manifest = load_latest_backup_manifest(root)
        if manifest is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No backup snapshot is available for rollback.",
            )

        node_bin, npm_bin = await _preflight_validate_or_raise(db, root, stop_running_servers=stop_running_servers)
        current_version = get_current_version(root)
        target_version = str(manifest.get("version") or "unknown")
        ip_addr = audit_service.client_ip(request)

        audit_service.record(
            db,
            AuditAction.SYSTEM_ROLLBACK_START,
            actor=actor,
            target=f"{current_version}->{target_version}",
            detail={
                "backup_id": manifest.get("backup_id"),
                "restore_db": restore_db,
                "stop_running_servers": stop_running_servers,
            },
            request=request,
        )
        await db.commit()

        notif = await NotificationService.create(
            db,
            type="system_rollback",
            title="SectorTail Rollback",
            message=f"Rolling back SectorTail to v{target_version}...",
            user_id=actor.id,
            status="running",
            progress=5,
        )
        bg_task = TaskManager.create(
            label=f"SectorTail Rollback (v{target_version})",
            task_type="system_rollback",
            detail="Starting rollback...",
        )

        # EN: Initialize job state synchronously before returning 202 so first status poll sees 'running'.
        # JA: 202 応答直後の初回ステータス取得で前回状態が見えないよう、同期的に 'running' へ初期化する。
        _set_job_state(
            status="running",
            mode="rollback",
            task_id=bg_task.id,
            notification_id=notif.id,
            current_version=current_version,
            target_version=target_version,
            progress=10,
            step="preflight",
            detail=f"Preparing rollback to v{target_version}",
            error=None,
            rolled_back=False,
        )
        _active_job_task = asyncio.create_task(
            _execute_rollback_pipeline(
                root=root,
                manifest=manifest,
                restore_db=restore_db,
                stop_running_servers=stop_running_servers,
                node_bin=node_bin,
                npm_bin=npm_bin,
                task_id=bg_task.id,
                notif_id=notif.id,
                actor_id=actor.id,
                actor_username=actor.username,
                ip_address=ip_addr,
            )
        )

        return {
            "status": "started",
            "mode": "rollback",
            "task_id": bg_task.id,
            "notification_id": notif.id,
            "current_version": current_version,
            "target_version": target_version,
            "backup_id": manifest.get("backup_id"),
        }
    finally:
        _starting_job = False
