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

import logging
import re
from pathlib import Path
from typing import NamedTuple, Optional

logger = logging.getLogger(__name__)

# 許可されるサーバー種別 (routers/servers.py の ALLOWED_SERVER_TYPES と同一集合)
ALLOWED_SERVER_TYPES = ("vanilla", "paper", "forge", "neoforge", "fabric", "bedrock")


class DetectResult(NamedTuple):
    server_type: str
    mc_version: str
    jar_file: str
    ambiguous: bool
    candidates: list[str]


# JAR ファイル名からサーバー種別を推定するパターン (先勝ち)
_TYPE_PATTERNS: tuple[tuple[re.Pattern, str], ...] = (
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
        "bedrock_server" in names
        or "bedrock_server.exe" in names
        or props.get("enable-bedrock", "").lower() == "true"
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
    mc_version = version_from_name or props.get("version") or props.get("level-name") or ""
    return DetectResult(
        server_type=detected_type or "vanilla",
        mc_version=mc_version,
        jar_file=jar,
        ambiguous=False,
        candidates=[],
    )
