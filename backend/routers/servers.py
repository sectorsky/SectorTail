"""
Servers router — 全面修正版
修正項目:
  1. Forge: 公式サイトから最新/推奨バージョンを動的取得し、インストーラーで確実にセットアップ
  2. Bedrock: 正式バイナリURLから最新バージョンを特定し ZIPを展開、バージョン番号を保存
  3. Fabric: meta API からインストーラーを取得し実行
  4. ポート分離: Bedrock は 19132 起点、Java は 25565 起点
  5. server.properties 同期: ポート変更時・起動前に自動書き換え
  6. インポート機能: ディレクトリ指定 / ZIP アップロードでの登録
  7. Forge 26.1+ Java 25 要件対応
  8. [Fix④] 幽霊プロセス対策: get_server, list_servers 時にプロセスの生存確認を呼び出し、死んでいればステータスをリセットする。
  9. [改修①] ポート番号の server.properties 反映/同期の強化:
     - 同期ロジックを services/server_properties.py に集約 (本ファイル内の重複実装は薄いラッパー化)。
     - サーバー作成直後に server.properties を「生成」し、作成時に指定したポートを即時反映
       (従来は初回起動までファイルが無く、デフォルト 25565 で生成されて管理画面とズレていた)。
     - Bedrock 版は server-port (IPv4) / server-portv6 (IPv6, +1) の双方を同期。
     - get_server / list_servers で server.properties → DB の逆方向同期を行い、
       ファイルエディタ等で手動変更されたポートも管理画面へ反映する。
     - 本 router が返すユーザー向けメッセージを i18n キー (`i18n:<key>?param=...`) 化し、
       フロントエンド側で ja_JP / en_US に翻訳表示できるようにした。
"""

import asyncio
import glob
import os
import platform
import re
import shutil
import stat

# [今回追加] サーバー最終起動日時 (last_started_at) の記録用。
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any, Dict, List, Optional

import httpx
import psutil
from core.config import settings

# [TSK-06] RCON パスワードの暗号化 (平文 DB 保存禁止)
from core.crypto import encrypt_str
from core.dependencies import CurrentUser, DbSession, ReauthDep

# [今回改修 TSK-BUG-C] i18n パラメタの URL エスケープユーティリティ。
from core.i18n_helper import _i18n_param
from core.logging import get_logger

# [今回追加] require_permission (作成系) / require_server_permission
# (サーバー単位の権限 + スコープ検査) に移行。require_admin への直接依存は廃止。
from core.security import (
    require_permission,
    require_server_permission,
)
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile

# [改修①-アイコン] server-icon.png をブラウザ (<img>) へ直接配信するための
# FileResponse インポート。画像バイナリを認証付きで返すのに使用する。
from fastapi.responses import FileResponse
from models import AuditLog, MinecraftServer, User
from schemas import (
    DownloadPreviewOut,
    DownloadPreviewRequest,
    LaunchPreviewOut,
    LaunchPreviewRequest,
    ServerCreate,
    ServerOut,
    ServerTypeMetadataOut,
    ServerTypesCatalogOut,
    ServerUpdate,
)

# [第4回追加: 監査 Phase2 / 改修6] ライフサイクルイベントの記録 (イベント相関)。
# エンジンのステータスウォッチャーと 5 秒デデュープ窓で二重記録を防ぐ。
from services import alert_events as alertevt

# [インポート刷新 Part 06] 旧インポート非同期ワーカー (services/server_import_service) は
# 新基盤 (/api/v1/import/*) へ移行済みのため import を削除した (REQ-028)。
# [今回追加] サーバースコープ評価 (list_servers のフィルタ) に使用。
from services import permission_service as perms

# [今回追加] 高危険操作の管理者通知 (サーバー削除 / 強制停止)。
from services import security_notification_service as secnotify

# [今回追加] サーバーライフサイクル通知 (通知センター表示)。
# セキュリティ系通知は監査ログのみに移行したが、サーバー関連通知は
# 従来通り通知センターへ表示する (起動 / 停止 / 再起動 / 強制停止 / 削除 / 新規構築)。
from services import server_notification_service as srvnotify
from services.java_manager import (
    ensure_java,
    get_required_java,
    resolve_java_for_server,
    resolve_java_path_for_version,
)

# [改修①-2] 起動コマンド生成 (実起動 / プレビュー共通の単一ソース) と
# 起動ファイル実在判定の共通ヘルパー。
from services.launch_command import (
    _bedrock_default_exe,
    build_launch_preview,
)
from services.launch_command import (
    launch_file_exists as _launch_file_exists,
)
from services.minecraft import (
    BedrockProcess,
    FabricProcess,
    ForgeProcess,
    MinecraftManager,
    MinecraftProcess,
    NeoForgeProcess,
)
from services.neoforge_version import (
    derive_mc_version as _neoforge_derive_mc_version,
)
from services.neoforge_version import (
    mc_version_sort_key as _neoforge_mc_sort_key,
)
from services.server_download import (
    ALLOWED_SERVER_TYPES,
    SERVER_CATEGORIES,
    SERVER_CATEGORY_MAP,
    SERVER_TYPE_LABELS,
    SERVER_TYPES_BY_CATEGORY,
    InvalidDownloadRequestError,
    VersionNotFoundError,
    _download_jar_for_server,
    _fetch_bedrock_latest_version,
    default_jar_filename_for_type,
    extract_filename_from_resolved_url,
    fetch_bungeecord_versions,
    fetch_folia_builds,
    fetch_folia_versions,
    fetch_paper_builds,
    fetch_paper_versions,
    fetch_purpur_builds,
    fetch_purpur_versions,
    fetch_velocity_builds,
    fetch_velocity_versions,
    fetch_youer_builds,
    fetch_youer_versions,
    get_server_category,
    resolve_download_url,
)
from services.server_properties import (
    # [今回改修] Java=§記法MOTD / Bedrock=server-name の分岐ヘルパー
    encode_java_motd_for_properties,
    normalize_bedrock_server_name,
    read_server_properties_max_players,
    sync_properties_to_db,
)

# [改修①] ポート同期ロジックの集約先。
#   sync_server_properties   : DB -> server.properties (作成/更新の双方に対応)
#   sync_properties_to_db    : server.properties -> DB (手動編集の取り込み)
from services.server_properties import (
    sync_server_properties as _sync_server_properties_impl,
)
from services.task_manager import TaskManager
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()
logger = get_logger(__name__)

# ──────────────────────────────────────────────
# 定数
# ──────────────────────────────────────────────
# ALLOWED_SERVER_TYPES (全 11 種類) とカテゴリ定義は services.server_download を単一ソースとする。

# [改修③] Fabric の loader / installer バージョンはインストール時にのみ使うメタ情報であり、
# JVM 引数 (起動コマンド) に混入させない。 jvm_args に埋め込まれた旧データを除去するために使う。
_FABRIC_META_PREFIXES = ("fabric_loader=", "fabric_installer=")


def _clean_fabric_meta_from_jvm_args(jvm_args: Optional[str]) -> str:
    """jvm_args から fabric_loader= / fabric_installer= トークンを除去した文字列を返す。

    [改修③] 旧バージョンでは Fabric のインストール用メタ情報が jvm_args に埋め込まれて
    いたため、設定画面（JVM引数）にそのまま表示されていた。このヘルパで読み出し/保存時に
    除去し、ユーザー向けにはクリーンな値だけを返す。
    """
    if not jvm_args:
        return ""
    tokens = [t for t in str(jvm_args).split() if not any(t.startswith(p) for p in _FABRIC_META_PREFIXES)]
    return " ".join(tokens)


# ──────────────────────────────────────────────
# ユーティリティ
# ──────────────────────────────────────────────


def _next_java_port(used: list[int]) -> int:
    """Java 版は 25565 起点"""
    port = 25565
    while port in used:
        port += 1
    return port


def _next_bedrock_port(used: list[int]) -> int:
    """Bedrock 版は 19132 起点（Java と分離）"""
    port = 19132
    while port in used:
        port += 1
    return port


async def _log_audit(db, user, action, target, detail="", ip="", server_id=None):
    db.add(
        AuditLog(
            user_id=user.id,
            action=action,
            target=target,
            detail=detail,
            ip_address=ip,
            server_id=server_id,
        )
    )


def _check_jar_ready(server: MinecraftServer) -> bool:
    if not server.directory:
        return False
    if server.server_type == "bedrock":
        # [今回追加] Termux では Bedrock 公式バイナリが動作しないため、
        # jar_ready を False に倒して UI 側で開始不可とする。
        from core.platform_utils import is_termux

        if is_termux():
            return False
        # [改修①-2] 実在判定ロジックを単一ソース (launch_file_exists) に統一。
        # 未指定時は OS 既定の実行ファイル名 (従来挙動) で判定する。
        return _launch_file_exists(
            server.directory,
            "bedrock",
            (getattr(server, "launch_file", "") or "").strip(),
            _bedrock_default_exe(),
        )
    if server.server_type in ("forge", "neoforge"):
        # [改修①-2] Forge / NeoForge は argfile (unix_args.txt / win_args.txt) や
        # run.sh / run.bat 経由で起動するため、起動ファイル (jar) そのものは不要。
        # この 2 タイプでは「argfile または run スクリプトが存在するか」で起動可否を判定し、
        # 起動ファイル名の実在チェックは行わない (argfile 内のライブラリパスが実体)。
        # 旧実装は launch_file (jar) の実在を先に見てしまい、
        # argfile 起動が可能でも「ファイル無し」と誤判定することがあった。
        arg_name = "win_args.txt" if platform.system().lower() == "windows" else "unix_args.txt"
        if server.server_type == "forge":
            sub = ("libraries", "net", "minecraftforge", "forge")
        else:
            sub = ("libraries", "net", "neoforged", "neoforge")
        if glob.glob(os.path.join(server.directory, *sub, "*", arg_name)):
            return True
        run_script = "run.bat" if platform.system().lower() == "windows" else "run.sh"
        return os.path.isfile(os.path.join(server.directory, run_script))

    # [改修①] 起動ファイル名 (launch_file) 優先で実在確認する。
    # [改修①-2] 実在判定ロジックを単一ソース (launch_file_exists) に統一。
    return _launch_file_exists(
        server.directory,
        server.server_type,
        (getattr(server, "launch_file", "") or "").strip(),
        server.jar_file,
    )


def _dir_exists(server: MinecraftServer) -> bool:
    return bool(server.directory) and os.path.isdir(server.directory)


def _get_bedrock_version(server_dir: str) -> Optional[str]:
    vf = os.path.join(server_dir, ".bedrock_version")
    if os.path.isfile(vf):
        try:
            return open(vf).read().strip()
        except Exception:  # noqa: BLE001
            pass
    return None


def _server_to_dict(server: MinecraftServer) -> Dict[str, Any]:
    ghost = not _dir_exists(server)
    bv = None
    if server.server_type == "bedrock" and server.directory:
        bv = _get_bedrock_version(server.directory)
    return {
        "id": server.id,
        "name": server.name,
        "display_name": server.display_name,
        "server_type": server.server_type,
        "category": get_server_category(server.server_type) or "official",
        "mc_version": server.mc_version,
        "java_version": server.java_version,
        "port": server.port,
        # [改修④] サブポート (Bedrock=server-portv6 / Java=query.port)。
        # 未設定 (None) のまま返し、フロントでは空欄=自動 (従来挙動) として扱う。
        "port_secondary": server.port_secondary,
        "max_memory": server.max_memory,
        "min_memory": server.min_memory,
        # [改修③] Fabric メタ情報を除去したクリーンな JVM 引数を返す (設定画面表示用)。
        "jvm_args": _clean_fabric_meta_from_jvm_args(server.jvm_args),
        # [改修③] Fabric の loader / installer バージョンを専用フィールドとして返す。
        "fabric_loader_version": getattr(server, "fabric_loader_version", "") or "",
        "fabric_installer_version": getattr(server, "fabric_installer_version", "") or "",
        "jar_file": server.jar_file,
        # [改修①] 起動ファイル名 (Java=jar名 / Bedrock=実行ファイル名)。
        # 旧データ (NULL/空) は jar_file にフォールバックして返す。
        "launch_file": (getattr(server, "launch_file", "") or "").strip() or server.jar_file,
        "status": "lost" if ghost else server.status,
        "auto_restart": server.auto_restart,
        "eula_accepted": server.eula_accepted,
        "jar_ready": False if ghost else _check_jar_ready(server),
        "ghost": ghost,
        "motd": server.motd,
        "discord_channel_id": server.discord_channel_id,
        "dynmap_url": server.dynmap_url,
        "created_at": server.created_at,
        "bedrock_version": bv,
        # [今回追加] サーバー最終起動日時。未起動の場合は None。
        "last_started_at": server.last_started_at,
        # [TSK-06] RCON 設定。パスワード本体は返さず設定済みフラグのみ返却。
        "rcon_enabled": getattr(server, "rcon_enabled", True),
        "rcon_port": getattr(server, "rcon_port", None),
        "rcon_password_set": bool(getattr(server, "rcon_password", "") or ""),
    }


# [TSK-02] Bedrock 作成・更新・インポート共通の launch_file / jar_file 正規化。
# Bedrock には jar_file 概念が存在しないため空文字とし、起動ファイルは
# OS 既定 (bedrock_server[.exe]) へ正規化する。ユーザーが明示指定した
# カスタム名 (自己差し替えバイナリ名) は尊重する。
def _normalize_bedrock_launch(launch_file: str) -> str:
    lf = (launch_file or "").strip()
    if not lf or lf == "server.jar":
        return _bedrock_default_exe()
    return lf


def _force_remove_readonly(func, path, exc_info):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Force remove failed for {path}: {e}")


def _safe_rmtree(path: str):
    if platform.system().lower() == "windows":
        shutil.rmtree(path, onerror=_force_remove_readonly)
    else:
        shutil.rmtree(path)


# ──────────────────────────────────────────────
# server.properties 同期
# ──────────────────────────────────────────────
# [改修①] 実装は services/server_properties.py に集約した。
# ここには「既存呼び出し (server_dir, port) との互換」を保つ薄いラッパーのみ残す。
# 旧実装との差分:
#   - Bedrock 版も server-portv6 を同期 (旧実装は Java の server-port/query.port のみ)。
#   - server.properties が存在しない場合でも作成できる (create=True 指定時)。
#   - MOTD も併せて同期する。


def _sync_server_properties(
    server_dir: str,
    port: int,
    *,
    server_type: str = "",
    motd: Optional[str] = None,
    port_secondary: Optional[int] = None,
    create: bool = False,
) -> None:
    """(server_dir, port) ベースの旧呼び出しを集約実装へ橋渡しする薄いラッパー。

    引数で渡された値だけで同期したいケース (import 等、MinecraftServer の完全な
    インスタンスが無い経路) のために残している。新規コードは可能な限り
    ``_sync_server_properties_for(server)`` を使うこと。
    ``motd=None`` の場合は MOTD 行を一切触らない (既存値を空で上書きしない)。
    [改修④] ``port_secondary`` を渡すと Bedrock=server-portv6 / Java=query.port に
    その値が使われる。None の場合は従来挙動 (Bedrock=port+1 / Java=port)。
    """

    class _ServerShim:
        """services.server_properties が必要とする属性のみを持つ軽量オブジェクト。"""

        # [今回改修] mc_version を追加 (Java 版 MOTD の 1.19 以下\uXXXX 判定に必要)。
        __slots__ = ("directory", "port", "server_type", "motd", "name", "port_secondary", "mc_version")

        def __init__(
            self, directory: str, port: int, server_type: str, motd: Optional[str], port_secondary: Optional[int]
        ):
            self.directory = directory
            self.port = port
            self.server_type = server_type
            self.motd = motd
            self.port_secondary = port_secondary
            # シム経路では MC バージョン不明 → 空文字 (安全側=エスケープで保存)
            self.mc_version = ""
            self.name = os.path.basename(directory.rstrip(os.sep)) or directory

    _sync_server_properties_impl(
        _ServerShim(server_dir, int(port), server_type, motd, port_secondary),
        create=create,
    )


def _sync_server_properties_for(server: MinecraftServer, *, create: bool = True) -> None:
    """MinecraftServer レコード全体 (port / motd / server_type) を使って同期する。

    [改修①] 既定で create=True とし、server.properties が未生成の状態
    (サーバー作成直後など) でもファイルを作成してポートを反映させる。
    """
    if not server.directory:
        return
    _sync_server_properties_impl(server, create=create)


@router.get("/mc-versions")
async def get_mc_versions(*, current_user: CurrentUser):
    """
    Mojang version_manifest_v2.json から全 MC バージョン一覧を取得する。
    type フィールド（release/snapshot）付きで返し、フロントで表示制御できるようにする。
    """
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            resp = await client.get("https://launchermeta.mojang.com/mc/game/version_manifest_v2.json")
            resp.raise_for_status()
            data = resp.json()
        latest = data.get("latest", {})
        versions = [
            {
                "id": v["id"],
                "type": v.get("type", "release"),
                "url": v.get("url", ""),
            }
            for v in data.get("versions", [])
        ]
        return {
            "latest_release": latest.get("release", ""),
            "latest_snapshot": latest.get("snapshot", ""),
            "versions": versions,  # 全量（バージョン数に上限なし）
        }
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Failed to fetch Mojang versions: {e}")
        # フォールバック: API 呼び出し失敗時も UI を動作させるため最低限を返す
        fallback = [
            "1.21.11",
            "1.21.10",
            "1.21.8",
            "1.21.7",
            "1.21.4",
            "1.21.3",
            "1.21.1",
            "1.21",
            "1.20.6",
            "1.20.4",
            "1.20.2",
            "1.20.1",
            "1.20",
            "1.19.4",
            "1.19.2",
            "1.18.2",
            "1.17.1",
            "1.16.5",
            "1.15.2",
            "1.14.4",
            "1.13.2",
            "1.12.2",
            "1.11.2",
            "1.10.2",
            "1.9.4",
            "1.8.9",
            "1.7.10",
        ]
        return {
            "latest_release": fallback[0],
            "latest_snapshot": "",
            "versions": [{"id": v, "type": "release", "url": ""} for v in fallback],
        }


@router.get("/paper-versions")
async def get_paper_versions(*, current_user: CurrentUser):
    """PaperMC の全バージョン一覧を PaperMC Fill v3 API から取得する。"""
    try:
        versions = await fetch_paper_versions()
        stable = [
            v for v in versions
            if not any(x in v.lower() for x in ["-rc", "-pre", "-snapshot", "-alpha", "-beta"])
        ]
        return {
            "versions": versions,
            "stable_versions": stable if stable else versions,
            "latest": stable[0] if stable else (versions[0] if versions else ""),
        }
    except Exception as e:  # noqa: BLE001
        logger.warning("Paper versions API error: %s", e)
        raise HTTPException(502, detail=f"PaperMC API error: {e}") from None


@router.get("/paper-builds")
async def get_paper_builds(*, mc_version: str, current_user: CurrentUser):
    """指定 MC バージョンの PaperMC ビルド一覧を PaperMC Fill v3 API から取得する。"""
    target_ver = (mc_version or "").strip()
    try:
        return await fetch_paper_builds(target_ver)
    except Exception as e:  # noqa: BLE001
        logger.warning("Paper builds API error for %s: %s", target_ver, e)
        raise HTTPException(502, detail=f"PaperMC API error: {e}") from None


@router.get("/forge-versions")
async def get_forge_versions(
    *, mc_version: str,
    current_user: CurrentUser,
):
    """
    Forge バージョン一覧を maven-metadata.xml から取得する。
    XML 構造: <versions><version>1.21-51.0.33</version>...</versions>
    指定 mc_version に合致するビルドをフィルタし、降順で返す。
    """
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            resp = await client.get("https://maven.minecraftforge.net/net/minecraftforge/forge/maven-metadata.xml")
            resp.raise_for_status()
            xml_text = resp.text

        import xml.etree.ElementTree as ET

        root = ET.fromstring(xml_text)
        # versioning/versions/version
        versioning = root.find("versioning")
        if versioning is None:
            raise ValueError("No <versioning> in maven-metadata.xml")
        versions_el = versioning.find("versions")
        all_versions = [v.text for v in versions_el.findall("version") if v.text]

        # フォーマット: "{mc_version}-{build}" 例: "1.21-51.0.33"
        def _ver_key(full: str) -> tuple:
            parts = full.split("-", 1)
            if len(parts) < 2:
                return (0, 0, 0, 0)
            build = parts[1]
            try:
                return tuple(int(x) for x in build.split("."))
            except Exception:  # noqa: BLE001
                return (0, 0, 0, 0)

        # mc_version に合致するもの抽出（完全一致 + 前方一致）
        matched = [v for v in all_versions if v == f"{mc_version}-" or v.startswith(f"{mc_version}-")]
        matched.sort(key=_ver_key, reverse=True)

        if not matched:
            return {"versions": [], "latest": None, "recommended": None}

        latest = matched[0]

        # build 番号部分のみ返す (例: "1.21-51.0.33" → "51.0.33")
        def _build_only(full: str) -> str:
            parts = full.split("-", 1)
            return parts[1] if len(parts) == 2 else full

        return {
            "versions": [_build_only(v) for v in matched],
            "latest": _build_only(latest),
            "recommended": _build_only(matched[-1]) if len(matched) > 1 else _build_only(latest),
        }
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, detail=f"Forge metadata fetch error: {e}") from None


# ──────────────────────────────────────────────
# NeoForge バージョン一覧取得
# ──────────────────────────────────────────────
# NeoForge は NeoForged Maven 上で配布されている。
# maven-metadata.xml に <version> ノードがフラットに並んでおり、
# 各 version は "<MC_MINOR>.<NF_BUILD>(-prerelease)?" のような形式となる。
# 例:
#   21.1.95         → MC 1.21.1 系
#   21.4.123-beta   → MC 1.21.4 系 (prerelease)
#   20.4.237        → MC 1.20.4 系
#
# UI のドリルダウンは「MC バージョン → NeoForge バージョン」とするため、
# version から MC バージョンを導出した上で MC 単位にグルーピングして返す。
@router.get("/neoforge-versions")
async def get_neoforge_versions(
    *, current_user: CurrentUser,
):
    """
    NeoForge バージョン一覧を NeoForged Maven の maven-metadata.xml から取得する。

    レスポンス例::

        {
          "versions": [
            { "version": "21.1.95",      "mc_version": "1.21.1", "stable": true  },
            { "version": "21.4.123-beta", "mc_version": "1.21.4", "stable": false },
            ...
          ],
          "mc_versions": ["1.21.4", "1.21.1", "1.20.4", ...],   # 降順、ユニーク
          "by_mc_version": {
              "1.21.4": [{"version": "21.4.123-beta", "stable": false}, ...],
              "1.21.1": [{"version": "21.1.95",      "stable": true},  ...],
              ...
          },
          "latest_stable": "21.1.95"
        }
    """
    META_URL = "https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml"
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            resp = await client.get(META_URL)
            resp.raise_for_status()
            xml_text = resp.text
    except httpx.HTTPError as e:
        logger.warning(f"NeoForge metadata HTTP error: {e}")
        raise HTTPException(502, detail=f"NeoForge metadata fetch error: {e}") from None
    except Exception as e:  # noqa: BLE001
        logger.warning(f"NeoForge metadata fetch failed: {e}")
        raise HTTPException(502, detail=f"NeoForge metadata fetch error: {e}") from None

    try:
        import xml.etree.ElementTree as ET

        root = ET.fromstring(xml_text)
        versioning = root.find("versioning")
        if versioning is None:
            raise ValueError("No <versioning> in NeoForge maven-metadata.xml")
        versions_el = versioning.find("versions")
        if versions_el is None:
            raise ValueError("No <versions> in NeoForge maven-metadata.xml")
        raw_versions = [v.text for v in versions_el.findall("version") if v.text]
    except Exception as e:  # noqa: BLE001
        logger.warning(f"NeoForge metadata parse error: {e}")
        raise HTTPException(502, detail=f"NeoForge metadata parse error: {e}") from None

    # NeoForge version → Minecraft version 変換は新旧系列で規則が分かれる。
    # 詳細は services/neoforge_version.py を参照。
    #   旧系列 (NF major < 26): 21.1.95       -> 1.21.1
    #   新系列 (NF major >= 26, calver): 26.1.0.5-beta -> 26.1 / 26.1.2.71 -> 26.1.2
    _derive_mc_version = _neoforge_derive_mc_version

    def _is_stable(v: str) -> bool:
        # ハイフン以降に alpha / beta / rc / pre / snapshot 等が入っていれば prerelease 扱い。
        if "-" not in v:
            return True
        return False

    def _ver_sort_key(v: str) -> tuple:
        # "21.4.123-beta" を (21,4,123, 0) のようにソート、beta は同 build より古い扱い。
        main, _, _suffix = v.partition("-")
        nums = []
        for p in main.split("."):
            try:
                nums.append(int(p))
            except ValueError:
                nums.append(0)
        # prerelease を main より小さく扱う (安定版を上位に)
        return tuple(nums) + (1 if not _suffix else 0,)

    items = []
    for v in raw_versions:
        mc_ver = _derive_mc_version(v)
        if not mc_ver:
            continue
        items.append(
            {
                "version": v,
                "mc_version": mc_ver,
                "stable": _is_stable(v),
            }
        )
    items.sort(key=lambda it: _ver_sort_key(it["version"]), reverse=True)

    # MC ごとにグルーピング
    by_mc: Dict[str, list] = {}
    for it in items:
        by_mc.setdefault(it["mc_version"], []).append(
            {
                "version": it["version"],
                "stable": it["stable"],
            }
        )

    # 旧系列 ("1.21.1") と新系列 ("26.1", "26.1.2") を同じ尺度で並べるソートキー。
    # services/neoforge_version.mc_version_sort_key は "1." prefix を落として
    # 数値タプル化するため、新系列 (>=26) が旧系列より大きくなる = 降順で先頭に来る。
    mc_versions = sorted(by_mc.keys(), key=_neoforge_mc_sort_key, reverse=True)
    latest_stable = next((it["version"] for it in items if it["stable"]), None)

    return {
        "versions": items,
        "mc_versions": mc_versions,
        "by_mc_version": by_mc,
        "latest_stable": latest_stable,
    }


@router.get("/fabric-versions")
async def get_fabric_versions(
    *, mc_version: str,
    current_user: CurrentUser,
):
    """
    Fabric loader / installer バージョン一覧を meta.fabricmc.net から取得する。
    stable フラグでフィルタリング可能。
    """
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            loaders_resp = await client.get(
                f"https://meta.fabricmc.net/v2/versions/loader/{mc_version}",
            )
            loaders_resp.raise_for_status()
            raw_loaders = loaders_resp.json()

            installer_resp = await client.get(
                "https://meta.fabricmc.net/v2/versions/installer",
            )
            installer_resp.raise_for_status()
            raw_installers = installer_resp.json()

        loaders = [
            {
                "version": entry["loader"]["version"],
                "stable": entry["loader"].get("stable", True),
            }
            for entry in raw_loaders
            if "loader" in entry
        ]
        installers = [
            {
                "version": i["version"],
                "stable": i.get("stable", True),
            }
            for i in raw_installers
        ]
        return {"loaders": loaders, "installers": installers}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, detail=f"Fabric API error: {e}") from None


# ──────────────────────────────────────────────
# サーバー種別カタログ / 新規サーバーアプリ バージョン一覧 / 統一ダウンロード URL プレビュー
# ──────────────────────────────────────────────
@router.get("/server-types", response_model=ServerTypesCatalogOut)
async def get_server_types_catalog(*, current_user: CurrentUser):
    """許可される全 11 種類の server_type と 5 つのカテゴリ定義を返却する。"""
    types_list = [
        ServerTypeMetadataOut(
            server_type=stype,
            category=cat,
            label=SERVER_TYPE_LABELS.get(stype, stype),
        )
        for cat in SERVER_CATEGORIES
        for stype in SERVER_TYPES_BY_CATEGORY.get(cat, ())
    ]
    return ServerTypesCatalogOut(
        categories=list(SERVER_CATEGORIES),
        by_category={cat: list(SERVER_TYPES_BY_CATEGORY.get(cat, ())) for cat in SERVER_CATEGORIES},
        category_map=dict(SERVER_CATEGORY_MAP),
        types=types_list,
    )


@router.get("/purpur-versions")
async def get_purpur_versions(*, current_user: CurrentUser):
    """Purpur の対応 Minecraft バージョン一覧を新しい順で取得する。"""
    try:
        versions = await fetch_purpur_versions()
        return {
            "versions": versions,
            "latest": versions[0] if versions else "",
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Purpur versions API error: %s", exc)
        raise HTTPException(502, detail=f"Purpur API error: {exc}") from None


@router.get("/purpur-builds")
async def get_purpur_builds(
    *,
    mc_version: Optional[str] = None,
    version: Optional[str] = None,
    current_user: CurrentUser,
):
    """指定 Minecraft バージョンの Purpur ビルド一覧と最新ビルド番号を取得する。"""
    target_ver = (version or mc_version or "").strip()
    try:
        return await fetch_purpur_builds(target_ver)
    except InvalidDownloadRequestError as exc:
        raise HTTPException(400, detail=str(exc)) from None
    except VersionNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Purpur builds API error for %s: %s", target_ver, exc)
        raise HTTPException(502, detail=f"Purpur API error: {exc}") from None


@router.get("/folia-versions")
async def get_folia_versions(*, current_user: CurrentUser):
    """Folia の対応 Minecraft バージョン一覧を新しい順で取得する。"""
    try:
        versions = await fetch_folia_versions()
        stable = [
            v for v in versions
            if not any(x in v.lower() for x in ["-rc", "-pre", "-snapshot", "-alpha", "-beta"])
        ]
        return {
            "versions": versions,
            "stable_versions": stable if stable else versions,
            "latest": stable[0] if stable else (versions[0] if versions else ""),
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Folia versions API error: %s", exc)
        raise HTTPException(502, detail=f"Folia API error: {exc}") from None


@router.get("/folia-builds")
async def get_folia_builds(
    *,
    mc_version: Optional[str] = None,
    version: Optional[str] = None,
    current_user: CurrentUser,
):
    """指定 Minecraft バージョンの Folia ビルド一覧を取得する。"""
    target_ver = (version or mc_version or "").strip()
    if not target_ver:
        return {"builds": [], "latest": None}
    try:
        return await fetch_folia_builds(target_ver)
    except InvalidDownloadRequestError as exc:
        raise HTTPException(400, detail=str(exc)) from None
    except VersionNotFoundError:
        return {"builds": [], "latest": None}
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Folia builds API error for %s: %s", target_ver, exc)
        raise HTTPException(502, detail=f"Folia API error: {exc}") from None


@router.get("/velocity-versions")
async def get_velocity_versions(*, current_user: CurrentUser):
    """Velocity 自身のバージョン一覧を新しい順で取得する。"""
    try:
        versions = await fetch_velocity_versions()
        stable = [
            v for v in versions
            if not any(x in v.lower() for x in ["-rc", "-pre", "-snapshot", "-alpha", "-beta"])
        ]
        return {
            "versions": versions,
            "stable_versions": stable if stable else versions,
            "latest": stable[0] if stable else (versions[0] if versions else ""),
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Velocity versions API error: %s", exc)
        raise HTTPException(502, detail=f"Velocity API error: {exc}") from None


@router.get("/velocity-builds")
async def get_velocity_builds(
    *,
    version: Optional[str] = None,
    mc_version: Optional[str] = None,
    current_user: CurrentUser,
):
    """指定 Velocity バージョンのビルド一覧を取得する。"""
    target_ver = (version or mc_version or "").strip()
    if not target_ver:
        return {"builds": [], "latest": None}
    try:
        return await fetch_velocity_builds(target_ver)
    except InvalidDownloadRequestError as exc:
        raise HTTPException(400, detail=str(exc)) from None
    except VersionNotFoundError:
        return {"builds": [], "latest": None}
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Velocity builds API error for %s: %s", target_ver, exc)
        raise HTTPException(502, detail=f"Velocity API error: {exc}") from None


@router.get("/bungeecord-versions")
async def get_bungeecord_versions(*, current_user: CurrentUser):
    """SpigotMC 公式 Jenkins API から BungeeCord の成功ビルド番号一覧を取得する。"""
    versions = await fetch_bungeecord_versions()
    latest_numeric = versions[1] if len(versions) > 1 else (versions[0] if versions else "latest")
    return {
        "versions": versions,
        "latest": latest_numeric,
    }


@router.get("/youer-versions")
async def get_youer_versions(*, current_user: CurrentUser):
    """MohistMC 公式 API から Youer のバージョン一覧を新しい順で取得する。"""
    try:
        versions = await fetch_youer_versions()
        return {
            "versions": versions,
            "latest": versions[0] if versions else "",
        }
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Youer versions API error: %s", exc)
        raise HTTPException(502, detail=f"Youer API error: {exc}") from None


@router.get("/youer-builds")
async def get_youer_builds(
    *,
    mc_version: Optional[str] = None,
    version: Optional[str] = None,
    current_user: CurrentUser,
):
    """指定 Minecraft バージョンの Youer ビルド一覧を取得する。"""
    target_ver = (version or mc_version or "").strip()
    if not target_ver:
        return {"builds": [], "latest": None}
    try:
        builds = await fetch_youer_builds(target_ver)
        return {"builds": builds, "latest": builds[0] if builds else None}
    except InvalidDownloadRequestError as exc:
        raise HTTPException(400, detail=str(exc)) from None
    except VersionNotFoundError:
        return {"builds": [], "latest": None}
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Youer builds API error for %s: %s", target_ver, exc)
        raise HTTPException(502, detail=f"Youer API error: {exc}") from None


@router.get("/bedrock-version")
async def get_bedrock_latest_version(*, current_user: CurrentUser):
    """Bedrock 公式配布の最新安定バージョンとダウンロード URL を取得する。"""
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            latest_ver = await _fetch_bedrock_latest_version(client)
            if not latest_ver:
                raise HTTPException(502, detail="Failed to resolve latest Bedrock version")
            dl_url = await resolve_download_url("bedrock", latest_ver, client=client)
        return {"version": latest_ver, "download_url": dl_url}
    except HTTPException:
        raise
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Bedrock version lookup failed: %s", exc)
        raise HTTPException(502, detail=f"Bedrock version lookup failed: {exc}") from None


async def _handle_download_preview(
    *,
    server_type: str,
    version: Optional[str] = None,
    mc_version: Optional[str] = None,
    build: Optional[str] = None,
    paper_build: Optional[int] = None,
    forge_version: Optional[str] = None,
    neoforge_version: Optional[str] = None,
    loader_version: Optional[str] = None,
    installer_version: Optional[str] = None,
    fabric_loader_version: Optional[str] = None,
    fabric_installer_version: Optional[str] = None,
    bedrock_manual_url: Optional[str] = None,
) -> DownloadPreviewOut:
    """全 11 種類の server_type 共通で最終ダウンロード URL を解決して返す内部ヘルパー。"""
    stype = (server_type or "").strip().lower()
    eff_version = (version or mc_version or "").strip()
    eff_build: Optional[str] = None
    if build is not None and str(build).strip() != "":
        eff_build = str(build).strip()
    elif paper_build is not None:
        eff_build = str(paper_build)
    eff_loader = (loader_version or fabric_loader_version or "").strip() or None
    eff_installer = (installer_version or fabric_installer_version or "").strip() or None

    try:
        dl_url = await resolve_download_url(
            stype,
            eff_version,
            build=eff_build,
            forge_version=forge_version,
            neoforge_version=neoforge_version,
            loader_version=eff_loader,
            installer_version=eff_installer,
            bedrock_manual_url=bedrock_manual_url,
        )
    except InvalidDownloadRequestError as exc:
        raise HTTPException(400, detail=str(exc)) from None
    except VersionNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except (httpx.HTTPError, OSError, RuntimeError, ValueError) as exc:
        logger.warning("Download preview resolution failed for %s (%s): %s", stype, eff_version, exc)
        raise HTTPException(502, detail=f"Download URL resolution failed: {exc}") from None

    category = get_server_category(stype) or "official"
    resolved_ver = eff_version or ("latest" if stype in ("bungeecord", "bedrock", "velocity", "vanilla") else "")
    filename = extract_filename_from_resolved_url(stype, dl_url, resolved_ver)
    return DownloadPreviewOut(
        server_type=stype,
        category=category,
        version=resolved_ver,
        download_url=dl_url,
        filename=filename,
    )


@router.get("/download-preview", response_model=DownloadPreviewOut)
async def get_download_preview(
    *,
    server_type: str,
    version: Optional[str] = None,
    mc_version: Optional[str] = None,
    build: Optional[str] = None,
    paper_build: Optional[int] = None,
    forge_version: Optional[str] = None,
    neoforge_version: Optional[str] = None,
    loader_version: Optional[str] = None,
    installer_version: Optional[str] = None,
    fabric_loader_version: Optional[str] = None,
    fabric_installer_version: Optional[str] = None,
    bedrock_manual_url: Optional[str] = None,
    current_user: CurrentUser,
):
    """全サーバーアプリケーション対応のダウンロード URL プレビュー解決 API (GET)。"""
    return await _handle_download_preview(
        server_type=server_type,
        version=version,
        mc_version=mc_version,
        build=build,
        paper_build=paper_build,
        forge_version=forge_version,
        neoforge_version=neoforge_version,
        loader_version=loader_version,
        installer_version=installer_version,
        fabric_loader_version=fabric_loader_version,
        fabric_installer_version=fabric_installer_version,
        bedrock_manual_url=bedrock_manual_url,
    )


@router.post("/download-preview", response_model=DownloadPreviewOut)
async def post_download_preview(
    *,
    payload: DownloadPreviewRequest,
    current_user: CurrentUser,
):
    """全サーバーアプリケーション対応のダウンロード URL プレビュー解決 API (POST)。"""
    return await _handle_download_preview(
        server_type=payload.server_type,
        version=payload.version,
        mc_version=payload.mc_version,
        build=payload.build,
        paper_build=payload.paper_build,
        forge_version=payload.forge_version,
        neoforge_version=payload.neoforge_version,
        loader_version=payload.loader_version,
        installer_version=payload.installer_version,
        fabric_loader_version=payload.fabric_loader_version,
        fabric_installer_version=payload.fabric_installer_version,
        bedrock_manual_url=payload.bedrock_manual_url,
    )


@router.get("/system/info")
async def system_info(
    # [今回改修] ダッシュボード表示権限 (menu.dashboard.read)。admin は短絡通過。
    current_user: Annotated[User, Depends(require_permission("menu.dashboard.read"))],
):
    # [今回修正] Termux (Android) 対応:
    #   デバイスルート "/" は権限エラーになり得るため、Termux では $PREFIX 等を使う。
    #   Windows / Ubuntu では従来通り "/" が返るため挙動は変わらない。
    import platform

    from core.platform_utils import (
        cpu_percent_safe,
        is_termux,
        psutil_disk_root,
        termux_disk_usage,
        termux_memory_info,
    )

    # [不具合1 修正] Termux では psutil が /proc/stat / /proc/meminfo を
    #   非 root で読めず PermissionError を投げるため、psutil を呼ばずに
    #   自プロセスの /proc/self/stat と os.statvfs() ベースで安全に値を返す。
    #   取れない値は 0.0 を返す (無理に取ろうとしない)。
    #   Windows / Ubuntu の分岐は一切変更していないので既存挙動は完全維持。
    # [不具合② 修正] cpu_percent は interval 明示 + 0–100 クランプ + コア数正規化を
    #   共通ヘルパー ``cpu_percent_safe`` で実施 (旧: コア合算/プロセス値が無加工
    #   で返り 100% 超え表示の原因になっていた)。
    if is_termux():
        mem_t = termux_memory_info()
        disk_t = termux_disk_usage()
        return {
            "os": "termux",
            "is_termux": True,
            "cpu_percent": cpu_percent_safe(interval=0.1),
            "memory_total_mb": mem_t["total_mb"],
            "memory_used_mb": mem_t["used_mb"],
            "memory_percent": mem_t["percent"],
            "disk_total_gb": disk_t["total_gb"],
            "disk_used_gb": disk_t["used_gb"],
            "disk_percent": disk_t["percent"],
        }

    disk = psutil.disk_usage(psutil_disk_root())
    mem = psutil.virtual_memory()
    return {
        "os": platform.system().lower(),
        "is_termux": False,
        "cpu_percent": cpu_percent_safe(interval=0.1),
        "memory_total_mb": mem.total / 1024 / 1024,
        "memory_used_mb": mem.used / 1024 / 1024,
        "memory_percent": mem.percent,
        "disk_total_gb": disk.total / 1024 / 1024 / 1024,
        "disk_used_gb": disk.used / 1024 / 1024 / 1024,
        "disk_percent": disk.percent,
    }


# ──────────────────────────────────────────────
# CRUD
# ──────────────────────────────────────────────


# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.get("", response_model=List[ServerOut])
@router.get("/", response_model=List[ServerOut])
async def list_servers(
    *, db: DbSession,
    current_user: CurrentUser,
):
    # [今回追加] サーバースコープで一覧をフィルタする。
    # スコープ外のサーバーはレスポンス自体に含めない
    # (フロントの非表示制御と二重防御。API 直接実行でも見えない)。
    _allowed = await perms.allowed_server_ids(db, current_user)
    result = await db.execute(select(MinecraftServer))
    servers = [s for s in result.scalars().all() if perms.server_scope_allows(_allowed, s.id)]
    out = []
    props_dirty = False
    for s in servers:
        if not _dir_exists(s):
            proc = MinecraftManager.get(s.id)
            if proc and proc.status == "running":
                await proc.force_kill()
                MinecraftManager.remove(s.id)
            s.status = "lost"
        else:
            # [改修①] server.properties -> DB の逆方向同期。
            # ファイルエディタ等で server-port / motd が手動変更されていた場合に
            # 一覧表示 (サーバー管理画面) へも最新値を反映させる。
            try:
                port_changed, motd_changed = sync_properties_to_db(s)
                props_dirty = props_dirty or port_changed or motd_changed
            except Exception as e:  # noqa: BLE001
                logger.warning(f"properties->db sync failed for {s.id}: {e}")

            proc = MinecraftManager.get(s.id)
            if proc:
                # [Fix④] 幽霊プロセス対策: get_resource_usage() を呼んで生存確認をトリガー
                proc.get_resource_usage()
                s.status = proc.status
        d = _server_to_dict(s)
        out.append(ServerOut(**d))
    if props_dirty:
        try:
            await db.commit()
        except Exception as e:  # noqa: BLE001
            logger.warning(f"properties->db sync commit failed: {e}")
    return out


# [F-101] スラッシュ有り/無しの両方で直接マッチさせ、FastAPI の 307 リダイレクト (redirect_slashes) を根絶する。
@router.post("", response_model=ServerOut)
@router.post("/", response_model=ServerOut)
async def create_server(
    *, payload: ServerCreate,
    request: Request,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("server.create"))],
):
    # バリデーション
    # [改修①/i18n] ユーザー向けエラーは i18n キー形式で返す
    # (フロントの extractErrorMessage が `i18n:<key>?params` を翻訳する)。
    stype = payload.server_type.lower()
    if stype not in ALLOWED_SERVER_TYPES:
        raise HTTPException(400, detail=f"i18n:api.servers.invalid_server_type?type={payload.server_type}")

    # [今回追加] Termux では Bedrock 公式バイナリ (x86_64/glibc) が実行できないため、
    # 作成自体を拒否して利用者に理由を明示する。
    if stype == "bedrock":
        from core.platform_utils import is_termux

        if is_termux():
            raise HTTPException(
                400,
                detail="i18n:api.servers.bedrock_not_supported_termux",
            )

    result = await db.execute(select(MinecraftServer.port))
    used_ports = [row[0] for row in result.all()]

    is_bedrock = stype == "bedrock"
    if payload.port:
        port = payload.port
        # [改修①] ポート番号の範囲バリデーション (1-65535)
        if not (1 <= port <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port}")
        if port in used_ports:
            raise HTTPException(400, detail=f"i18n:api.servers.port_in_use?port={port}")
    else:
        port = _next_bedrock_port(used_ports) if is_bedrock else _next_java_port(used_ports)

    # [改修④] サブポート (Bedrock=server-portv6 / Java=query.port) の検証。
    # 未指定 (None) は許容し、その場合は従来挙動 (Bedrock=port+1 / Java=port) で同期される。
    port_secondary = payload.port_secondary
    if port_secondary is not None and not (1 <= port_secondary <= 65535):
        raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port_secondary}")

    server_dir = os.path.join(os.path.abspath(settings.SERVERS_DIR), payload.name)
    os.makedirs(server_dir, exist_ok=True)

    mc_ver = (payload.mc_version or "").strip()
    if stype == "bungeecord" and not mc_ver:
        mc_ver = (
            str(payload.build).strip()
            if payload.build is not None and str(payload.build).strip()
            else "latest"
        )

    custom_java_ver: str | None = None
    if not is_bedrock:
        jv_candidate = (payload.java_version or "").strip()
        if jv_candidate:
            import re

            if not re.match(r"^[A-Za-z0-9._-]{1,32}$", jv_candidate):
                raise HTTPException(400, detail="i18n:api.servers.invalid_java_version")
            custom_java_ver = jv_candidate

    # Forge の jar_file 名に forge バージョンを埋め込む
    jar_file = payload.jar_file
    if stype == "forge" and hasattr(payload, "forge_version") and payload.forge_version:
        jar_file = f"forge-{mc_ver}-{payload.forge_version}-installer.jar"

    # NeoForge: installer jar 名は "neoforge-<neoforge_version>-installer.jar" とする。
    # これは NeoForged Maven 上のファイル名規則と一致させるため。
    if stype == "neoforge" and getattr(payload, "neoforge_version", None):
        jar_file = f"neoforge-{payload.neoforge_version}-installer.jar"

    # Paper / Purpur / Folia / Velocity / BungeeCord / Youer の既定 JAR ファイル名を解決する。
    if stype == "paper":
        explicit_paper_build = payload.paper_build if payload.paper_build is not None else payload.build
        if (not jar_file or jar_file == "server.jar") and explicit_paper_build is not None and str(explicit_paper_build).strip():
            jar_file = default_jar_filename_for_type("paper", mc_ver, explicit_paper_build)
    elif stype == "purpur":
        explicit_purpur_build = payload.purpur_build or payload.build
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("purpur", mc_ver, explicit_purpur_build)
    elif stype == "folia":
        explicit_folia_build = payload.folia_build if payload.folia_build is not None else payload.build
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("folia", mc_ver, explicit_folia_build)
    elif stype == "velocity":
        explicit_velocity_build = payload.velocity_build if payload.velocity_build is not None else payload.build
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("velocity", mc_ver, explicit_velocity_build)
    elif stype == "bungeecord":
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("bungeecord", mc_ver, payload.build)
    elif stype == "youer":
        explicit_youer_build = payload.youer_build or payload.build
        if not jar_file or jar_file == "server.jar":
            jar_file = default_jar_filename_for_type("youer", mc_ver, explicit_youer_build)

    # [改修③] Fabric の loader/installer バージョンは jvm_args に埋め込まず、
    # 専用カラム (fabric_loader_version / fabric_installer_version) に保存する。
    # 起動時に JVM 引数として渡されないようにする (インストール時のメタ情報のため)。
    # 旧バージョンで jvm_args に埋め込まれていた名残を防ぐため、
    # ここでは jvm_args にメタ情報を入れず、extra_jvm は Bedrock のみで使う。
    extra_jvm = ""
    fabric_loader_ver = ""
    fabric_installer_ver = ""
    if stype == "fabric":
        fabric_loader_ver = getattr(payload, "fabric_loader_version", None) or ""
        fabric_installer_ver = getattr(payload, "fabric_installer_version", None) or ""
        if not jar_file or jar_file == "server.jar":
            jar_file = "fabric-server.jar"
    elif stype == "bedrock":
        # [TSK-02] Bedrock には jar_file 概念が存在しないため空文字に強制する。
        # schemas.ServerCreate.jar_file の既定値 "server.jar" がそのまま DB に
        # 流入すると launch_file_exists が server.jar を探して起動不可となる。
        jar_file = ""
        # 手動 URL が指定されている場合は jvm_args に埋め込む
        manual_url = getattr(payload, "bedrock_manual_url", None) or ""
        if manual_url:
            extra_jvm = f"bedrock_manual_url={manual_url}"

    # [TSK-06/TSK-02] RCON 設定。未指定 (None) の既定は無効 (false) に統一。
    # Bedrock では RCON 非対応のため常に無効として保持される (既定が False のため
    # 明示指定がなければ自動的に無効)。
    rcon_enabled = False if payload.rcon_enabled is None else bool(payload.rcon_enabled)
    rcon_port = payload.rcon_port
    # [TSK-06] RCON ポートの範囲・重複バリデーション (port / port_secondary との重複拒否)
    if rcon_port is not None:
        if not (1 <= rcon_port <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={rcon_port}")
        if rcon_port == port or (port_secondary is not None and rcon_port == port_secondary):
            raise HTTPException(400, detail=f"i18n:api.servers.rcon_port_in_use?port={rcon_port}")

    # [TSK-05] Bedrock では JVM メモリ指定を無視し "" で保存する。
    max_memory_v, min_memory_v = _import_memory_values(stype, payload.max_memory, payload.min_memory)

    server = MinecraftServer(
        name=payload.name,
        display_name=payload.display_name or payload.name,
        server_type=stype,
        mc_version=mc_ver,
        java_version=custom_java_ver,
        port=port,
        port_secondary=port_secondary,
        max_memory=max_memory_v,
        min_memory=min_memory_v,
        # [改修③] jvm_args には Fabric メタ情報を混ぜない。Bedrock の手動 URL のみ併合する。
        jvm_args=" ".join(filter(None, [_clean_fabric_meta_from_jvm_args(payload.jvm_args), extra_jvm])),
        # [改修③] Fabric メタ情報を専用カラムへ保存する。
        fabric_loader_version=fabric_loader_ver,
        fabric_installer_version=fabric_installer_ver,
        jar_file=jar_file,
        # [改修①] 起動ファイル名。未指定 (空) 時は jar_file を初期値とする。
        # [TSK-02] Bedrock は jar_file="" のため、OS 既定の bedrock_server[.exe] へ正規化。
        launch_file=(
            _normalize_bedrock_launch(getattr(payload, "launch_file", ""))
            if stype == "bedrock"
            else (getattr(payload, "launch_file", "") or "").strip() or jar_file
        ),
        # [今回改修] 作成時に渡された motd は UI 内部表現 (Java=§記法+実改行) の
        # 可能性があるため、ここで保存形式へエンコードして DB を統一する。
        # Bedrock の場合は server-name (単一行) として正規化する。
        motd=(
            normalize_bedrock_server_name(payload.motd)
            if stype == "bedrock"
            else encode_java_motd_for_properties(payload.motd, mc_ver)
        ),
        auto_restart=payload.auto_restart,
        directory=server_dir,
        status="stopped",
        # [TSK-06] RCON 設定。パスワードは sync_server_properties 側で
        # 自動生成→暗号化→DB 保存される (ここでは空のまま)。
        rcon_enabled=rcon_enabled,
        rcon_port=rcon_port,
        eula_accepted=(stype in ("velocity", "bungeecord")),
    )
    db.add(server)
    await _log_audit(
        db,
        current_user,
        "server_create",
        payload.name,
        ip=request.client.host if request.client else "",
        server_id=server.id,
    )
    await db.commit()
    await db.refresh(server)

    # [改修①] サーバー作成時点で server.properties を生成し、
    # 作成画面で指定したポート番号 (および MOTD) を即座に反映させる。
    # 従来はファイルが存在しなかったため初回起動時に Minecraft 側のデフォルト
    # (Java=25565 / Bedrock=19132) で生成され、管理画面の表示とズレていた。
    # Velocity / BungeeCord はプロキシサーバーで server.properties を使用しないため create=False とする。
    # [TSK-06] RCON 有効時はパスワードが自動生成され server.rcon_password へ
    # 暗号化保存されるため、同期後に再 commit して永続化する。
    _sync_server_properties_for(server, create=(stype not in ("velocity", "bungeecord")))
    if server.server_type != "bedrock" and getattr(server, "rcon_password", ""):
        try:
            await db.commit()
            await db.refresh(server)
        except Exception as e:  # noqa: BLE001
            logger.warning(f"RCON password persist failed for {server.id}: {e}")

    # タスクを即時登録してフロントエンドが即座にポーリングできるようにする
    # 改修③: detail のハードコード英語 ("Starting...") を i18n キー形式へ変更。
    initial_task = TaskManager.create(
        label=server.display_name or server.name,
        task_type="download",
        server_id=str(server.id),
        detail="i18n:servers.server_setup_preparing",
    )
    background_tasks.add_task(_download_jar_for_server, server, initial_task.id)

    # [今回追加] サーバーの新規構築を通知センターへ通知 (10.3)。
    await srvnotify.notify_server_event(
        srvnotify.EVENT_SERVER_CREATE,
        server_id=str(server.id),
        server_name=server.display_name or server.name,
        actor=current_user.username,
    )

    d = _server_to_dict(server)
    d["task_id"] = initial_task.id  # フロントへタスクIDを返す
    return ServerOut(**d)


@router.get("/{server_id}", response_model=ServerOut)
async def get_server(
    *, server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.read"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    if not _dir_exists(server):
        server.status = "lost"
    else:
        # [改修①] server.properties -> DB の逆方向同期。
        # 管理画面のファイルエディタ等で server-port / motd が手動変更されていた
        # 場合に、その値を管理画面 (本 API のレスポンス) へ反映させる。
        # [TSK-01] 稼働中サーバーに対してはポートの DB 取り込みをスキップする。
        # 稼働中のポート変更は Minecraft が再起動まで反映しないため、ファイル側の
        # 値を DB に取り込むと表示と実態が再乖離する (ZIP 展開による既定値上書き
        # からの逆流汚染もここで防ぐ)。
        _proc_running = False
        _proc = MinecraftManager.get(server_id)
        if _proc and getattr(_proc, "status", "") == "running":
            _proc_running = True
        try:
            if _proc_running:
                # 稼働中は MOTD / RCON のみ取り込み、ポートは DB の値を正とする
                port_changed, motd_changed = sync_properties_to_db(server)
                # sync_properties_to_db 内部で port が更新された場合は元に戻す
                # (呼び出し側でポート取り込みをスキップする設計のため、
                #  稼働中は順方向同期で管理する)
                if port_changed:
                    _sync_server_properties_for(server, create=False)
                    port_changed = False
                if motd_changed:
                    await db.commit()
                    await db.refresh(server)
            else:
                port_changed, motd_changed = sync_properties_to_db(server)
                if port_changed or motd_changed:
                    await db.commit()
                    await db.refresh(server)
        except Exception as e:  # noqa: BLE001
            logger.warning(f"properties->db sync failed for {server_id}: {e}")

        proc = MinecraftManager.get(server_id)
        if proc:
            # [Fix④] 幽霊プロセス対策: get_resource_usage() を呼んで生存確認をトリガー
            proc.get_resource_usage()
            server.status = proc.status
    d = _server_to_dict(server)
    return ServerOut(**d)


# [改修①-アイコン] サーバーアイコン配信エンドポイント。
#
# 目的:
#   各サーバーディレクトリ直下に Minecraft 標準の `server-icon.png` が存在する場合、
#   サーバー一覧画面 (ServerCard) とサーバー詳細画面の両方でその画像をアイコンとして
#   表示するため、ブラウザの <img> から直接参照できる配信用エンドポイントを追加する。
#   存在しない場合は 404 を返し、フロントエンド側 (<ServerIcon> コンポーネント) が
#   onError でエディション別のデフォルト SVG (frontend/public/images/icon-*.svg) へ
#   フォールバックする。
#
# 互換性 (Windows / Ubuntu / Termux):
#   - パス結合は os.path.join のみ使用し、OS ごとの区切り文字差異を吸収する。
#   - ファイル存在確認は os.path.isfile (Termux の storage 権限でも安全に False を返す)。
#   - 画像は読み取りのみで書き込み・外部コマンド実行を伴わないため、全 OS で同一挙動。
#
# セキュリティ:
#   - パスはサーバーレコードの directory と固定ファイル名からのみ生成するため、
#     パストラバーサルの余地はない。
#   - 認証は他のサーバー API と同じく get_current_user (Bearer トークン) を要求する。
#     ブラウザの <img> からは Authorization ヘッダーを付けられないため、フロントエンドは
#     fetch(Authorization 付き) → blob URL 方式で読み込む (lib/serverIcon.ts 参照)。
#
# キャッシュ:
#   - server-icon.png はユーザーがサーバー内ファイルとして差し替え得るため、
#     変更が即座に反映されるよう no-cache を付与する。
@router.get("/{server_id}/icon")
async def get_server_icon(
    *, server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.read"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        # i18n キー形式 (フロントの extractErrorMessage が翻訳) に統一する。
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    icon_path = os.path.join(server.directory, "server-icon.png")
    if not os.path.isfile(icon_path):
        raise HTTPException(404, detail="i18n:api.servers.server_icon_not_found")
    return FileResponse(
        icon_path,
        media_type="image/png",
        headers={"Cache-Control": "no-cache"},
    )


@router.post("/{server_id}/icon")
async def upload_server_icon(
    *, server_id: str,
    file: Annotated[UploadFile, File()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    if file.content_type != "image/png":
        raise HTTPException(400, detail="i18n:api.servers.icon_invalid_type")
    data = await file.read()
    if len(data) > 128 * 1024:
        raise HTTPException(400, detail="i18n:api.servers.icon_too_large")
    try:
        import io

        from PIL import Image

        with Image.open(io.BytesIO(data)) as img:
            if img.format != "PNG" or img.size != (64, 64):
                raise ValueError
    except Exception:  # noqa: BLE001
        raise HTTPException(400, detail="i18n:api.servers.icon_invalid_size") from None
    server = await _get_server(server_id, db)  # noqa: F821
    Path(server.directory).mkdir(parents=True, exist_ok=True)
    (Path(server.directory) / "server-icon.png").write_bytes(data)
    return {"message": "i18n:api.servers.icon_updated"}


@router.delete("/{server_id}/icon")
async def delete_server_icon(
    *, server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    server = await _get_server(server_id, db)  # noqa: F821
    p = Path(server.directory) / "server-icon.png"
    if p.exists():
        p.unlink()
    return {"message": "i18n:api.servers.icon_deleted"}


@router.patch("/{server_id}", response_model=ServerOut)
async def update_server(
    *, server_id: str,
    payload: ServerUpdate,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.update"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    old_port = server.port
    # [改修④] サブポート (Bedrock=server-portv6 / Java=query.port) の変更検知用。
    old_port_secondary = server.port_secondary
    old_motd = server.motd
    update_data = payload.model_dump(exclude_none=True)

    # [改修①] ポート変更時のバリデーション (範囲 + 他サーバーとの重複)
    if "port" in update_data and update_data["port"] is not None:
        new_port = int(update_data["port"])
        if not (1 <= new_port <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={new_port}")
        if new_port != old_port:
            dup = await db.execute(
                select(MinecraftServer).where(
                    MinecraftServer.port == new_port,
                    MinecraftServer.id != server.id,
                )
            )
            if dup.scalar_one_or_none():
                raise HTTPException(400, detail=f"i18n:api.servers.port_in_use?port={new_port}")

    # [改修④] サブポートの範囲バリデーション
    if "port_secondary" in update_data and update_data["port_secondary"] is not None:
        new_secondary = int(update_data["port_secondary"])
        if not (1 <= new_secondary <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={new_secondary}")

    # [今回改修] Bedrock の server-name バリデーション / 正規化。
    # サーバー種別の変更と同時に motd が送られるケースを考慮し、
    # 更新後の種別で判定する。Microsoft Learn 仕様: セミコロンを含まない任意文字列。
    if "server_type" in update_data and update_data["server_type"] is not None:
        normalized_stype = str(update_data["server_type"]).strip().lower()
        if normalized_stype not in ALLOWED_SERVER_TYPES:
            raise HTTPException(
                400,
                detail=f"i18n:api.servers.invalid_server_type?type={update_data['server_type']}",
            )
        update_data["server_type"] = normalized_stype
    new_server_type = (update_data.get("server_type") or server.server_type or "").lower()
    if "motd" in update_data and update_data["motd"] is not None:
        if new_server_type == "bedrock":
            if ";" in str(update_data["motd"]):
                raise HTTPException(400, detail="i18n:api.servers.invalid_server_name")
            # 単一行文字列へ正規化 (前後空白除去 / 改行→スペース)
            update_data["motd"] = normalize_bedrock_server_name(str(update_data["motd"]))
        else:
            # Java 版: 実改行や実体 § が直接送られてきた場合でも
            # 保存形式 (\u00A7 / \n / 必要に応じ \uXXXX) へ正規化して DB を統一する。
            # フロントから既に保存形式で届く場合はこの変換は冪等 (再エンコードされない)。
            raw_motd = str(update_data["motd"])
            if "\u00a7" in raw_motd or "\n" in raw_motd or "\r" in raw_motd:
                update_data["motd"] = encode_java_motd_for_properties(raw_motd, server.mc_version or "")

    # [改修③] jvm_args に埋め込まれた Fabric メタ情報を除去して保存する
    # (旧データの後始末と、設定画面からの再保存時の二重登録防止)。
    if "jvm_args" in update_data and update_data["jvm_args"] is not None:
        update_data["jvm_args"] = _clean_fabric_meta_from_jvm_args(str(update_data["jvm_args"]))

    # [改修①] 起動ファイル名 (launch_file) / jar_file の安全性チェック。
    # サーバーディレクトリ内のファイル名のみ許可し、パス区切り (/, \\) や
    # トラバーサル (..) を含む値は拒否する (Windows / Ubuntu / Termux 共通)。
    for _lf_key in ("launch_file", "jar_file"):
        if _lf_key in update_data and update_data[_lf_key] is not None:
            _lf_val = str(update_data[_lf_key]).strip()
            if _lf_val and (
                _lf_val != os.path.basename(_lf_val.replace("\\", "/")) or _lf_val in (".", "..") or "\x00" in _lf_val
            ):
                raise HTTPException(400, detail="i18n:api.servers.invalid_launch_file")
            update_data[_lf_key] = _lf_val

    # [TSK-02] Bedrock では jar_file を空文字に強制し、launch_file を
    # OS 既定 (bedrock_server[.exe]) へ正規化する。ユーザー指定のカスタム名は尊重。
    if new_server_type == "bedrock":
        update_data["jar_file"] = ""
        update_data["launch_file"] = _normalize_bedrock_launch(
            str(update_data.get("launch_file") or getattr(server, "launch_file", "") or "")
        )

    # [TSK-06] RCON ポートの範囲・重複バリデーション
    if "rcon_port" in update_data and update_data["rcon_port"] is not None:
        _new_rcon_port = int(update_data["rcon_port"])
        if not (1 <= _new_rcon_port <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={_new_rcon_port}")
        _eff_port = int(update_data.get("port", server.port))
        _eff_secondary = update_data.get("port_secondary", server.port_secondary)
        if _new_rcon_port == _eff_port or (_eff_secondary is not None and _new_rcon_port == int(_eff_secondary)):
            raise HTTPException(400, detail=f"i18n:api.servers.rcon_port_in_use?port={_new_rcon_port}")

    # [今回追加] サーバーごとの Java バージョン設定。
    # Bedrock サーバーは Java 不要のため常に None に正規化。
    # Java サーバーで明示指定された場合はバリデーションし、空文字または None は None (デフォルト/自動解決) とする。
    if "java_version" in payload.model_fields_set:
        if new_server_type == "bedrock":
            update_data["java_version"] = None
        else:
            jv_val = (payload.java_version or "").strip()
            if jv_val:
                import re

                if not re.match(r"^[A-Za-z0-9._-]{1,32}$", jv_val):
                    raise HTTPException(400, detail="i18n:api.servers.invalid_java_version")
                update_data["java_version"] = jv_val
            else:
                update_data["java_version"] = None

    for field, value in update_data.items():
        setattr(server, field, value)

    # [改修①] ポート (または MOTD) が変更された場合は server.properties へ即時反映する。
    # ファイルがまだ無い場合でも作成する (作成時同期と同じくズレを残さないため)。
    # [改修④] サブポートの変更も同期トリガに含める。
    # [TSK-06] RCON 設定変更も同期トリガに含める
    _rcon_changed = "rcon_enabled" in update_data or "rcon_port" in update_data
    if (
        (
            server.port != old_port
            or server.motd != old_motd
            or server.port_secondary != old_port_secondary
            or _rcon_changed
        )
        and server.directory
        and os.path.isdir(server.directory)
    ):
        _sync_server_properties_for(server, create=(new_server_type not in ("velocity", "bungeecord")))
        # [TSK-06] RCON パスワードが自動生成された場合は DB へ永続化する
        if getattr(server, "rcon_password", "") and "rcon_password" not in update_data:
            try:
                await db.commit()
            except Exception as e:  # noqa: BLE001
                logger.warning(f"RCON password persist failed for {server_id}: {e}")

    # [第5回追加: 改修7] 設定変更イベント (グラフマーカー) の自動記録。
    # Minecraft 版 / サーバー種別 / JVM 引数 / メモリ割当の変更を監査可能な
    # イベントとして残す (作成者 = 操作ユーザー、作成元 = auto)。
    # イベント記録の失敗は本体処理に影響しない (emit_event 内で例外捕捉)。
    _CONFIG_EVENT_MAP = {
        "mc_version": "config.mc_version",
        "server_type": "config.mc_version",
        "jvm_args": "config.jvm_args",
        "max_memory": "config.jvm_args",
        "min_memory": "config.jvm_args",
    }
    _settings_changed: list = []
    for _ck in update_data:
        _ce = _CONFIG_EVENT_MAP.get(_ck)
        if _ce is not None:
            await alertevt.emit_event(
                _ce,
                server_id=server.id,
                label=_ck,
                detail={"field": _ck},
                created_by=current_user.username,
                source="auto",
            )
        elif _ck not in ("motd",):
            _settings_changed.append(_ck)
    if _settings_changed:
        await alertevt.emit_event(
            "config.settings",
            server_id=server.id,
            label=",".join(sorted(set(_settings_changed)))[:256],
            detail={"fields": sorted(set(_settings_changed))},
            created_by=current_user.username,
            source="auto",
        )

    await _log_audit(
        db,
        current_user,
        "server_update",
        server.name,
        ip=request.client.host if request.client else "",
        server_id=server.id,
    )
    await db.commit()
    await db.refresh(server)
    d = _server_to_dict(server)
    return ServerOut(**d)


@router.post("/{server_id}/launch-preview", response_model=LaunchPreviewOut)
async def launch_preview(
    *, server_id: str,
    payload: LaunchPreviewRequest,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.read"))],
):
    """[改修①] 起動コマンドプレビュー生成 API。

    サーバー設定画面で編集中の値 (起動ファイル名 / 最大・最小メモリ / JVM引数)
    を受け取り、実際に起動されるコマンドラインの表示用プレビューを返す。
    - 実際の起動処理 (services/minecraft.py) には影響しない読み取り専用 API。
    - server_type=bedrock ではメモリ / JVM引数を含まないコマンドを返す。
    - 空欄の項目は DB の現在値にフォールバックする (未編集項目の混在に対応)。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    stype = (payload.server_type or server.server_type or "").lower()
    # [改修①-2] バグ修正: 旧実装は空欄の launch_file を DB 値 → jar_file へ
    # フォールバックしていたため、Bedrock で空欄 (＝OS 既定の実行ファイル名で
    # 起動する意図) の場合でも、実際には使われない jar_file (例: server.jar) を
    # プレビュー表示してしまっていた。実起動と同じ解決規則
    # (Bedrock 空欄 → bedrock_server[.exe] / Java 空欄 → jar_file → server.jar) を
    # 適用するため、フォールバックは build_launch_preview 内部に委譲する。
    launch_file = (payload.launch_file or "").strip()
    min_mem = (payload.min_memory or "").strip() or server.min_memory
    max_mem = (payload.max_memory or "").strip() or server.max_memory
    jvm_args = payload.jvm_args if payload.jvm_args is not None else server.jvm_args

    # [改修①-2] jar_file / server_dir を渡し、Forge / NeoForge の argfile /
    # run.sh 起動分岐もプレビューへ反映させる (表示 = 実起動の一致を保証)。
    eff_java_path = (payload.java_path or "").strip()
    if (not eff_java_path or eff_java_path == "java") and stype != "bedrock":
        eff_jv = payload.java_version if "java_version" in payload.model_fields_set else server.java_version
        eff_jv = (eff_jv or "").strip() or None
        if eff_jv:
            resolved_jv_path = resolve_java_path_for_version(eff_jv)
            if resolved_jv_path:
                eff_java_path = resolved_jv_path
        if not eff_java_path or eff_java_path == "java":
            try:
                eff_java_path = await ensure_java(server.mc_version, server_type=stype)
            except Exception:
                eff_java_path = "java"
    elif not eff_java_path:
        eff_java_path = "java"

    preview = build_launch_preview(
        server_type=stype,
        launch_file=launch_file,
        min_mem=min_mem,
        max_mem=max_mem,
        jvm_args=jvm_args or "",
        jar_file=(payload.jar_file or "").strip() or server.jar_file or "",
        java_path=eff_java_path,
        server_dir=server.directory or "",
    )
    # [改修①-2] 指定された起動ファイルが実在するかを notes に含める。
    # フロント側で「存在しない起動ファイル名」を警告表示するために使用する。
    notes = dict(preview.get("notes") or {})
    notes["launch_file_exists"] = _launch_file_exists(
        server.directory or "",
        stype,
        launch_file,
        (payload.jar_file or "").strip() or server.jar_file or "",
    )
    preview["notes"] = notes
    return LaunchPreviewOut(**preview)


@router.delete("/{server_id}")
async def delete_server(
    *, server_id: str,
    request: Request,
    delete_files: bool = False,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.delete"))],
    # [今回追加] サーバー削除は高危険操作のため再認証 (X-Reauth-Token) を必須化。
    # 未提示の場合は 403 + i18n:auth.reauth_required を返し、フロントエンドが
    # 再認証モーダルを開いて自動リトライする (frontend/src/lib/reauth.ts)。
    _reauth: ReauthDep,
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        await proc.stop()
    if proc:
        await proc.force_kill()
    MinecraftManager.remove(server_id)
    await asyncio.sleep(0.5)

    server_dir = server.directory
    server_name = server.name
    await _log_audit(
        db,
        current_user,
        "server_delete",
        server_name,
        detail=f"delete_files={delete_files}",
        ip=request.client.host if request.client else "",
        server_id=server_id,
    )
    # [第6回追加: 指示4] SQLite の PRAGMA foreign_keys が未設定の環境でも
    # 孤児行が残らないよう、ORM リレーション未登録のメトリクス関連テーブル
    # (metric_rollups / server_metric_events) を明示削除する (冪等)。
    # server_metrics は ORM 関係 (cascade=all, delete-orphan) で処理される。
    from models import ImportSession, MetricRollup, Notification, PlayerSessionHash, ServerMetric, ServerMetricEvent
    from sqlalchemy import delete as _sql_delete
    from sqlalchemy import update as _sql_update

    await db.execute(_sql_delete(MetricRollup).where(MetricRollup.server_id == server_id))
    await db.execute(_sql_delete(ServerMetricEvent).where(ServerMetricEvent.server_id == server_id))
    await db.execute(_sql_delete(ServerMetric).where(ServerMetric.server_id == server_id))

    # [今回追加] 外部キー制約違反を防ぐため、リレーション未定義のレコードを削除・NULL化する
    await db.execute(_sql_delete(PlayerSessionHash).where(PlayerSessionHash.server_id == server_id))
    await db.execute(_sql_delete(Notification).where(Notification.server_id == server_id))
    await db.execute(_sql_update(ImportSession).where(ImportSession.server_id == server_id).values(server_id=None))

    # [第6回追加: 指示3] メモリ内のプレイヤー名スナップショットも消去する。
    from services import player_presence

    player_presence.reset(server_id)
    await db.delete(server)
    await db.commit()
    # [今回改修] 高危険操作イベントは監査ログへのみ記録 (通知センターには表示しない、9)
    await secnotify.notify_high_risk_operation(
        actor=current_user.username,
        action="server_delete",
        target=server_name,
    )
    # [今回追加] サーバー削除を通知センターへ通知 (10.2)
    await srvnotify.notify_server_event(
        srvnotify.EVENT_SERVER_DELETE,
        server_name=server_name,
        actor=current_user.username,
    )

    if delete_files and server_dir and os.path.isdir(server_dir):
        try:
            await asyncio.to_thread(_safe_rmtree, server_dir)
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Failed to delete directory {server_dir}: {e}")
            return {"message": "i18n:api.servers.delete_files_failed", "error": str(e)}

    return {"message": "i18n:api.servers.deleted"}


# ──────────────────────────────────────────────
# JAR ダウンロード（手動トリガー）
# ──────────────────────────────────────────────


@router.post("/{server_id}/download-jar")
async def download_jar(
    *, server_id: str,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.update"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        raise HTTPException(400, detail="i18n:api.servers.cannot_update_running")
    background_tasks.add_task(_download_jar_for_server, server)
    return {"message": "i18n:api.servers.download_started"}


# ──────────────────────────────────────────────
# 起動 / 停止 / 再起動 / 強制終了
# ──────────────────────────────────────────────


@router.post("/{server_id}/start")
async def start_server(
    *, server_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.lifecycle.start"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    if not _dir_exists(server):
        raise HTTPException(400, detail="i18n:api.servers.dir_missing")

    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        raise HTTPException(400, detail="i18n:api.servers.already_running")

    if not server.eula_accepted and (server.server_type or "").lower() not in ("velocity", "bungeecord"):
        raise HTTPException(400, detail="i18n:api.servers.eula_required")

    if not _check_jar_ready(server):
        # [改修①-2] 起動失敗の原因を正確にユーザーへ伝えるため、
        # 「設定された起動ファイル名が実在しない」ケースを区別する。
        # 不正なファイル名 (未配置/タイポ) を設定したまま起動しようとした場合に、
        # どのファイルが足りないかを明示したエラーを返す。
        _lf = (getattr(server, "launch_file", "") or "").strip()
        if server.server_type not in ("forge", "neoforge") and not _launch_file_exists(
            server.directory or "", server.server_type or "", _lf, server.jar_file or ""
        ):
            from urllib.parse import quote as _q

            raise HTTPException(
                400,
                detail=f"i18n:api.servers.launch_file_not_found?file={_q(_lf or server.jar_file)}",
            )
        raise HTTPException(400, detail="i18n:api.servers.jar_missing")

    # [改修①] 起動直前にポート同期 (Bedrock も含め全タイプで同期する)。
    # Velocity / BungeeCord はプロキシサーバーで server.properties を使用しないため create=False とする。
    if server.directory:
        _sync_server_properties_for(
            server,
            create=(server.server_type not in ("velocity", "bungeecord")),
        )

    if server.server_type == "bedrock":
        # [改修①] サーバー単位の起動ファイル名を Bedrock プロセスへ渡す。
        proc = BedrockProcess(
            server_id=server.id,
            server_dir=server.directory,
            launch_file=(getattr(server, "launch_file", "") or "").strip(),
        )
    else:
        java_path = await resolve_java_for_server(server)

        # Forge の場合はインストール済みフラグを確認
        if server.server_type == "forge":
            proc = ForgeProcess(
                server_id=server.id,
                server_dir=server.directory,
                jar_file=server.jar_file,
                launch_file=(getattr(server, "launch_file", "") or "").strip(),
                java_path=java_path,
                min_mem=server.min_memory,
                max_mem=server.max_memory,
                jvm_args=server.jvm_args,
            )
        elif server.server_type == "neoforge":
            # NeoForge は Forge 同様 run.sh / argfile 起動を使うが、
            # libraries チレイン (net/neoforged/neoforge) が異なるため専用プロセスを使う。
            proc = NeoForgeProcess(
                server_id=server.id,
                server_dir=server.directory,
                jar_file=server.jar_file,
                launch_file=(getattr(server, "launch_file", "") or "").strip(),
                java_path=java_path,
                min_mem=server.min_memory,
                max_mem=server.max_memory,
                jvm_args=server.jvm_args,
            )
        elif server.server_type == "fabric":
            # [Fix①] FabricProcess を使うことで jvm_args の fabric_loader= / fabric_installer=
            # トークンが -jar の前に渡されて ClassNotFoundException になるバグを解消
            proc = FabricProcess(
                server_id=server.id,
                server_dir=server.directory,
                jar_file=server.jar_file,
                launch_file=(getattr(server, "launch_file", "") or "").strip(),
                java_path=java_path,
                min_mem=server.min_memory,
                max_mem=server.max_memory,
                jvm_args=server.jvm_args,
            )
        else:
            proc = MinecraftProcess(
                server_id=server.id,
                server_dir=server.directory,
                jar_file=server.jar_file,
                launch_file=(getattr(server, "launch_file", "") or "").strip(),
                java_path=java_path,
                min_mem=server.min_memory,
                max_mem=server.max_memory,
                jvm_args=server.jvm_args,
                server_type=server.server_type,
            )

    MinecraftManager.set(server_id, proc)
    success = await proc.start()
    if success:
        server.status = "running"
        # [今回追加] サーバー最終起動日時を記録する (詳細画面の「最終起動日時」表示用)。
        # プロセスの started_at はメモリ上の値で再起動で消えるため、DB に永続化する。
        server.last_started_at = datetime.now(timezone.utc)
        await _log_audit(
            db,
            current_user,
            "server_start",
            server.name,
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        # [今回追加] サーバー起動を通知センターへ通知 (10.2)
        await srvnotify.notify_server_event(
            srvnotify.EVENT_SERVER_START,
            server_id=str(server.id),
            server_name=server.name,
            actor=current_user.username,
        )
        # [第4回追加: 改修6] 起動イベントをメトリクス相関イベントとして記録。
        await alertevt.emit_event(
            alertevt.EVT_SERVER_START,
            server_id=str(server.id),
            label=server.name,
        )
        return {"message": "i18n:api.servers.started"}
    else:
        # [TSK-04] 起動失敗の原因種別をクエリパラメータで付与する。
        # プロセス生成失敗 (Errno 2 等) は spawn_failed、それ以外は汎用 start_failed。
        _reason = "spawn_failed" if getattr(proc, "status", "") == "crashed" else ""
        if _reason:
            raise HTTPException(
                500,
                detail="i18n:api.servers.start_failed_spawn?reason=spawn_failed",
            )
        raise HTTPException(500, detail="i18n:api.servers.start_failed")


@router.post("/{server_id}/stop")
async def stop_server(
    *, server_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.lifecycle.stop"))],
):
    proc = MinecraftManager.get(server_id)
    # [TSK-03] 起動処理中 (starting) の stop は通常の not_running (400) と区別し、
    #   専用 i18n キー + 409 (Conflict) で明示拒否する。
    #   UI は「起動処理中のため不可」と表示でき、force_kill は従来どおり許可。
    if proc and proc.status == "starting":
        raise HTTPException(409, detail="i18n:api.servers.not_running_starting")
    if not proc or proc.status != "running":
        raise HTTPException(400, detail="i18n:api.servers.not_running")
    await proc.stop()
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server:
        server.status = "stopped"
        await _log_audit(
            db,
            current_user,
            "server_stop",
            server.name,
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        # [今回追加] サーバー停止を通知センターへ通知 (10.2)
        await srvnotify.notify_server_event(
            srvnotify.EVENT_SERVER_STOP,
            server_id=str(server.id),
            server_name=server.name,
            actor=current_user.username,
        )
        # [第4回追加: 改修6] 停止イベントを記録。
        await alertevt.emit_event(
            alertevt.EVT_SERVER_STOP,
            server_id=str(server.id),
            label=server.name,
        )
    return {"message": "i18n:api.servers.stopped"}


@router.post("/{server_id}/restart")
async def restart_server(
    *, server_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.lifecycle.restart"))],
):
    # [改修①-2] 旧実装は登録済みプロセス (MinecraftManager) のインスタンスを
    # そのまま stop → start していた。プロセスは前回起動時のパラメータ
    # (起動ファイル名 / メモリ / JVM 引数) を保持し続けるため、
    # 設定画面で起動ファイル名を変更しても再起動には反映されなかった
    # (「設定表示と実起動コマンドの食い違い」の直接原因の一つ)。
    # また DB レコード未読込・EULA / 起動ファイル未チェックのまま起動され、
    # 存在しないファイル名でも「起動できてしまった」ように見えていた。
    #
    # 修正後は「DB の現在値からプロセスを再生成して起動する」方式に統一する。
    # (start エンドポイントおよびスケジューラ共通サービスと同一の前提となる)
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")

    if not _dir_exists(server):
        raise HTTPException(400, detail="i18n:api.servers.dir_missing")

    if not server.eula_accepted and (server.server_type or "").lower() not in ("velocity", "bungeecord"):
        raise HTTPException(400, detail="i18n:api.servers.eula_required")

    if not _check_jar_ready(server):
        # [改修①-2] start と同じく、起動ファイル不在を明示したエラーを返す。
        _lf = (getattr(server, "launch_file", "") or "").strip()
        if server.server_type not in ("forge", "neoforge") and not _launch_file_exists(
            server.directory or "", server.server_type or "", _lf, server.jar_file or ""
        ):
            from urllib.parse import quote as _q

            raise HTTPException(
                400,
                detail=f"i18n:api.servers.launch_file_not_found?file={_q(_lf or server.jar_file)}",
            )
        raise HTTPException(400, detail="i18n:api.servers.jar_missing")

    # 既存プロセスがあれば停止してから破棄する
    # (古いパラメータを保持したインスタンスを使い回さない)。
    old_proc = MinecraftManager.get(server_id)
    # [TSK-03] 起動処理中 (starting) の restart も stop と同様に 409 で明示拒否する。
    #   (starting 中に stop → start を走らせると状態機械が不整合になるため)
    if old_proc and old_proc.status == "starting":
        raise HTTPException(409, detail="i18n:api.servers.not_running_starting")
    if old_proc:
        try:
            if old_proc.status == "running":
                await old_proc.stop()
            else:
                await old_proc.force_kill()
        except Exception:  # noqa: BLE001
            pass
        MinecraftManager.remove(server_id)

    # DB の最新設定 (launch_file / メモリ / JVM 引数) からプロセスを再生成する。
    if server.server_type == "bedrock":
        proc = BedrockProcess(
            server_id=server.id,
            server_dir=server.directory,
            launch_file=(getattr(server, "launch_file", "") or "").strip(),
        )
    else:
        java_path = await resolve_java_for_server(server)
        launch_file = (getattr(server, "launch_file", "") or "").strip()
        if server.server_type == "forge":
            proc = ForgeProcess(
                server_id=server.id,
                server_dir=server.directory,
                jar_file=server.jar_file,
                launch_file=launch_file,
                java_path=java_path,
                min_mem=server.min_memory,
                max_mem=server.max_memory,
                jvm_args=server.jvm_args,
            )
        elif server.server_type == "neoforge":
            proc = NeoForgeProcess(
                server_id=server.id,
                server_dir=server.directory,
                jar_file=server.jar_file,
                launch_file=launch_file,
                java_path=java_path,
                min_mem=server.min_memory,
                max_mem=server.max_memory,
                jvm_args=server.jvm_args,
            )
        elif server.server_type == "fabric":
            proc = FabricProcess(
                server_id=server.id,
                server_dir=server.directory,
                jar_file=server.jar_file,
                launch_file=launch_file,
                java_path=java_path,
                min_mem=server.min_memory,
                max_mem=server.max_memory,
                jvm_args=server.jvm_args,
            )
        else:
            proc = MinecraftProcess(
                server_id=server.id,
                server_dir=server.directory,
                jar_file=server.jar_file,
                launch_file=launch_file,
                java_path=java_path,
                min_mem=server.min_memory,
                max_mem=server.max_memory,
                jvm_args=server.jvm_args,
                server_type=server.server_type,
            )

    MinecraftManager.set(server_id, proc)
    success = await proc.start()
    if not success:
        raise HTTPException(500, detail="i18n:api.servers.start_failed")

    server.status = "running"
    # [改修①-2] 再起動成功時も最終起動日時を更新する (start と挙動を揃える)。
    server.last_started_at = datetime.now(timezone.utc)
    await _log_audit(
        db,
        current_user,
        "server_restart",
        server.name,
        ip=request.client.host if request.client else "",
        server_id=server.id,
    )
    await db.commit()
    # [今回追加] サーバー再起動を通知センターへ通知 (10.2)
    await srvnotify.notify_server_event(
        srvnotify.EVENT_SERVER_RESTART,
        server_id=str(server.id),
        server_name=server.name,
        actor=current_user.username,
    )
    # [第4回追加: 改修6] 再起動イベントを記録。
    await alertevt.emit_event(
        alertevt.EVT_SERVER_RESTART,
        server_id=str(server.id),
        label=server.name,
    )
    return {"message": "i18n:api.servers.restarted"}


@router.post("/{server_id}/rcon/regenerate")
async def regenerate_rcon_password(
    *, server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
    # [TSK-06] 危険操作 (パスワード再生成) のため既存の再認証フローに乗せる。
    _reauth: ReauthDep,
):
    """[TSK-06] RCON パスワードを再生成し server.properties へ同期する。

    - Java 版のみ有効 (Bedrock では RCON 非対応)。
    - 再生成したパスワードは暗号化して DB 保存し、server.properties には平文で書き込む
      (Minecraft 本体の仕様上不可避。設定画面にその旨の注記を表示)。
    - Minecraft 側は再起動まで新パスワードを反映しないため、
      レスポンスに「再起動後に有効」の i18n キーを含める。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="i18n:api.servers.not_found")
    if (server.server_type or "").lower() == "bedrock":
        raise HTTPException(400, detail="i18n:api.servers.rcon_not_supported_bedrock")

    import secrets as _secrets

    new_password = _secrets.token_urlsafe(24)
    try:
        server.rcon_password = encrypt_str(new_password)
    except Exception as e:  # noqa: BLE001
        logger.error(f"RCON password encryption failed for {server_id}: {e}")
        raise HTTPException(500, detail="i18n:api.servers.rcon_regenerate_failed") from None

    # server.properties へ即時同期 (再起動まで Minecraft 側は旧値のまま)
    if server.directory and os.path.isdir(server.directory):
        _sync_server_properties_for(server, create=False)

    await _log_audit(db, current_user, "server_rcon_regenerate", server.name, ip="", server_id=server.id)
    await db.commit()
    return {"message": "i18n:api.servers.rcon_regenerated"}


@router.post("/{server_id}/force-kill")
async def force_kill_server(
    *, server_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.lifecycle.force_stop"))],
    # [今回追加] 強制停止は高危険操作のため再認証 (X-Reauth-Token) を必須化。
    _reauth: ReauthDep,
):
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.force_kill()
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if server:
        server.status = "stopped"
        await _log_audit(
            db,
            current_user,
            "server_force_kill",
            server.name,
            ip=request.client.host if request.client else "",
            server_id=server.id,
        )
        await db.commit()
        # [今回改修] 高危険操作イベントは監査ログへのみ記録 (通知センターには表示しない、9)
        await secnotify.notify_high_risk_operation(
            actor=current_user.username,
            action="server_force_kill",
            target=server.name,
        )
        # [今回追加] サーバー強制停止を通知センターへ通知 (10.2)
        await srvnotify.notify_server_event(
            srvnotify.EVENT_SERVER_FORCE_KILL,
            server_id=str(server.id),
            server_name=server.name,
            actor=current_user.username,
        )
        # [第4回追加: 改修6] 強制停止は停止イベントとして記録。
        await alertevt.emit_event(
            alertevt.EVT_SERVER_STOP,
            server_id=str(server.id),
            label=server.name,
            detail={"reason": "force_kill"},
        )
    return {"message": "i18n:api.servers.force_killed"}


# ──────────────────────────────────────────────
# EULA
# ──────────────────────────────────────────────


@router.post("/{server_id}/eula")
async def accept_eula(
    *, server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.update"))],
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404)
    os.makedirs(server.directory, exist_ok=True)
    eula_path = os.path.join(server.directory, "eula.txt")
    with open(eula_path, "w") as f:
        f.write("# Generated by Sector-Tail\n")
        f.write("# https://aka.ms/MinecraftEULA\n")
        f.write("eula=true\n")
    server.eula_accepted = True
    await db.commit()
    return {"message": "i18n:api.servers.eula_accepted"}


# ──────────────────────────────────────────────
# ステータス / ブロードキャスト
# ──────────────────────────────────────────────


@router.get("/{server_id}/status")
async def server_status(
    *, server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.lifecycle.read"))],
):
    """サーバー単位のリアルタイム状態 (CPU / メモリ / 連続稼働時間 / 最終起動日時)。

    [今回改修] サーバー詳細画面の④(現在のメモリ使用量)⑤(CPU 使用率)⑥(連続稼働時間)
    ⑦(最終起動日時)の表示用に、このエンドポイントのレスポンスを拡張した。
    - cpu / memory_mb はプロセス単位 (psutil) でリアルタイム取得する。
    - uptime_seconds はプロセス起動時刻 (started_at) からの経過秒。
    - last_started_at は DB 永続化された最終起動日時 (バックエンド再起動後も保持)。
    従来の戻り値キー (status / cpu / memory_mb / uptime_seconds) は維持するため
    既存呼び出し側への影響はない。
    [改修⑥] プレイヤー数表示のため online_players (list コマンド出力の解析)
    と max_players (server.properties の max-players) を追加した。
    """
    # DB から最終起動日時を取得 (プロセスの有無に関わらず返すため先に読む)。
    last_started_at = None
    try:
        result = await db.execute(select(MinecraftServer.last_started_at).where(MinecraftServer.id == server_id))
        last_started_at = result.scalar_one_or_none()
    except Exception:  # noqa: BLE001
        # DB 読み取り失敗時もステータス取得自体は継続する (None として返す)。
        pass
    if last_started_at is not None:
        if last_started_at.tzinfo is None:
            # naive datetime (SQLite 由来) は UTC と見なす。
            last_started_at = last_started_at.replace(tzinfo=timezone.utc)
        else:
            last_started_at = last_started_at.astimezone(timezone.utc)

    # [改修⑥] 最大参加人数 (max-players) を server.properties から読む。
    # 停止中でもファイルは読めるため、プロセスの有無に関わらず返す。
    max_players = None
    try:
        result = await db.execute(select(MinecraftServer.directory).where(MinecraftServer.id == server_id))
        server_dir = result.scalar_one_or_none()
        if server_dir:
            max_players = read_server_properties_max_players(server_dir)
    except Exception:  # noqa: BLE001
        # 読み取り失敗時もステータス取得自体は継続する (None として返す)。
        pass

    proc = MinecraftManager.get(server_id)
    if not proc:
        return {
            "status": "stopped",
            "cpu": 0,
            "memory_mb": 0,
            "uptime_seconds": 0,
            "last_started_at": last_started_at.isoformat() if last_started_at else None,
            "online_players": None,
            "max_players": max_players,
        }
    usage = proc.get_resource_usage()
    uptime = 0
    if proc.started_at:
        uptime = int((datetime.now(timezone.utc) - proc.started_at).total_seconds())
    # [改修⑥] 現在の参加プレイヤー数。稼働中のみ list コマンドの出力解析で取得する
    # (停止中・タイムアウト時は None = 取得不可)。
    online_players = None
    if proc.status == "running":
        online_players = await proc.get_online_player_count()
    return {
        "status": proc.status,
        "uptime_seconds": uptime,
        "last_started_at": last_started_at.isoformat() if last_started_at else None,
        "online_players": online_players,
        "max_players": max_players,
        **usage,
    }


@router.post("/{server_id}/broadcast")
async def broadcast(
    server_id: str,
    body: dict,
    # [F-018] コンソール書き込み操作 (say コマンド) は server.console.write 権限で
    # 保護する (旧: server.lifecycle.restart はライフサイクル権限であり不適切)。
    current_user: Annotated[User, Depends(require_server_permission("server.console.write"))],
):
    proc = MinecraftManager.get(server_id)
    if not proc:
        raise HTTPException(404, detail="i18n:api.servers.process_not_found")
    await proc.send_command(f"say {body.get('message', '')}")
    return {"message": "i18n:api.servers.broadcast_sent"}


# ──────────────────────────────────────────────
# インポート機能
# ──────────────────────────────────────────────
# [今回改修 TSK-01〜05 / TSK-BUG-A〜D] インポート系エンドポイント全面刷新:
#   - TSK-01: 全インポート経路で mc_version を Mojang version_manifest_v2 由来の
#     ホワイトリスト (_load_mc_version_whitelist) で検証し、空/不正値を 400 で拒否。
#   - TSK-02: GET /import/orphans + POST /import/orphan を新設し、SERVERS_DIR 直下の
#     DB 未登録ディレクトリ (孤児サーバー) を選択式で再登録できるようにした。
#     旧 POST /import/directory は後方互換の薄いラッパとして残置。
#   - TSK-03: ZIP インポートは tempfile へのチャンク受信 + BackgroundTasks による
#     非同期展開 (HTTP 202 + task_id 即時返却) へ刷新。展開・登録の実体は
#     services/server_import_service.run_zip_import。Zip Slip 対策
#     (validate_archive_members) を展開前に必ず通す (TSK-BUG-D)。
#   - TSK-04: フォルダアップロード (start → upload × N → finalize) の 3 段 API を新設。
#   - TSK-05: Bedrock では max_memory / min_memory を無視し "" で保存 (_import_memory_values)。
#   - TSK-BUG-A: 名前重複 / ディレクトリ衝突の検査を makedirs より必ず先に行い、
#     失敗経路では _safe_rmtree (ワーカー側) で作りかけを回収する。
#   - TSK-BUG-B: PermissionError を HTTPException(403, i18n キー) へ変換。
#   - TSK-BUG-C: i18n パラメタ埋め込みは core.i18n_helper._i18n_param で
#     URL エンコードしてから行い、パーサ衝突 (? & =) を防ぐ。

# [TSK-01] Mojang manifest 由来バージョンリストのキャッシュ (1 時間)。
_MC_VERSION_WHITELIST_CACHE: Dict[str, Any] = {"expires": 0.0, "versions": set()}


async def _load_mc_version_whitelist() -> set:
    """[TSK-01] Mojang version_manifest_v2 由来の MC バージョンホワイトリストを返す。

    インポート時にクライアント入力の mc_version を検証するために使用する。
    1 時間メモリキャッシュし、取得失敗時は既知の安定版リストで縮退する
    (空集合にはしない = ネットワーク障害時に全入力を拒否しないためのフェイルセーフ)。
    """
    now = datetime.now(timezone.utc).timestamp()
    cached = _MC_VERSION_WHITELIST_CACHE.get("versions") or set()
    if cached and now < float(_MC_VERSION_WHITELIST_CACHE.get("expires") or 0.0):
        return cached
    fallback = {
        "1.21.11",
        "1.21.10",
        "1.21.9",
        "1.21.8",
        "1.21.7",
        "1.21.6",
        "1.21.5",
        "1.21.4",
        "1.21.3",
        "1.21.2",
        "1.21.1",
        "1.21",
        "1.20.6",
        "1.20.5",
        "1.20.4",
        "1.20.3",
        "1.20.2",
        "1.20.1",
        "1.20",
        "1.19.4",
        "1.19.3",
        "1.19.2",
        "1.19.1",
        "1.19",
        "1.18.2",
        "1.18.1",
        "1.18",
        "1.17.1",
        "1.17",
        "1.16.5",
        "1.16.4",
        "1.15.2",
        "1.14.4",
        "1.13.2",
        "1.12.2",
        "1.11.2",
        "1.10.2",
        "1.9.4",
        "1.8.8",
    }
    versions: set = set()
    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
            resp = await client.get("https://launchermeta.mojang.com/mc/game/version_manifest_v2.json")
            resp.raise_for_status()
            data = resp.json()
        versions = {str(v.get("id", "")) for v in data.get("versions", []) if v.get("id")}
    except Exception as exc:  # noqa: BLE001
        logger.warning("MC version whitelist fetch failed: %s", exc)
    if not versions:
        versions = set(fallback)
    _MC_VERSION_WHITELIST_CACHE["versions"] = versions
    _MC_VERSION_WHITELIST_CACHE["expires"] = now + 3600
    return versions


async def _validate_mc_version(mc_version: Optional[str], stype: str) -> str:
    """[TSK-01] インポート全経路共通の mc_version バリデータ。

    Bedrock / BungeeCord はバージョン自動選定 ("latest") やビルド番号を許容し、
    Velocity は自身のバージョン体系 (3.4.0-SNAPSHOT 等) を安全なトークンとして検証する。
    それ以外の Java 系は空文字 / Mojang ホワイトリスト未収録を HTTPException(400) で拒否する。
    """
    if stype == "bedrock":
        return (mc_version or "").strip() or "latest"
    if stype == "bungeecord":
        v_bc = (mc_version or "").strip().lstrip("#") or "latest"
        if v_bc != "latest" and not v_bc.isdigit():
            raise HTTPException(400, detail="i18n:api.servers.mc_version_required_or_invalid")
        return v_bc
    if stype == "velocity":
        v_vel = (mc_version or "").strip()
        if not v_vel or not re.match(r"^[A-Za-z0-9._+-]{1,128}$", v_vel) or ".." in v_vel:
            raise HTTPException(400, detail="i18n:api.servers.mc_version_required_or_invalid")
        return v_vel
    v = (mc_version or "").strip()
    if not v:
        raise HTTPException(400, detail="i18n:api.servers.mc_version_required_or_invalid")
    whitelist = await _load_mc_version_whitelist()
    if v not in whitelist:
        raise HTTPException(400, detail="i18n:api.servers.mc_version_required_or_invalid")
    return v


def _import_memory_values(stype: str, max_memory: Optional[str], min_memory: Optional[str]):
    """[TSK-05] Bedrock では JVM メモリ指定を無視し "" で保存する。"""
    if stype == "bedrock":
        return "", ""
    return (max_memory or "2G"), (min_memory or "1G")


def _parse_server_properties(path: Path) -> Dict[str, str]:
    """server.properties を key=value の dict として読む (失敗時は空 dict)。

    読み取りは bytes.decode("utf-8", errors="replace") で行い、
    壊れたバイト列・権限エラーでも例外を外へ出さない (TSK-BUG-B 配慮)。
    """
    props: Dict[str, str] = {}
    try:
        raw = path.read_bytes().decode("utf-8", errors="replace")
    except (PermissionError, OSError):
        return props
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        props[k.strip()] = v.strip()
    return props


def _detect_orphan_meta(entry_path: Path):
    """[TSK-02] 孤児候補ディレクトリのサーバー種別 / MC バージョンを推定する。

    種別: bedrock_server[.exe] が存在、または server.properties の
    enable-bedrock=true なら "bedrock"、それ以外は "vanilla"。
    バージョン: server.properties の version= / level-name= を併用推定。
    """
    detected_type = "vanilla"
    detected_version: Optional[str] = None
    try:
        with os.scandir(entry_path) as it:
            names = {e.name for e in it}
    except (PermissionError, OSError):
        return detected_type, detected_version
    if "bedrock_server" in names or "bedrock_server.exe" in names:
        detected_type = "bedrock"
    props = _parse_server_properties(entry_path / "server.properties")
    if detected_type != "bedrock":
        if props.get("enable-bedrock", "").lower() == "true":
            detected_type = "bedrock"
    detected_version = props.get("version") or props.get("level-name") or None
    return detected_type, detected_version


# [TSK-02] 孤児候補とみなすサーバー要素マーカー (直下に 1 つでもあれば候補化)。
_ORPHAN_MARKERS = (
    "server.properties",
    "server.jar",
    "bedrock_server",
    "bedrock_server.exe",
    "world",
    "worlds",
)


# ──────────────────────────────────────────────
# [インポート刷新 Part 06] 旧インポート API の廃止 (REQ-028 / §F-3-9〔判断 H-03〕)
#
# 旧 /api/servers/import/* の 7 エンドポイントは新基盤 (/api/v1/import/*) へ
# 移行済みのため、HTTP 410 Gone + 安定コード IMPORT_LEGACY_REMOVED
# (i18n_key=api.import.legacy_removed) の廃止応答を返す。
# リクエスト本体の読み取りや副作用のある処理は一切行わない。
# 共通ヘルパ (_next_java_port / _next_bedrock_port / _safe_rmtree /
# _normalize_bedrock_launch / ALLOWED_SERVER_TYPES / _detect_orphan_meta /
# _ORPHAN_MARKERS / _import_memory_values / _register_existing_server_dir) は
# 新基盤・他機能が利用するため残置する。
# ──────────────────────────────────────────────

_LEGACY_IMPORT_REMOVED_DETAIL = {
    "code": "IMPORT_LEGACY_REMOVED",
    "i18n_key": "api.import.legacy_removed",
    "params": {},
}


def _raise_import_legacy_removed() -> None:
    """旧インポート API 共通の 410 廃止応答を送出する (必ず例外を送出し返らない)。"""
    raise HTTPException(status_code=410, detail=dict(_LEGACY_IMPORT_REMOVED_DETAIL))


@router.post("/import/zip")
async def import_from_zip_legacy_removed() -> None:
    """[廃止] 旧 ZIP インポート API。410 IMPORT_LEGACY_REMOVED。"""
    _raise_import_legacy_removed()


@router.post("/import/folder/start")
async def import_folder_start_legacy_removed() -> None:
    """[廃止] 旧フォルダインポート開始 API。410 IMPORT_LEGACY_REMOVED。"""
    _raise_import_legacy_removed()


@router.post("/import/folder/upload")
async def import_folder_upload_legacy_removed() -> None:
    """[廃止] 旧フォルダインポートアップロード API。410 IMPORT_LEGACY_REMOVED。"""
    _raise_import_legacy_removed()


@router.post("/import/folder/finalize")
async def import_folder_finalize_legacy_removed() -> None:
    """[廃止] 旧フォルダインポート確定 API。410 IMPORT_LEGACY_REMOVED。"""
    _raise_import_legacy_removed()


@router.post("/import/directory")
async def import_from_directory_legacy_removed() -> None:
    """[廃止] 旧ディレクトリ登録 API。410 IMPORT_LEGACY_REMOVED。"""
    _raise_import_legacy_removed()


@router.post("/import/orphan")
async def import_from_orphan_legacy_removed() -> None:
    """[廃止] 旧 Orphan 登録 API。410 IMPORT_LEGACY_REMOVED。"""
    _raise_import_legacy_removed()


@router.get("/import/orphans")
async def list_import_orphans_legacy_removed() -> None:
    """[廃止] 旧 Orphan 一覧 API。410 IMPORT_LEGACY_REMOVED。"""
    _raise_import_legacy_removed()


async def _register_existing_server_dir(
    db: AsyncSession,
    request: Request,
    current_user,
    *,
    directory: Path,
    name: str,
    display_name: str = "",
    stype: str = "vanilla",
    mc_version: str = "",
    port: Optional[int] = None,
    port_secondary: Optional[int] = None,
    max_memory: Optional[str] = None,
    min_memory: Optional[str] = None,
    audit_action: str = "server_import",
) -> MinecraftServer:
    """[TSK-02] 既存ディレクトリを管理下に登録する共通内部関数。

    import_from_directory (後方互換ラッパ) と import_from_orphan の双方から
    呼ばれる。JAR 自動検出 / EULA 判定 / ポート採番 / server.properties 同期を
    一括で行い、登録済み MinecraftServer を返す。
    """
    name = (name or "").strip()
    stype = (stype or "vanilla").lower()
    is_bedrock = stype == "bedrock"
    # [TSK-01] mc_version 検証 (Bedrock は自動選定)。
    mc_version = await _validate_mc_version(mc_version, stype)

    dup = await db.execute(select(MinecraftServer).where(MinecraftServer.name == name))
    if dup.scalar_one_or_none():
        raise HTTPException(400, detail=f"i18n:api.servers.name_in_use?name={_i18n_param(name)}")

    result = await db.execute(select(MinecraftServer.port))
    used_ports = [row[0] for row in result.all()]
    if port is not None:
        try:
            port = int(port)
        except (TypeError, ValueError):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port}") from None
        if not (1 <= port <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port}")
    assigned_port = port or (_next_bedrock_port(used_ports) if is_bedrock else _next_java_port(used_ports))
    if port_secondary is not None:
        try:
            port_secondary = int(port_secondary)
        except (TypeError, ValueError):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port_secondary}") from None
        if not (1 <= port_secondary <= 65535):
            raise HTTPException(400, detail=f"i18n:api.servers.invalid_port?port={port_secondary}")

    # JAR 自動検出。Bedrock には jar_file 概念が存在しないため空文字のまま。
    jar_file = ""
    if not is_bedrock:
        try:
            with os.scandir(directory) as it:
                for entry in it:
                    if entry.name.endswith(".jar") and "installer" not in entry.name.lower():
                        jar_file = entry.name
                        break
        except PermissionError:
            # [TSK-BUG-B] 権限エラーを 403 + i18n キーへ変換 (Termux $HOME 外等)。
            raise HTTPException(403, detail="i18n:api.servers.dir_permission_denied") from None
        jar_file = jar_file or "server.jar"

    # EULA 状態確認 (bytes.decode errors="replace" で壊れた文字コードでも落ちない)。
    eula_accepted = False
    eula_path = directory / "eula.txt"
    if eula_path.is_file():
        try:
            eula_accepted = "eula=true" in eula_path.read_bytes().decode("utf-8", errors="replace").lower()
        except (PermissionError, OSError):
            pass

    # [TSK-05] Bedrock ではメモリ値を "" で保存する。
    max_memory_v, min_memory_v = _import_memory_values(stype, max_memory, min_memory)

    server = MinecraftServer(
        name=name,
        display_name=(display_name or "").strip() or name,
        server_type=stype,
        mc_version=mc_version,
        java_version=None,
        port=assigned_port,
        port_secondary=port_secondary,
        max_memory=max_memory_v,
        min_memory=min_memory_v,
        jvm_args="",
        jar_file=jar_file,
        # Bedrock は jar_file="" のため OS 既定の bedrock_server[.exe] へ正規化。
        launch_file=(_normalize_bedrock_launch("") if is_bedrock else jar_file),
        motd=(
            normalize_bedrock_server_name("A Minecraft Server powered by Sector-Tail")
            if is_bedrock
            else encode_java_motd_for_properties("A Minecraft Server powered by Sector-Tail", mc_version)
        ),
        auto_restart=False,
        directory=str(directory.resolve()),
        status="stopped",
        eula_accepted=eula_accepted,
        rcon_enabled=False,
    )
    db.add(server)
    await _log_audit(
        db,
        current_user,
        audit_action,
        name,
        detail=f"directory={directory}",
        ip=request.client.host if request.client else "",
        server_id=server.id,
    )
    await db.commit()
    await db.refresh(server)
    # 管理ポートを server.properties へ反映 (Bedrock は server-portv6 も同期)。
    _sync_server_properties_for(server, create=(stype not in ("velocity", "bungeecord")))
    if getattr(server, "rcon_password", ""):
        try:
            await db.commit()
        except Exception as e:  # noqa: BLE001
            logger.warning(f"RCON password persist failed for {server.id}: {e}")
    return server
