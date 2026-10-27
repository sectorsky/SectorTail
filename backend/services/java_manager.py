"""
Java Version Auto-Manager
Fetches and manages Java binaries from Adoptium API

[今回修正] Android Termux 対応:
  - get_os_arch(): Termux では Adoptium API が "linux/aarch64" の JRE/JDK を
    配布しておらず (glibc ではなく bionic libc のため)、ダウンロードしても
    実行できない。そのため Termux 判定時はシステム Java
    (pkg install openjdk-21 で導入される $PREFIX/lib/jvm/...) に
    フォールバックする。
  - get_java_executable(): Termux 上では権限・ファイル名規則が Ubuntu と
    同じ (java) ためロジックは共通で問題ないが、コメントで明示する。
  - ensure_java(): Termux ではダウンロードを試みず、即座にシステム Java
    検索にフォールバックする。
"""

import glob
import os
import platform
import shutil
import stat
import tarfile
from typing import Any, Optional
import zipfile
from pathlib import Path

import httpx
from core.config import settings
from core.logging import get_logger
from core.platform_utils import is_termux

logger = get_logger(__name__)

ADOPTIUM_API = "https://api.adoptium.net/v3"

# Minecraft version → required Java version mapping
MC_JAVA_MAP = {
    "26.1": 25,
    "26.": 25,
    "1.26": 25,
    "1.25": 21,
    "1.24": 21,
    "1.23": 21,
    "1.22": 21,
    "1.21": 21,
    "1.20": 21,
    "1.19": 17,
    "1.18": 17,
    "1.17": 16,
    "1.16": 11,
    "1.15": 8,
    "1.14": 8,
    "1.13": 8,
    "1.12": 8,
    "1.11": 8,
    "1.8": 8,
}


def get_required_java(mc_version: str, server_type: str = "") -> int:
    """MCバージョンおよびサーバー種別から必要なJavaバージョンを返す"""
    stype = (server_type or "").strip().lower()
    if stype in ("velocity", "bungeecord"):
        return 21
    ver = (mc_version or "").strip()
    for prefix, java_ver in sorted(MC_JAVA_MAP.items(), reverse=True):
        if ver.startswith(prefix):
            return java_ver
    return 25  # default latest


def get_os_arch() -> tuple[str, str]:
    """
    Adoptium API 用の (os, arch) タプルを返す。

    [今回修正] Termux 対応:
      Termux (Android) では platform.system() が "Linux" を返すが、
      Adoptium は "linux" ビルドしか配布しておらず、glibc 前提のため
      bionic libc の Termux では実行できない。
      そのため is_termux() 時は (os_name="termux") を返し、
      呼び出し側 (download_java) で「Adoptium から取らない」判定に使う。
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

    # Termux (aarch64) や Raspberry Pi OS (armv7l) 等も含めて aarch64/arm64 を扱う
    if arch in ("x86_64", "amd64"):
        arch_name = "x64"
    elif arch in ("aarch64", "arm64", "armv8l"):
        arch_name = "aarch64"
    elif arch in ("armv7l", "armv6l", "arm"):
        arch_name = "arm"  # Adoptium 非対応。フォールバック判定用
    else:
        arch_name = "x64"

    return os_name, arch_name


def get_java_executable(java_dir: str) -> str:
    """
    インストール済みJavaのパスを返す。

    [今回修正] Termux 対応:
      ファイル名規則は Ubuntu と同じく "java" (拡張子なし) のため、
      探索ロジック自体は変更不要。ただし Termux 上で
      os.walk がパーミッションエラーで中断する可能性を考慮し、
      例外を安全に握りつぶす。
    """
    sys_os = platform.system().lower()
    exe = "java.exe" if sys_os == "windows" else "java"
    try:
        for root, dirs, files in os.walk(java_dir):  # noqa: B007
            for f in files:
                if f == exe:
                    full = os.path.join(root, f)
                    # [TSK-04] exec 系 API (asyncio.create_subprocess_exec 等) へは
                    # 必ず絶対パスを返す。子プロセスは cwd= (servers/<name>) 基準で
                    # 相対パスを解決するため、settings.JAVA_DIR ("./java_runtimes")
                    # 配下の相対パスをそのまま返すと [Errno 2] で起動不能となる
                    # (Ubuntu / Termux で顕在。Windows も共通で絶対パス化する)。
                    # なおフォールバックの "java" (PATH 解決に委ねる特殊値) は
                    # 絶対パス化しない (下の return を維持)。
                    return os.path.abspath(full)
    except PermissionError as e:
        logger.warning(f"get_java_executable: permission error walking {java_dir}: {e}")
    except OSError:
        logger.exception("get_java_executable: walk failed on %s", java_dir)
    return "java"  # fallback to system java


async def ensure_java(mc_version: str, server_type: str = "") -> str:
    """
    MCバージョンに合ったJavaを確保し実行ファイルパスを返す。

    [今回修正] Termux 対応:
      Termux では Adoptium API から実行可能な JDK が取得できないため、
      ダウンロード処理をスキップし、以下の優先順位で Java を解決する:

        1. settings.JAVA_DIR/jdk-<ver>/ 配下 (既に導入済みの場合)
        2. Termux 標準の JDK 配置パス ($PREFIX/lib/jvm/java-*/bin/java)
        3. システム PATH 上の "java"

      Windows / Ubuntu では従来通り Adoptium からのダウンロードを行う。
    """
    java_ver = get_required_java(mc_version, server_type=server_type)
    java_dir = Path(settings.JAVA_DIR) / f"jdk-{java_ver}"

    exe = get_java_executable(str(java_dir))
    if os.path.exists(exe):
        logger.info(f"Java {java_ver} already available at {exe}")
        return exe

    # [Termux] Adoptium 非対応のため、Termux の JDK 配置を先に探す
    if is_termux():
        # [不具合2 修正] 必要 Java バージョンを伝えて、要求以上の java を
        #   優先選択させる (openjdk-25 未提供なら openjdk-24/23/21 で fallback)。
        termux_java = _find_termux_java(required_major=java_ver)
        if termux_java != "java":
            detected = _detect_java_major_version(termux_java)
            if detected is not None and detected < java_ver:
                # 見つかったがバージョン不足→ログに明示。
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
    return "java"  # fallback to system java


def _detect_java_major_version(java_path: str) -> int | None:
    """
    [不具合2 修正] 与えられた java 実行ファイルのメジャーバージョンを
    数値で返す (例: 21, 24, 25)。失敗時は None。

    `java -version` は stderr に出力されるので stderr をキャプチャする。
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

    import re as _re

    # 例: openjdk version "25" 2025-09-16 / "21.0.4" 2024-07-16
    m = _re.search(r'version\s+"(\d+)(?:\.(\d+))?', out)
    if not m:
        return None
    major = int(m.group(1))
    # Java 8 以前は "1.8.x" 形式
    if major == 1 and m.group(2):
        try:
            return int(m.group(2))
        except ValueError:
            return None
    return major


def _find_termux_java(required_major: int | None = None) -> str:
    """
    [今回追加 / 不具合2 拡張] Termux 環境で利用可能な java 実行ファイルを探す。

    検索順:
      1. $PREFIX/lib/jvm/java-*/bin/java  (openjdk-21, openjdk-24, openjdk-25 等)
      2. $PREFIX/opt/openjdk*/bin/java    (パッケージの別レイアウト)
      3. $PREFIX/bin/java                 (JAVA_HOME 未設定の直接配置)

    required_major が指定された場合は、-version でメジャーを検知して
    「要求バージョン以上」を満たす java を優先する。検知できない/
    バージョン不足の場合は、見つかった中で最新のもの (ソート順末尾) を
    フォールバックとして返す。

    Returns:
        str: 見つかった java の絶対パス。見つからなければ "java"。
    """
    prefix = os.environ.get("PREFIX", "/data/data/com.termux/files/usr")
    candidates: list[str] = []

    # 1) $PREFIX/lib/jvm/java-*/bin/java
    jvm_glob = os.path.join(prefix, "lib", "jvm", "java-*", "bin", "java")
    try:
        for p in sorted(glob.glob(jvm_glob)):
            if os.path.isfile(p):
                candidates.append(p)
    except OSError as exc:
        logger.warning("Termux JVM discovery failed for %s: %s", jvm_glob, exc)

    # 2) $PREFIX/opt/openjdk*/bin/java (Termux のパッケージではこちらに入ることもある)
    opt_glob = os.path.join(prefix, "opt", "openjdk*", "bin", "java")
    try:
        for p in sorted(glob.glob(opt_glob)):
            if os.path.isfile(p) and p not in candidates:
                candidates.append(p)
    except OSError as exc:
        logger.warning("Termux JVM discovery failed for %s: %s", opt_glob, exc)

    # 3) $PREFIX/bin/java (シンボリックリンクの一括入り口)
    direct = os.path.join(prefix, "bin", "java")
    if os.path.isfile(direct) and direct not in candidates:
        candidates.append(direct)

    if not candidates:
        return "java"

    # [不具合2 修正] 要求バージョン以上を満たす java を優先選択。
    #   Termux の pkg には openjdk-25 がまだ存在しないバージョンがあるため、
    #   openjdk-24 や openjdk-23 が代替として入るケースをサポートする。
    #   ソート順末尾 (つまり ‘java-25’ > ‘java-24’ > ...) を優先しつつ、
    #   実際に -version で確認する (シンボリックリンクの実体とズレ対策)。
    if required_major is not None:
        # 新しいものから順に → 要求を満たすものをさがす
        for p in reversed(candidates):
            major = _detect_java_major_version(p)
            if major is not None and major >= required_major:
                return p
        # 見つからない場合は末尾 (実行可能な中では最新) をフォールバックとして返す。
        # 呼び出し側 (ensure_java) でログ・警告を出し、起動は試行させる。
        return candidates[-1]

    return candidates[-1]


async def download_java(java_ver: int, target_dir: str) -> bool:
    os_name, arch_name = get_os_arch()

    # [今回追加] Termux では Adoptium から実行可能なバイナリが取得できない。
    # 明示的に失敗させず、False を返して ensure_java() のフォールバックに回す。
    if os_name == "termux":
        logger.warning(
            f"download_java: Termux (Android) is not supported by Adoptium API. "
            f"Please install OpenJDK via 'pkg install openjdk-{java_ver}' instead."
        )
        return False

    ext = "zip" if os_name == "windows" else "tar.gz"

    url_ga = f"{ADOPTIUM_API}/binary/latest/{java_ver}/ga/{os_name}/{arch_name}/jdk/hotspot/normal/eclipse?project=jdk"
    url_ea = f"{ADOPTIUM_API}/binary/latest/{java_ver}/ea/{os_name}/{arch_name}/jdk/hotspot/normal/eclipse?project=jdk"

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
            for root, dirs, files in os.walk(target_dir):  # noqa: B007
                for f in files:
                    path = os.path.join(root, f)
                    st = os.stat(path)
                    os.chmod(path, st.st_mode | stat.S_IEXEC)

        logger.info(f"Java {java_ver} installed at {target_dir}")
        return True
    except (httpx.HTTPError, OSError, tarfile.TarError, zipfile.BadZipFile) as exc:
        logger.exception("Failed to download Java %s: %s", java_ver, exc)
        return False


def get_java_major_from_identifier(identifier: Optional[str | int]) -> Optional[int]:
    """'21', 'jdk-21', 'java-21' などの文字列からメジャーバージョン番号 (int) を抽出する。"""
    if identifier is None:
        return None
    raw = str(identifier).strip().lower()
    if raw.isdigit():
        return int(raw)
    import re
    m = re.search(r"(?:jdk|java|version)[-_]?(\d+)", raw)
    if m:
        return int(m.group(1))
    return None


def resolve_java_path_for_version(java_version: Optional[str | int]) -> Optional[str]:
    """
    指定された java_version (例: "21", "jdk-21") に対応する Java 実行ファイルの絶対パスを解決する。
    見つからない場合は None を返す。
    """
    if not java_version or not str(java_version).strip():
        return None
    ver_str = str(java_version).strip()
    major = get_java_major_from_identifier(ver_str)
    base = Path(settings.JAVA_DIR)

    candidates_dirs: list[Path] = []
    if base.exists():
        d_direct = base / ver_str
        if d_direct.is_dir():
            candidates_dirs.append(d_direct)
        if major is not None:
            d_major = base / f"jdk-{major}"
            if d_major.is_dir() and d_major not in candidates_dirs:
                candidates_dirs.append(d_major)
        for d in sorted(base.iterdir()):
            if d.is_dir() and d not in candidates_dirs:
                d_major_num = get_java_major_from_identifier(d.name)
                if major is not None and d_major_num == major:
                    candidates_dirs.append(d)

    for d in candidates_dirs:
        exe = get_java_executable(str(d))
        if os.path.isfile(exe):
            return os.path.abspath(exe)

    # Termux 環境のフォールバック
    if is_termux() and major is not None:
        termux_java = _find_termux_java(required_major=major)
        if termux_java != "java" and os.path.isfile(termux_java):
            detected = _detect_java_major_version(termux_java)
            if detected == major:
                return os.path.abspath(termux_java)

    return None


async def resolve_java_for_server(server: Any) -> str:
    """
    サーバー単位で指定された Java バージョン (server.java_version) を優先して解決し、
    未指定 (None / 空文字) の場合は Minecraft バージョンに応じた自動解決 (ensure_java) を行う。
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
                result.append({
                    "version": d.name,
                    "major": major,
                    "path": abs_path,
                    "installed": installed,
                    "vendor": "Adoptium" if "jdk-" in d.name else "Custom",
                })

    if is_termux():
        termux_java = _find_termux_java()
        if termux_java != "java" and termux_java not in seen_paths and os.path.isfile(termux_java):
            major = _detect_java_major_version(termux_java)
            seen_paths.add(termux_java)
            result.append({
                "version": f"termux-{major}" if major else "termux-java",
                "major": major,
                "path": termux_java,
                "installed": True,
                "vendor": "Termux OpenJDK",
            })

    return result


async def get_java_usage_counts(db: Any) -> dict[str, int]:
    """各 Java バージョン (またはメジャー) を使用しているサーバー数を集計する。"""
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


def delete_java(version: str) -> bool:
    """指定された Java ランタイムディレクトリを安全に削除する。"""
    if not version or not str(version).strip():
        return False
    v_clean = str(version).strip()
    if ".." in v_clean or "/" in v_clean or "\\" in v_clean:
        raise ValueError("Invalid Java version identifier")

    base = Path(settings.JAVA_DIR).resolve()
    target = (base / v_clean).resolve()
    if not str(target).startswith(str(base)):
        raise ValueError("Path traversal detected")

    if not target.exists() and v_clean.isdigit():
        target = (base / f"jdk-{v_clean}").resolve()

    if target.exists() and target.is_dir():
        shutil.rmtree(target)
        logger.info("Deleted Java runtime: %s", target)
        return True
    return False
