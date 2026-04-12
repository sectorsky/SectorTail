"""
Java Version Auto-Manager
Fetches and manages Java binaries from Adoptium API
"""
import asyncio
import logging
import os
import platform
import stat
import tarfile
import zipfile
import httpx
from pathlib import Path
from core.config import settings

logger = logging.getLogger(__name__)

ADOPTIUM_API = "https://api.adoptium.net/v3"

# Minecraft version → required Java version mapping
MC_JAVA_MAP = {
    "26.1": 25, "26.": 25, "1.26": 25,
    "1.25": 21, "1.24": 21, "1.23": 21, "1.22": 21, "1.21": 21,
    "1.20": 21, "1.19": 17, "1.18": 17, "1.17": 16,
    "1.16": 11, "1.15": 8,  "1.14": 8,  "1.13": 8,
    "1.12": 8,  "1.11": 8,  "1.8": 8,
}


def get_required_java(mc_version: str) -> int:
    """MCバージョンから必要なJavaバージョンを返す"""
    for prefix, java_ver in sorted(MC_JAVA_MAP.items(), reverse=True):
        if mc_version.startswith(prefix):
            return java_ver
    return 25  # default latest


def get_os_arch() -> tuple[str, str]:
    sys_os = platform.system().lower()
    arch = platform.machine().lower()
    if sys_os == "windows":
        os_name = "windows"
    elif sys_os == "linux":
        os_name = "linux"
    elif sys_os == "darwin":
        os_name = "mac"
    else:
        os_name = "linux"

    if arch in ("x86_64", "amd64"):
        arch_name = "x64"
    elif arch in ("aarch64", "arm64"):
        arch_name = "aarch64"
    else:
        arch_name = "x64"

    return os_name, arch_name


def get_java_executable(java_dir: str) -> str:
    """インストール済みJavaのパスを返す"""
    sys_os = platform.system().lower()
    exe = "java.exe" if sys_os == "windows" else "java"
    for root, dirs, files in os.walk(java_dir):
        for f in files:
            if f == exe:
                full = os.path.join(root, f)
                return full
    return "java"  # fallback to system java


async def ensure_java(mc_version: str) -> str:
    """MCバージョンに合ったJavaを確保し実行ファイルパスを返す"""
    java_ver = get_required_java(mc_version)
    java_dir = Path(settings.JAVA_DIR) / f"jdk-{java_ver}"

    exe = get_java_executable(str(java_dir))
    if os.path.exists(exe):
        logger.info(f"Java {java_ver} already available at {exe}")
        return exe

    logger.info(f"Downloading Java {java_ver} for MC {mc_version}...")
    downloaded = await download_java(java_ver, str(java_dir))
    if downloaded:
        exe = get_java_executable(str(java_dir))
        return exe
    return "java"


async def download_java(java_ver: int, target_dir: str) -> bool:
    os_name, arch_name = get_os_arch()
    ext = "zip" if os_name == "windows" else "tar.gz"

    url_ga = (
        f"{ADOPTIUM_API}/binary/latest/{java_ver}/ga"
        f"/{os_name}/{arch_name}/jdk/hotspot/normal/eclipse"
        f"?project=jdk"
    )
    url_ea = (
        f"{ADOPTIUM_API}/binary/latest/{java_ver}/ea"
        f"/{os_name}/{arch_name}/jdk/hotspot/normal/eclipse"
        f"?project=jdk"
    )

    os.makedirs(target_dir, exist_ok=True)
    archive_path = os.path.join(target_dir, f"jdk-{java_ver}.{ext}")

    try:
        async with httpx.AsyncClient(timeout=300, follow_redirects=True) as client:
            try:
                resp = await client.get(url_ga)
                resp.raise_for_status()
                url_to_use = url_ga
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    logger.info(f"Java {java_ver} GA not found, trying EA...")
                    resp = await client.get(url_ea)
                    resp.raise_for_status()
                    url_to_use = url_ea
                else:
                    raise

            async with client.stream("GET", url_to_use) as stream_resp:
                stream_resp.raise_for_status()
                with open(archive_path, "wb") as f:
                    async for chunk in stream_resp.aiter_bytes(chunk_size=65536):
                        f.write(chunk)

        # 展開
        if ext == "tar.gz":
            with tarfile.open(archive_path) as tf:
                tf.extractall(target_dir)
        else:
            with zipfile.ZipFile(archive_path) as zf:
                zf.extractall(target_dir)

        os.remove(archive_path)

        # 実行権限付与 (Linux/Mac)
        if os_name != "windows":
            for root, dirs, files in os.walk(target_dir):
                for f in files:
                    path = os.path.join(root, f)
                    st = os.stat(path)
                    os.chmod(path, st.st_mode | stat.S_IEXEC)

        logger.info(f"Java {java_ver} installed at {target_dir}")
        return True
    except Exception as e:
        logger.error(f"Failed to download Java {java_ver}: {e}")
        return False


async def list_installed_javas() -> list:
    result =[]
    base = Path(settings.JAVA_DIR)
    if not base.exists():
        return result
    for d in base.iterdir():
        if d.is_dir():
            exe = get_java_executable(str(d))
            result.append({"version": d.name, "path": exe, "installed": os.path.exists(exe)})
    return result
