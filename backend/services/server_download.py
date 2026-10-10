import asyncio
import io
import logging
import os
import platform
import re
import stat
import zipfile
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import httpx
from core.platform_utils import is_termux
from database import AsyncSessionLocal
from models import MinecraftServer

from services.java_manager import ensure_java

# NeoForge / Forge: ダウンロード・インストールの主要イベントを通知センター /
# 通知タブへ反映させるため、既存バックアップと同じ NotificationService を再利用する。
from services.notification_service import NotificationService
from services.task_manager import TaskManager

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────
# NeoForge 用ヘルパー (URL 規則 / version 抽出 / 通知発行)
# ──────────────────────────────────────────────────────────────────
NEOFORGE_MAVEN_BASE = "https://maven.neoforged.net/releases/net/neoforged/neoforge"


def _build_neoforge_installer_url(neoforge_version: str) -> str:
    """
    NeoForge installer jar のダウンロード URL を規則ベースで生成する。

        https://maven.neoforged.net/releases/net/neoforged/neoforge/<version>/neoforge-<version>-installer.jar

    URL 規則が将来変わった際にもここだけを見れば追跡できるよう、
    文字列組み立てはこの 1 箇所に集約している。
    """
    return f"{NEOFORGE_MAVEN_BASE}/{neoforge_version}/neoforge-{neoforge_version}-installer.jar"


def _extract_neoforge_version_from_server(server: MinecraftServer) -> Optional[str]:
    """
    server レコードから NeoForge version を取り出す。

    取得元の優先順:
        1. jar_file ("neoforge-21.1.95-installer.jar")
        2. jvm_args に "neoforge_version=21.1.95" の形で埋め込んだ値
    どちらも見つからなければ None。
    """
    m = re.search(
        r"neoforge-([\d.]+(?:-[A-Za-z0-9.]+)?)-installer\.jar",
        server.jar_file or "",
    )
    if m:
        return m.group(1)

    for part in (server.jvm_args or "").split():
        if part.startswith("neoforge_version="):
            return part.split("=", 1)[1] or None
    return None


def _i18n_message(key: str, **params: Any) -> str:
    """
    通知メッセージ用の i18n エンコード文字列を組み立てる。

    形式: ``i18n:<key>?param=value&...``
    NotificationCenter / 通知一覧ページの translateNotifText() がこの形式を
    解釈して、クライアントの表示言語 (ja_JP / en_US) でレンダリングする。
    """
    qs = urlencode({k: str(v) for k, v in params.items() if v is not None})
    return f"i18n:{key}" + (f"?{qs}" if qs else "")


async def _emit_server_setup_notification(
    *,
    server: MinecraftServer,
    status: str,
    progress: int,
    message: str,
    notif_id: Optional[str] = None,
    # 改修④: 全体進捗 (progress) に加えて「現在フェーズの内部進捗」を
    # detail JSON の sub_progress / sub_label_key として付与する。
    # UI (NotificationCenter / 通知一覧) は既にこのフィールドを描画可能。
    sub_progress: Optional[int] = None,
    sub_label_key: Optional[str] = None,
    clear_sub: bool = False,
) -> Optional[str]:
    """
    サーバー作成時のダウンロード/インストール状況を通知センターへ反映する。

    改修①②③: 通知は「1 サーバー作成 = 1 通知レコード」に統一する。
      - NeoForge / Forge は旧来「ダウンロード通知」「初期インストール通知」と
        2 通発行していたが、本関数が担う単一レコードへ集約した。
      - タイトル・本文はすべて ``i18n:<key>?params`` 形式で発行し、
        クライアント側の表示言語に追従させる (英語ハードコード排除)。
      - 進捗はダウンロードフェーズ (0〜60%) と初期セットアップフェーズ
        (60〜100%) に線形マッピングしてリアルタイム更新する (改修④)。
    """
    title = _i18n_message(
        "servers.server_setup_notif_title",
        server=server.display_name or server.name or "",
    )
    try:
        async with AsyncSessionLocal() as session:
            if notif_id is None:
                notif = await NotificationService.create(
                    session,
                    type="server",
                    title=title,
                    message=message,
                    server_id=str(server.id),
                )
                notif_id = notif.id
            await NotificationService.update(
                session,
                notif_id,
                progress=max(0, min(100, int(progress))),
                status=status,
                message=message,
                sub_progress=sub_progress,
                sub_label_key=sub_label_key,
                clear_sub=clear_sub,
            )
            return notif_id
    except Exception as exc:  # noqa: BLE001
        logger.warning("Server setup notification emit failed (%s/%s): %s", server.id, status, exc)
        return notif_id


async def _fetch_forge_versions(mc_version: str) -> Dict[str, Any]:
    meta_url = "https://files.minecraftforge.net/net/minecraftforge/forge/maven-metadata.json"
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            resp = await client.get(meta_url)
            resp.raise_for_status()
            data = resp.json()

        forge_builds: list[str] = data.get(mc_version, [])
        if not forge_builds:
            for key in data:
                if key.startswith(mc_version):
                    forge_builds = data[key]
                    break

        if not forge_builds:
            return {"latest": None, "recommended": None, "versions": []}

        promo_url = "https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json"
        latest_ver = recommended_ver = None
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                promo = (await client.get(promo_url)).json()
            promos = promo.get("promos", {})
            latest_ver = promos.get(f"{mc_version}-latest")
            recommended_ver = promos.get(f"{mc_version}-recommended")
        except ValueError:
            pass

        sorted_builds = sorted(
            forge_builds,
            key=lambda v: [int(x) for x in re.split(r"[.\-]", v) if x.isdigit()],
            reverse=True,
        )
        return {
            "latest": latest_ver,
            "recommended": recommended_ver,
            "versions": sorted_builds[:30],
        }
    except OSError as e:
        logger.warning(f"Failed to fetch Forge versions for {mc_version}: {e}")
        return {"latest": None, "recommended": None, "versions": []}


async def _fetch_bedrock_latest_version(
    client: httpx.AsyncClient,
) -> Optional[str]:
    import json as _json
    import platform as _platform
    import subprocess as _subprocess

    is_win = _platform.system().lower() == "windows"
    os_key = "windows" if is_win else "linux"
    GITHUB_JSON_URL = "https://raw.githubusercontent.com/Bedrock-OSS/BDS-Versions/main/versions.json"
    GITHUB_HEADERS = {
        "User-Agent": "SectorTail-Server-Manager/1.0",
        "Accept": "application/json,text/plain,*/*",
    }

    def _parse_version(json_data: dict) -> Optional[str]:
        try:
            os_section = json_data.get(os_key, {})
            if not isinstance(os_section, dict):
                return None
            stable = os_section.get("stable")
            if not stable:
                versions = os_section.get("versions", [])
                if isinstance(versions, list) and versions:
                    stable = versions[-1]
            if not stable:
                return None
            version_str = str(stable).strip()
            logger.info(f"Bedrock stable[{os_key}]: {version_str}")
            return version_str
        except Exception as _e:  # noqa: BLE001
            logger.warning(f"_parse_version error: {_e}")
            return None

    try:
        logger.info(f"Bedrock Phase1: httpx → {GITHUB_JSON_URL}")
        resp = await client.get(
            GITHUB_JSON_URL,
            headers=GITHUB_HEADERS,
            follow_redirects=True,
            timeout=20,
        )
        logger.info(f"Phase1: HTTP {resp.status_code}")
        if resp.status_code == 200:
            try:
                json_data = resp.json()
            except ValueError:
                json_data = {}
            version = _parse_version(json_data)
            if version:
                return version
            logger.warning("Phase1: JSON OK but no stable version found")
        else:
            logger.warning(f"Phase1: HTTP {resp.status_code}")
    except OSError as e:
        logger.warning(f"Phase1 failed: {type(e).__name__}: {e}")

    try:
        logger.info(f"Bedrock Phase2: curl → {GITHUB_JSON_URL}")
        curl_cmd = [
            "curl",
            "-s",
            "-L",
            "--max-time",
            "25",
            "-H",
            f"User-Agent: {GITHUB_HEADERS['User-Agent']}",
            "-H",
            f"Accept: {GITHUB_HEADERS['Accept']}",
            GITHUB_JSON_URL,
        ]
        loop = asyncio.get_event_loop()
        proc = await loop.run_in_executor(
            None,
            lambda: _subprocess.run(curl_cmd, capture_output=True, timeout=30),
        )
        if proc.returncode == 0:
            curl_output = proc.stdout.decode("utf-8", errors="replace")
            logger.info(f"Phase2: curl OK ({len(curl_output)} chars)")
            try:
                json_data = _json.loads(curl_output)
            except ValueError:
                json_data = {}
            version = _parse_version(json_data)
            if version:
                return version
            logger.warning("Phase2: JSON OK but no stable version found")
        else:
            stderr_out = proc.stderr.decode("utf-8", errors="replace")[:200]
            logger.warning(f"Phase2: curl exit {proc.returncode}: {stderr_out}")
    except FileNotFoundError:
        logger.warning("Phase2: curl not found")
    except OSError as e:
        logger.warning(f"Phase2 failed: {type(e).__name__}: {e}")

    logger.error(
        "Bedrock fetch failed: Phase1 (httpx) and Phase2 (curl) both failed. "
        f"Source: {GITHUB_JSON_URL}. "
        "Please provide a manual download URL."
    )
    return None


# ──────────────────────────────────────────────────────────────────
# 改修④: リアルタイム進捗ヘルパー
#   - ダウンロード進捗は 1% 刻みの更新が頻発するため、TaskManager への反映を
#     時間ベース (0.15s 毎) でスロットルしつつ「必ず変化のたびに細かく記録」する。
#   - 通知レコードは (全体進捗, フェーズ内進捗) の 2 層で更新する。
#     * インストーラ不要 (vanilla/paper/fabric/bedrock): DL 進捗を 1〜100 に直結。
#     * インストーラ必要 (forge/neoforge): DL = 1〜60%、install = 60〜100% に
#       線形マッピングする。これで 1% → 100% へのジャンプが解消される。
# ──────────────────────────────────────────────────────────────────
_DL_PROGRESS_MIN_INTERVAL = 0.15  # TaskManager 更新の最短間隔 (秒)


class _ProgressReporter:
    """
    チャンクループ内で呼ぶ進捗レポーター。

    TaskManager.update() を頻発させるとポーリング UI が追いつかず
    「1% → 100% に見える」ため、直前の通知から一定時間 (0.15s) 経過した
    タイミングのみ中間更新を流す。最後の 100% は必ず別途通知される前提。
    通知レコード (DB) 側も同じ値で同期させ、NotificationCenter の
    1.5s ポーリングでも滑らかに見えるようにする (改修④)。
    """

    def __init__(self, task_id: str, *, detail: str = "") -> None:
        self._task_id = task_id
        self._detail = detail
        self._last_emit = 0.0
        self._last_pct = -1

    def emit(self, pct: int, *, force: bool = False) -> None:
        pct = max(0, min(100, int(pct)))
        now = asyncio.get_event_loop().time()
        if not force and pct != 100 and (now - self._last_emit) < _DL_PROGRESS_MIN_INTERVAL:
            return
        if pct == self._last_pct:
            return
        self._last_pct = pct
        self._last_emit = now
        TaskManager.update(self._task_id, pct, self._detail)


def _installer_overall(downloaded_ratio: float) -> int:
    """forge / neoforge: ダウンロード進捗率 (0..1) → 全体進捗 1..60%。改修④"""
    return max(1, min(60, 1 + int(max(0.0, min(1.0, downloaded_ratio)) * 59)))


async def _download_jar_for_server(server: MinecraftServer, initial_task_id: str = "") -> bool:
    server_dir = server.directory
    mc_version = (server.mc_version or "").strip()
    server_type = server.server_type.lower()
    os.makedirs(server_dir, exist_ok=True)

    # 改修①②③: 作成〜ダウンロード〜初期セットアップまでを 1 つの通知で表現する。
    # タイトル/本文は i18n キー形式で発行し、UI 側の表示言語に追従させる。
    setup_notif_id: Optional[str] = await _emit_server_setup_notification(
        server=server,
        status="running",
        progress=1,
        message=_i18n_message(
            "servers.server_setup_preparing",
            server=server.display_name or server.name or "",
            type=server_type,
        ),
    )

    if initial_task_id:
        TaskManager.update(initial_task_id, 1, "i18n:servers.server_setup_preparing")

    async def _notify_progress(
        overall: int,
        message_key: str,
        *,
        sub_progress: Optional[int] = None,
        sub_label_key: Optional[str] = None,
        clear_sub: bool = False,
        **msg_params: Any,
    ) -> None:
        """setup_notif_id を伴う進捗更新の簡易ラッパ (改修④)。"""
        nonlocal setup_notif_id
        setup_notif_id = await _emit_server_setup_notification(
            server=server,
            status="running",
            progress=overall,
            message=_i18n_message(message_key, **msg_params),
            notif_id=setup_notif_id,
            sub_progress=sub_progress,
            sub_label_key=sub_label_key,
            clear_sub=clear_sub,
        )

    try:
        async with httpx.AsyncClient(
            timeout=300,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/122.0.0.0 Safari/537.36"
                ),
            },
        ) as client:
            if server_type == "paper":
                # Extract build number from jar_file if possible (e.g., paper-1.21.4-127.jar)
                build_num = None
                m = re.search(r"paper-[\d.]+-(.+?)\.jar", server.jar_file or "")
                if m and m.group(1).isdigit():
                    build_num = int(m.group(1))

                if not build_num:
                    # Fallback to latest build using v3 API
                    builds_url = f"https://fill.papermc.io/v3/projects/paper/versions/{mc_version}"
                    resp = await client.get(builds_url)
                    resp.raise_for_status()
                    builds_data = resp.json()
                    build_ids = builds_data.get("builds", [])
                    if not build_ids:
                        raise ValueError(f"Paper builds not found for {mc_version}")
                    build_num = sorted(build_ids, reverse=True)[0]

                # Get build details
                build_detail_url = f"https://fill.papermc.io/v3/projects/paper/versions/{mc_version}/builds/{build_num}"
                detail_resp = await client.get(build_detail_url)
                detail_resp.raise_for_status()
                build_detail = detail_resp.json()

                downloads = build_detail.get("downloads", {})
                dl_info = downloads.get("server:default", downloads.get("application", {}))
                dl_url = dl_info.get("url")

                if not dl_url:
                    raise ValueError(f"Download URL not found for Paper {mc_version} build {build_num}")

                jar_path = os.path.join(server_dir, server.jar_file)
                logger.info(f"Downloading Paper JAR (build {build_num}) → {jar_path}")
                task = TaskManager.create(
                    label=f"Paper {mc_version} build-{build_num}",
                    task_type="download",
                    server_id=server.id,
                    detail=dl_url,
                )
                await _notify_progress(
                    1,
                    "servers.server_setup_downloading",
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=mc_version,
                    sub_progress=0,
                    sub_label_key="tasks.phase_downloading",
                )
                reporter = _ProgressReporter(task.id, detail=dl_url)
                async with client.stream("GET", dl_url) as r:
                    r.raise_for_status()
                    total = int(r.headers.get("content-length", 0))
                    downloaded = 0
                    with open(jar_path, "wb") as f:
                        async for chunk in r.aiter_bytes(65536):
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total > 0:
                                pct = max(1, int(downloaded * 100 / total))
                                reporter.emit(pct)
                                # 改修④: 通知レコード側も同じペースで全体進捗を更新
                                await _notify_progress(
                                    max(1, pct),
                                    "servers.server_setup_downloading",
                                    server=server.display_name or server.name or "",
                                    type=server_type,
                                    version=mc_version,
                                    sub_progress=pct,
                                    sub_label_key="tasks.phase_downloading",
                                )
                TaskManager.done(task.id)

            elif server_type == "vanilla":
                manifest_url = "https://launchermeta.mojang.com/mc/game/version_manifest_v2.json"
                resp = await client.get(manifest_url)
                resp.raise_for_status()
                data = resp.json()
                versions = data.get("versions", [])
                ver_info = next((v for v in versions if v["id"] == mc_version), None)
                if not ver_info:
                    latest_release = data.get("latest", {}).get("release", "")
                    ver_info = next((v for v in versions if v["id"] == latest_release), None)
                if not ver_info:
                    raise ValueError(f"Version {mc_version} not found in Mojang manifest")
                ver_resp = await client.get(ver_info["url"])
                ver_resp.raise_for_status()
                dl_url = ver_resp.json()["downloads"]["server"]["url"]
                jar_path = os.path.join(server_dir, server.jar_file)
                logger.info(f"Downloading Vanilla JAR → {jar_path}")
                task = TaskManager.create(
                    label=f"Vanilla {mc_version}",
                    task_type="download",
                    server_id=server.id,
                    detail=dl_url,
                )
                await _notify_progress(
                    1,
                    "servers.server_setup_downloading",
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=mc_version,
                    sub_progress=0,
                    sub_label_key="tasks.phase_downloading",
                )
                reporter = _ProgressReporter(task.id, detail=dl_url)
                async with client.stream("GET", dl_url) as r:
                    r.raise_for_status()
                    total = int(r.headers.get("content-length", 0))
                    downloaded = 0
                    with open(jar_path, "wb") as f:
                        async for chunk in r.aiter_bytes(65536):
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total > 0:
                                pct = max(1, int(downloaded * 100 / total))
                                reporter.emit(pct)
                                await _notify_progress(
                                    max(1, pct),
                                    "servers.server_setup_downloading",
                                    server=server.display_name or server.name or "",
                                    type=server_type,
                                    version=mc_version,
                                    sub_progress=pct,
                                    sub_label_key="tasks.phase_downloading",
                                )
                TaskManager.done(task.id)

            elif server_type == "forge":
                # ──────────────────────────────────────────────────────────────
                # Forge ダウンロード + --installServer 実行
                #
                # 改修②: NeoForge と同様に「ダウンロード」「初期セットアップ」を
                # 1 つの通知レコードで表現する。進捗は
                #   ダウンロード: 1〜60% (実測バイト数から算出)
                #   初期セットアップ: 60〜100% (インストーラ出力のフェーズ推定)
                # にマッピングし、リアルタイムに更新する (改修④)。
                # ──────────────────────────────────────────────────────────────
                forge_version = (server.jvm_args or "").strip()
                m = re.search(r"(?:neo)?forge-[\d.]+-(.+?)-installer\.jar", server.jar_file or "")
                if m:
                    forge_version = m.group(1)

                if not forge_version:
                    fv = await _fetch_forge_versions(mc_version)
                    forge_version = (
                        fv.get("recommended") or fv.get("latest") or (fv["versions"][0] if fv["versions"] else None)
                    )
                if not forge_version:
                    raise ValueError(f"No Forge version found for MC {mc_version}")

                installer_name = f"forge-{mc_version}-{forge_version}-installer.jar"
                installer_url = (
                    f"https://maven.minecraftforge.net/net/minecraftforge/forge/"
                    f"{mc_version}-{forge_version}/"
                    f"{installer_name}"
                )
                installer_path = os.path.join(server_dir, installer_name)

                logger.info(f"Downloading Forge installer: {installer_url}")
                forge_task = TaskManager.create(
                    label=f"Forge {mc_version}-{forge_version}",
                    task_type="download",
                    server_id=server.id,
                    detail=installer_url,
                )
                TaskManager.update(forge_task.id, 1, installer_url)
                if initial_task_id and initial_task_id != forge_task.id:
                    TaskManager.done(initial_task_id)

                await _notify_progress(
                    1,
                    "servers.server_setup_downloading",
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=f"{mc_version}-{forge_version}",
                    sub_progress=0,
                    sub_label_key="tasks.phase_downloading",
                )
                reporter = _ProgressReporter(forge_task.id, detail=installer_url)
                async with client.stream("GET", installer_url) as forge_stream:
                    forge_stream.raise_for_status()
                    forge_total = int(forge_stream.headers.get("content-length", 0))
                    forge_downloaded = 0
                    with open(installer_path, "wb") as f:
                        async for chunk in forge_stream.aiter_bytes(65536):
                            f.write(chunk)
                            forge_downloaded += len(chunk)
                            if forge_total > 0:
                                ratio = forge_downloaded / forge_total
                                # 改修④: タスク表示は実測 %、通知は 1〜60% にマッピング
                                reporter.emit(max(1, int(ratio * 100)))
                                dl_pct = max(1, int(ratio * 100))
                                await _notify_progress(
                                    _installer_overall(ratio),
                                    "servers.server_setup_downloading",
                                    server=server.display_name or server.name or "",
                                    type=server_type,
                                    version=f"{mc_version}-{forge_version}",
                                    sub_progress=dl_pct,
                                    sub_label_key="tasks.phase_downloading",
                                )
                reporter.emit(100, force=True)
                TaskManager.done(forge_task.id)

                install_task = TaskManager.create(
                    label=f"Forge {mc_version}-{forge_version}",
                    task_type="install",
                    server_id=server.id,
                    detail="i18n:tasks.phase_installing",
                )
                TaskManager.update(install_task.id, 1, "i18n:tasks.phase_installing")

                # Forgeインストーラー実行時もバージョンを正しく判定してJava 25を要求する
                java_ver_to_use = mc_version
                if (mc_version and mc_version.startswith("26.")) or (forge_version and forge_version.startswith("26.")):
                    java_ver_to_use = "26.1"

                await _notify_progress(
                    60,
                    "servers.server_setup_installing",
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=f"{mc_version}-{forge_version}",
                    sub_progress=0,
                    sub_label_key="tasks.phase_installing",
                )
                java_path = await ensure_java(java_ver_to_use)

                # 環境変数を設定して、インストーラー実行時も指定の Java を使うようにする
                env = os.environ.copy()
                if java_path and java_path != "java":
                    java_bin_dir = os.path.dirname(java_path)
                    java_home_dir = os.path.dirname(java_bin_dir)
                    env["JAVA_HOME"] = java_home_dir

                    path_key = "PATH"
                    for k in env.keys():
                        if k.upper() == "PATH":
                            path_key = k
                            break
                    env[path_key] = f"{java_bin_dir}{os.pathsep}{env.get(path_key, '')}"

                logger.info(f"Running Forge --installServer in {server_dir} with Java {java_path}")
                proc = await asyncio.create_subprocess_exec(
                    java_path,
                    "-jar",
                    installer_name,
                    "--installServer",
                    cwd=server_dir,
                    env=env,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                )

                # 改修④: インストーラの出力行数から擬似的にフェーズ内進捗を推定し、
                # 60〜95% の範囲で少しずつ前進させる (出力が停滞しても上限で待機)。
                install_lines = 0
                install_last_pct = -1

                async def _read_install_output():
                    nonlocal install_lines, install_last_pct
                    while True:
                        line = await proc.stdout.readline()
                        if not line:
                            break
                        decoded = line.decode(errors="replace").strip()
                        if decoded:
                            install_lines += 1
                            sub_pct = min(95, int(install_lines * 2))
                            TaskManager.update(install_task.id, max(1, sub_pct), decoded[:60])
                            # 改修④: 通知レコードの更新は 2% 変化毎にスロットル
                            # (1 行ごとに DB 更新するとインストーラの大量出力で遅延する)
                            if sub_pct - install_last_pct >= 2:
                                install_last_pct = sub_pct
                                await _notify_progress(
                                    60 + int(sub_pct * 0.35),
                                    "servers.server_setup_installing",
                                    server=server.display_name or server.name or "",
                                    type=server_type,
                                    version=f"{mc_version}-{forge_version}",
                                    sub_progress=sub_pct,
                                    sub_label_key="tasks.phase_installing",
                                )

                await asyncio.gather(_read_install_output(), proc.wait())

                if proc.returncode != 0:
                    logger.error(f"Forge installer failed (rc={proc.returncode})")
                    TaskManager.error(install_task.id, f"exit code: {proc.returncode}")
                    await _emit_server_setup_notification(
                        server=server,
                        status="failed",
                        progress=0,
                        message=_i18n_message(
                            "servers.server_setup_install_failed",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            reason=f"exit code: {proc.returncode}",
                        ),
                        notif_id=setup_notif_id,
                        clear_sub=True,
                    )
                    return False

                run_script_win = os.path.join(server_dir, "run.bat")
                run_script_linux = os.path.join(server_dir, "run.sh")
                libraries_dir = os.path.join(server_dir, "libraries")

                has_run_script = os.path.isfile(run_script_win) or os.path.isfile(run_script_linux)
                has_libraries = os.path.isdir(libraries_dir)

                if not has_run_script and not has_libraries:
                    logger.error(
                        f"Forge installer ran but neither run script nor libraries dir found. "
                        f"Installation may have failed. Contents: {os.listdir(server_dir)}"
                    )
                    await _emit_server_setup_notification(
                        server=server,
                        status="failed",
                        progress=0,
                        message=_i18n_message(
                            "servers.server_setup_install_failed",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            reason="artifacts_missing",
                        ),
                        notif_id=setup_notif_id,
                        clear_sub=True,
                    )
                    return False

                if os.path.isfile(run_script_linux):
                    try:
                        st = os.stat(run_script_linux)
                        os.chmod(run_script_linux, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
                        logger.info(f"chmod +x applied to {run_script_linux}")
                    except OSError as e:
                        logger.warning(f"chmod failed: {e}")

                logger.info(
                    f"Forge server setup complete at {server_dir} "
                    f"(run_script={has_run_script}, libraries={has_libraries})"
                )
                TaskManager.update(install_task.id, 100, "i18n:tasks.status_done")
                TaskManager.done(install_task.id)
                await _emit_server_setup_notification(
                    server=server,
                    status="success",
                    progress=100,
                    message=_i18n_message(
                        "servers.server_setup_completed",
                        server=server.display_name or server.name or "",
                        type=server_type,
                        version=f"{mc_version}-{forge_version}",
                    ),
                    notif_id=setup_notif_id,
                    clear_sub=True,
                )
                return True

            elif server_type == "neoforge":
                # ──────────────────────────────────────────────────────────────
                # NeoForge ダウンロード + --installServer 実行
                #
                # 改修①: 旧来は「ダウンロード通知」と「初期インストール通知」の
                # 2 通を発行していたが、_emit_server_setup_notification の
                # 1 通知に統一した (タイトルが途中で切り替わらないため UX が安定)。
                #
                # 進捗マッピング (改修④):
                #   ダウンロード: 1〜60% (実測バイト数)
                #   初期セットアップ: 60〜100% (インストーラ出力から推定)
                #
                # Forge とパスや URL 規則が異なるため専用分岐として実装する。
                # ただし「Java 解決」「サブプロセス起動」「TaskManager 進捗」
                # 「認証を含む HTTP クライアント」は上位の共通処理をそのまま使う。
                # ──────────────────────────────────────────────────────────────
                neoforge_version = _extract_neoforge_version_from_server(server)
                if not neoforge_version:
                    msg = (
                        "NeoForge version is not specified. Expected jar_file "
                        "'neoforge-<version>-installer.jar' or jvm_args "
                        "'neoforge_version=<version>'."
                    )
                    await _emit_server_setup_notification(
                        server=server,
                        status="failed",
                        progress=0,
                        message=_i18n_message(
                            "servers.server_setup_failed",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            reason="version_missing",
                        ),
                        notif_id=setup_notif_id,
                        clear_sub=True,
                    )
                    raise ValueError(msg)

                installer_name = f"neoforge-{neoforge_version}-installer.jar"
                installer_url = _build_neoforge_installer_url(neoforge_version)
                installer_path = os.path.join(server_dir, installer_name)
                installer_tmp = installer_path + ".part"

                logger.info(f"Downloading NeoForge installer: {installer_url}")

                # ── ダウンロード開始: TaskManager + 統一通知 ──
                neoforge_dl_task = TaskManager.create(
                    label=f"NeoForge {neoforge_version}",
                    task_type="download",
                    server_id=server.id,
                    detail=installer_url,
                )
                TaskManager.update(neoforge_dl_task.id, 1, installer_url)
                if initial_task_id and initial_task_id != neoforge_dl_task.id:
                    TaskManager.done(initial_task_id)

                await _notify_progress(
                    1,
                    "servers.server_setup_downloading",
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=neoforge_version,
                    sub_progress=0,
                    sub_label_key="tasks.phase_downloading",
                )
                reporter = _ProgressReporter(neoforge_dl_task.id, detail=installer_url)

                try:
                    async with client.stream("GET", installer_url) as nf_stream:
                        nf_stream.raise_for_status()
                        nf_total = int(nf_stream.headers.get("content-length", 0))
                        nf_downloaded = 0
                        # 部分保存を避けるため .part に書き、成功時に rename する
                        with open(installer_tmp, "wb") as f:
                            async for chunk in nf_stream.aiter_bytes(65536):
                                f.write(chunk)
                                nf_downloaded += len(chunk)
                                if nf_total > 0:
                                    ratio = nf_downloaded / nf_total
                                    dl_pct = max(1, int(ratio * 100))
                                    reporter.emit(dl_pct)
                                    await _notify_progress(
                                        _installer_overall(ratio),
                                        "servers.server_setup_downloading",
                                        server=server.display_name or server.name or "",
                                        type=server_type,
                                        version=neoforge_version,
                                        sub_progress=dl_pct,
                                        sub_label_key="tasks.phase_downloading",
                                    )
                    if nf_downloaded <= 0:
                        raise ValueError("Downloaded installer is empty")
                    os.replace(installer_tmp, installer_path)
                    reporter.emit(100, force=True)
                except Exception as dl_exc:  # noqa: BLE001
                    # 中途ファイルをクリーンアップ
                    try:
                        if os.path.exists(installer_tmp):
                            os.remove(installer_tmp)
                    except ValueError:
                        pass
                    TaskManager.error(neoforge_dl_task.id, str(dl_exc)[:200])
                    await _emit_server_setup_notification(
                        server=server,
                        status="failed",
                        progress=0,
                        message=_i18n_message(
                            "servers.server_setup_download_failed",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            reason=str(dl_exc)[:120],
                        ),
                        notif_id=setup_notif_id,
                        clear_sub=True,
                    )
                    raise

                TaskManager.done(neoforge_dl_task.id)

                # ── --installServer 実行 (統一通知の 60〜100% として報告) ──
                nf_install_task = TaskManager.create(
                    label=f"NeoForge {neoforge_version}",
                    task_type="install",
                    server_id=server.id,
                    detail="i18n:tasks.phase_installing",
                )
                TaskManager.update(nf_install_task.id, 1, "i18n:tasks.phase_installing")

                await _notify_progress(
                    60,
                    "servers.server_setup_installing",
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=neoforge_version,
                    sub_progress=0,
                    sub_label_key="tasks.phase_installing",
                )

                # Java 解決: 既存ロジックを再利用する。
                # NeoForge は Minecraft 1.20.2+ / Java 21+ 要求のため、mc_version をそのまま渡し
                # get_required_java の map に任せる。
                java_ver_to_use = mc_version or "1.20.2"
                try:
                    java_path = await ensure_java(java_ver_to_use)
                except Exception as java_exc:  # noqa: BLE001
                    TaskManager.error(nf_install_task.id, f"java resolve failed: {java_exc}")
                    await _emit_server_setup_notification(
                        server=server,
                        status="failed",
                        progress=0,
                        message=_i18n_message(
                            "servers.server_setup_install_failed",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            reason=f"java_resolve: {java_exc}"[:120],
                        ),
                        notif_id=setup_notif_id,
                        clear_sub=True,
                    )
                    raise

                # Java 環境変数 (Forge 実装と同じパターン)
                env = os.environ.copy()
                if java_path and java_path != "java":
                    java_bin_dir = os.path.dirname(java_path)
                    java_home_dir = os.path.dirname(java_bin_dir)
                    env["JAVA_HOME"] = java_home_dir
                    path_key = "PATH"
                    for k in env.keys():
                        if k.upper() == "PATH":
                            path_key = k
                            break
                    env[path_key] = f"{java_bin_dir}{os.pathsep}{env.get(path_key, '')}"

                logger.info(f"Running NeoForge --installServer in {server_dir} with Java {java_path}")
                try:
                    proc = await asyncio.create_subprocess_exec(
                        java_path,
                        "-jar",
                        installer_name,
                        "--installServer",
                        cwd=server_dir,
                        env=env,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.STDOUT,
                    )
                except Exception as spawn_exc:  # noqa: BLE001
                    TaskManager.error(nf_install_task.id, f"spawn failed: {spawn_exc}")
                    await _emit_server_setup_notification(
                        server=server,
                        status="failed",
                        progress=0,
                        message=_i18n_message(
                            "servers.server_setup_install_failed",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            reason=f"installer_spawn: {spawn_exc}"[:120],
                        ),
                        notif_id=setup_notif_id,
                        clear_sub=True,
                    )
                    raise

                # 改修④: インストーラ出力の行数からフェーズ内進捗を推定して
                # 60〜95% を少しずつ前進させる (Forge と同じロジック)。
                nf_install_lines = 0
                nf_install_last_pct = -1

                async def _read_nf_install_output():
                    nonlocal nf_install_lines, nf_install_last_pct
                    while True:
                        line = await proc.stdout.readline()
                        if not line:
                            break
                        decoded = line.decode(errors="replace").strip()
                        if decoded:
                            nf_install_lines += 1
                            sub_pct = min(95, int(nf_install_lines * 2))
                            TaskManager.update(nf_install_task.id, max(1, sub_pct), decoded[:60])
                            # 改修④: 通知レコードの更新は 2% 変化毎にスロットル
                            if sub_pct - nf_install_last_pct >= 2:
                                nf_install_last_pct = sub_pct
                                await _notify_progress(
                                    60 + int(sub_pct * 0.35),
                                    "servers.server_setup_installing",
                                    server=server.display_name or server.name or "",
                                    type=server_type,
                                    version=neoforge_version,
                                    sub_progress=sub_pct,
                                    sub_label_key="tasks.phase_installing",
                                )

                await asyncio.gather(_read_nf_install_output(), proc.wait())

                if proc.returncode != 0:
                    logger.error(f"NeoForge installer failed (rc={proc.returncode})")
                    TaskManager.error(nf_install_task.id, f"exit code: {proc.returncode}")
                    await _emit_server_setup_notification(
                        server=server,
                        status="failed",
                        progress=0,
                        message=_i18n_message(
                            "servers.server_setup_install_failed",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            reason=f"exit code: {proc.returncode}",
                        ),
                        notif_id=setup_notif_id,
                        clear_sub=True,
                    )
                    return False

                # ── 成功判定 (exit code だけでなく生成物も見る) ──
                run_script_win = os.path.join(server_dir, "run.bat")
                run_script_linux = os.path.join(server_dir, "run.sh")
                user_jvm_args = os.path.join(server_dir, "user_jvm_args.txt")
                libraries_dir = os.path.join(server_dir, "libraries")

                has_run_script = os.path.isfile(run_script_win) or os.path.isfile(run_script_linux)
                has_libraries = os.path.isdir(libraries_dir)
                has_user_jvm_args = os.path.isfile(user_jvm_args)

                # NeoForge の公式ドキュメント上、--installServer 実行後は
                # run.sh / run.bat / user_jvm_args.txt が生成される。
                # libraries/net/neoforged/neoforge/<version>/unix_args.txt も同時に生成されるため
                # チェックされる。
                if not (has_run_script or has_user_jvm_args) and not has_libraries:
                    logger.error(
                        f"NeoForge installer ran but expected artifacts not found. Contents: {os.listdir(server_dir)}"
                    )
                    await _emit_server_setup_notification(
                        server=server,
                        status="failed",
                        progress=0,
                        message=_i18n_message(
                            "servers.server_setup_install_failed",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            reason="artifacts_missing",
                        ),
                        notif_id=setup_notif_id,
                        clear_sub=True,
                    )
                    return False

                # Linux では run.sh に実行権を付ける (Forge と同様)
                if os.path.isfile(run_script_linux):
                    try:
                        st = os.stat(run_script_linux)
                        os.chmod(
                            run_script_linux,
                            st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH,
                        )
                        logger.info(f"chmod +x applied to {run_script_linux}")
                    except OSError as e:
                        logger.warning(f"chmod failed: {e}")

                logger.info(
                    f"NeoForge server setup complete at {server_dir} "
                    f"(run_script={has_run_script}, libraries={has_libraries}, "
                    f"user_jvm_args={has_user_jvm_args})"
                )
                TaskManager.update(nf_install_task.id, 100, "i18n:tasks.status_done")
                TaskManager.done(nf_install_task.id)

                await _emit_server_setup_notification(
                    server=server,
                    status="success",
                    progress=100,
                    message=_i18n_message(
                        "servers.server_setup_completed",
                        server=server.display_name or server.name or "",
                        type=server_type,
                        version=neoforge_version,
                    ),
                    notif_id=setup_notif_id,
                    clear_sub=True,
                )
                return True

            elif server_type == "fabric":

                def _parse_fabric_args(jvm_args_str: str):
                    loader = installer = None
                    for part in (jvm_args_str or "").split():
                        if part.startswith("fabric_loader="):
                            loader = part.split("=", 1)[1]
                        elif part.startswith("fabric_installer="):
                            installer = part.split("=", 1)[1]
                    return loader, installer

                # [改修③] 専用カラム (fabric_loader_version / fabric_installer_version) を優先し、
                # 無ければ旧バージョン後方互換として jvm_args から後読みする。
                fabric_loader_ver = getattr(server, "fabric_loader_version", "") or ""
                fabric_installer_ver = getattr(server, "fabric_installer_version", "") or ""
                if not fabric_loader_ver or not fabric_installer_ver:
                    _fb_loader, _fb_installer = _parse_fabric_args(server.jvm_args)
                    fabric_loader_ver = fabric_loader_ver or _fb_loader or ""
                    fabric_installer_ver = fabric_installer_ver or _fb_installer or ""

                if not fabric_loader_ver:
                    try:
                        r = await client.get(
                            f"https://meta.fabricmc.net/v2/versions/loader/{mc_version}",
                            timeout=15,
                        )
                        r.raise_for_status()
                        loaders = r.json()
                        if loaders:
                            fabric_loader_ver = loaders[0]["loader"]["version"]
                    except Exception as ex:  # noqa: BLE001
                        logger.warning(f"Fabric loader list error: {ex}")

                if not fabric_installer_ver:
                    try:
                        r = await client.get(
                            "https://meta.fabricmc.net/v2/versions/installer",
                            timeout=15,
                        )
                        r.raise_for_status()
                        installers = r.json()
                        if installers:
                            fabric_installer_ver = installers[0]["version"]
                    except Exception as ex:  # noqa: BLE001
                        logger.warning(f"Fabric installer list error: {ex}")

                if not fabric_loader_ver or not fabric_installer_ver:
                    raise ValueError(
                        f"Could not resolve Fabric versions for MC {mc_version}: "
                        f"loader={fabric_loader_ver!r} installer={fabric_installer_ver!r}"
                    )

                fabric_jar_url = (
                    f"https://meta.fabricmc.net/v2/versions/loader"
                    f"/{mc_version}/{fabric_loader_ver}/{fabric_installer_ver}/server/jar"
                )
                logger.info(f"Downloading Fabric server jar from: {fabric_jar_url}")
                task_fab = TaskManager.create(
                    label=f"Fabric {mc_version} loader-{fabric_loader_ver}",
                    task_type="download",
                    server_id=server.id,
                    detail=fabric_jar_url,
                )
                await _notify_progress(
                    1,
                    "servers.server_setup_downloading",
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=f"{mc_version} loader-{fabric_loader_ver}",
                    sub_progress=0,
                    sub_label_key="tasks.phase_downloading",
                )
                reporter = _ProgressReporter(task_fab.id, detail=fabric_jar_url)
                async with client.stream("GET", fabric_jar_url, timeout=120) as r_fab:
                    r_fab.raise_for_status()
                    total_fab = int(r_fab.headers.get("content-length", 0))
                    downloaded_fab = 0
                    target_jar = os.path.join(server_dir, server.jar_file or "fabric-server.jar")
                    with open(target_jar, "wb") as fh:
                        async for chunk in r_fab.aiter_bytes(65536):
                            fh.write(chunk)
                            downloaded_fab += len(chunk)
                            if total_fab > 0:
                                pct = max(1, int(downloaded_fab * 100 / total_fab))
                                reporter.emit(pct)
                                await _notify_progress(
                                    max(1, pct),
                                    "servers.server_setup_downloading",
                                    server=server.display_name or server.name or "",
                                    type=server_type,
                                    version=f"{mc_version} loader-{fabric_loader_ver}",
                                    sub_progress=pct,
                                    sub_label_key="tasks.phase_downloading",
                                )
                reporter.emit(100, force=True)
                TaskManager.done(task_fab.id)
                logger.info(f"Fabric server jar saved → {target_jar}")

                for d in ["mods", "config"]:
                    os.makedirs(os.path.join(server_dir, d), exist_ok=True)

                with open(os.path.join(server_dir, ".fabric_versions"), "w") as fh:
                    fh.write(f"{mc_version},{fabric_loader_ver},{fabric_installer_ver}\n")

                # [改修③] 解決した Fabric バージョンを専用カラムへ永続化し、
                # jvm_args にメタ情報が残らないようにする。
                try:
                    server.fabric_loader_version = fabric_loader_ver
                    server.fabric_installer_version = fabric_installer_ver
                    # jvm_args からメタトークンを除去してクリーン化
                    server.jvm_args = " ".join(
                        t
                        for t in (server.jvm_args or "").split()
                        if not t.startswith(("fabric_loader=", "fabric_installer="))
                    )
                    async with AsyncSessionLocal() as session:
                        from sqlalchemy import update as _sa_update

                        await session.execute(
                            _sa_update(MinecraftServer)
                            .where(MinecraftServer.id == server.id)
                            .values(
                                fabric_loader_version=fabric_loader_ver,
                                fabric_installer_version=fabric_installer_ver,
                                jvm_args=server.jvm_args,
                            )
                        )
                        await session.commit()
                except Exception as _persist_exc:  # noqa: BLE001
                    logger.warning(f"Fabric meta persist failed: {_persist_exc}")

                logger.info(
                    f"Fabric server setup complete at {server_dir} "
                    f"(mc={mc_version} loader={fabric_loader_ver} installer={fabric_installer_ver})"
                )

            elif server_type == "bedrock":
                # [今回追加] Termux (Android) 対応:
                #   公式 Bedrock Dedicated Server は x86_64 / glibc 前提の Linux バイナリ
                #   のみ配布されており、ARM + bionic libc の Termux では実行できない。
                #   ダウンロードだけ通して後で起動失敗、という UX を避けるため、
                #   ここで早期に明確なエラーを返す。
                if is_termux():
                    # [TSK-02/i18n] ハードコード日本語を廃止し i18n キー形式へ置換。
                    raise ValueError(_i18n_message("api.servers.bedrock_not_supported_termux"))
                is_win = platform.system().lower() == "windows"

                _manual_url = None
                for _part in (server.jvm_args or "").split():
                    if _part.startswith("bedrock_manual_url="):
                        _manual_url = _part.split("=", 1)[1]
                        break

                if _manual_url:
                    dl_url = _manual_url
                    _m = re.search(r"bedrock-server-([\d.]+)\.zip", dl_url)
                    bedrock_version = _m.group(1) if _m else "manual"
                    logger.info(f"Bedrock: using manual URL: {dl_url}")
                else:
                    bedrock_version = await _fetch_bedrock_latest_version(client)
                    if not bedrock_version:
                        # [TSK-02/i18n] ハードコード英語を廃止し i18n キー形式へ置換。
                        raise ValueError(_i18n_message("api.servers.bedrock_manual_url_failed"))
                    if is_win:
                        dl_url = f"https://www.minecraft.net/bedrockdedicatedserver/bin-win/bedrock-server-{bedrock_version}.zip"
                    else:
                        dl_url = f"https://www.minecraft.net/bedrockdedicatedserver/bin-linux/bedrock-server-{bedrock_version}.zip"

                logger.info(f"Downloading Bedrock server ZIP (v{bedrock_version}) → {server_dir}")
                task = TaskManager.create(
                    label=f"Bedrock {bedrock_version or 'latest'}",
                    task_type="download",
                    server_id=server.id,
                    detail=dl_url,
                )
                TaskManager.update(task.id, 5, dl_url)
                await _notify_progress(
                    1,
                    "servers.server_setup_downloading",
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=bedrock_version,
                    sub_progress=0,
                    sub_label_key="tasks.phase_downloading",
                )
                reporter = _ProgressReporter(task.id, detail=dl_url)
                async with client.stream("GET", dl_url) as r:
                    r.raise_for_status()
                    total = int(r.headers.get("content-length", 0))
                    downloaded = 0
                    chunks_list = []
                    async for chunk in r.aiter_bytes(65536):
                        chunks_list.append(chunk)
                        downloaded += len(chunk)
                        if total > 0:
                            ratio = downloaded / total
                            # Bedrock は展開フェーズが残るため DL 側は 5〜80% に留める (改修④)
                            pct = max(5, int(5 + ratio * 75))
                            reporter.emit(pct)
                            await _notify_progress(
                                pct,
                                "servers.server_setup_downloading",
                                server=server.display_name or server.name or "",
                                type=server_type,
                                version=bedrock_version,
                                sub_progress=max(1, int(ratio * 100)),
                                sub_label_key="tasks.phase_downloading",
                            )
                resp_content = b"".join(chunks_list)
                reporter.emit(80, force=True)

                class _FakeResp:
                    content = resp_content
                    headers = r.headers
                    url = r.url

                resp = _FakeResp()

                if not bedrock_version:
                    for src in [str(resp.url), resp.headers.get("content-disposition", "")]:
                        m = re.search(r"bedrock-server-([\d.]+)\.zip", src)
                        if m:
                            bedrock_version = m.group(1)
                            break

                TaskManager.update(task.id, 82, "i18n:tasks.phase_extracting")
                await _notify_progress(
                    82,
                    "servers.server_setup_extracting",
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=bedrock_version,
                    sub_progress=0,
                    sub_label_key="tasks.phase_extracting",
                )

                def _extract_bedrock_zip(content_bytes, dest_dir, task_id):
                    with zipfile.ZipFile(io.BytesIO(content_bytes)) as zf:
                        members = zf.infolist()
                        total = len(members)
                        current = 0
                        for member in members:
                            zf.extract(member, dest_dir)
                            current += 1
                            if current % max(1, total // 20) == 0:
                                pct = 82 + int((current / total) * 16)
                                TaskManager.update(task_id, pct, "i18n:tasks.phase_extracting")

                await asyncio.to_thread(_extract_bedrock_zip, resp.content, server_dir, task.id)

                # [TSK-01] ZIP 展開で上書きされた管理値 (server-port / server-portv6 /
                # server-name) を DB → properties の順方向同期で再適用する。
                # Bedrock 公式 ZIP には既定値 (server-port=19132 / server-portv6=19133)
                # の server.properties が同梱されており、zf.extract が作成時に生成した
                # 管理値入りファイルを無条件で上書きするため、展開直後に再同期が必須。
                # create=False とし「展開された実ファイルへの部分書き換えのみ」に留める
                # (コメント・他設定行を破壊しない既存ロジックをそのまま利用)。
                # 手動 URL 版配布物に server.properties が含まれない場合は create=True
                # 相当のフォールバックで生成する。
                try:
                    from services.server_properties import sync_server_properties

                    _props_exist = os.path.isfile(os.path.join(server_dir, "server.properties"))
                    sync_server_properties(server, create=not _props_exist)
                    logger.info(
                        f"Re-synced server.properties after Bedrock ZIP extraction "
                        f"(server={getattr(server, 'name', '')}, create={not _props_exist})"
                    )
                except Exception as _sync_exc:  # noqa: BLE001
                    # 同期失敗は起動フローを阻害しない (起動前同期が別途存在する)
                    logger.warning(f"Post-extraction properties sync failed: {_sync_exc}")

                TaskManager.update(task.id, 99, "i18n:tasks.phase_finalizing")
                await _notify_progress(
                    99,
                    "servers.server_setup_extracting",
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=bedrock_version,
                    sub_progress=100,
                    sub_label_key="tasks.phase_extracting",
                )

                if not is_win:
                    exe_path = os.path.join(server_dir, "bedrock_server")
                    if os.path.exists(exe_path):
                        st = os.stat(exe_path)
                        os.chmod(exe_path, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
                        logger.info(f"chmod +x applied: {exe_path}")

                if bedrock_version:
                    with open(os.path.join(server_dir, ".bedrock_version"), "w") as vf:
                        vf.write(bedrock_version)

                logger.info(f"Bedrock server ready at {server_dir} (v{bedrock_version})")
                if "task" in locals():
                    TaskManager.update(task.id, 100, "i18n:tasks.status_done")
                    TaskManager.done(task.id)

            else:
                raise ValueError(f"Unknown server type: {server_type}")

        if initial_task_id:
            t_init = TaskManager.get(initial_task_id)
            if t_init and t_init.status == "running":
                TaskManager.done(initial_task_id)

        logger.info(f"Download complete: {server_dir}")
        await _emit_server_setup_notification(
            server=server,
            status="success",
            progress=100,
            message=_i18n_message(
                "servers.server_setup_completed",
                server=server.display_name or server.name or "",
                type=server_type,
                version=mc_version,
            ),
            notif_id=setup_notif_id,
            clear_sub=True,
        )
        return True
    except OSError as e:
        logger.error(f"Download failed for server {server.id}: {e}")
        for t in TaskManager.list_all():
            if str(t.server_id) == str(server.id) and t.status == "running":
                TaskManager.error(t.id, str(e)[:200])
        await _emit_server_setup_notification(
            server=server,
            status="failed",
            progress=0,
            message=_i18n_message(
                "servers.server_setup_failed",
                server=server.display_name or server.name or "",
                type=server_type,
                reason=str(e)[:180],
            ),
            notif_id=setup_notif_id,
            clear_sub=True,
        )
        return False
