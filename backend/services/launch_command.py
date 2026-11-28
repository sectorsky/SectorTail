# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft launch command resolution service constructing process arguments across mod loaders.
JA: 各種 Mod ローダーに対応してプロセス起動引数を組み立てる Minecraft 起動コマンド解決サービス。
"""

from __future__ import annotations

import glob
import os
import platform
import re
import shlex
from typing import Any, Dict, List, Optional

# Bedrock を示す server_type の候補 (拡張性のため set 化)
_BEDROCK_TYPES = {"bedrock"}

# argfile (win_args.txt / unix_args.txt) 起動を持つ Modded タイプ
_MODDED_TYPES = {"forge", "neoforge"}

# プロキシおよびネットワーク補助サーバー (--nogui 引数を付与しない)
_PROXY_TYPES = {
    "velocity",
    "bungeecord",
    "waterdogpe",
    "mc_xbox_broadcast",
    "geyser_standalone",
    "bedrock_connect",
    "viaproxy",
}

# EN: Metadata key prefixes excluded from JVM launch arguments.
# JA: JVM 引数として渡してはいけないメタ情報プレフィックス。
_META_PREFIXES = ("fabric_loader=", "fabric_installer=", "bedrock_manual_url=")

# EN: Dangerous JVM arguments capable of loading arbitrary native code or executing OS commands.
# JA: 任意のネイティブコード読み込みやOSコマンド実行を引き起こす危険なJVM引数プレフィックス。
FORBIDDEN_JVM_ARG_PREFIXES = (
    "-xx:onerror=",
    "-xx:onoutofmemoryerror=",
    "-javaagent:",
    "-agentlib:",
    "-agentpath:",
    "-xrun",
    "-djava.library.path=",
)


def _is_safe_jvm_token(token: str) -> bool:
    cleaned = token.strip()
    if not cleaned:
        return False
    # EN: Block Java @argfile references so untrusted files cannot inject forbidden JVM flags.
    # JA: 外部ファイル経由で危険な JVM 引数を注入されるのを防ぐため @argfile 指定を遮断する。
    if cleaned.startswith("@"):
        return False
    low = cleaned.lower()
    if any(low.startswith(p) for p in FORBIDDEN_JVM_ARG_PREFIXES):
        return False
    if any(low.startswith(p) for p in _META_PREFIXES):
        return False
    return True


def _read_safe_argfile_tokens(argfile_path: str) -> List[str]:
    """
    EN: Parse JVM options from user_jvm_args.txt line-by-line while stripping comments, @argfiles, and dangerous flags.
    JA: user_jvm_args.txt からコメント行・@argfile・危険なフラグを排除して安全な JVM 引数のみを抽出する。
    """
    if not argfile_path or os.path.islink(argfile_path) or not os.path.isfile(argfile_path):
        return []
    safe_tokens: List[str] = []
    try:
        with open(argfile_path, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                try:
                    parts = shlex.split(stripped, comments=True)
                except ValueError:
                    parts = stripped.split()
                for tok in parts:
                    if _is_safe_jvm_token(tok):
                        safe_tokens.append(tok)
    except OSError:
        return []
    return safe_tokens


def _is_bedrock(server_type: str | None) -> bool:
    return (server_type or "").strip().lower() in _BEDROCK_TYPES


def _is_windows() -> bool:
    return platform.system().lower() == "windows"


def _bedrock_default_exe() -> str:
    """
    EN: Return default Bedrock server executable filename with platform-specific extension.
    JA: プラットフォームに応じた拡張子を持つ Bedrock サーバーの既定実行ファイル名を返す。
    """
    return "bedrock_server.exe" if _is_windows() else "bedrock_server"


def _normalize_launch_file(server_type: str, launch_file: str | None) -> str:
    """
    EN: Normalize custom launch script or executable filename stripping unsafe path segments.
    JA: 危険なパス文字を除去してカスタム起動スクリプトまたは実行ファイル名を正規化する。
    """
    lf = (launch_file or "").strip()
    if _is_bedrock(server_type):
        return lf or _bedrock_default_exe()
    return lf or "server.jar"


def _split_jvm_args(jvm_args: str | None) -> List[str]:
    """
    EN: Tokenize raw JVM argument string into argument list handling quoted substrings and filtering unsafe options.
    JA: クォート文字列を適切に処理しながら危険な引数を除去して JVM 引数文字列をトークンリストへ分割する。
    """
    if not jvm_args:
        return []
    try:
        tokens = shlex.split(jvm_args)
    except ValueError:
        # 引用符が閉じていない等の場合は素朴に split
        tokens = jvm_args.split()
    return [t for t in tokens if _is_safe_jvm_token(t)]


# ---------------------------------------------------------------------------
# Forge / NeoForge の argfile 検出
# ---------------------------------------------------------------------------
def _detect_runtime_version(stype: str, server_dir: str, jar_file: str) -> tuple[str, tuple[str, ...]]:
    """Forge / NeoForge のランタイム識別子と libraries サブパスを返す。

    services/minecraft.py の ForgeProcess._detect_forge_runtime_version /
    NeoForgeProcess._detect_forge_runtime_version と同一の規則:
      - まず installer jar のファイル名から推定する
      - 取れなければ libraries 以下のディレクトリ走査にフォールバックする
    """
    if stype == "neoforge":
        sub = ("net", "neoforged", "neoforge")
        m = re.search(
            r"neoforge-([\d.]+(?:-[A-Za-z0-9.]+)?)-installer\.jar",
            jar_file or "",
        )
    else:
        sub = ("net", "minecraftforge", "forge")
        m = re.search(
            r"(?:neo)?forge-([\d.]+-[\d.]+(?:\.[\d.]+)*)-installer\.jar",
            jar_file or "",
        )
    if m:
        return m.group(1), sub

    matches = sorted(p for p in glob.glob(os.path.join(server_dir, "libraries", *sub, "*")) if os.path.isdir(p))
    return (os.path.basename(matches[-1]) if matches else ""), sub


def find_modded_argfile(
    server_type: str,
    server_dir: str,
    jar_file: str = "",
) -> Optional[str]:
    """
    EN: Detect Forge or NeoForge launch argument file (win_args.txt or unix_args.txt) in server directory.
    JA: サーバーディレクトリ内の Forge または NeoForge 起動 argfile を検出する。
    """
    stype = (server_type or "").strip().lower()
    if stype not in _MODDED_TYPES or not server_dir:
        return None
    arg_name = "win_args.txt" if _is_windows() else "unix_args.txt"
    runtime_version, sub = _detect_runtime_version(stype, server_dir, jar_file)

    if runtime_version:
        candidate = os.path.join(server_dir, "libraries", *sub, runtime_version, arg_name)
        if os.path.isfile(candidate):
            return candidate

    matches = sorted(glob.glob(os.path.join(server_dir, "libraries", *sub, "*", arg_name)))
    return matches[-1] if matches else None


def _to_rel_argfile(path: str, server_dir: str) -> str:
    """
    EN: Convert absolute argfile path into normalized relative path anchored to server root.
    JA: argfile の絶対パスをサーバーディレクトリ基準の正規化スラッシュ区切り相対パスへ変換する。
    """
    rel = os.path.relpath(path, server_dir)
    return rel.replace(os.sep, "/")


# ---------------------------------------------------------------------------
# メイン: 実起動 argv の生成 (単一ソース)
# ---------------------------------------------------------------------------
def build_launch_argv(
    server_type: str,
    launch_file: str,
    min_mem: str,
    max_mem: str,
    jvm_args: str,
    *,
    jar_file: str = "",
    java_path: str = "java",
    server_dir: str = "",
) -> List[str]:
    """実際の起動で使用する argv を生成する (表示用と実起動用の単一ソース)。

    Parameters
    ----------
    server_type : str
        "vanilla" / "paper" / "forge" / "neoforge" / "fabric" / "bedrock" / "youer" 等
    launch_file : str
        起動ファイル名 (Java版=jar名 / Bedrock=実行ファイル名)。
        空欄の場合は jar_file → 既定値 の順でフォールバックする
        (services/minecraft.py:MinecraftProcess.__init__ の挙動と同一)。
    min_mem, max_mem : str
        "1G" / "2048M" 等の JVM メモリ指定。Bedrock では無視される。
    jvm_args : str
        追加 JVM 引数 (スペース区切り)。メタ情報プレフィックスは除外される。
        Bedrock では無視される。
    jar_file : str
        サーバーレコード上の jar ファイル名。launch_file 未指定時の
        フォールバックおよび Forge/NeoForge ランタイム識別子の推定に使う。
    java_path : str
        Java 実行ファイルパス (既定 "java")。
    server_dir : str
        サーバーディレクトリ。Forge / NeoForge の argfile / run.sh 検出に使う。
        空の場合は argfile / run.sh 検出を行わず jar 直起動形式を返す。
    """
    stype = (server_type or "").strip().lower()

    # --- Bedrock (統合版): メモリ / JVM引数は使わない。バイナリを実行するだけ ---
    if _is_bedrock(stype):
        lf = _normalize_launch_file(stype, launch_file)
        if _is_windows():
            return [lf]
        return [lf if lf.startswith("./") else f"./{lf}"]

    # --- Java 版: launch_file 未指定 (空) は jar_file へフォールバック ---
    lf = _normalize_launch_file(stype, launch_file or jar_file)

    # --- Forge / NeoForge: argfile → run.sh/run.bat → jar 直起動 の順で決定 ---
    if stype in _MODDED_TYPES and server_dir:
        argfile = find_modded_argfile(stype, server_dir, jar_file)
        if argfile:
            # Forge 1.17+ / NeoForge の推奨起動形式。
            # run.bat / run.sh を経由せず Java を直接起動することで
            # Windows の .bat 実行差異やシェル依存を回避する。
            cmd: List[str] = [java_path or "java"]
            if min_mem:
                cmd.append(f"-Xms{min_mem}")
            if max_mem:
                cmd.append(f"-Xmx{max_mem}")
            cmd.extend(_split_jvm_args(jvm_args))
            user_jvm_args = os.path.join(server_dir, "user_jvm_args.txt")
            cmd.extend(_read_safe_argfile_tokens(user_jvm_args))
            cmd.append(f"@{_to_rel_argfile(argfile, server_dir)}")
            cmd.append(f"@{_to_rel_argfile(argfile, server_dir)}")
            cmd.append("nogui")
            return cmd

        run_script = "run.bat" if _is_windows() else "run.sh"
        run_script_path = os.path.join(server_dir, run_script)
        if os.path.isfile(run_script_path):
            if _is_windows():
                return ["cmd.exe", "/d", "/c", run_script, "nogui"]
            return ["bash", run_script, "nogui"]

    # --- Vanilla / Paper / Purpur / Folia / Fabric / Youer / Proxy / (argfile 無しの Forge/NeoForge) ---
    cmd = [java_path or "java"]
    if min_mem:
        cmd.append(f"-Xms{min_mem}")
    if max_mem:
        cmd.append(f"-Xmx{max_mem}")

    # EN: For Youer servers using TerminalConsoleAppender and JLine, inject terminal flags
    #     to enable DumbTerminal under non-interactive piped stdin, ensuring console commands and clean stop.
    # JA: TerminalConsoleAppender および JLine を採用する Youer サーバー向けに、
    #     パイプ経由の非対話的標準入力下でも DumbTerminal を有効化し、
    #     コンソールコマンド受付および正常停止を可能にするフラグを付与する。
    if stype == "youer":
        user_args = jvm_args or ""
        if "-Dterminal.jline=" not in user_args:
            cmd.append("-Dterminal.jline=true")
        if "-Dterminal.ansi=" not in user_args:
            cmd.append("-Dterminal.ansi=true")

    cmd.extend(_split_jvm_args(jvm_args))
    if stype == "geyser_standalone":
        cmd.extend(["-jar", lf, "nogui"])
    elif stype == "bedrock_connect":
        cmd.extend(["-jar", lf, "nodb=true"])
    elif stype == "viaproxy":
        cmd.extend(["-jar", lf, "--cli"])
    elif stype in _PROXY_TYPES:
        cmd.extend(["-jar", lf])
    else:
        cmd.extend(["-jar", lf, "--nogui"])
    return cmd


def build_launch_preview(
    server_type: str,
    launch_file: str,
    min_mem: str,
    max_mem: str,
    jvm_args: str,
    *,
    jar_file: str = "",
    java_path: str = "java",
    server_dir: str = "",
) -> Dict[str, Any]:
    """
    EN: Construct display preview string of server launch command for UI configuration screens.
    JA: UI 設定画面表示用にサーバー起動コマンドのプレビュー文字列を生成する。
    """
    stype = (server_type or "").strip().lower()
    argv = build_launch_argv(
        stype,
        launch_file,
        min_mem,
        max_mem,
        jvm_args,
        jar_file=jar_file,
        java_path=java_path,
        server_dir=server_dir,
    )
    is_bedrock = _is_bedrock(stype)
    return {
        "argv": argv,
        # 表示用は空白を含むトークンを shlex.quote で安全に連結する
        "command": " ".join(shlex.quote(t) for t in argv),
        "edition": "bedrock" if is_bedrock else "java",
        "notes": {
            "memory_relevant": not is_bedrock,
            "jvm_args_relevant": not is_bedrock,
        },
    }


def launch_file_exists(
    directory: str,
    server_type: str,
    launch_file: str,
    jar_file: str = "",
) -> bool:
    """
    EN: Verify whether specified launch executable or script physically exists in server directory.
    JA: 指定された起動実行ファイルまたはスクリプトがサーバーディレクトリ内に実在するか確認する。
    """
    if not directory or not os.path.isdir(directory):
        return False
    stype = (server_type or "").strip().lower()
    lf = _normalize_launch_file(stype, (launch_file or "").strip() or ("" if _is_bedrock(stype) else jar_file))
    path = os.path.join(directory, lf)
    return os.path.isfile(path) and os.path.getsize(path) > 0
