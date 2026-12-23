# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: In-place server version and server core upgrade service supporting family-aware compatibility.
JA: サーバー種別ファミリの互換性を考慮した既存データ保持インプレース・バージョン/コア更新サービス。
"""

from __future__ import annotations

import inspect
import os
import platform
import shutil
from typing import Any, Dict, Optional, Set

import httpx
from core.logging import get_logger

from services.server_download import (
    BEDROCK_VERSION_RE,
    InvalidDownloadRequestError,
    _download_jar_for_server,
    _validate_safe_download_url,
    normalize_bedrock_version,
)

logger = get_logger(__name__)

# EN: Server core families defining allowable in-place cross-core transitions.
# JA: 相互切り替えが安全に許可されるサーバーコアファミリ定義。
PLUGIN_CORES: Set[str] = {"paper", "purpur", "folia"}
MOD_CORES: Set[str] = {"fabric", "forge", "neoforge"}
PROXY_CORES: Set[str] = {"velocity", "bungeecord", "waterdogpe", "viaproxy"}
_BEDROCK_CONFIG_FILES: tuple[str, ...] = ("server.properties", "allowlist.json", "permissions.json")


def _rebuild_bedrock_jvm_args(raw_args: str, *, manual_url: str, channel: str) -> str:
    """
    EN: Strip stale Bedrock override tokens and append only the active manual URL or preview channel token.
    JA: 既存の Bedrock 上書きトークンを除去し、今回の手動 URL または Preview チャンネル指定のみを付与する。
    """
    kept = [
        tok
        for tok in (raw_args or "").split()
        if not tok.startswith("bedrock_manual_url=") and not tok.startswith("bedrock_channel=")
    ]
    if manual_url:
        kept.append(f"bedrock_manual_url={manual_url}")
    elif channel == "preview":
        kept.append("bedrock_channel=preview")
    return " ".join(kept)


def _format_upgrade_error(target_version: str, exc: Exception) -> str:
    """
    EN: Format a concise upgrade error message exposing real HTTP status or i18n keys without redundancy.
    JA: 冗長な文言を避け、HTTP ステータスや i18n キー等の実原因を含む簡潔な更新エラーメッセージを整形する。
    """
    raw = str(exc).strip()
    if raw.startswith("i18n:"):
        return raw
    if isinstance(exc, httpx.HTTPStatusError) and exc.response is not None:
        return f"Failed to install target version {target_version or 'latest'}: HTTP {exc.response.status_code}"
    return f"Failed to install target version {target_version or 'latest'}: {raw or type(exc).__name__}"


def check_upgrade_compatibility(current_type: str, target_type: str) -> bool:
    """
    EN: Validate whether target server core is compatible with current server instance.
    JA: 指定された更新先サーバーコアが現行サーバー構成と互換性があるかを検証する。
    """
    cur = (current_type or "").lower()
    tgt = (target_type or cur).lower()

    if cur == tgt:
        return True
    # EN: Plugin servers (Paper/Purpur/Folia) are fully cross-compatible.
    # JA: プラグイン系サーバー（Paper/Purpur/Folia）は相互に切り替え可能。
    if cur in PLUGIN_CORES and tgt in PLUGIN_CORES:
        return True
    # EN: Vanilla servers can transition into Paper-based plugin cores.
    # JA: Vanilla から Paper 等のプラグインコアへのアップグレードを許可。
    if cur == "vanilla" and tgt in PLUGIN_CORES:
        return True

    return False


async def _invoke_download_for_upgrade(
    server,
    *,
    is_bedrock: bool,
    bedrock_manual_url: str,
    bedrock_channel: str,
) -> bool:
    """
    EN: Call _download_jar_for_server passing upgrade options only when accepted by its signature.
    JA: テスト差し替え関数等との互換性を維持しつつ、対応キーワードのみを _download_jar_for_server へ渡す。
    """
    sig = inspect.signature(_download_jar_for_server)
    params = sig.parameters
    accepts_kwargs = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
    call_kwargs: Dict[str, Any] = {}
    if accepts_kwargs or "raise_on_error" in params:
        call_kwargs["raise_on_error"] = True
    if is_bedrock:
        if accepts_kwargs or "bedrock_manual_url_override" in params:
            call_kwargs["bedrock_manual_url_override"] = bedrock_manual_url
        if accepts_kwargs or "bedrock_channel" in params:
            call_kwargs["bedrock_channel"] = bedrock_channel
        if accepts_kwargs or "preserve_existing_configs" in params:
            call_kwargs["preserve_existing_configs"] = True
        if accepts_kwargs or "persist_resolved_version" in params:
            call_kwargs["persist_resolved_version"] = False
    return await _download_jar_for_server(server, **call_kwargs)


async def upgrade_server_version(
    server,
    target_version: str,
    target_type: Optional[str] = None,
    target_build: Optional[str] = None,
    loader_version: Optional[str] = None,
    installer_version: Optional[str] = None,
    forge_version: Optional[str] = None,
    neoforge_version: Optional[str] = None,
    download_now: bool = True,
    bedrock_manual_url: Optional[str] = None,
    bedrock_channel: Optional[str] = None,
) -> Dict[str, Any]:
    """
    EN: Download new server core executable, backing up existing binary and updating DB.
    JA: 既存バイナリを退避バックアップの上で新バージョンを取得し、DBレコードを更新する。
    """
    from services.minecraft import MinecraftManager
    from services.server_download_jobs import is_server_download_running

    status = getattr(server, "status", "stopped")
    proc = MinecraftManager.get(str(getattr(server, "id", "")))
    if status == "running" or (proc is not None and getattr(proc, "status", "") in ("running", "starting", "stopping")):
        raise ValueError("Cannot upgrade server while running. Stop the server first.")
    if is_server_download_running(str(getattr(server, "id", ""))):
        raise ValueError("i18n:server_upgrade.error_download_in_progress")

    current_type = (getattr(server, "server_type", "vanilla") or "vanilla").lower()
    new_type = (target_type or current_type).lower()

    if not check_upgrade_compatibility(current_type, new_type):
        raise ValueError(f"Cross-architecture core upgrade from '{current_type}' to '{new_type}' is not supported")

    server_dir = getattr(server, "directory", "") or ""
    is_bedrock = new_type == "bedrock"
    target_version = (target_version or "").strip()
    clean_manual_url = (bedrock_manual_url or "").strip()
    eff_bedrock_channel = "preview" if (bedrock_channel or "").strip().lower() == "preview" else "stable"

    if is_bedrock and download_now and target_version:
        normalized_target = normalize_bedrock_version(target_version)
        if target_version.lower() not in {"latest", "stable", "preview"} and not normalized_target:
            logger.warning(
                "Ignoring non-4-segment Bedrock upgrade target %r; resolving latest %s release",
                target_version,
                eff_bedrock_channel,
            )
        target_version = normalized_target

    if is_bedrock and clean_manual_url:
        if any(ch.isspace() for ch in clean_manual_url):
            raise ValueError("i18n:api.servers.invalid_download_url")
        try:
            clean_manual_url = _validate_safe_download_url(clean_manual_url)
        except InvalidDownloadRequestError as exc:
            raise ValueError("i18n:api.servers.invalid_download_url") from exc

    current_jar = getattr(server, "jar_file", "") or ("" if is_bedrock else "server.jar")
    current_jar_path = os.path.join(server_dir, current_jar) if current_jar else ""
    prev_launch_file = getattr(server, "launch_file", None)

    # EN: Create backup of current binary before overwriting (executable backup for Bedrock, JAR backup otherwise).
    # JA: 上書き前に現行バイナリの安全バックアップを作成する（Bedrock は実行バイナリ、他種別は JAR を退避）。
    backup_path = ""
    backup_src_path = ""
    config_snapshots: Dict[str, bytes] = {}
    if is_bedrock:
        if download_now and server_dir:
            default_bin = "bedrock_server.exe" if platform.system().lower() == "windows" else "bedrock_server"
            candidate_name = prev_launch_file if prev_launch_file and os.path.basename(prev_launch_file) == prev_launch_file else default_bin
            candidate_path = os.path.join(server_dir, candidate_name)
            if os.path.isfile(candidate_path):
                backup_src_path = candidate_path
                backup_path = f"{candidate_path}.bak"
                try:
                    shutil.copy2(backup_src_path, backup_path)
                    logger.info("Backed up Bedrock executable to %s", backup_path)
                except OSError as exc:
                    logger.warning("Failed to create Bedrock executable backup: %s", str(exc))
                    backup_path = ""
            for cfg_name in _BEDROCK_CONFIG_FILES:
                cfg_path = os.path.join(server_dir, cfg_name)
                if os.path.isfile(cfg_path):
                    try:
                        with open(cfg_path, "rb") as cf:
                            config_snapshots[cfg_name] = cf.read()
                    except OSError as exc:
                        logger.warning("Failed to snapshot %s before upgrade: %s", cfg_name, str(exc))
    elif current_jar_path and os.path.isfile(current_jar_path):
        backup_src_path = current_jar_path
        backup_path = f"{current_jar_path}.bak"
        try:
            shutil.copy2(backup_src_path, backup_path)
            logger.info("Backed up old JAR to %s", backup_path)
        except OSError as exc:
            logger.warning("Failed to create JAR backup: %s", str(exc))
            backup_path = ""

    # EN: Derive appropriate jar filename for new version and core family (empty for Bedrock).
    # JA: 更新先バージョンおよびコアファミリに応じた適切な JAR ファイル名を算出する（Bedrock は空文字を維持）。
    if is_bedrock:
        jar_filename = ""
    elif (
        current_jar
        and current_jar.lower() == "server.jar"
        and not target_build
        and new_type not in {"neoforge", "forge"}
    ):
        jar_filename = "server.jar"
    elif new_type == "neoforge" and neoforge_version:
        jar_filename = f"neoforge-{neoforge_version}-installer.jar"
    elif new_type == "forge" and forge_version:
        jar_filename = f"forge-{target_version}-{forge_version}-installer.jar"
    elif new_type == "geyser_standalone" and target_build:
        jar_filename = f"Geyser-Standalone-{target_version}-{target_build}.jar"
    elif target_build and new_type in {"paper", "purpur", "folia", "velocity", "youer"}:
        jar_filename = f"{new_type}-{target_version}-{target_build}.jar"
    else:
        jar_filename = f"{new_type}-{target_version}.jar"

    target_file_path = os.path.join(server_dir, jar_filename) if jar_filename else ""

    prev_version = getattr(server, "mc_version", "") or ""
    prev_type = getattr(server, "server_type", "vanilla")
    prev_jar_file = getattr(server, "jar_file", "")
    prev_jvm_args = getattr(server, "jvm_args", "") if hasattr(server, "jvm_args") else ""
    prev_fabric_loader = getattr(server, "fabric_loader_version", None) if hasattr(server, "fabric_loader_version") else None
    prev_fabric_installer = (
        getattr(server, "fabric_installer_version", None) if hasattr(server, "fabric_installer_version") else None
    )

    server.mc_version = target_version
    server.server_type = new_type
    server.jar_file = jar_filename
    if not is_bedrock:
        server.launch_file = jar_filename
    elif hasattr(server, "jvm_args"):
        server.jvm_args = _rebuild_bedrock_jvm_args(
            prev_jvm_args or "",
            manual_url=clean_manual_url,
            channel=eff_bedrock_channel,
        )

    # EN: Update specialized mod loader metadata columns if applicable.
    # JA: 対応するモッドローダーメタデータカラムが存在する場合は値を更新。
    if loader_version and hasattr(server, "fabric_loader_version"):
        server.fabric_loader_version = loader_version
    if installer_version and hasattr(server, "fabric_installer_version"):
        server.fabric_installer_version = installer_version

    if download_now:
        try:
            ok = await _invoke_download_for_upgrade(
                server,
                is_bedrock=is_bedrock,
                bedrock_manual_url=clean_manual_url,
                bedrock_channel=eff_bedrock_channel,
            )
            if not ok:
                raise RuntimeError(f"Download failed for target version {target_version or 'latest'}")
        except Exception as exc:
            # EN: Roll back mutated server metadata and restore original server binary and configs from backup.
            # JA: ダウンロード失敗時はサーバーメタデータ変更を巻き戻し、元のバイナリおよび設定ファイルを復元する。
            server.mc_version = prev_version
            server.server_type = prev_type
            server.jar_file = prev_jar_file
            if not is_bedrock and prev_launch_file is not None:
                server.launch_file = prev_launch_file
            if is_bedrock and hasattr(server, "jvm_args"):
                server.jvm_args = prev_jvm_args
            if hasattr(server, "fabric_loader_version"):
                server.fabric_loader_version = prev_fabric_loader
            if hasattr(server, "fabric_installer_version"):
                server.fabric_installer_version = prev_fabric_installer

            if backup_path and backup_src_path and os.path.isfile(backup_path):
                try:
                    shutil.copy2(backup_path, backup_src_path)
                except OSError as restore_exc:
                    logger.warning("Failed to restore backup binary to %s: %s", backup_src_path, str(restore_exc))
            for cfg_name, cfg_bytes in config_snapshots.items():
                try:
                    with open(os.path.join(server_dir, cfg_name), "wb") as cf:
                        cf.write(cfg_bytes)
                except OSError as cfg_exc:
                    logger.warning("Failed to restore %s on rollback: %s", cfg_name, str(cfg_exc))
            if (
                target_file_path
                and current_jar_path
                and os.path.abspath(target_file_path) != os.path.abspath(current_jar_path)
                and os.path.isfile(target_file_path)
            ):
                try:
                    os.remove(target_file_path)
                except OSError:
                    pass
            try:
                from services.automation_engine.state_tracker import AutomationStateTracker

                AutomationStateTracker.instance().record_event(server.id, "update.apply_failed")
            except Exception:  # noqa: BLE001
                pass
            raise RuntimeError(_format_upgrade_error(target_version, exc)) from exc

    resolved_version = target_version
    if is_bedrock and download_now:
        _resolved_bv = str(getattr(server, "_resolved_bedrock_version", "") or "").strip()
        if _resolved_bv and BEDROCK_VERSION_RE.fullmatch(_resolved_bv):
            resolved_version = _resolved_bv
        else:
            resolved_version = target_version or normalize_bedrock_version(prev_version) or prev_version

    # EN: Update database model fields while keeping jar_file empty and preserving launch_file on Bedrock.
    # JA: サーバーレコードのバージョンおよび種別を更新する（Bedrock では jar_file を空に保ち launch_file を維持する）。
    server.mc_version = resolved_version
    server.server_type = new_type
    server.jar_file = jar_filename
    if not is_bedrock:
        server.launch_file = jar_filename

    try:
        from services.automation_engine.state_tracker import AutomationStateTracker

        tr = AutomationStateTracker.instance()
        tr.record_event(server.id, "update.apply_done")
        tr.record_event(server.id, "update.version_changed")
    except Exception:  # noqa: BLE001
        pass

    logger.info(
        "Successfully upgraded server %s to type=%s version=%s",
        server.id,
        new_type,
        resolved_version,
    )
    return {
        "server_id": server.id,
        "old_version": prev_version,
        "new_version": resolved_version,
        "server_type": new_type,
        "jar_file": jar_filename,
        "backup_file": backup_path,
        "status": "success",
    }
