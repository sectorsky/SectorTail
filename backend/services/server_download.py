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
    meta_url = (
        "https://files.minecraftforge.net/net/minecraftforge/forge/"
        "maven-metadata.json"
    )
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            resp = await client.get(meta_url)
            resp.raise_for_status()
            data = resp.json()

        forge_builds: list[str] = data.get(mc_version,[])
        if not forge_builds:
            for key in data:
                if key.startswith(mc_version):
                    forge_builds = data[key]
                    break

        if not forge_builds:
            return {"latest": None, "recommended": None, "versions":[]}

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

        sorted_builds = sorted(
            forge_builds,
            key=lambda v:[int(x) for x in re.split(r"[.\-]", v) if x.isdigit()],
            reverse=True,
        )
        return {
            "latest": latest_ver,
            "recommended": recommended_ver,
            "versions": sorted_builds[:30],
        }
    except Exception as e:
        logger.warning(f"Failed to fetch Forge versions for {mc_version}: {e}")
        return {"latest": None, "recommended": None, "versions":[]}

async def _fetch_bedrock_latest_version(
    client: httpx.AsyncClient,
) -> Optional[str]:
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
                versions = os_section.get("versions",[])
                if isinstance(versions, list) and versions:
                    stable = versions[-1]
            if not stable:
                return None
            version_str = str(stable).strip()
            logger.info(f"Bedrock stable[{os_key}]: {version_str}")
            return version_str
        except Exception as _e:
            logger.warning(f"_parse_version error: {_e}")
            return None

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

    try:
        logger.info(f"Bedrock Phase2: curl → {GITHUB_JSON_URL}")
        curl_cmd =[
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
                    build_ids = builds_data.get("builds",[])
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

            elif server_type == "vanilla":
                manifest_url = "https://launchermeta.mojang.com/mc/game/version_manifest_v2.json"
                resp = await client.get(manifest_url)
                resp.raise_for_status()
                data = resp.json()
                versions = data.get("versions",[])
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

            elif server_type == "forge":
                forge_version = (server.jvm_args or "").strip()
                m = re.search(r"(?:neo)?forge-[\d.]+-(.+?)-installer\.jar", server.jar_file or "")
                if m:
                    forge_version = m.group(1)

                if not forge_version:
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
                forge_task = TaskManager.create(
                    label=f"Forge {mc_version}-{forge_version}",
                    task_type="download",
                    server_id=server.id,
                    detail=installer_url,
                )
                TaskManager.update(forge_task.id, 1, installer_url)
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
                TaskManager.done(forge_task.id)

                install_task = TaskManager.create(
                    label=f"Forge {mc_version}-{forge_version}",
                    task_type="install",
                    server_id=server.id,
                    detail="installing",
                )
                TaskManager.update(install_task.id, 1, "installing")

                # Forgeインストーラー実行時もバージョンを正しく判定してJava 25を要求する
                java_ver_to_use = mc_version
                if (mc_version and mc_version.startswith("26.")) or (forge_version and forge_version.startswith("26.")):
                    java_ver_to_use = "26.1"
                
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
                    java_path, "-jar", installer_name, "--installServer",
                    cwd=server_dir,
                    env=env,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                )
                
                async def _read_install_output():
                    while True:
                        line = await proc.stdout.readline()
                        if not line:
                            break
                        decoded = line.decode(errors="replace").strip()
                        if decoded:
                            TaskManager.update(install_task.id, 50, decoded[:60])
                
                await asyncio.gather(_read_install_output(), proc.wait())

                if proc.returncode != 0:
                    logger.error(f"Forge installer failed (rc={proc.returncode})")
                    TaskManager.error(install_task.id, f"exit code: {proc.returncode}")
                    return False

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
                TaskManager.update(install_task.id, 100, "Done")
                TaskManager.done(install_task.id)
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

                fabric_loader_ver, fabric_installer_ver = _parse_fabric_args(server.jvm_args)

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

                for d in ["mods", "config"]:
                    os.makedirs(os.path.join(server_dir, d), exist_ok=True)

                with open(os.path.join(server_dir, ".fabric_versions"), "w") as fh:
                    fh.write(f"{mc_version},{fabric_loader_ver},{fabric_installer_ver}\n")

                logger.info(
                    f"Fabric server setup complete at {server_dir} "
                    f"(mc={mc_version} loader={fabric_loader_ver} installer={fabric_installer_ver})"
                )

            elif server_type == "bedrock":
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
                    chunks_list =[]
                    async for chunk in r.aiter_bytes(65536):
                        chunks_list.append(chunk)
                        downloaded += len(chunk)
                        if total > 0:
                            pct = max(5, int(downloaded * 90 / total))
                            TaskManager.update(task.id, pct, dl_url)
                resp_content = b"".join(chunks_list)
                TaskManager.update(task.id, 95, dl_url)
                
                class _FakeResp:
                    content = resp_content
                    headers = r.headers
                    url = r.url
                resp = _FakeResp()

                if not bedrock_version:
                    for src in[str(resp.url), resp.headers.get("content-disposition", "")]:
                        m = re.search(r"bedrock-server-([\d.]+)\.zip", src)
                        if m:
                            bedrock_version = m.group(1)
                            break

                TaskManager.update(task.id, 96, "Extracting...")
                
                def _extract_bedrock_zip(content_bytes, dest_dir, task_id):
                    with zipfile.ZipFile(io.BytesIO(content_bytes)) as zf:
                        members = zf.infolist()
                        total = len(members)
                        current = 0
                        for member in members:
                            zf.extract(member, dest_dir)
                            current += 1
                            if current % max(1, total // 20) == 0:
                                pct = 96 + int((current / total) * 3)
                                TaskManager.update(task_id, pct, f"Extracting... {current}/{total}")

                await asyncio.to_thread(_extract_bedrock_zip, resp.content, server_dir, task.id)
                TaskManager.update(task.id, 99, "Finalizing...")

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
                    TaskManager.update(task.id, 100, "Done")
                    TaskManager.done(task.id)

            else:
                raise ValueError(f"Unknown server type: {server_type}")

        if initial_task_id:
            t_init = TaskManager.get(initial_task_id)
            if t_init and t_init.status == "running":
                TaskManager.done(initial_task_id)

        logger.info(f"Download complete: {server_dir}")
        return True

    except Exception as e:
        logger.error(f"Download failed for server {server.id}: {e}")
        for t in TaskManager.list_all():
            if t.server_id == server.id and t.status == "running":
                TaskManager.error(t.id, str(e)[:200])
        return False