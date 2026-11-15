"""
EN: In-place server version and server core upgrade service supporting family-aware compatibility.
JA: サーバー種別ファミリの互換性を考慮した既存データ保持インプレース・バージョン/コア更新サービス。
"""

from __future__ import annotations

import os
import shutil
from typing import Any, Dict, Optional, Set

from core.logging import get_logger

from services.server_download import _download_jar_for_server

logger = get_logger(__name__)

# EN: Server core families defining allowable in-place cross-core transitions.
# JA: 相互切り替えが安全に許可されるサーバーコアファミリ定義。
PLUGIN_CORES: Set[str] = {"paper", "purpur", "folia"}
MOD_CORES: Set[str] = {"fabric", "forge", "neoforge"}
PROXY_CORES: Set[str] = {"velocity", "bungeecord", "waterdogpe", "viaproxy"}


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
) -> Dict[str, Any]:
    """
    EN: Download new server core executable, backing up existing binary and updating DB.
    JA: 既存バイナリを退避バックアップの上で新バージョンを取得し、DBレコードを更新する。
    """
    status = getattr(server, "status", "stopped")
    if status == "running":
        raise ValueError("Cannot upgrade server while running. Stop the server first.")

    current_type = (getattr(server, "server_type", "vanilla") or "vanilla").lower()
    new_type = (target_type or current_type).lower()

    if not check_upgrade_compatibility(current_type, new_type):
        raise ValueError(f"Cross-architecture core upgrade from '{current_type}' to '{new_type}' is not supported")

    server_dir = getattr(server, "directory", "") or ""
    current_jar = getattr(server, "jar_file", "server.jar") or "server.jar"
    current_jar_path = os.path.join(server_dir, current_jar)

    # EN: Create backup of current JAR or binary before overwriting.
    # JA: 上書き前に現行の JAR またはバイナリの安全バックアップを作成。
    backup_jar_path = f"{current_jar_path}.bak"
    if os.path.isfile(current_jar_path):
        try:
            shutil.copy2(current_jar_path, backup_jar_path)
            logger.info("Backed up old JAR to %s", backup_jar_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to create JAR backup: %s", exc)

    # EN: Derive appropriate jar filename for new version and core family.
    # JA: 更新先バージョンおよびコアファミリに応じた適切な JAR ファイル名を算出。
    if (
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
    elif target_build and new_type in {"paper", "purpur", "folia", "velocity", "youer", "waterdogpe"}:
        jar_filename = f"{new_type}-{target_version}-{target_build}.jar"
    else:
        jar_filename = f"{new_type}-{target_version}.jar"

    target_file_path = os.path.join(server_dir, jar_filename)

    prev_version = getattr(server, "mc_version", "") or ""
    server.mc_version = target_version
    server.server_type = new_type
    server.jar_file = jar_filename
    server.launch_file = jar_filename

    # EN: Update specialized mod loader metadata columns if applicable.
    # JA: 対応するモッドローダーメタデータカラムが存在する場合は値を更新。
    if loader_version and hasattr(server, "fabric_loader_version"):
        server.fabric_loader_version = loader_version
    if installer_version and hasattr(server, "fabric_installer_version"):
        server.fabric_installer_version = installer_version

    if download_now:
        try:
            await _download_jar_for_server(server)
        except Exception as exc:
            # EN: Restore backup JAR if download failed.
            # JA: ダウンロード失敗時はバックアップから元の JAR を復元。
            if os.path.isfile(backup_jar_path) and not os.path.isfile(target_file_path):
                shutil.copy2(backup_jar_path, target_file_path)
            try:
                from services.scheduler_engine.state_tracker import SchedulerStateTracker

                SchedulerStateTracker.instance().record_event(server.id, "update.apply_failed")
            except Exception:  # noqa: BLE001
                pass
            raise RuntimeError(f"Failed to install target version {target_version}: {exc}") from exc

    # EN: Update database model fields.
    # JA: サーバーレコードのバージョンおよび種別を更新。
    server.mc_version = target_version
    server.server_type = new_type
    server.jar_file = jar_filename
    server.launch_file = jar_filename

    try:
        from services.scheduler_engine.state_tracker import SchedulerStateTracker

        tr = SchedulerStateTracker.instance()
        tr.record_event(server.id, "update.apply_done")
        tr.record_event(server.id, "update.version_changed")
    except Exception:  # noqa: BLE001
        pass

    logger.info(
        "Successfully upgraded server %s to type=%s version=%s",
        server.id,
        new_type,
        target_version,
    )
    return {
        "server_id": server.id,
        "old_version": prev_version,
        "new_version": target_version,
        "server_type": new_type,
        "jar_file": jar_filename,
        "backup_file": backup_jar_path,
        "status": "success",
    }
