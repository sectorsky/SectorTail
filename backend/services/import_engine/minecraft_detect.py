"""[今回追加: インポート刷新 Part 04] Minecraft サーバー種別 / バージョン判定。

要件 REQ-012、全体編 §H-3 の確定シグネチャどおりに実装する。

detect_server(root) -> DetectResult:
  JAR ファイル・bedrock_server[.exe]・server.properties (enable-bedrock 等) を
  材料に、サーバー種別 (vanilla/paper/forge/neoforge/fabric/bedrock) と
  MC バージョン、起動 jar を推定する。

  既存の routers/servers.py の _detect_orphan_meta (種別の骨格) と
  _register_existing_server_dir (JAR 検出: installer 除外) の考え方を
  拡張・共通化したもの。判定不能/曖昧 (複数候補の JAR 等) の場合は
  ambiguous=True と candidates を返し、呼び出し側 (Phase 4 ワーカー) が
  ユーザー再選択を要求する (failed + IMPORT_VALIDATION) 判断材料とする。

Java バージョンの決定は java_manager.get_required_java (既存) を利用する。
OS 依存処理なし (pathlib / 文字列処理のみ)。
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from typing import NamedTuple, Optional

from core.logging import get_logger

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
)


class DetectResult(NamedTuple):
    server_type: str
    mc_version: str
    jar_file: str
    ambiguous: bool
    candidates: list[str]


# JAR ファイル名からサーバー種別を推定するパターン (先勝ち)
_TYPE_PATTERNS: tuple[tuple[re.Pattern, str], ...] = (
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
    """server.properties を key=value の dict として読む (失敗時は空 dict)。

    routers/servers.py の _parse_server_properties と同等の寛容なパーサ。
    壊れたバイト列・権限エラーでも例外を外へ出さない。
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
    try:
        return {entry.name for entry in root.iterdir()}
    except OSError:
        return set()


def _find_jars(root: Path) -> list[str]:
    """直下のサーバー本体候補 JAR 名一覧 (installer 等を除外)。"""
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
    """JAR ファイル名から (種別, バージョン) を推定する。得られなければ None。"""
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
    """設定ファイル・特有ディレクトリの存在からサーバー種別を推定する。"""
    try:
        # Purpur
        if (root / "purpur.yml").is_file():
            return "purpur"
        # Velocity
        if (root / "velocity.toml").is_file():
            return "velocity"
        # Youer (Youer / Mohist 系統)
        if (
            (root / "youer-config").is_dir()
            or (root / "mohist-config").is_dir()
            or (root / "youer.yml").is_file()
        ):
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
        if (
            (root / "paper.yml").is_file()
            or (root / "config" / "paper-global.yml").is_file()
        ):
            return "paper"
    except (OSError, PermissionError):
        return None
    return None


def _inspect_jar_entries(jar_path: Path) -> tuple[Optional[str], Optional[str]]:
    """JAR 内部のエントリ一覧からサーバー種別とバージョンを安全に推定する。"""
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


def detect_server(root: Path) -> DetectResult:
    """展開済みルートからサーバー種別 / MC バージョン / 起動 jar を推定する。

    判定順序:
      1. bedrock_server[.exe] の存在、または server.properties の
         enable-bedrock=true → bedrock
      2. 直下の JAR (installer 除外) から種別・バージョンを推定
         - JAR が 1 個: それを採用。種別は名前パターン、無ければ vanilla。
         - JAR が複数: ambiguous=True、candidates に全候補を返す。
      3. バージョンは JAR 名の 1.x[.y] → server.properties の version/level-name の順。

    判定不能 (JAR も bedrock バイナリも無い) は server_type="vanilla" のまま
    ambiguous=False で返す (呼び出し側が server.properties の有無等で検証する)。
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
        # 判定材料なし (JAR も bedrock も無い)。vanilla 既定で返す。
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
    mc_version = (
        version_from_name
        or entry_ver
        or props.get("version")
        or props.get("level-name")
        or ""
    )

    return DetectResult(
        server_type=final_type,
        mc_version=mc_version,
        jar_file=jar,
        ambiguous=False,
        candidates=[],
    )
