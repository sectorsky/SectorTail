# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft server type and version detector inspecting config files and jar manifest entries.
JA: 設定ファイルおよびJARマニフェストエントリを走査してMinecraftサーバー種別とバージョンを推定する判定モジュール。
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from typing import NamedTuple, Optional

from core.logging import get_logger

from services.neoforge_version import derive_mc_version as _derive_neoforge_mc_version

logger = get_logger(__name__)

# 許可されるサーバー種別 (routers/servers.py / services/server_download.py の ALLOWED_SERVER_TYPES と同一集合)
ALLOWED_SERVER_TYPES = (
    "vanilla",
    "paper",
    "forge",
    "neoforge",
    "fabric",
    "bedrock",
    "purpur",
    "folia",
    "velocity",
    "bungeecord",
    "youer",
    "waterdogpe",
    "geyser_standalone",
    "bedrock_connect",
    "mc_xbox_broadcast",
    "viaproxy",
)


class DetectResult(NamedTuple):
    """
    EN: Result container representing inferred server type, Minecraft version, startup jar, and ambiguity status.
    JA: 推定されたサーバー種別、Minecraftバージョン、起動JAR名、および曖昧状態を保持する結果コンテナ。
    """

    server_type: str
    mc_version: str
    jar_file: str
    ambiguous: bool
    candidates: list[str]


# JAR ファイル名からサーバー種別を推定するパターン (先勝ち)
_TYPE_PATTERNS: tuple[tuple[re.Pattern, str], ...] = (
    (re.compile(r"geyser", re.IGNORECASE), "geyser_standalone"),
    (re.compile(r"bedrockconnect", re.IGNORECASE), "bedrock_connect"),
    (re.compile(r"mcxboxbroadcast", re.IGNORECASE), "mc_xbox_broadcast"),
    (re.compile(r"waterdog", re.IGNORECASE), "waterdogpe"),
    (re.compile(r"viaproxy", re.IGNORECASE), "viaproxy"),
    (re.compile(r"purpur", re.IGNORECASE), "purpur"),
    (re.compile(r"folia", re.IGNORECASE), "folia"),
    (re.compile(r"velocity", re.IGNORECASE), "velocity"),
    (re.compile(r"bungeecord", re.IGNORECASE), "bungeecord"),
    (re.compile(r"youer", re.IGNORECASE), "youer"),
    (re.compile(r"paper", re.IGNORECASE), "paper"),
    (re.compile(r"neoforge", re.IGNORECASE), "neoforge"),
    (re.compile(r"forge", re.IGNORECASE), "forge"),
    (re.compile(r"fabric", re.IGNORECASE), "fabric"),
    (re.compile(r"(?:spigot|bukkit)", re.IGNORECASE), "paper"),  # 派生は paper 系として扱う
)

# JAR ファイル名から MC バージョンを推定するパターン (1.x.y / 1.x)
_VERSION_PATTERN = re.compile(r"(1\.\d+(?:\.\d+)?)")

# サーバー本体として採用しない JAR (installer 等)
_EXCLUDE_JAR_KEYWORDS = ("installer", "install")


def _parse_server_properties(path: Path) -> dict[str, str]:
    """
    EN: Parse server.properties file into key-value dictionary handling comments and encodings safely.
    JA: コメントやエンコーディングを安全に処理しながらserver.propertiesファイルを辞書として解析する。
    """
    props: dict[str, str] = {}
    try:
        raw = path.read_bytes().decode("utf-8", errors="replace")
    except (PermissionError, OSError):
        return props
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        props[key.strip()] = value.strip()
    return props


def _list_root_names(root: Path) -> set[str]:
    """
    EN: List all direct child file and folder names under the extracted root directory.
    JA: 展開ルート直下のすべてのファイル名およびディレクトリ名を一覧化する。
    """
    try:
        return {entry.name for entry in root.iterdir()}
    except OSError:
        return set()


def _find_jars(root: Path) -> list[str]:
    """
    EN: Enumerate candidate server JAR filenames excluding installer and tool binaries.
    JA: インストーラーやツール系バイナリを除外したサーバー本体候補のJARファイル名一覧を抽出する。
    """
    jars: list[str] = []
    try:
        for entry in root.iterdir():
            if not entry.is_file():
                continue
            name = entry.name
            if not name.endswith(".jar"):
                continue
            lower = name.lower()
            if any(kw in lower for kw in _EXCLUDE_JAR_KEYWORDS):
                continue
            jars.append(name)
    except OSError:
        return []
    return sorted(jars)


def _infer_type_and_version_from_jar(jar_name: str) -> tuple[Optional[str], Optional[str]]:
    """
    EN: Infer server type and version string from candidate JAR filename patterns.
    JA: 候補JARファイル名のパターンからサーバー種別およびバージョン文字列を推定する。
    """
    detected_type: Optional[str] = None
    for pattern, stype in _TYPE_PATTERNS:
        if pattern.search(jar_name):
            detected_type = stype
            break
    version: Optional[str] = None
    m = _VERSION_PATTERN.search(jar_name)
    if m:
        version = m.group(1)
    return detected_type, version


def _inspect_config_files(root: Path) -> Optional[str]:
    """
    EN: Infer server type based on characteristic configuration files and directory structures.
    JA: 特有の設定ファイルやディレクトリ構造の存在からサーバー種別を推定する。
    """
    try:
        # Purpur
        if (root / "purpur.yml").is_file():
            return "purpur"
        # Velocity
        if (root / "velocity.toml").is_file():
            return "velocity"
        # WaterdogPE
        if (root / "waterdog.yml").is_file() or (root / "waterdogpe.yml").is_file():
            return "waterdogpe"
        # BedrockConnect
        if (root / "serverlist.json").is_file():
            return "bedrock_connect"
        # ViaProxy
        if (root / "viaproxy.yml").is_file() or (root / "viaproxy.conf").is_file():
            return "viaproxy"
        # Youer (Youer / Mohist 系統)
        if (root / "youer-config").is_dir() or (root / "mohist-config").is_dir() or (root / "youer.yml").is_file():
            return "youer"
        # Folia
        if (
            (root / "folia.yml").is_file()
            or (root / "folia-global.yml").is_file()
            or (root / "config" / "folia-global.yml").is_file()
        ):
            return "folia"
        # BungeeCord: config.yml 内の listeners: または ip_forward:
        cfg = root / "config.yml"
        if cfg.is_file():
            try:
                content = cfg.read_bytes().decode("utf-8", errors="replace")
                if "listeners:" in content or "ip_forward:" in content:
                    return "bungeecord"
            except (OSError, PermissionError):
                pass
        # Paper
        if (root / "paper.yml").is_file() or (root / "config" / "paper-global.yml").is_file():
            return "paper"
    except (OSError, PermissionError):
        return None
    return None


def _inspect_jar_entries(jar_path: Path) -> tuple[Optional[str], Optional[str]]:
    """
    EN: Safely inspect internal zip entries and manifests inside JAR files to infer server type and version.
    JA: JARファイル内のZIPエントリおよびマニフェストを安全に走査してサーバー種別とバージョンを推定する。
    """
    if not jar_path.is_file():
        return None, None
    try:
        if not zipfile.is_zipfile(jar_path):
            return None, None
    except (OSError, PermissionError):
        return None, None

    detected_type: Optional[str] = None
    detected_ver: Optional[str] = None

    try:
        with zipfile.ZipFile(jar_path, "r") as zf:
            namelist = zf.namelist()

            # バージョン抽出 (version.json があれば優先)
            if "version.json" in namelist:
                try:
                    data = json.loads(zf.read("version.json").decode("utf-8", errors="replace"))
                    vid = str(data.get("id") or "").strip()
                    m = _VERSION_PATTERN.search(vid)
                    if m:
                        detected_ver = m.group(1)
                except Exception:  # noqa: BLE001
                    pass

            # エントリパスからサーバー種別を特定 (シグネチャの独自性順)
            for entry in namelist:
                low = entry.lower()
                # Folia (Threaded regions)
                if "threadedregions" in low or ("folia" in low and not low.endswith(".png")):
                    detected_type = "folia"
                    break
                # Purpur
                if "org/purpurmc/purpur" in low or "purpur.yml" in low:
                    detected_type = "purpur"
                    break
                # Velocity
                if "velocity.toml" in low or "com/velocitypowered" in low:
                    detected_type = "velocity"
                    break
                # BungeeCord
                if "net/md_5/bungee" in low:
                    detected_type = "bungeecord"
                    break
                # Youer
                if "net/youer" in low or "com/mohistmc/youer" in low:
                    detected_type = "youer"
                    break
                # NeoForge
                if "net/neoforged" in low:
                    detected_type = "neoforge"
                    break
                # Forge
                if "net/minecraftforge" in low:
                    detected_type = "forge"
                    break
                # Fabric
                if "net/fabricmc" in low:
                    detected_type = "fabric"
                    break
                # Paper
                if "io/papermc/paper" in low or "com/destroystokyo/paper" in low:
                    detected_type = "paper"
                    break
    except Exception:  # noqa: BLE001
        return None, None

    return detected_type, detected_ver


def _detect_modern_modded(root: Path, props: dict[str, str]) -> Optional[DetectResult]:
    """
    EN: Detect jarless Forge (1.17+) and NeoForge installations via library argfiles or launch scripts.
    JA: サーバー本体 JAR を持たない Forge (1.17+) や NeoForge 構成を libraries 階層および起動スクリプトから検出する。
    """
    script_texts: list[str] = []
    for script_name in ("run.sh", "run.bat"):
        script_path = root / script_name
        if script_path.is_file():
            try:
                script_texts.append(script_path.read_bytes().decode("utf-8", errors="replace"))
            except OSError:
                pass
    combined_scripts = "\n".join(script_texts)

    def _pick_launch_marker(lib_root: Path) -> str:
        for arg_name in ("unix_args.txt", "win_args.txt"):
            found = sorted(lib_root.glob(f"*/{arg_name}"))
            if found:
                return found[0].relative_to(root).as_posix()
        for script_name in ("run.sh", "run.bat"):
            if (root / script_name).is_file():
                return script_name
        return ""

    # EN: Check NeoForge directory structure (`libraries/net/neoforged/neoforge/<ver>`) or launch script reference.
    # JA: NeoForge のディレクトリ構成および run.sh/run.bat 内の参照パスを検査する。
    neoforge_dir = root / "libraries" / "net" / "neoforged" / "neoforge"
    nf_versions = sorted(p.name for p in neoforge_dir.iterdir() if p.is_dir()) if neoforge_dir.is_dir() else []
    nf_script_match = re.search(r"libraries[/\\]net[/\\]neoforged[/\\]neoforge[/\\]([^/\\\s\"']+)", combined_scripts)
    if nf_versions or nf_script_match:
        ver_token = nf_versions[-1] if nf_versions else nf_script_match.group(1)  # type: ignore[union-attr]
        mc_ver = _derive_neoforge_mc_version(ver_token) or ""
        if not mc_ver:
            m = _VERSION_PATTERN.search(ver_token)
            mc_ver = m.group(1) if m else (props.get("version") or "")
        return DetectResult(
            server_type="neoforge",
            mc_version=mc_ver,
            jar_file=_pick_launch_marker(neoforge_dir),
            ambiguous=False,
            candidates=[],
        )

    # EN: Check modern jarless Forge layout (`libraries/net/minecraftforge/forge/<ver>`).
    # JA: モダン Forge (1.17+) のライブラリ配置および起動スクリプト参照パスを検査する。
    forge_dir = root / "libraries" / "net" / "minecraftforge" / "forge"
    fg_versions = sorted(p.name for p in forge_dir.iterdir() if p.is_dir()) if forge_dir.is_dir() else []
    fg_script_match = re.search(
        r"libraries[/\\]net[/\\]minecraftforge[/\\]forge[/\\]([^/\\\s\"']+)", combined_scripts
    )
    if fg_versions or fg_script_match:
        ver_token = fg_versions[-1] if fg_versions else fg_script_match.group(1)  # type: ignore[union-attr]
        m = _VERSION_PATTERN.search(ver_token)
        mc_ver = m.group(1) if m else (props.get("version") or "")
        return DetectResult(
            server_type="forge",
            mc_version=mc_ver,
            jar_file=_pick_launch_marker(forge_dir),
            ambiguous=False,
            candidates=[],
        )

    # EN: Fallback to launch script markers + user_jvm_args.txt when scripts reference NeoForge/Forge directly.
    # JA: `user_jvm_args.txt` や起動スクリプト内のローダー識別子からサーバー種別を補完判定する。
    has_runner = any((root / name).is_file() for name in ("run.sh", "run.bat", "user_jvm_args.txt"))
    if has_runner and combined_scripts:
        low_scripts = combined_scripts.lower()
        if "neoforge" in low_scripts:
            return DetectResult(
                server_type="neoforge",
                mc_version=props.get("version") or "",
                jar_file="run.sh" if (root / "run.sh").is_file() else ("run.bat" if (root / "run.bat").is_file() else ""),
                ambiguous=False,
                candidates=[],
            )
        if "forge" in low_scripts:
            return DetectResult(
                server_type="forge",
                mc_version=props.get("version") or "",
                jar_file="run.sh" if (root / "run.sh").is_file() else ("run.bat" if (root / "run.bat").is_file() else ""),
                ambiguous=False,
                candidates=[],
            )

    return None


def detect_server(root: Path) -> DetectResult:
    """
    EN: Detect server type, Minecraft version, and primary startup jar from extracted directory root.
    JA: 展開済みルートディレクトリからサーバー種別、Minecraftバージョン、および起動JARを推定する。
    """
    root = Path(root)
    names = _list_root_names(root)
    props = _parse_server_properties(root / "server.properties")

    # ── Bedrock 判定 ──
    is_bedrock = (
        "bedrock_server" in names or "bedrock_server.exe" in names or props.get("enable-bedrock", "").lower() == "true"
    )
    if is_bedrock:
        version = props.get("version") or props.get("level-name") or ""
        return DetectResult(
            server_type="bedrock",
            mc_version=version,
            jar_file="",
            ambiguous=False,
            candidates=[],
        )

    # ── Java 系: JAR 検出 ──
    jars = _find_jars(root)
    if not jars:
        # EN: Check modern jarless Forge (1.17+) / NeoForge structures before defaulting to vanilla.
        # JA: JAR が存在しない場合は vanilla へフォールバックする前に jarless 構成の Forge / NeoForge を検査する。
        modded = _detect_modern_modded(root, props)
        if modded is not None:
            return modded
        return DetectResult(
            server_type="vanilla",
            mc_version=(props.get("version") or props.get("level-name") or ""),
            jar_file="server.jar",
            ambiguous=False,
            candidates=[],
        )

    if len(jars) > 1:
        # 複数候補 → 曖昧。ユーザー選択を要求するための材料を返す。
        return DetectResult(
            server_type="vanilla",
            mc_version="",
            jar_file="",
            ambiguous=True,
            candidates=jars,
        )

    jar = jars[0]
    detected_type, version_from_name = _infer_type_and_version_from_jar(jar)

    # JAR 名で特定できない場合は設定ファイル・JAR内部エントリを検査
    config_type = _inspect_config_files(root)
    entry_type, entry_ver = _inspect_jar_entries(root / jar)

    final_type = detected_type or config_type or entry_type or "vanilla"
    mc_version = version_from_name or entry_ver or props.get("version") or props.get("level-name") or ""

    return DetectResult(
        server_type=final_type,
        mc_version=mc_version,
        jar_file=jar,
        ambiguous=False,
        candidates=[],
    )
