import io
import os
import re
import asyncio
import httpx
import platform
import shutil
import stat
import zipfile
import logging
from typing import Optional, Dict, Any

from models import MinecraftServer
from services.task_manager import TaskManager
from services.java_manager import ensure_java

logger = logging.getLogger(__name__)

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

async def _fetch_bedrock_latest_version(
    client: httpx.AsyncClient,
) -> Optional[str]:
    """
    Bedrock-OSS GitHub JSON から stable バージョン文字列を取得する。
    取得ソース: https://raw.githubusercontent.com/Bedrock-OSS/BDS-Versions/main/versions.json
    Phase 1: httpx、Phase 2: subprocess curl
    """
    import platform as _platform
    import subprocess as _subprocess
    import json as _json

    is_win = _platform.system().lower() == "windows"
    os_key = "windows" if is_win else "linux"
    GITHUB_JSON_URL = (
        "https://raw.githubusercontent.com/Bedrock-OSS/"
        "BDS-Versions/main/versions.json"
    )
    GITHUB_HEADERS = {
        "User-Agent": "SectorTail-Server-Manager/1.0",
        "Accept":     "application/json,text/plain,*/*",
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
            logger.info(f"Bedrock stable [{os_key}]: {version_str}")
            return version_str
        except Exception as _e:
            logger.warning(f"_parse_version error: {_e}")
            return None

    # ── Phase 1: httpx ───────────────────────────────────────────────
    try:
        logger.info(f"Bedrock Phase1: httpx → {GITHUB_JSON_URL}")
        resp = await client.get(
            GITHUB_JSON_URL, headers=GITHUB_HEADERS,
            follow_redirects=True, timeout=20,
        )
        logger.info(f"Phase1: HTTP {resp.status_code}")
        if resp.status_code == 200:
            try:
                json_data = resp.json()
            except Exception:
                json_data = {}
            version = _parse_version(json_data)
            if version:
                return version
            logger.warning("Phase1: JSON OK but no stable version found")
        else:
            logger.warning(f"Phase1: HTTP {resp.status_code}")
    except Exception as e:
        logger.warning(f"Phase1 failed: {type(e).__name__}: {e}")

    # ── Phase 2: curl ────────────────────────────────────────────────
    try:
        logger.info(f"Bedrock Phase2: curl → {GITHUB_JSON_URL}")
        curl_cmd = [
            "curl", "-s", "-L", "--max-time", "25",
            "-H", f"User-Agent: {GITHUB_HEADERS['User-Agent']}",
            "-H", f"Accept: {GITHUB_HEADERS['Accept']}",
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
            except Exception:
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
    except Exception as e:
        logger.warning(f"Phase2 failed: {type(e).__name__}: {e}")

    logger.error(
        "Bedrock fetch failed: Phase1 (httpx) and Phase2 (curl) both failed. "
        f"Source: {GITHUB_JSON_URL}. "
        "Please provide a manual download URL."
    )
    return None

async def _download_jar_for_server(server: MinecraftServer, initial_task_id: str = "") -> bool:
    server_dir = server.directory
    mc_version  = (server.mc_version or "").strip()
    server_type = server.server_type.lower()
    os.makedirs(server_dir, exist_ok=True)

    # 呼び出し元から渡された初期タスクを即座に「準備中」に更新
    if initial_task_id:
        TaskManager.update(initial_task_id, 1, f"Preparing {server_type}...")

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
                # Forge インストーラーDLの進捗を TaskManager に即時登録
                forge_task = TaskManager.create(
                    label=f"Forge {mc_version}-{forge_version}",
                    task_type="download",
                    server_id=server.id,
                    detail=installer_url,
                )
                TaskManager.update(forge_task.id, 1, installer_url)
                # initial_task_id (Preparing forge... 1%) を即座に完了させて
                # フロントに残存しないようにする
                if initial_task_id and initial_task_id != forge_task.id:
                    TaskManager.done(initial_task_id)
                async with client.stream("GET", installer_url) as forge_stream:
                    forge_stream.raise_for_status()
                    forge_total = int(forge_stream.headers.get("content-length", 0))
                    forge_downloaded = 0
                    with open(installer_path, "wb") as f:
                        async for chunk in forge_stream.aiter_bytes(65536):
                            f.write(chunk)
                            forge_downloaded += len(chunk)
                            if forge_total > 0:
                                pct = max(1, int(forge_downloaded * 95 / forge_total))
                                TaskManager.update(forge_task.id, pct, installer_url)
                TaskManager.update(forge_task.id, 96, installer_url)
                TaskManager.done(forge_task.id)  # DL フェーズ完了

                # ── インストールフェーズ ──────────────────────────────────
                # type="install" で新規タスクを登録してフロントに「インストール中」を通知
                install_task = TaskManager.create(
                    label=f"Forge {mc_version}-{forge_version}",
                    task_type="install",
                    server_id=server.id,
                    detail="installing",
                )
                TaskManager.update(install_task.id, 1, "installing")

                java_path = await ensure_java(mc_version)
                logger.info(f"Running Forge --installServer in {server_dir}")
                proc = await asyncio.create_subprocess_exec(
                    java_path, "-jar", installer_name, "--installServer",
                    cwd=server_dir,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                )
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=600)
                output = stdout.decode(errors="replace")
                logger.info(f"Forge installer output (tail):\n{output[-1200:]}")

                if proc.returncode != 0:
                    logger.error(f"Forge installer failed (rc={proc.returncode})")
                    TaskManager.error(install_task.id, f"exit code: {proc.returncode}")
                    return False

                # ── インストール成功確認 ──────────────────────────────────
                # Forge 1.17+ は run.sh / run.bat を生成する
                run_script_win = os.path.join(server_dir, "run.bat")
                run_script_linux = os.path.join(server_dir, "run.sh")
                libraries_dir = os.path.join(server_dir, "libraries")

                has_run_script = (
                    os.path.isfile(run_script_win) or
                    os.path.isfile(run_script_linux)
                )
                has_libraries = os.path.isdir(libraries_dir)

                if not has_run_script and not has_libraries:
                    logger.error(
                        f"Forge installer ran but neither run script nor libraries dir found. "
                        f"Installation may have failed. Contents: {os.listdir(server_dir)}"
                    )
                    return False

                # run.sh に実行権限を付与
                if os.path.isfile(run_script_linux):
                    try:
                        st = os.stat(run_script_linux)
                        os.chmod(run_script_linux, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
                        logger.info(f"chmod +x applied to {run_script_linux}")
                    except Exception as e:
                        logger.warning(f"chmod failed: {e}")

                logger.info(
                    f"Forge server setup complete at {server_dir} "
                    f"(run_script={has_run_script}, libraries={has_libraries})"
                )
                TaskManager.done(install_task.id)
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
                if 'task' in locals():
                    TaskManager.done(task.id)

            else:
                raise ValueError(f"Unknown server type: {server_type}")

        # initial_task_id（Preparing xxx...）を確実にクリーンアップ
        # Forge は forge_task 作成時に完了させるため、その他のエディション用
        if initial_task_id:
            t_init = TaskManager.get(initial_task_id)
            if t_init and t_init.status == "running":
                TaskManager.done(initial_task_id)

        logger.info(f"Download complete: {server_dir}")
        return True

    except Exception as e:
        logger.error(f"Download failed for server {server.id}: {e}")
        # 実行中のタスクをエラー状態にする
        for t in TaskManager.list_all():
            if t.server_id == server.id and t.status == "running":
                TaskManager.error(t.id, str(e)[:200])
        return False
