# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Java runtime discovery and download management service supporting Termux, Linux, and Windows.
JA: Termux、Linux、および Windows をサポートする Java ランタイム検出および自動ダウンロード管理サービス。
"""

import asyncio
import glob
import os
import platform
import re
import shutil
import stat
import tarfile
import zipfile
from pathlib import Path
from typing import Any, Optional

import httpx
from core.config import settings
from core.logging import get_logger
from core.platform_utils import is_termux

from services.task_manager import BgTask, TaskManager

logger = get_logger(__name__)

# EN: Track active Java download asyncio tasks per major version to prevent duplicate concurrent installs.
# JA: メジャーバージョン別の進行中ダウンロードタスクを追跡し、同一バージョンの重複実行を防止する。
_active_java_downloads: dict[int, tuple[str, asyncio.Task[bool]]] = {}

ADOPTIUM_API = "https://api.adoptium.net/v3"

# EN: Supported Java LTS major versions ordered from newest to oldest.
# JA: サポート対象の Java LTS メジャーバージョン一覧（新しい順）。
SUPPORTED_JAVA_LTS_VERSIONS: tuple[int, ...] = (25, 21, 17, 11, 8)

# EN: Server types that operate as standalone proxies or cross-play companion services.
# JA: スタンドアロンのプロキシまたはクロスプレイ・接続補助サービスとして動作するサーバー種別。
_PROXY_AND_COMPANION_TYPES: frozenset[str] = frozenset(
    {
        "velocity",
        "bungeecord",
        "waterdogpe",
        "viaproxy",
        "geyser_standalone",
        "bedrock_connect",
        "mc_xbox_broadcast",
    }
)

# EN: Server types that run mod loaders sensitive to bytecode/ASM classloader compatibility.
# JA: バイトコード・ASM クラスローダー互換性の影響を受ける Mod ローダー系サーバー種別。
_MOD_LOADER_TYPES: frozenset[str] = frozenset({"forge", "neoforge", "fabric", "youer"})

# EN: Baseline prefix mapping from Minecraft release families to recommended Java LTS versions.
# JA: Minecraft リリース系統から推奨 Java LTS メジャーバージョンへの基本マッピング。
MC_JAVA_MAP = {
    "26.1": 25,
    "26.": 25,
    "1.26": 25,
    "1.25": 21,
    "1.24": 21,
    "1.23": 21,
    "1.22": 21,
    "1.21": 21,
    "1.20.5": 21,
    "1.20.6": 21,
    "1.20": 17,
    "1.19": 17,
    "1.18": 17,
    "1.17": 17,
    "1.16": 8,
    "1.15": 8,
    "1.14": 8,
    "1.13": 8,
    "1.12": 8,
    "1.11": 8,
    "1.10": 8,
    "1.9": 8,
    "1.8": 8,
    "1.7": 8,
}


def get_required_java(mc_version: str, server_type: str = "") -> int:
    """
    EN: Return recommended Java LTS major version based on Minecraft version and server platform type.
    JA: Minecraft バージョンおよびサーバー種別に基づいて推奨 Java LTS メジャーバージョンを返す。
    """
    stype = (server_type or "").strip().lower()
    if stype in _PROXY_AND_COMPANION_TYPES:
        return 21

    ver = (mc_version or "").strip()
    if not ver or ver.lower() == "latest":
        return 21 if stype in _MOD_LOADER_TYPES else 25

    if ver == "26" or ver.startswith("26."):
        return 25

    # EN: Parse standard 1.x.y Minecraft version strings to distinguish 1.20.5+ (Java 21) from 1.17-1.20.4 (Java 17) and <=1.16.5 (Java 8).
    # JA: 標準の 1.x.y 形式の Minecraft バージョンを解析し、1.20.5以降（Java 21）、1.17〜1.20.4（Java 17）、1.16.5以下（Java 8）を判定する。
    mc_match = re.match(r"^1\.(\d+)(?:\.(\d+))?(?:$|[-+_a-zA-Z])", ver)
    if mc_match:
        minor = int(mc_match.group(1))
        patch = int(mc_match.group(2) or 0)
        if minor >= 26:
            return 25
        if minor >= 21 or (minor == 20 and patch >= 5):
            return 21
        if 17 <= minor <= 19 or (minor == 20 and patch <= 4):
            return 17
        if 1 <= minor <= 16:
            return 8

    for prefix, java_ver in sorted(MC_JAVA_MAP.items(), key=lambda kv: len(kv[0]), reverse=True):
        if ver.startswith(prefix):
            return java_ver

    # EN: Fallback to modern LTS (21 for mod loaders, 25 for general/unknown versions) rather than legacy Java 8.
    # JA: パース不能なバージョン文字列の場合は Java 8 ではなく最新系の LTS（Mod系は 21、それ以外は 25）へフォールバックする。
    return 21 if stype in _MOD_LOADER_TYPES else 25


def get_os_arch() -> tuple[str, str]:
    """
    EN: Return the (os_name, arch_name) tuple used to query the Adoptium binary API.
        On Termux (Android bionic libc), returns os_name="termux" so callers bypass glibc binaries.
    JA: Adoptium API 用の (os_name, arch_name) タプルを返す。
        Termux (Android bionic libc) 環境では glibc バイナリが動作しないため os_name="termux" を返す。
    """
    sys_os = platform.system().lower()
    arch = platform.machine().lower()

    if is_termux():
        os_name = "termux"
    elif sys_os == "windows":
        os_name = "windows"
    elif sys_os == "linux":
        os_name = "linux"
    elif sys_os == "darwin":
        os_name = "mac"
    else:
        os_name = "linux"

    # EN: Normalize CPU architecture identifiers across x86_64, ARM64 (Termux/Raspberry Pi), and 32-bit ARM.
    # JA: x86_64、ARM64（Termux / Raspberry Pi 等）、および 32bit ARM のアーキテクチャ識別子を正規化する。
    if arch in ("x86_64", "amd64"):
        arch_name = "x64"
    elif arch in ("aarch64", "arm64", "armv8l"):
        arch_name = "aarch64"
    elif arch in ("armv7l", "armv6l", "arm"):
        arch_name = "arm"
    else:
        arch_name = "x64"

    return os_name, arch_name


def get_java_executable(java_dir: str) -> str:
    """
    EN: Return absolute filesystem path to installed Java runtime executable matching major version.
    JA: 指定ディレクトリ配下のインストール済み Java 実行ファイルの絶対パスを返す。
    """
    sys_os = platform.system().lower()
    exe = "java.exe" if sys_os == "windows" else "java"
    try:
        for root, dirs, files in os.walk(java_dir):  # noqa: B007
            for f in files:
                if f == exe:
                    full = os.path.join(root, f)
                    # EN: Always return an absolute path for subprocess execution because child processes run with cwd set to the server directory.
                    # JA: 子プロセスはサーバーディレクトリを cwd として起動されるため、相対パスによる起動失敗を防ぐべく常に絶対パスを返す。
                    return os.path.abspath(full)
    except PermissionError as e:
        logger.warning(f"get_java_executable: permission error walking {java_dir}: {e}")
    except OSError:
        logger.exception("get_java_executable: walk failed on %s", java_dir)
    return "java"


async def ensure_java(mc_version: str, server_type: str = "") -> str:
    """
    EN: Ensure a compatible Java runtime is available for the target server and return its executable path.
        On Termux, resolves local JDK packages under $PREFIX/lib/jvm instead of downloading glibc builds from Adoptium.
    JA: 対象サーバーに適合する Java ランタイムを確保し実行ファイルパスを返す。
        Termux 環境では Adoptium からのダウンロードを行わず、$PREFIX/lib/jvm 配下の JDK を優先解決する。
    """
    java_ver = get_required_java(mc_version, server_type=server_type)
    java_dir = Path(settings.JAVA_DIR) / f"jdk-{java_ver}"

    exe = get_java_executable(str(java_dir))
    if os.path.exists(exe):
        logger.info(f"Java {java_ver} already available at {exe}")
        return exe

    # EN: On Termux, discover locally installed OpenJDK packages before falling back to PATH.
    # JA: Termux 環境では Adoptium 非対応のため、ローカル導入済みの OpenJDK パッケージを探索する。
    if is_termux():
        # EN: Prefer Java runtime matching or exceeding required major version with fallback.
        # JA: 要求メジャーバージョン以上を満たす java を優先選択し、未提供時は下位バージョンへフォールバックする。
        termux_java = _find_termux_java(required_major=java_ver)
        if termux_java != "java":
            detected = _detect_java_major_version(termux_java)
            if detected is not None and detected < java_ver:
                logger.warning(
                    f"Termux: found Java {detected} at {termux_java}, but Minecraft "
                    f"{mc_version} requires Java {java_ver}+. The server may fail to start. "
                    f"Please install a newer JDK, e.g. 'pkg install openjdk-{java_ver}' "
                    f"(fallbacks: openjdk-{java_ver - 1}, openjdk-{java_ver - 2}, openjdk-21)."
                )
            else:
                logger.info(f"Termux: using system Java {detected or '?'} at {termux_java} (required: {java_ver}+)")
        else:
            logger.warning(
                f"Termux: no suitable Java found under $PREFIX/lib/jvm. "
                f"Please run 'pkg install openjdk-{java_ver}' "
                f"(or a lower-numbered fallback available on your Termux: "
                f"openjdk-{max(java_ver - 1, 21)}, openjdk-21)."
            )
        return termux_java

    logger.info(f"Downloading Java {java_ver} for MC {mc_version}...")
    downloaded = await download_java(java_ver, str(java_dir))
    if downloaded:
        exe = get_java_executable(str(java_dir))
        return exe
    return "java"


def _detect_java_major_version(java_path: str) -> int | None:
    """
    EN: Detect major version integer of given Java executable by parsing version command output.
    JA: バージョンコマンド出力を解析し、指定された java 実行ファイルのメジャーバージョン数値を検出する。
    """
    if not java_path or not os.path.isfile(java_path):
        return None
    try:
        import subprocess

        result = subprocess.run(
            [java_path, "-version"],
            capture_output=True,
            timeout=5,
            text=True,
        )
        out = (result.stderr or "") + (result.stdout or "")
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        logger.warning("Java version detection failed for %s: %s", java_path, exc)
        return None

    m = re.search(r'version\s+"(\d+)(?:\.(\d+))?', out)
    if not m:
        return None
    major = int(m.group(1))
    # EN: Parse Java 8 version strings formatted as 1.8.x.
    # JA: 1.8.x 形式で出力される Java 8 のバージョン文字列を解析する。
    if major == 1 and m.group(2):
        try:
            return int(m.group(2))
        except ValueError:
            return None
    return major


def _find_termux_java(required_major: int | None = None) -> str:
    """
    EN: Discover available Java runtime executables in Termux environment matching required major version.
    JA: 要求メジャーバージョンを満たす Termux 環境内の利用可能な java 実行ファイルを探索する。
    """
    prefix = os.environ.get("PREFIX", "/data/data/com.termux/files/usr")
    candidates: list[str] = []

    jvm_glob = os.path.join(prefix, "lib", "jvm", "java-*", "bin", "java")
    try:
        for p in sorted(glob.glob(jvm_glob)):
            if os.path.isfile(p):
                candidates.append(p)
    except OSError as exc:
        logger.warning("Termux JVM discovery failed for %s: %s", jvm_glob, exc)

    opt_glob = os.path.join(prefix, "opt", "openjdk*", "bin", "java")
    try:
        for p in sorted(glob.glob(opt_glob)):
            if os.path.isfile(p) and p not in candidates:
                candidates.append(p)
    except OSError as exc:
        logger.warning("Termux JVM discovery failed for %s: %s", opt_glob, exc)

    direct = os.path.join(prefix, "bin", "java")
    if os.path.isfile(direct) and direct not in candidates:
        candidates.append(direct)

    if not candidates:
        return "java"

    # EN: Prefer Java runtime satisfying required version, supporting available Termux OpenJDK packages.
    # JA: 要求バージョンを満たす java を優先選択し、Termux の利用可能な OpenJDK パッケージをサポートする。
    if required_major is not None:
        for p in reversed(candidates):
            major = _detect_java_major_version(p)
            if major is not None and major >= required_major:
                return p
        return candidates[-1]

    return candidates[-1]


def _normalize_arch_label(raw: str) -> str:
    """
    EN: Normalize CPU architecture identifier for consistent UI display across hosts.
    JA: ホストや JDK ごとの CPU アーキテクチャ表記を画面表示向けに正規化する。
    """
    token = raw.strip().lower()
    if token in {"x64", "amd64", "x86_64"}:
        return "x86_64"
    if token in {"arm64", "aarch64", "armv8l"}:
        return "aarch64"
    return token or "x86_64"


def _detect_java_arch(install_dir: Optional[Path] = None) -> str:
    """
    EN: Inspect JDK `release` file for `OS_ARCH` metadata or fall back to normalized host architecture.
    JA: JDK 配下の `release` ファイルから `OS_ARCH` を読み取り、未検出時はホストアーキテクチャへフォールバックする。
    """
    if install_dir is not None and install_dir.is_dir():
        candidates = [install_dir / "release", *sorted(install_dir.glob("*/release"))]
        for rel_file in candidates:
            if rel_file.is_file():
                try:
                    content = rel_file.read_text(encoding="utf-8", errors="ignore")
                    match = re.search(r'^OS_ARCH\s*=\s*"?([A-Za-z0-9_.\-]+)"?', content, re.MULTILINE)
                    if match:
                        return _normalize_arch_label(match.group(1))
                except OSError:
                    pass
    machine = platform.machine().strip()
    return _normalize_arch_label(machine or get_os_arch()[1])


def _extract_java_archive_sync(archive_path: str, target_dir: str, ext: str, os_name: str) -> None:
    """
    EN: Validate archive members against path traversal/unsafe links and extract JDK files on a worker thread.
    JA: ワーカースレッド上でパストラバーサル・危険リンク検査を行った上で JDK アーカイブを展開し実行権限を付与する。
    """
    from services.path_safety import UnsafePathError, resolve_within, validate_archive_members

    if ext == "tar.gz":
        with tarfile.open(archive_path) as tf:
            members = tf.getmembers()
            validate_archive_members(target_dir, [m.name for m in members])
            for m in members:
                if not (m.isfile() or m.isdir() or m.issym() or m.islnk()):
                    raise tarfile.TarError(f"Unsupported tar member type: {m.name}")
                if m.issym() or m.islnk():
                    # EN: Allow internal relative links inside target_dir but block links escaping extraction root.
                    # JA: 展開先ディレクトリ内部で完結するリンクのみ許可し、外部へ脱出するリンクを拒否する。
                    member_dst = resolve_within(target_dir, m.name)
                    base_dir = member_dst.parent if m.issym() else os.path.abspath(target_dir)
                    link_target = os.path.abspath(os.path.join(str(base_dir), m.linkname))
                    try:
                        resolve_within(target_dir, os.path.relpath(link_target, os.path.abspath(target_dir)))
                    except UnsafePathError as exc:
                        raise tarfile.TarError(f"Unsafe tar link target: {m.name} -> {m.linkname}") from exc
            if hasattr(tarfile, "fully_trusted_filter"):
                tf.extractall(target_dir, filter="fully_trusted")
            else:
                tf.extractall(target_dir)
    else:
        with zipfile.ZipFile(archive_path) as zf:
            infos = zf.infolist()
            validate_archive_members(target_dir, [i.filename for i in infos])
            for i in infos:
                if stat.S_ISLNK((int(i.external_attr) >> 16) & 0xFFFF):
                    raise zipfile.BadZipFile(f"Unsafe symlink entry in Java archive: {i.filename}")
            zf.extractall(target_dir)

    os.remove(archive_path)

    # EN: Ensure execute permissions are set on extracted binaries on POSIX systems.
    # JA: POSIX 環境において展開後のバイナリに実行権限を付与する。
    if os_name != "windows":
        for root, dirs, files in os.walk(target_dir):  # noqa: B007
            for f in files:
                path = os.path.join(root, f)
                st = os.stat(path)
                os.chmod(path, st.st_mode | stat.S_IEXEC)


async def download_java(java_ver: int, target_dir: str, task_id: Optional[str] = None) -> bool:
    """
    EN: Download and extract an Adoptium Temurin JDK archive for the given Java major version.
    JA: 指定された Java メジャーバージョンの Adoptium Temurin JDK アーカイブをダウンロードして展開する。
    """
    os_name, arch_name = get_os_arch()

    # EN: Skip Adoptium download on Termux because glibc builds cannot execute on Android bionic libc.
    # JA: Termux 環境では Adoptium の glibc ビルドが実行できないため、ダウンロードをスキップして False を返す。
    if os_name == "termux":
        logger.warning(
            f"download_java: Termux (Android) is not supported by Adoptium API. "
            f"Please install OpenJDK via 'pkg install openjdk-{java_ver}' instead."
        )
        if task_id:
            TaskManager.error(task_id, "i18n:java.termux_hint")
        return False

    ext = "zip" if os_name == "windows" else "tar.gz"

    url_ga = f"{ADOPTIUM_API}/binary/latest/{java_ver}/ga/{os_name}/{arch_name}/jdk/hotspot/normal/eclipse?project=jdk"
    url_ea = f"{ADOPTIUM_API}/binary/latest/{java_ver}/ea/{os_name}/{arch_name}/jdk/hotspot/normal/eclipse?project=jdk"

    os.makedirs(target_dir, exist_ok=True)
    archive_path = os.path.join(target_dir, f"jdk-{java_ver}.{ext}")

    try:
        if task_id:
            TaskManager.update(task_id, 5, "i18n:tasks.phase_downloading")
        async with httpx.AsyncClient(timeout=300, follow_redirects=True) as client:
            downloaded_ok = False
            for idx, candidate_url in enumerate((url_ga, url_ea)):
                async with client.stream("GET", candidate_url) as stream_resp:
                    if stream_resp.status_code == 404 and idx == 0:
                        logger.info(f"Java {java_ver} GA not found, trying EA...")
                        continue
                    stream_resp.raise_for_status()
                    raw_cl = str(stream_resp.headers.get("content-length") or "").strip()
                    total_bytes = int(raw_cl) if raw_cl.isdigit() else 0
                    downloaded = 0
                    last_pct = 10
                    if task_id:
                        TaskManager.update(task_id, 10, "i18n:tasks.phase_downloading")
                    with open(archive_path, "wb") as f:
                        async for chunk in stream_resp.aiter_bytes(chunk_size=65536):
                            f.write(chunk)
                            downloaded += len(chunk)
                            if task_id and total_bytes > 0:
                                pct = min(75, 10 + int((downloaded * 65) / total_bytes))
                                if pct >= last_pct + 4:
                                    last_pct = pct
                                    TaskManager.update(task_id, pct, "i18n:tasks.phase_downloading")
                    downloaded_ok = True
                    break
            if not downloaded_ok:
                raise RuntimeError(f"Failed to download Java {java_ver} from Adoptium")

        if task_id:
            TaskManager.update(task_id, 80, "i18n:tasks.phase_extracting")
        await asyncio.to_thread(_extract_java_archive_sync, archive_path, target_dir, ext, os_name)
        if task_id:
            TaskManager.update(task_id, 95, "i18n:tasks.phase_finalizing")
            TaskManager.done(task_id, "i18n:tasks.status_done")

        logger.info(f"Java {java_ver} installed at {target_dir}")
        return True
    except (httpx.HTTPError, OSError, tarfile.TarError, zipfile.BadZipFile, RuntimeError) as exc:
        logger.exception("Failed to download Java %s: %s", java_ver, exc)
        if os.path.exists(archive_path):
            try:
                os.remove(archive_path)
            except OSError:
                pass
        if task_id:
            TaskManager.error(task_id, "i18n:java.error.download_failed")
        return False


def start_java_download_task(java_ver: int, target_dir: str) -> BgTask:
    """
    EN: Schedule an asynchronous JDK download job in TaskManager, reusing an active job if already running.
    JA: TaskManager 上に非同期 JDK ダウンロードタスクを登録し、同一バージョンの実行中タスクがあれば再利用する。
    """
    existing = _active_java_downloads.get(java_ver)
    if existing:
        existing_task = TaskManager.get(existing[0])
        if existing_task and existing_task.status == "running" and not existing[1].done():
            return existing_task

    task = TaskManager.create(
        label=f"Java {java_ver}",
        task_type="download",
        detail="i18n:tasks.phase_downloading",
    )

    async def _runner() -> bool:
        try:
            return await download_java(java_ver, target_dir, task_id=task.id)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Unexpected failure during Java %s background download: %s", java_ver, exc)
            TaskManager.error(task.id, "i18n:java.error.download_failed")
            return False
        finally:
            active_entry = _active_java_downloads.get(java_ver)
            if active_entry and active_entry[0] == task.id:
                _active_java_downloads.pop(java_ver, None)

    bg_task = asyncio.create_task(_runner())
    _active_java_downloads[java_ver] = (task.id, bg_task)
    return task


def get_java_major_from_identifier(identifier: Optional[str | int]) -> Optional[int]:
    """
    EN: Extract major version integer from string identifier (e.g. '21', 'jdk-21', 'java-21').
    JA: '21', 'jdk-21', 'java-21' などのバージョン識別文字列からメジャーバージョン番号 (int) を抽出する。
    """
    if identifier is None:
        return None
    raw = str(identifier).strip().lower()
    if raw.isdigit():
        return int(raw)
    m = re.search(r"(?:jdk|java|version)[-_]?(\d+)", raw)
    if m:
        return int(m.group(1))
    return None


def resolve_java_path_for_version(java_version: Optional[str | int]) -> Optional[str]:
    """
    EN: Resolve absolute executable path for given Java version identifier with fallback matching.
    JA: 指定された java_version 識別子に対応する Java 実行ファイルの絶対パスを解決する。
    """
    if not java_version or not str(java_version).strip():
        return None
    ver_str = str(java_version).strip()
    major = get_java_major_from_identifier(ver_str)
    base = Path(settings.JAVA_DIR)

    candidates_dirs: list[Path] = []
    if base.exists():
        base_resolved = base.resolve()
        if "\x00" not in ver_str and ".." not in ver_str and "/" not in ver_str and "\\" not in ver_str and ver_str != ".":
            d_direct = base / ver_str
            try:
                if d_direct.is_dir() and not d_direct.is_symlink() and d_direct.resolve().is_relative_to(base_resolved):
                    candidates_dirs.append(d_direct)
            except (OSError, ValueError):
                pass
        if major is not None:
            d_major = base / f"jdk-{major}"
            try:
                if d_major.is_dir() and not d_major.is_symlink() and d_major.resolve().is_relative_to(base_resolved) and d_major not in candidates_dirs:
                    candidates_dirs.append(d_major)
            except (OSError, ValueError):
                pass
        for d in sorted(base.iterdir()):
            if d.is_dir() and d not in candidates_dirs:
                d_major_num = get_java_major_from_identifier(d.name)
                if major is not None and d_major_num == major:
                    candidates_dirs.append(d)

    for d in candidates_dirs:
        exe = get_java_executable(str(d))
        if os.path.isfile(exe):
            return os.path.abspath(exe)

    # EN: Fallback to Termux OpenJDK installation when running on Termux.
    # JA: Termux 環境での実行時は Termux の OpenJDK インストールパスへフォールバックする。
    if is_termux() and major is not None:
        termux_java = _find_termux_java(required_major=major)
        if termux_java != "java" and os.path.isfile(termux_java):
            detected = _detect_java_major_version(termux_java)
            if detected == major:
                return os.path.abspath(termux_java)

    return None


async def resolve_java_for_server(server: Any) -> str:
    """
    EN: Resolve Java runtime executable for server prioritizing server.java_version with platform fallback.
    JA: サーバー個別設定 (server.java_version) を優先し、プラットフォームに応じた Java を解決する。
    """
    stype = (getattr(server, "server_type", "") or "").strip().lower()
    if stype == "bedrock":
        return "java"

    custom_jv = (getattr(server, "java_version", "") or "").strip()
    if custom_jv:
        resolved_path = resolve_java_path_for_version(custom_jv)
        if resolved_path:
            return resolved_path

        s_name = getattr(server, "display_name", "") or getattr(server, "name", "") or getattr(server, "id", "")
        logger.warning(
            "Configured Java '%s' for server '%s' was not found on system. Falling back to auto-ensured Java...",
            custom_jv,
            s_name,
        )

    mc_ver = getattr(server, "mc_version", "") or ""
    return await ensure_java(mc_ver, server_type=stype)


async def list_installed_javas() -> list[dict]:
    """
    EN: Enumerate all installed Java runtimes in the managed directory and Termux environment.
    JA: 管理ディレクトリ内および Termux 環境にインストールされている全 Java ランタイムを列挙する。
    """
    result: list[dict] = []
    seen_paths: set[str] = set()
    base = Path(settings.JAVA_DIR)
    if base.exists():
        for d in sorted(base.iterdir()):
            if d.is_dir():
                exe = get_java_executable(str(d))
                installed = os.path.exists(exe)
                major = get_java_major_from_identifier(d.name)
                if installed:
                    detected_major = _detect_java_major_version(exe)
                    if detected_major is not None:
                        major = detected_major
                abs_path = os.path.abspath(exe) if installed else exe
                seen_paths.add(abs_path)
                result.append(
                    {
                        "version": d.name,
                        "major": major,
                        "path": abs_path,
                        "installed": installed,
                        "vendor": "Adoptium" if "jdk-" in d.name else "Custom",
                        "arch": _detect_java_arch(d),
                    }
                )

    if is_termux():
        termux_java = _find_termux_java()
        if termux_java != "java" and termux_java not in seen_paths and os.path.isfile(termux_java):
            major = _detect_java_major_version(termux_java)
            seen_paths.add(termux_java)
            result.append(
                {
                    "version": f"termux-{major}" if major else "termux-java",
                    "major": major,
                    "path": termux_java,
                    "installed": True,
                    "vendor": "Termux OpenJDK",
                    "arch": _detect_java_arch(None),
                }
            )

    return result


async def get_java_usage_counts(db: Any) -> dict[str, int]:
    """
    EN: Aggregate count of configured servers utilizing each installed Java runtime version.
    JA: インストール済み各 Java ランタイムを使用しているサーバー数を集計して返す。
    """
    from models import MinecraftServer
    from sqlalchemy import select

    result: dict[str, int] = {}
    try:
        stmt = select(MinecraftServer.java_version).where(
            MinecraftServer.server_type != "bedrock",
            MinecraftServer.java_version.isnot(None),
            MinecraftServer.java_version != "",
        )
        rows = await db.execute(stmt)
        for (jv,) in rows:
            if not jv:
                continue
            key = str(jv).strip()
            result[key] = result.get(key, 0) + 1
            major = get_java_major_from_identifier(key)
            if major is not None:
                m_key = str(major)
                if m_key != key:
                    result[m_key] = result.get(m_key, 0) + 1
                jdk_key = f"jdk-{major}"
                if jdk_key != key:
                    result[jdk_key] = result.get(jdk_key, 0) + 1
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to count Java usage: %s", exc)
    return result


async def get_java_usage_details(
    db: Any,
    allowed_server_ids: Optional[set[str]] = None,
) -> dict[str, list[dict[str, str]]]:
    """
    EN: Return per-runtime lists of configured servers filtered by an optional server scope set.
    JA: オプションのサーバースコープで絞り込んだ、Java ランタイムごとの利用サーバー詳細一覧を返す。
    """
    from models import MinecraftServer
    from sqlalchemy import select

    result: dict[str, list[dict[str, str]]] = {}
    seen_per_key: dict[str, set[str]] = {}
    try:
        stmt = select(
            MinecraftServer.id,
            MinecraftServer.name,
            MinecraftServer.display_name,
            MinecraftServer.status,
            MinecraftServer.java_version,
        ).where(
            MinecraftServer.server_type != "bedrock",
            MinecraftServer.java_version.isnot(None),
            MinecraftServer.java_version != "",
        )
        rows = await db.execute(stmt)
        for sid, sname, disp_name, sstatus, jv in rows:
            if not jv:
                continue
            if allowed_server_ids is not None and sid not in allowed_server_ids:
                continue
            entry = {
                "id": str(sid),
                "name": str(disp_name or sname or sid),
                "status": str(sstatus or "stopped"),
            }
            key = str(jv).strip()
            keys = [key]
            major = get_java_major_from_identifier(key)
            if major is not None:
                if str(major) != key:
                    keys.append(str(major))
                jdk_key = f"jdk-{major}"
                if jdk_key != key:
                    keys.append(jdk_key)
            for k in keys:
                seen = seen_per_key.setdefault(k, set())
                if sid not in seen:
                    seen.add(sid)
                    result.setdefault(k, []).append(entry)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to load Java usage details: %s", exc)
    return result


def delete_java(version: str) -> bool:
    """
    EN: Safely delete specified Java runtime directory tree from local installation storage.
    JA: 指定された Java ランタイムディレクトリをローカルストレージから安全に削除する。
    """
    if not version or not str(version).strip():
        return False
    v_clean = str(version).strip()
    if v_clean in {".", ".."} or ".." in v_clean or "/" in v_clean or "\\" in v_clean or "\x00" in v_clean:
        raise ValueError("Invalid Java version identifier")

    base = Path(settings.JAVA_DIR).resolve()
    raw_target = base / v_clean
    if raw_target.is_symlink():
        raise ValueError("Path traversal detected")
    target = raw_target.resolve()
    if not target.is_relative_to(base) or target == base:
        raise ValueError("Path traversal detected")

    if not target.exists() and v_clean.isdigit():
        raw_fallback = base / f"jdk-{v_clean}"
        if raw_fallback.is_symlink():
            raise ValueError("Path traversal detected")
        target = raw_fallback.resolve()
        if not target.is_relative_to(base) or target == base:
            raise ValueError("Path traversal detected")

    if target.exists() and target.is_dir():
        shutil.rmtree(target)
        logger.info("Deleted Java runtime: %s", target)
        return True
    return False
