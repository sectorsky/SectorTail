"""[TSK-03 / TSK-04] サーバーインポート非同期ワーカーサービス (新規)。

ZIP アップロード / フォルダアップロードの重い処理 (展開・移送・DB 登録) を
リクエストハンドラから切り離し、BackgroundTasks で実行する。
進捗は TaskManager (task_type="import") 経由で通知センター / ServerCard /
TaskOverlay へ配信される。

設計上の注意:
  - routers/servers.py との循環 import を避けるため、router 側ヘルパー
    (_normalize_bedrock_launch / _sync_server_properties_for 等) は
    関数内で遅延 import する (呼び出し時点では router モジュールは
    ロード済みのため安全)。
  - OS 依存処理は core.platform_utils.is_termux() で分岐し、
    shutil.chown は一切使わない (Termux では uid が存在しないため)。
    subprocess も使用しない (ZIP 展開は zipfile のみ)。
  - パス操作は pathlib.Path のみ使用し、Windows / Ubuntu / Termux で
    同一に動作する。
"""
from __future__ import annotations

import asyncio
import logging
import os
import shutil
import stat
import tempfile
import time
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import select

from core.config import settings
from core.i18n_helper import _i18n_param
from core.platform_utils import is_termux
from services.path_safety import validate_archive_members
from services.task_manager import TaskManager

logger = logging.getLogger(__name__)

# ZIP 受信の上限バイト数 (2 GiB)。超過時は HTTP 413 + i18n:api.servers.zip_too_large。
MAX_ZIP_BYTES = 2 * 1024 * 1024 * 1024

# アップロード / 展開のチャンクサイズ (8 MiB)。メモリ常駐を防ぐ。
_CHUNK_SIZE = 8 * 1024 * 1024

# フォルダアップロードセッションの有効時間 (秒)。
_FOLDER_SESSION_TTL = 3600.0


# ──────────────────────────────────────────────
# ZIP メンバー名正規化 (Shift_JIS ZIP 対応)
# ──────────────────────────────────────────────

def _normalize_member_name(name: str) -> str:
    """ZIP 内のファイル名を正規化する。

    zipfile は UTF-8 フラグが無いエントリ名を CP437 でデコードするため、
    Windows (日本語環境) で作成された ZIP の日本語ファイル名が文字化けする。
    一度 raw bytes に戻して UTF-8 → CP932 (Shift_JIS 拡張) の順に
    再デコードを試みる。いずれも失敗した場合は元の名前をそのまま返す。
    """
    try:
        raw = name.encode("cp437")
    except UnicodeEncodeError:
        return name
    for enc in ("utf-8", "cp932"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return name


# ──────────────────────────────────────────────
# フォルダアップロード セッション管理 (インメモリ)
# ──────────────────────────────────────────────

@dataclass
class FolderUploadSession:
    """フォルダアップロード (start → upload × N → finalize) の進行状態。"""

    upload_id: str
    task_id: str
    staging_dir: Path
    params: Dict[str, Any]
    total_files: int = 0
    received: int = 0
    created_at: float = field(default_factory=time.time)


_FOLDER_UPLOADS: Dict[str, FolderUploadSession] = {}


def folder_staging_root() -> Path:
    """フォルダアップロードのステージングルートを返す (無ければ作成)。

    SERVERS_DIR と同一ファイルシステム上に置くことで、finalize 時の
    shutil.move が高速 (rename) に完了する。Termux で /data/data/... と
    外部 SD を跨ぐケースでもコピーへ縮退する実装のため安全。
    """
    root = Path(settings.SERVERS_DIR).resolve().parent / ".import-staging"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _gc_folder_sessions() -> None:
    """期限切れのセッションを回収し、ステージング残骸を削除する。"""
    now = time.time()
    expired = [
        uid for uid, s in _FOLDER_UPLOADS.items()
        if now - s.created_at > _FOLDER_SESSION_TTL
    ]
    for uid in expired:
        session = _FOLDER_UPLOADS.pop(uid, None)
        if session is None:
            continue
        try:
            TaskManager.error(
                session.task_id, "i18n:api.servers.folder_upload_expired"
            )
        except Exception:  # noqa: BLE001
            pass
        try:
            shutil.rmtree(session.staging_dir, ignore_errors=True)
        except Exception:  # noqa: BLE001
            pass


def folder_session_create(
    task_id: str, params: Dict[str, Any], total_files: int = 0
) -> FolderUploadSession:
    """新しいフォルダアップロードセッションを作成して返す。"""
    _gc_folder_sessions()
    upload_id = uuid.uuid4().hex
    staging_dir = folder_staging_root() / upload_id
    staging_dir.mkdir(parents=True, exist_ok=False)
    session = FolderUploadSession(
        upload_id=upload_id,
        task_id=task_id,
        staging_dir=staging_dir,
        params=params,
        total_files=max(0, int(total_files or 0)),
    )
    _FOLDER_UPLOADS[upload_id] = session
    return session


def folder_session_get(upload_id: str) -> Optional[FolderUploadSession]:
    """upload_id に対応する有効なセッションを返す (期限切れは None)。"""
    _gc_folder_sessions()
    return _FOLDER_UPLOADS.get(upload_id)


def folder_session_pop(upload_id: str) -> Optional[FolderUploadSession]:
    """セッションを取り出してレジストリから除去する (finalize 用)。"""
    _gc_folder_sessions()
    return _FOLDER_UPLOADS.pop(upload_id, None)


# ──────────────────────────────────────────────
# 共通: 展開 / 移送済みディレクトリの DB 登録
# ──────────────────────────────────────────────

async def _register_server_from_dir(
    *,
    directory: Path,
    params: Dict[str, Any],
    actor_name: str = "",
    actor_id: str = "",
) -> str:
    """既にファイルが配置済みのディレクトリを MinecraftServer として DB 登録する。

    ZIP インポート / フォルダインポートのバックグラウンドワーカーから
    呼ばれる共通登録処理。独立した DB セッション (AsyncSessionLocal) を
    開くため、呼び出し元のリクエストトランザクションに影響しない。

    Returns:
        登録されたサーバーの id。

    Raises:
        ValueError: 名前重複などの登録不可事由 (i18n: キー文字列を保持)。
    """
    # 遅延 import: routers.servers は本モジュールを import するため、
    # モジュール先頭で import すると循環する。呼び出し時点ではロード済み。
    from database import AsyncSessionLocal
    from models import MinecraftServer, AuditLog
    from routers.servers import (
        _normalize_bedrock_launch,
        _sync_server_properties_for,
        _next_java_port,
        _next_bedrock_port,
        ALLOWED_SERVER_TYPES,
    )
    from services.java_manager import get_required_java
    from services.server_properties import (
        encode_java_motd_for_properties,
        normalize_bedrock_server_name,
    )

    name = str(params.get("name") or "").strip()
    stype = str(params.get("server_type") or "vanilla").lower()
    mc_version = str(params.get("mc_version") or "").strip()
    is_bedrock = stype == "bedrock"

    if not name or stype not in ALLOWED_SERVER_TYPES:
        raise ValueError("i18n:api.servers.invalid_server_type?type=" + _i18n_param(stype))

    async with AsyncSessionLocal() as db:
        dup = await db.execute(
            select(MinecraftServer).where(MinecraftServer.name == name)
        )
        if dup.scalar_one_or_none():
            raise ValueError("i18n:api.servers.name_in_use?name=" + _i18n_param(name))

        result = await db.execute(select(MinecraftServer.port))
        used_ports = [row[0] for row in result.all()]
        port = params.get("port") or (
            _next_bedrock_port(used_ports) if is_bedrock else _next_java_port(used_ports)
        )
        port_secondary = params.get("port_secondary") or None

        # JAR 自動検出 (Bedrock には jar 概念が無いため空文字)
        jar_file = ""
        if not is_bedrock:
            try:
                for fname in os.listdir(directory):
                    if fname.endswith(".jar") and "installer" not in fname.lower():
                        jar_file = fname
                        break
            except (PermissionError, OSError) as exc:
                logger.warning("jar detection failed for %s: %s", directory, exc)
            jar_file = jar_file or "server.jar"

        # EULA 状態確認 (UTF-8 / 壊れたバイト列は置換して読む)
        eula_accepted = False
        eula_path = directory / "eula.txt"
        if eula_path.is_file():
            try:
                eula_accepted = "eula=true" in eula_path.read_bytes().decode(
                    "utf-8", errors="replace"
                ).lower()
            except (PermissionError, OSError) as exc:
                logger.warning("eula read failed for %s: %s", eula_path, exc)

        # [TSK-05] Bedrock では JVM メモリ指定は無意味のため空文字で保存する。
        if is_bedrock:
            max_memory_v = ""
            min_memory_v = ""
        else:
            max_memory_v = str(params.get("max_memory") or "2G")
            min_memory_v = str(params.get("min_memory") or "1G")

        java_ver = get_required_java(mc_version) if mc_version and not is_bedrock else 25
        server = MinecraftServer(
            name=name,
            display_name=str(params.get("display_name") or "") or name,
            server_type=stype,
            mc_version=mc_version,
            java_version=str(java_ver),
            port=int(port),
            port_secondary=port_secondary,
            max_memory=max_memory_v,
            min_memory=min_memory_v,
            jvm_args="",
            jar_file=jar_file,
            launch_file=(
                _normalize_bedrock_launch("") if is_bedrock else jar_file
            ),
            motd=(
                normalize_bedrock_server_name("A Minecraft Server powered by Sector-Tail")
                if is_bedrock
                else encode_java_motd_for_properties(
                    "A Minecraft Server powered by Sector-Tail", mc_version
                )
            ),
            auto_restart=False,
            directory=str(directory.resolve()),
            status="stopped",
            eula_accepted=eula_accepted,
            rcon_enabled=False,
        )
        db.add(server)
        if actor_id:
            db.add(AuditLog(
                user_id=actor_id,
                action=str(params.get("audit_action") or "server_import"),
                target=name,
                detail=f"directory={directory}",
                ip="",
                server_id=server.id,
            ))
        await db.commit()
        await db.refresh(server)

        # 管理ポートを server.properties へ反映 (Bedrock は server-portv6 も)。
        # 同期処理のためスレッドへ逃がしてイベントループをブロックしない。
        await asyncio.to_thread(_sync_server_properties_for, server, create=True)
        if getattr(server, "rcon_password", ""):
            try:
                await db.commit()
            except Exception as exc:  # noqa: BLE001
                logger.warning("RCON password persist failed for %s: %s", server.id, exc)
        return str(server.id)


# ──────────────────────────────────────────────
# [TSK-03] ZIP インポート ワーカー
# ──────────────────────────────────────────────

async def run_zip_import(
    task_id: str,
    tmp_zip_path: Path,
    params: Dict[str, Any],
    actor_name: str = "",
    actor_id: str = "",
) -> None:
    """一時保存済み ZIP を展開し、サーバーとして登録する (バックグラウンド)。

    フェーズ構成:
      1. tasks.phase_scanning    (sub 0-10)  : ZIP 検査 + Zip Slip 検証
      2. tasks.phase_extracting  (sub 10-90) : メンバー単位の進捗付き展開
      3. tasks.phase_registering (sub 90-100): EULA / JAR 検出 + DB 登録

    いずれのフェーズでも失敗時は作りかけの server_dir を _safe_rmtree 相当で
    回収し、TaskManager.error で i18n キー付きエラーを通知する。
    """
    from routers.servers import _safe_rmtree  # 遅延 import (循環回避)
    from services import server_notification_service as srvnotify

    name = str(params.get("name") or "").strip()
    server_dir = Path(settings.SERVERS_DIR).resolve() / name
    made_dir = False

    async def _fail(detail: str) -> None:
        if made_dir:
            try:
                await asyncio.to_thread(_safe_rmtree, str(server_dir))
            except Exception as exc:  # noqa: BLE001
                logger.warning("cleanup failed for %s: %s", server_dir, exc)
        TaskManager.error(task_id, detail)
        try:
            os.unlink(tmp_zip_path)
        except OSError:
            pass

    try:
        # ── フェーズ 1: スキャン + Zip Slip 検証 ─────────────────
        TaskManager.update(task_id, 2, detail="i18n:tasks.phase_scanning")
        try:
            zf = zipfile.ZipFile(tmp_zip_path)
        except zipfile.BadZipFile:
            await _fail("i18n:api.servers.invalid_zip")
            return

        with zf:
            raw_names = [m.filename for m in zf.infolist()]
            # Zip Slip 対策 (TSK-BUG-D): 展開前に必ず全メンバーを検証する。
            try:
                validate_archive_members(server_dir, [_normalize_member_name(n) for n in raw_names])
            except ValueError as exc:
                await _fail(
                    "i18n:api.servers.zip_unsafe_member?name=" + _i18n_param(exc)
                )
                return

            # ── フェーズ 2: 展開 (展開直前に makedirs — TSK-BUG-A) ──
            total_bytes = sum(max(1, m.file_size) for m in zf.infolist()) or 1
            extracted = 0
            server_dir.mkdir(parents=True, exist_ok=False)
            made_dir = True
            TaskManager.update(task_id, 10, detail="i18n:tasks.phase_extracting")
            for info in zf.infolist():
                member_name = _normalize_member_name(info.filename)
                # 検証済みのため resolve_within 相当の逸脱は起きないが、
                # 念のため結合は Path 演算のみで行う。
                dst = server_dir.joinpath(*Path(member_name).parts)
                if info.is_dir():
                    dst.mkdir(parents=True, exist_ok=True)
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, open(dst, "wb") as out:
                    while True:
                        chunk = src.read(_CHUNK_SIZE)
                        if not chunk:
                            break
                        out.write(chunk)
                # パーミッション反映。Termux では chown 禁止・chmod は 0o755 固定。
                try:
                    if is_termux():
                        os.chmod(dst, 0o755)
                    else:
                        mode = (info.external_attr >> 16) & 0o777
                        os.chmod(dst, mode or 0o644)
                except OSError:
                    # Windows では POSIX モードの一部が反映できない場合がある。
                    pass
                extracted += max(1, info.file_size)
                progress = 10 + int(extracted / total_bytes * 80)
                TaskManager.update(
                    task_id, min(90, progress), detail="i18n:tasks.phase_extracting"
                )

        # ── フェーズ 3: 登録 ─────────────────────────────────────
        TaskManager.update(task_id, 92, detail="i18n:tasks.phase_registering")
        try:
            await _register_server_from_dir(
                directory=server_dir, params=params,
                actor_name=actor_name, actor_id=actor_id,
            )
        except ValueError as exc:
            await _fail(str(exc))
            return

        TaskManager.done(task_id, "i18n:servers.import_done")
        try:
            await srvnotify.notify_server_event(
                srvnotify.EVENT_SERVER_CREATE,
                server_id=None,
                server_name=params.get("display_name") or name,
                actor=actor_name,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("import notification failed: %s", exc)
        try:
            os.unlink(tmp_zip_path)
        except OSError:
            pass
    except asyncio.CancelledError:
        await _fail("i18n:api.servers.extract_failed?error=" + _i18n_param("cancelled"))
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("zip import failed: %s", exc)
        await _fail("i18n:api.servers.extract_failed?error=" + _i18n_param(exc))


# ──────────────────────────────────────────────
# [TSK-04] フォルダインポート ワーカー
# ──────────────────────────────────────────────

async def run_folder_import(
    task_id: str,
    staging_dir: Path,
    params: Dict[str, Any],
    actor_name: str = "",
    actor_id: str = "",
) -> None:
    """ステージング済みフォルダを SERVERS_DIR へ移送して登録する。

    webkitdirectory 経由のアップロードでは相対パスの先頭に選択した
    フォルダ名が付くため、直下が単一ディレクトリのみの場合はそれを
    ルートとしてアンラップする。

    移送は同一 FS では shutil.move (rename) で高速に行い、
    跨ぐ場合 (Termux の /data/data と外部 SD 等) は copytree + 削除へ縮退。
    """
    from routers.servers import _safe_rmtree  # 遅延 import (循環回避)
    from services import server_notification_service as srvnotify

    name = str(params.get("name") or "").strip()
    server_dir = Path(settings.SERVERS_DIR).resolve() / name

    async def _fail(detail: str) -> None:
        try:
            shutil.rmtree(staging_dir, ignore_errors=True)
        except Exception:  # noqa: BLE001
            pass
        if server_dir.exists():
            try:
                await asyncio.to_thread(_safe_rmtree, str(server_dir))
            except Exception as exc:  # noqa: BLE001
                logger.warning("cleanup failed for %s: %s", server_dir, exc)
        TaskManager.error(task_id, detail)

    try:
        # ── フェーズ 1: ファイル配置 (moving) ────────────────────
        TaskManager.update(task_id, 5, detail="i18n:tasks.phase_moving")
        if server_dir.exists():
            await _fail(
                "i18n:api.servers.dir_exists?path=" + _i18n_param(server_dir)
            )
            return

        # 直下が単一ディレクトリのみならアンラップ (webkitdirectory のルート名)。
        try:
            children = list(staging_dir.iterdir())
        except (PermissionError, OSError) as exc:
            await _fail("i18n:api.servers.extract_failed?error=" + _i18n_param(exc))
            return
        source_root = staging_dir
        if len(children) == 1 and children[0].is_dir():
            source_root = children[0]

        try:
            await asyncio.to_thread(shutil.move, str(source_root), str(server_dir))
        except (OSError, shutil.Error):
            # FS 跨ぎ等で rename が失敗した場合はコピーへ縮退 (Termux 対策)。
            try:
                await asyncio.to_thread(
                    shutil.copytree, str(source_root), str(server_dir)
                )
                shutil.rmtree(source_root, ignore_errors=True)
            except Exception as exc:  # noqa: BLE001
                await _fail("i18n:api.servers.extract_failed?error=" + _i18n_param(exc))
                return
        # ステージング殻を除去
        shutil.rmtree(staging_dir, ignore_errors=True)
        TaskManager.update(task_id, 60, detail="i18n:tasks.phase_moving")

        # ── フェーズ 2: 登録 ─────────────────────────────────────
        TaskManager.update(task_id, 92, detail="i18n:tasks.phase_registering")
        try:
            await _register_server_from_dir(
                directory=server_dir, params=params,
                actor_name=actor_name, actor_id=actor_id,
            )
        except ValueError as exc:
            await _fail(str(exc))
            return

        TaskManager.done(task_id, "i18n:servers.import_done")
        try:
            await srvnotify.notify_server_event(
                srvnotify.EVENT_SERVER_CREATE,
                server_id=None,
                server_name=params.get("display_name") or name,
                actor=actor_name,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("import notification failed: %s", exc)
    except asyncio.CancelledError:
        await _fail("i18n:api.servers.extract_failed?error=" + _i18n_param("cancelled"))
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("folder import failed: %s", exc)
        await _fail("i18n:api.servers.extract_failed?error=" + _i18n_param(exc))
