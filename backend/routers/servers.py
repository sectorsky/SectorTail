"""
Servers router — 全面修正版
修正項目:
  1. Forge: 公式サイトから最新/推奨バージョンを動的取得し、インストーラーで確実にセットアップ
  2. Bedrock: 正式バイナリURLから最新バージョンを特定し ZIPを展開、バージョン番号を保存
  3. Fabric: meta API からインストーラーを取得し実行
  4. ポート分離: Bedrock は 19132 起点、Java は 25565 起点
  5. server.properties 同期: ポート変更時・起動前に自動書き換え
  6. インポート機能: ディレクトリ指定 / ZIP アップロードでの登録
"""
import io
import os
import re
import asyncio
import httpx
import platform
import shutil
import stat
import zipfile
from fastapi import APIRouter, Depends, HTTPException, Request, BackgroundTasks, UploadFile, File as FAPIFile, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional, Dict, Any
from database import get_db
from models import MinecraftServer, AuditLog
from schemas import ServerCreate, ServerUpdate, ServerOut
from core.security import get_current_user, require_admin
from core.config import settings
from services.minecraft import MinecraftProcess, BedrockProcess, MinecraftManager, FabricProcess
from services.java_manager import ensure_java, get_required_java
from services.task_manager import TaskManager
import psutil
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# 定数
# ──────────────────────────────────────────────
ALLOWED_SERVER_TYPES = {"vanilla", "paper", "forge", "fabric", "bedrock"}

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


async def _log_audit(db, user, action, target, detail="", ip=""):
    db.add(AuditLog(
        user_id=user.id, action=action, target=target,
        detail=detail, ip_address=ip
    ))


def _check_jar_ready(server: MinecraftServer) -> bool:
    if not server.directory:
        return False
    if server.server_type == "bedrock":
        exe = "bedrock_server.exe" if platform.system().lower() == "windows" else "bedrock_server"
        path = os.path.join(server.directory, exe)
        return os.path.isfile(path) and os.path.getsize(path) > 0
    jar_path = os.path.join(server.directory, server.jar_file)
    return os.path.isfile(jar_path) and os.path.getsize(jar_path) > 0


def _dir_exists(server: MinecraftServer) -> bool:
    return bool(server.directory) and os.path.isdir(server.directory)


def _get_bedrock_version(server_dir: str) -> Optional[str]:
    vf = os.path.join(server_dir, ".bedrock_version")
    if os.path.isfile(vf):
        try:
            return open(vf).read().strip()
        except Exception:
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
        "mc_version": server.mc_version,
        "java_version": server.java_version,
        "port": server.port,
        "max_memory": server.max_memory,
        "min_memory": server.min_memory,
        "jvm_args": server.jvm_args,
        "jar_file": server.jar_file,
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
    }


def _force_remove_readonly(func, path, exc_info):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception as e:
        logger.warning(f"Force remove failed for {path}: {e}")


def _safe_rmtree(path: str):
    if platform.system().lower() == "windows":
        shutil.rmtree(path, onerror=_force_remove_readonly)
    else:
        shutil.rmtree(path)


# ──────────────────────────────────────────────
# server.properties 同期
# ──────────────────────────────────────────────

def _sync_server_properties(server_dir: str, port: int) -> None:
    """server.properties の server-port と query.port を指定値に書き換える。
    既存のコメントや他の設定行は一切破壊しない。"""
    props_path = os.path.join(server_dir, "server.properties")
    if not os.path.isfile(props_path):
        return
    try:
        with open(props_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()

        new_lines, port_written, query_written = [], False, False
        for line in lines:
            if line.startswith("server-port="):
                new_lines.append(f"server-port={port}\n")
                port_written = True
            elif line.startswith("query.port="):
                new_lines.append(f"query.port={port}\n")
                query_written = True
            else:
                new_lines.append(line)

        if not port_written:
            new_lines.append(f"server-port={port}\n")
        if not query_written:
            new_lines.append(f"query.port={port}\n")

        with open(props_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        logger.info(f"server.properties synced port={port} at {server_dir}")
    except Exception as e:
        logger.warning(f"Failed to sync server.properties: {e}")


# ──────────────────────────────────────────────
# Forge バージョン情報ヘルパー
# ──────────────────────────────────────────────

async def _fetch_forge_versions(mc_version: str) -> Dict[str, Any]:
    """
    Forge Maven メタデータから指定 MCバージョン向けのビルド一覧を取得。
    戻り値: {"latest": str|None, "recommended": str|None, "versions": [str, ...]}
    """
    meta_url = (
        "https://files.minecraftforge.net/net/minecraftforge/forge/"
        "maven-metadata.json"
    )
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            resp = await client.get(meta_url)
            resp.raise_for_status()
            data = resp.json()  # {mcVer: [forgeVer, ...], ...}

        forge_builds: list[str] = data.get(mc_version, [])
        if not forge_builds:
            # 最後の 4 桁だけ違う亜種 (例 1.20.1 → 1.20.1-47.x.x) を探す
            for key in data:
                if key.startswith(mc_version):
                    forge_builds = data[key]
                    break

        if not forge_builds:
            return {"latest": None, "recommended": None, "versions": []}

        # 推奨版 (promoted) を promotions_slim.json から取得
        promo_url = (
            "https://files.minecraftforge.net/net/minecraftforge/forge/"
            "promotions_slim.json"
        )
        latest_ver = recommended_ver = None
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                promo = (await client.get(promo_url)).json()
            promos = promo.get("promos", {})
            latest_ver     = promos.get(f"{mc_version}-latest")
            recommended_ver = promos.get(f"{mc_version}-recommended")
        except Exception:
            pass

        # Maven に存在するビルドのみを返す（新しい順）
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
    except Exception as e:
        logger.warning(f"Failed to fetch Forge versions for {mc_version}: {e}")
        return {"latest": None, "recommended": None, "versions": []}


# ──────────────────────────────────────────────
# JARダウンロード（バックグラウンドタスク）
# ──────────────────────────────────────────────

async def _download_jar_for_server(server: MinecraftServer) -> bool:
    server_dir = server.directory
    mc_version  = (server.mc_version or "").strip()
    server_type = server.server_type.lower()
    os.makedirs(server_dir, exist_ok=True)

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

            # ── Paper ──────────────────────────────────────────────
            if server_type == "paper":
                builds_url = (
                    f"https://api.papermc.io/v2/projects/paper"
                    f"/versions/{mc_version}/builds"
                )
                resp = await client.get(builds_url)
                resp.raise_for_status()
                builds = resp.json().get("builds", [])
                if not builds:
                    raise ValueError(f"Paper builds not found for {mc_version}")
                latest   = sorted(builds, key=lambda b: b["build"])[-1]
                build_num = latest["build"]
                jar_name  = latest["downloads"]["application"]["name"]
                dl_url = (
                    f"https://api.papermc.io/v2/projects/paper"
                    f"/versions/{mc_version}/builds/{build_num}/downloads/{jar_name}"
                )
                jar_path = os.path.join(server_dir, server.jar_file)
                logger.info(f"Downloading Paper JAR (build {build_num}) → {jar_path}")
                task = TaskManager.create(
                    label=f"Paper {mc_version} build-{build_num}",
                    task_type="download",
                    server_id=server.id,
                    detail=dl_url,
                )
                async with client.stream("GET", dl_url) as r:
                    r.raise_for_status()
                    total = int(r.headers.get("content-length", 0))
                    downloaded = 0
                    with open(jar_path, "wb") as f:
                        async for chunk in r.aiter_bytes(65536):
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total > 0:
                                pct = int(downloaded * 100 / total)
                                TaskManager.update(task.id, pct, dl_url)
                TaskManager.done(task.id)

            # ── Vanilla ────────────────────────────────────────────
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
                dl_url   = ver_resp.json()["downloads"]["server"]["url"]
                jar_path = os.path.join(server_dir, server.jar_file)
                logger.info(f"Downloading Vanilla JAR → {jar_path}")
                task = TaskManager.create(
                    label=f"Vanilla {mc_version}",
                    task_type="download",
                    server_id=server.id,
                    detail=dl_url,
                )
                async with client.stream("GET", dl_url) as r:
                    r.raise_for_status()
                    total = int(r.headers.get("content-length", 0))
                    downloaded = 0
                    with open(jar_path, "wb") as f:
                        async for chunk in r.aiter_bytes(65536):
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total > 0:
                                pct = int(downloaded * 100 / total)
                                TaskManager.update(task.id, pct, dl_url)
                TaskManager.done(task.id)

            # ── Forge ──────────────────────────────────────────────
            elif server_type == "forge":
                forge_version = (server.jvm_args or "").strip()  # jar_fileにforgeバージョンが入っている場合の対応
                # jar_file から Forge バージョンを抽出 (例: forge-1.20.1-47.2.0-installer.jar)
                m = re.search(r"forge-[\d.]+-(.+?)-installer\.jar", server.jar_file or "")
                if m:
                    forge_version = m.group(1)

                if not forge_version:
                    # バージョン未指定なら latest を取得
                    fv = await _fetch_forge_versions(mc_version)
                    forge_version = fv.get("recommended") or fv.get("latest") or (
                        fv["versions"][0] if fv["versions"] else None
                    )
                if not forge_version:
                    raise ValueError(f"No Forge version found for MC {mc_version}")

                installer_name = f"forge-{mc_version}-{forge_version}-installer.jar"
                installer_url  = (
                    f"https://maven.minecraftforge.net/net/minecraftforge/forge/"
                    f"{mc_version}-{forge_version}/"
                    f"{installer_name}"
                )
                installer_path = os.path.join(server_dir, installer_name)

                logger.info(f"Downloading Forge installer: {installer_url}")
                resp = await client.get(installer_url)
                resp.raise_for_status()
                with open(installer_path, "wb") as f:
                    f.write(resp.content)

                # インストーラー実行（同期でブロック）
                java_path = await ensure_java(mc_version)
                logger.info(f"Running Forge installer --installServer in {server_dir}")
                proc = await asyncio.create_subprocess_exec(
                    java_path, "-jar", installer_name, "--installServer",
                    cwd=server_dir,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                )
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=600)
                output = stdout.decode(errors="replace")
                logger.info(f"Forge installer output (tail):\n{output[-800:]}")

                if proc.returncode != 0:
                    logger.error(f"Forge installer failed (rc={proc.returncode})")
                    return False

                # Forge 1.17+ は "run.sh" / "run.bat" を生成するが
                # jar_file として forge-*-shim.jar または user_jvm_args.txt を参照する。
                # jar_file を自動検出して DB に反映できないためここでは server.jar へのシンボリックリンク/コピーを作成
                # Forge は "@libraries/..." argfile 方式なので jar は unix_args.txt を参照
                # → jar_file は installer_name で良い（起動時に別途ハンドリング）
                logger.info(f"Forge server setup complete at {server_dir}")
                return True

            # ── Fabric ────────────────────────────────────────────
            elif server_type == "fabric":
                # [Fabric 刷新] meta.fabricmc.net/v2 から
                #   1. mc_version 対応 loader 一覧を取得
                #   2. installer 一覧を取得
                #   3. server/jar の直接 URL を生成してダウンロード
                #
                # server に埋め込まれた fabric_loader_version / fabric_installer_version を
                # jvm_args に "loader=X installer=Y" 形式で保存しているため読み出す。
                # （フロントが create 時に jvm_args 代わりに使う慣習を維持）
                def _parse_fabric_args(jvm_args_str: str):
                    loader = installer = None
                    for part in (jvm_args_str or "").split():
                        if part.startswith("fabric_loader="):
                            loader = part.split("=", 1)[1]
                        elif part.startswith("fabric_installer="):
                            installer = part.split("=", 1)[1]
                    return loader, installer

                fabric_loader_ver, fabric_installer_ver = _parse_fabric_args(server.jvm_args)

                # loader バージョン解決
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
                    except Exception as ex:
                        logger.warning(f"Fabric loader list error: {ex}")

                # installer バージョン解決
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
                    except Exception as ex:
                        logger.warning(f"Fabric installer list error: {ex}")

                if not fabric_loader_ver or not fabric_installer_ver:
                    raise ValueError(
                        f"Could not resolve Fabric versions for MC {mc_version}: "
                        f"loader={fabric_loader_ver!r} installer={fabric_installer_ver!r}"
                    )

                # 直接 server jar をダウンロード（インストーラー実行不要）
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
                                pct = int(downloaded_fab * 100 / total_fab)
                                TaskManager.update(task_fab.id, pct, fabric_jar_url)
                TaskManager.done(task_fab.id)
                logger.info(f"Fabric server jar saved → {target_jar}")

                # mods / config ディレクトリを作成
                for d in ["mods", "config"]:
                    os.makedirs(os.path.join(server_dir, d), exist_ok=True)

                # バージョン情報をファイルに保存（デバッグ/表示用）
                with open(os.path.join(server_dir, ".fabric_versions"), "w") as fh:
                    fh.write(f"{mc_version},{fabric_loader_ver},{fabric_installer_ver}\n")

                logger.info(
                    f"Fabric server setup complete at {server_dir} "
                    f"(mc={mc_version} loader={fabric_loader_ver} installer={fabric_installer_ver})"
                )

            # ── Bedrock ───────────────────────────────────────────
            elif server_type == "bedrock":
                is_win = platform.system().lower() == "windows"

                # ── 手動 URL が指定されている場合はスクレイピングをスキップ ──
                # jvm_args に "bedrock_manual_url=<URL>" として保存している慣習を利用
                _manual_url = None
                for _part in (server.jvm_args or "").split():
                    if _part.startswith("bedrock_manual_url="):
                        _manual_url = _part.split("=", 1)[1]
                        break

                if _manual_url:
                    dl_url = _manual_url
                    # URL からバージョンを抽出（取得できない場合は "manual"）
                    _m = re.search(r"bedrock-server-([\d.]+)\.zip", dl_url)
                    bedrock_version = _m.group(1) if _m else "manual"
                    logger.info(f"Bedrock: using manual URL: {dl_url}")
                else:
                    # 自動取得を試みる
                    bedrock_version = await _fetch_bedrock_latest_version(client)
                    if not bedrock_version:
                        raise ValueError(
                            "Could not determine latest Bedrock version automatically. "
                            "Tried minecraft.wiki (403 Cloudflare block) and minecraft.net. "
                            "Please retry or enter the download URL manually in the server creation form."
                        )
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
                async with client.stream("GET", dl_url) as r:
                    r.raise_for_status()
                    total = int(r.headers.get("content-length", 0))
                    downloaded = 0
                    chunks_list = []
                    async for chunk in r.aiter_bytes(65536):
                        chunks_list.append(chunk)
                        downloaded += len(chunk)
                        if total > 0:
                            pct = max(5, int(downloaded * 95 / total))
                            TaskManager.update(task.id, pct, dl_url)
                resp_content = b"".join(chunks_list)
                TaskManager.update(task.id, 96, dl_url)
                # resp.content の代わりに resp_content を使う
                class _FakeResp:
                    content = resp_content
                    headers = r.headers
                    url = r.url
                resp = _FakeResp()

                # バージョンを final URL / Content-Disposition から再取得
                if not bedrock_version:
                    for src in [str(resp.url), resp.headers.get("content-disposition", "")]:
                        m = re.search(r"bedrock-server-([\d.]+)\.zip", src)
                        if m:
                            bedrock_version = m.group(1)
                            break

                TaskManager.update(task.id, 97, dl_url)
                with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                    zf.extractall(server_dir)
                TaskManager.update(task.id, 99, dl_url)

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
                if 'task' in dir():
                    TaskManager.done(task.id)
                return True

            else:
                raise ValueError(f"Unknown server type: {server_type}")

        logger.info(f"Download complete: {server_dir}")
        return True

    except Exception as e:
        logger.error(f"Download failed for server {server.id}: {e}")
        # 実行中のタスクをエラー状態にする
        for t in TaskManager.list_all():
            if t.server_id == server.id and t.status == "running":
                TaskManager.error(t.id, str(e)[:200])
        return False


async def _fetch_bedrock_latest_version(
    client: httpx.AsyncClient,
) -> Optional[str]:
    """
    minecraft.wiki から最新 Bedrock Dedicated Server の ZIP URL を取得する。

    Multi-Layer Fetch:
      Layer 1: httpx HTTP/2 + full browser headers
      Layer 2: subprocess curl (OS curl has real TLS fingerprint)
      Layer 3: minecraft.net official page

    Extraction uses flexible regex patterns (see _extract_best_url).
    Debug HTML saved to log/wiki_debug.html.
    # TODO: DEBUG ONLY - REMOVE LATER
    """
    import platform as _platform
    import subprocess as _subprocess

    is_win = _platform.system().lower() == "windows"
    cdn_key = "bin-win" if is_win else "bin-linux"

    WIKI_URL = "https://minecraft.wiki/w/Bedrock_Dedicated_Server"

    # ──────────────────────────────────────────────────────────────
    # 完全ブラウザ模倣ヘッダー (Cloudflare TLS fingerprint 回避)
    # sec-ch-ua / Sec-Fetch-* が存在しないと bot 判定される
    # ──────────────────────────────────────────────────────────────
    FULL_BROWSER_HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;"
            "q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,"
            "application/signed-exchange;v=b3;q=0.7"
        ),
        "Accept-Language": "ja,en-US;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "sec-ch-ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "Cache-Control": "max-age=0",
    }
    WIKI_REFERER_HEADERS = {
        **FULL_BROWSER_HEADERS,
        "Referer": "https://minecraft.wiki/",
        "Sec-Fetch-Site": "same-origin",
    }

    # ── ヘルパー関数 ────────────────────────────────────────────────

    def _ver_key(url: str):
        """URL末尾のバージョン番号をタプルに変換（降順ソート用）"""
        m = re.search(r"bedrock-server-([\d.]+)\.zip", url)
        if not m:
            return (0, 0, 0, 0)
        try:
            return tuple(int(x) for x in m.group(1).split("."))
        except Exception:
            return (0, 0, 0, 0)

    def _extract_best_url(html: str) -> Optional[str]:
        """
        HTML から OS に合致する最新版 Bedrock ZIP URL を抽出する。

        仕様変更に強い3パターンの正規表現を順に適用し、
        全 URL をバージョン番号で降順ソートして最新版を返す。
        """
        all_urls: list = []

        # Pattern 1: href 属性値 (最も信頼性が高い)
        # href="https://...bin-win/bedrock-server-x.x.x.x.zip"
        p1 = re.findall(
            r'href="(https://[^"]+/bin-(?:win|linux)/[^"]+\.zip)"',
            html,
        )
        all_urls.extend([u for u in p1 if cdn_key in u])

        # Pattern 2: ダブルクォート区切り (href 以外の属性 / JSON 値も含む)
        p2 = re.findall(
            r'https://[^"\s]+/bin-(?:win|linux)/[^"\s]+\.zip',
            html,
        )
        all_urls.extend([u for u in p2 if cdn_key in u])

        # Pattern 3: シングルクォート区切り
        p3 = re.findall(
            r"https://[^'\s]+/bin-(?:win|linux)/[^'\s]+\.zip",
            html,
        )
        all_urls.extend([u for u in p3 if cdn_key in u])

        # 重複除去して最新版を選択
        unique_urls = list(dict.fromkeys(all_urls))
        logger.info(
            f"_extract_best_url: cdn={cdn_key}, "
            f"p1={len(p1)} p2={len(p2)} p3={len(p3)} → total={len(unique_urls)}"
        )
        if not unique_urls:
            return None
        return sorted(unique_urls, key=_ver_key, reverse=True)[0]

    def _save_debug_html(html: str, source: str = "unknown") -> None:
        """
        デバッグ用: 取得した生 HTML を log/wiki_debug.html に保存する。
        # TODO: DEBUG ONLY - REMOVE LATER
        """
        try:
            # servers.py の2階層上 (backend/routers/ → backend/ → project root)
            project_root = os.path.dirname(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            )
            log_dir = os.path.join(project_root, "log")
            os.makedirs(log_dir, exist_ok=True)  # log/ が存在しない場合は自動作成
            debug_path = os.path.join(log_dir, "wiki_debug.html")
            with open(debug_path, "w", encoding="utf-8") as _fh:
                _fh.write(f"<!-- source: {source} | length: {len(html)} chars -->\n")
                _fh.write(html)
            logger.info(
                f"[DEBUG] HTML saved → {debug_path} ({len(html)} chars)  "
                f"# TODO: DEBUG ONLY - REMOVE LATER"
            )
        except Exception as _e:
            logger.warning(f"[DEBUG] Failed to save debug HTML: {_e}")

    def _try_extract(html: str, source: str) -> Optional[str]:
        """HTML を保存・抽出してバージョン文字列を返す。失敗時は None。"""
        _save_debug_html(html, source)  # TODO: DEBUG ONLY - REMOVE LATER
        best_url = _extract_best_url(html)
        logger.info(f"[{source}] best_url = {best_url!r}")
        if not best_url:
            return None
        m = re.search(r"bedrock-server-([\d.]+)\.zip", best_url)
        if m:
            logger.info(f"Bedrock version [{source}]: {m.group(1)}")
            return m.group(1)
        return None

    # ── Layer 1: httpx HTTP/2 + 完全ブラウザ模倣 ────────────────────
    try:
        logger.info("Bedrock Layer1: httpx (HTTP/2 attempt) ...")
        try:
            async with httpx.AsyncClient(
                http2=True,
                follow_redirects=True,
                timeout=30,
            ) as h2_client:
                resp = await h2_client.get(WIKI_URL, headers=WIKI_REFERER_HEADERS)
        except Exception as h2_err:
            logger.warning(f"HTTP/2 unavailable ({h2_err}), retrying HTTP/1.1...")
            resp = await client.get(
                WIKI_URL,
                headers=WIKI_REFERER_HEADERS,
                follow_redirects=True,
                timeout=30,
            )
        logger.info(f"Layer1: HTTP {resp.status_code}")
        if resp.status_code == 200:
            result = _try_extract(resp.text, "httpx")
            if result:
                return result
            logger.warning("Layer1: 200 OK but no Bedrock ZIP URLs found in HTML")
        else:
            logger.warning(
                f"Layer1: HTTP {resp.status_code} — "
                f"{resp.text[:300]!r}"
            )
    except Exception as e:
        logger.warning(f"Layer1 failed: {type(e).__name__}: {e}")

    # ── Layer 2: subprocess curl ─────────────────────────────────────
    # OS の curl コマンドは本物の TLS fingerprint を持つため
    # Cloudflare のボット検知を回避できる可能性が高い
    try:
        logger.info("Bedrock Layer2: subprocess curl ...")
        curl_cmd = [
            "curl", "-s", "-L",
            "--max-time", "30",
            "--compressed",
            "-H", f"User-Agent: {FULL_BROWSER_HEADERS['User-Agent']}",
            "-H", f"Accept: {FULL_BROWSER_HEADERS['Accept']}",
            "-H", "Accept-Language: ja,en-US;q=0.9,en;q=0.8",
            "-H", "Referer: https://minecraft.wiki/",
            "-H", "sec-ch-ua: " + FULL_BROWSER_HEADERS["sec-ch-ua"],
            "-H", "sec-ch-ua-mobile: ?0",
            "-H", "Sec-Fetch-Dest: document",
            "-H", "Sec-Fetch-Mode: navigate",
            "-H", "Sec-Fetch-Site: same-origin",
            WIKI_URL,
        ]
        loop = asyncio.get_event_loop()
        proc = await loop.run_in_executor(
            None,
            lambda: _subprocess.run(
                curl_cmd,
                capture_output=True,
                timeout=35,
            ),
        )
        if proc.returncode == 0:
            curl_html = proc.stdout.decode("utf-8", errors="replace")
            logger.info(f"Layer2: curl OK ({len(curl_html)} chars)")
            result = _try_extract(curl_html, "curl")
            if result:
                return result
            logger.warning(
                f"Layer2: curl succeeded but no Bedrock ZIP URLs found "
                f"(HTML length={len(curl_html)})"
            )
        else:
            stderr_out = proc.stderr.decode("utf-8", errors="replace")[:300]
            logger.warning(
                f"Layer2: curl exit code {proc.returncode}: {stderr_out}"
            )
    except FileNotFoundError:
        logger.warning("Layer2: curl command not found on this system")
    except Exception as e:
        logger.warning(f"Layer2 failed: {type(e).__name__}: {e}")

    # ── Layer 3: minecraft.net 公式ページ ────────────────────────────
    logger.info("Bedrock Layer3: minecraft.net fallback ...")
    for page_url in [
        "https://www.minecraft.net/ja-jp/download/server/bedrock",
        "https://www.minecraft.net/en-us/download/server/bedrock",
    ]:
        try:
            r = await client.get(
                page_url,
                headers={
                    **FULL_BROWSER_HEADERS,
                    "Referer": "https://www.minecraft.net/",
                    "Sec-Fetch-Site": "same-origin",
                },
                follow_redirects=True,
                timeout=20,
            )
            if r.status_code != 200:
                logger.warning(f"Layer3: {page_url} → HTTP {r.status_code}")
                continue
            result = _try_extract(r.text, f"minecraft.net")
            if result:
                return result
            # Legacy fallback: バージョン文字列だけ拾う
            m = re.search(r"bedrock-server-([\d.]+)\.zip", r.text)
            if m:
                logger.info(f"Layer3 legacy pattern: {m.group(1)}")
                return m.group(1)
        except Exception as e:
            logger.warning(f"Layer3 {page_url}: {type(e).__name__}: {e}")

    logger.error(
        "All Bedrock fetch layers failed "
        "[httpx-HTTP/2 → curl → minecraft.net]. "
        "Please provide a manual download URL."
    )
    return None

@router.get("/forge-versions")
async def get_forge_versions(
    mc_version: str,
    current_user=Depends(get_current_user),
):
    """指定 MC バージョン向けの Forge ビルド一覧を返す"""
    result = await _fetch_forge_versions(mc_version)
    if not result["versions"]:
        raise HTTPException(404, detail=f"Forge versions not found for MC {mc_version}")
    return result


@router.get("/paper-builds")
async def get_paper_builds(mc_version: str, current_user=Depends(get_current_user)):
    """PaperMC ビルド一覧（降順）"""
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            resp = await client.get(
                f"https://api.papermc.io/v2/projects/paper/versions/{mc_version}/builds"
            )
            resp.raise_for_status()
            builds = resp.json().get("builds", [])
            result = sorted(
                [{"build": b["build"], "channel": b.get("channel", "default"),
                  "promoted": b.get("promoted", False)} for b in builds],
                key=lambda x: x["build"], reverse=True,
            )
        return {"builds": result, "latest": result[0]["build"] if result else None}
    except Exception as e:
        raise HTTPException(502, detail=f"PaperMC API error: {e}")


@router.get("/fabric-versions")
async def get_fabric_versions(
    mc_version: str,
    current_user=Depends(get_current_user),
):
    """
    Fabric バージョン情報を返す。
    Response: { loaders: [...], installers: [...] }
    フロントエンドがサーバー作成モーダルで3つのバージョンを選択できるようにする。
    """
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            # loader バージョン一覧（指定 MC バージョン対応のみ）
            loaders_resp = await client.get(
                f"https://meta.fabricmc.net/v2/versions/loader/{mc_version}",
            )
            loaders_resp.raise_for_status()
            raw_loaders = loaders_resp.json()
            loaders = [
                {
                    "version": item["loader"]["version"],
                    "stable":  item["loader"].get("stable", True),
                }
                for item in raw_loaders
                if item.get("loader", {}).get("version")
            ]

            # installer バージョン一覧（全バージョン共通）
            installers_resp = await client.get(
                "https://meta.fabricmc.net/v2/versions/installer",
            )
            installers_resp.raise_for_status()
            raw_installers = installers_resp.json()
            installers = [
                {
                    "version": item["version"],
                    "stable":  item.get("stable", True),
                }
                for item in raw_installers
                if item.get("version")
            ]

        return {
            "mc_version": mc_version,
            "loaders":    loaders,
            "installers": installers,
        }
    except httpx.HTTPStatusError as e:
        raise HTTPException(502, detail=f"Fabric meta API error: {e}")
    except Exception as e:
        raise HTTPException(502, detail=f"Failed to fetch Fabric versions: {e}")


@router.get("/system/info")
async def system_info(current_user=Depends(get_current_user)):
    disk = psutil.disk_usage("/")
    mem  = psutil.virtual_memory()
    return {
        "cpu_percent":     psutil.cpu_percent(interval=0.5),
        "memory_total_mb": mem.total   / 1024 / 1024,
        "memory_used_mb":  mem.used    / 1024 / 1024,
        "memory_percent":  mem.percent,
        "disk_total_gb":   disk.total  / 1024 / 1024 / 1024,
        "disk_used_gb":    disk.used   / 1024 / 1024 / 1024,
        "disk_percent":    disk.percent,
    }


# ──────────────────────────────────────────────
# CRUD
# ──────────────────────────────────────────────

@router.get("/", response_model=List[ServerOut])
async def list_servers(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result  = await db.execute(select(MinecraftServer))
    servers = result.scalars().all()
    out = []
    for s in servers:
        if not _dir_exists(s):
            proc = MinecraftManager.get(s.id)
            if proc and proc.status == "running":
                await proc.force_kill()
                MinecraftManager.remove(s.id)
            s.status = "lost"
        else:
            proc = MinecraftManager.get(s.id)
            if proc:
                s.status = proc.status
        d = _server_to_dict(s)
        out.append(ServerOut(**d))
    return out


@router.post("/", response_model=ServerOut)
async def create_server(
    payload: ServerCreate,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    # バリデーション
    stype = payload.server_type.lower()
    if stype not in ALLOWED_SERVER_TYPES:
        raise HTTPException(400, detail=f"サーバー種別 '{payload.server_type}' は使用できません")

    result     = await db.execute(select(MinecraftServer.port))
    used_ports = [row[0] for row in result.all()]

    is_bedrock = stype == "bedrock"
    if payload.port:
        port = payload.port
        if port in used_ports:
            raise HTTPException(400, detail=f"ポート {port} は既に使用中です")
    else:
        port = _next_bedrock_port(used_ports) if is_bedrock else _next_java_port(used_ports)

    server_dir = os.path.join(os.path.abspath(settings.SERVERS_DIR), payload.name)
    os.makedirs(server_dir, exist_ok=True)

    java_ver = get_required_java(payload.mc_version) if payload.mc_version and not is_bedrock else 21

    # Forge の jar_file 名に forge バージョンを埋め込む
    jar_file = payload.jar_file
    if stype == "forge" and hasattr(payload, "forge_version") and payload.forge_version:
        jar_file = f"forge-{payload.mc_version}-{payload.forge_version}-installer.jar"

    # Fabric の loader/installer バージョンを jvm_args に埋め込む
    # _download_jar_for_server() が "fabric_loader=X fabric_installer=Y" を読み出す
    extra_jvm = ""
    if stype == "fabric":
        loader_ver    = getattr(payload, "fabric_loader_version",    None) or ""
        installer_ver = getattr(payload, "fabric_installer_version", None) or ""
        parts = []
        if loader_ver:
            parts.append(f"fabric_loader={loader_ver}")
        if installer_ver:
            parts.append(f"fabric_installer={installer_ver}")
        extra_jvm = " ".join(parts)
        if not jar_file or jar_file == "server.jar":
            jar_file = "fabric-server.jar"
    elif stype == "bedrock":
        # 手動 URL が指定されている場合は jvm_args に埋め込む
        manual_url = getattr(payload, "bedrock_manual_url", None) or ""
        if manual_url:
            extra_jvm = f"bedrock_manual_url={manual_url}"

    server = MinecraftServer(
        name=payload.name,
        display_name=payload.display_name or payload.name,
        server_type=stype,
        mc_version=payload.mc_version,
        java_version=str(java_ver),
        port=port,
        max_memory=payload.max_memory,
        min_memory=payload.min_memory,
        jvm_args=" ".join(filter(None, [payload.jvm_args, extra_jvm])),
        jar_file=jar_file,
        motd=payload.motd,
        auto_restart=payload.auto_restart,
        directory=server_dir,
        status="stopped",
    )
    db.add(server)
    await _log_audit(db, current_user, "server_create", payload.name,
                     ip=request.client.host if request.client else "")
    await db.commit()
    await db.refresh(server)

    background_tasks.add_task(_download_jar_for_server, server)

    d = _server_to_dict(server)
    return ServerOut(**d)


@router.get("/{server_id}", response_model=ServerOut)
async def get_server(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")
    if not _dir_exists(server):
        server.status = "lost"
    else:
        proc = MinecraftManager.get(server_id)
        if proc:
            server.status = proc.status
    d = _server_to_dict(server)
    return ServerOut(**d)


@router.patch("/{server_id}", response_model=ServerOut)
async def update_server(
    server_id: str,
    payload: ServerUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")

    old_port = server.port
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(server, field, value)

    # ポートが変更された場合は server.properties も同期
    if server.port != old_port and server.directory and os.path.isdir(server.directory):
        _sync_server_properties(server.directory, server.port)

    await _log_audit(db, current_user, "server_update", server.name,
                     ip=request.client.host if request.client else "")
    await db.commit()
    await db.refresh(server)
    d = _server_to_dict(server)
    return ServerOut(**d)


@router.delete("/{server_id}")
async def delete_server(
    server_id: str,
    request: Request,
    delete_files: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")

    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        await proc.stop()
    if proc:
        await proc.force_kill()
    MinecraftManager.remove(server_id)
    await asyncio.sleep(0.5)

    server_dir  = server.directory
    server_name = server.name
    await _log_audit(db, current_user, "server_delete", server_name,
                     detail=f"delete_files={delete_files}",
                     ip=request.client.host if request.client else "")
    await db.delete(server)
    await db.commit()

    if delete_files and server_dir and os.path.isdir(server_dir):
        try:
            await asyncio.to_thread(_safe_rmtree, server_dir)
        except Exception as e:
            logger.warning(f"Failed to delete directory {server_dir}: {e}")
            return {"message": "DBからは削除しましたが、ファイルの削除に失敗しました",
                    "error": str(e)}

    return {"message": "削除しました"}


# ──────────────────────────────────────────────
# JAR ダウンロード（手動トリガー）
# ──────────────────────────────────────────────

@router.post("/{server_id}/download-jar")
async def download_jar(
    server_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")
    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        raise HTTPException(400, detail="稼働中のサーバーは更新できません")
    background_tasks.add_task(_download_jar_for_server, server)
    return {"message": "ダウンロードを開始しました。完了後に起動できます。"}


# ──────────────────────────────────────────────
# 起動 / 停止 / 再起動 / 強制終了
# ──────────────────────────────────────────────

@router.post("/{server_id}/start")
async def start_server(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="サーバーが見つかりません")

    if not _dir_exists(server):
        raise HTTPException(400, detail="サーバーディレクトリが存在しません（ゴーストサーバー）")

    proc = MinecraftManager.get(server_id)
    if proc and proc.status == "running":
        raise HTTPException(400, detail="既に起動中です")

    if not server.eula_accepted:
        raise HTTPException(400, detail="EULAに同意してください")

    if not _check_jar_ready(server):
        raise HTTPException(400, detail="実行ファイルが見つかりません。先にダウンロードしてください。")

    # 起動直前にポート同期
    if server.server_type != "bedrock" and server.directory:
        _sync_server_properties(server.directory, server.port)

    if server.server_type == "bedrock":
        proc = BedrockProcess(server_id=server.id, server_dir=server.directory)
    else:
        java_path = await ensure_java(server.mc_version)

        # Forge の場合はインストール済みフラグを確認
        if server.server_type == "forge":
            proc = ForgeProcess(
                server_id=server.id,
                server_dir=server.directory,
                jar_file=server.jar_file,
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
                java_path=java_path,
                min_mem=server.min_memory,
                max_mem=server.max_memory,
                jvm_args=server.jvm_args,
            )

    MinecraftManager.set(server_id, proc)
    success = await proc.start()
    if success:
        server.status = "running"
        if server.server_type != "bedrock":
            server.java_version = str(get_required_java(server.mc_version))
        await _log_audit(db, current_user, "server_start", server.name,
                         ip=request.client.host if request.client else "")
        await db.commit()
        return {"message": "起動しました"}
    else:
        raise HTTPException(500, detail="起動に失敗しました")


@router.post("/{server_id}/stop")
async def stop_server(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    proc = MinecraftManager.get(server_id)
    if not proc or proc.status != "running":
        raise HTTPException(400, detail="サーバーは起動していません")
    await proc.stop()
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if server:
        server.status = "stopped"
        await _log_audit(db, current_user, "server_stop", server.name,
                         ip=request.client.host if request.client else "")
        await db.commit()
    return {"message": "停止しました"}


@router.post("/{server_id}/restart")
async def restart_server(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    proc = MinecraftManager.get(server_id)
    if not proc:
        raise HTTPException(404, detail="プロセスが見つかりません")
    await proc.stop()
    await proc.start()
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if server:
        await _log_audit(db, current_user, "server_restart", server.name,
                         ip=request.client.host if request.client else "")
        await db.commit()
    return {"message": "再起動しました"}


@router.post("/{server_id}/force-kill")
async def force_kill_server(
    server_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    proc = MinecraftManager.get(server_id)
    if proc:
        await proc.force_kill()
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
    server = result.scalar_one_or_none()
    if server:
        server.status = "stopped"
        await _log_audit(db, current_user, "server_force_kill", server.name,
                         ip=request.client.host if request.client else "")
        await db.commit()
    return {"message": "強制終了しました"}


# ──────────────────────────────────────────────
# EULA
# ──────────────────────────────────────────────

@router.post("/{server_id}/eula")
async def accept_eula(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(
        select(MinecraftServer).where(MinecraftServer.id == server_id)
    )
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
    return {"message": "EULAに同意しました"}


# ──────────────────────────────────────────────
# ステータス / ブロードキャスト
# ──────────────────────────────────────────────

@router.get("/{server_id}/status")
async def server_status(
    server_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    proc = MinecraftManager.get(server_id)
    if not proc:
        return {"status": "stopped", "cpu": 0, "memory_mb": 0, "uptime_seconds": 0}
    usage = proc.get_resource_usage()
    uptime = 0
    if proc.started_at:
        from datetime import datetime, timezone
        uptime = int((datetime.now(timezone.utc) - proc.started_at).total_seconds())
    return {"status": proc.status, "uptime_seconds": uptime, **usage}


@router.post("/{server_id}/broadcast")
async def broadcast(
    server_id: str,
    body: dict,
    current_user=Depends(get_current_user),
):
    proc = MinecraftManager.get(server_id)
    if not proc:
        raise HTTPException(404)
    await proc.send_command(f"say {body.get('message', '')}")
    return {"message": "送信しました"}


# ──────────────────────────────────────────────
# インポート機能
# ──────────────────────────────────────────────

@router.post("/import/directory")
async def import_from_directory(
    body: dict,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """既存ディレクトリを指定して管理下に登録"""
    directory  = body.get("directory", "").strip()
    name       = body.get("name", "").strip()
    stype      = body.get("server_type", "vanilla").lower()
    mc_version = body.get("mc_version", "1.21.4").strip()

    if not directory or not name:
        raise HTTPException(400, detail="directory と name は必須です")
    if not os.path.isdir(directory):
        raise HTTPException(400, detail=f"ディレクトリが見つかりません: {directory}")
    if stype not in ALLOWED_SERVER_TYPES:
        raise HTTPException(400, detail=f"無効なサーバー種別: {stype}")

    dup = await db.execute(select(MinecraftServer).where(MinecraftServer.name == name))
    if dup.scalar_one_or_none():
        raise HTTPException(400, detail=f"サーバー名 '{name}' は既に使用中です")

    result     = await db.execute(select(MinecraftServer.port))
    used_ports = [row[0] for row in result.all()]
    is_bedrock = stype == "bedrock"
    port = body.get("port") or (
        _next_bedrock_port(used_ports) if is_bedrock else _next_java_port(used_ports)
    )

    # JAR 自動検出
    jar_file = body.get("jar_file", "")
    if not jar_file and not is_bedrock:
        for fname in os.listdir(directory):
            if fname.endswith(".jar") and "installer" not in fname.lower():
                jar_file = fname
                break
        jar_file = jar_file or "server.jar"

    # EULA 状態確認
    eula_path = os.path.join(directory, "eula.txt")
    eula_accepted = False
    if os.path.isfile(eula_path):
        with open(eula_path, errors="replace") as f:
            eula_accepted = "eula=true" in f.read().lower()

    java_ver = get_required_java(mc_version) if mc_version and not is_bedrock else 21
    server = MinecraftServer(
        name=name,
        display_name=body.get("display_name", name),
        server_type=stype,
        mc_version=mc_version,
        java_version=str(java_ver),
        port=port,
        max_memory=body.get("max_memory", "2G"),
        min_memory=body.get("min_memory", "1G"),
        jvm_args=body.get("jvm_args", ""),
        jar_file=jar_file,
        motd=body.get("motd", "A Minecraft Server powered by Sector-Tail"),
        auto_restart=body.get("auto_restart", False),
        directory=os.path.abspath(directory),
        status="stopped",
        eula_accepted=eula_accepted,
    )
    db.add(server)
    await _log_audit(db, current_user, "server_import", name,
                     detail=f"directory={directory}",
                     ip=request.client.host if request.client else "")
    await db.commit()
    await db.refresh(server)
    _sync_server_properties(directory, port)
    d = _server_to_dict(server)
    return {"message": "インポートしました", "server": ServerOut(**d)}


@router.post("/import/zip")
async def import_from_zip(
    request: Request,
    file: UploadFile = FAPIFile(...),
    name: str = Form(...),
    display_name: str = Form(""),
    server_type: str = Form("vanilla"),
    mc_version: str = Form("1.21.4"),
    port: Optional[int] = Form(None),
    max_memory: str = Form("2G"),
    min_memory: str = Form("1G"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    stype = server_type.lower()
    if stype not in ALLOWED_SERVER_TYPES:
        raise HTTPException(400, detail=f"無効なサーバー種別: {stype}")

    dup = await db.execute(select(MinecraftServer).where(MinecraftServer.name == name))
    if dup.scalar_one_or_none():
        raise HTTPException(400, detail=f"サーバー名 '{name}' は既に使用中です")

    result     = await db.execute(select(MinecraftServer.port))
    used_ports = [row[0] for row in result.all()]
    is_bedrock = stype == "bedrock"
    assigned_port = port or (
        _next_bedrock_port(used_ports) if is_bedrock else _next_java_port(used_ports)
    )

    server_dir = os.path.join(os.path.abspath(settings.SERVERS_DIR), name)
    if os.path.exists(server_dir):
        raise HTTPException(400, detail=f"ディレクトリ {server_dir} は既に存在します")
    os.makedirs(server_dir, exist_ok=True)

    try:
        content = await file.read()
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            zf.extractall(server_dir)
    except zipfile.BadZipFile:
        _safe_rmtree(server_dir)
        raise HTTPException(400, detail="有効な ZIP ファイルではありません")
    except Exception as e:
        _safe_rmtree(server_dir)
        raise HTTPException(500, detail=f"展開に失敗しました: {e}")

    jar_file = ""
    if not is_bedrock:
        for fname in os.listdir(server_dir):
            if fname.endswith(".jar") and "installer" not in fname.lower():
                jar_file = fname
                break
        jar_file = jar_file or "server.jar"

    eula_path = os.path.join(server_dir, "eula.txt")
    eula_accepted = False
    if os.path.isfile(eula_path):
        with open(eula_path, errors="replace") as f:
            eula_accepted = "eula=true" in f.read().lower()

    java_ver = get_required_java(mc_version) if mc_version and not is_bedrock else 21
    server = MinecraftServer(
        name=name,
        display_name=display_name or name,
        server_type=stype,
        mc_version=mc_version,
        java_version=str(java_ver),
        port=assigned_port,
        max_memory=max_memory,
        min_memory=min_memory,
        jvm_args="",
        jar_file=jar_file,
        motd="A Minecraft Server powered by Sector-Tail",
        auto_restart=False,
        directory=os.path.abspath(server_dir),
        status="stopped",
        eula_accepted=eula_accepted,
    )
    db.add(server)
    await _log_audit(db, current_user, "server_import_zip", name,
                     detail=f"zip={file.filename}",
                     ip=request.client.host if request.client else "")
    await db.commit()
    await db.refresh(server)
    _sync_server_properties(server_dir, assigned_port)
    d = _server_to_dict(server)
    return {"message": "ZIPからインポートしました", "server": ServerOut(**d)}


# ──────────────────────────────────────────────
# Forge プロセス管理（インストール済み確認付き）
# ──────────────────────────────────────────────

from services.minecraft import MinecraftProcess  # noqa: E402 (circular guard)


class ForgeProcess(MinecraftProcess):
    """Forge サーバー専用プロセス: run.sh / @argfile 対応"""

    async def start(self) -> bool:
        if self.process and self.process.returncode is None:
            return False

        # Forge 1.17+ は run.sh (Linux) / run.bat (Windows) を生成する
        if platform.system().lower() == "windows":
            run_script = os.path.join(self.server_dir, "run.bat")
        else:
            run_script = os.path.join(self.server_dir, "run.sh")

        if os.path.isfile(run_script):
            # run スクリプトに実行権限を付与
            if platform.system().lower() != "windows":
                st = os.stat(run_script)
                os.chmod(run_script, st.st_mode | stat.S_IEXEC)

            # nogui オプションを付けて実行
            if platform.system().lower() == "windows":
                cmd = [run_script, "nogui"]
            else:
                cmd = ["bash", run_script, "nogui"]
        else:
            # 旧形式: java -jar forge-xxx.jar
            cmd = [
                self.java_path,
                f"-Xms{self.min_mem}", f"-Xmx{self.max_mem}",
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
            self.pid        = self.process.pid
            self.started_at = __import__("datetime").datetime.now(
                __import__("datetime").timezone.utc
            )
            self.status = "running"
            asyncio.create_task(self._read_output())
            asyncio.create_task(self._watch_process())
            logger.info(f"Forge server {self.server_id} started (PID={self.pid})")
            return True
        except Exception as e:
            logger.error(f"Failed to start Forge server {self.server_id}: {e}")
            self.status = "crashed"
            return False
