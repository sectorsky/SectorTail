"""
起動コマンド生成ロジック (表示用 / 実起動用の単一ソース)
==========================================================

[改修①-2 (今回修正)]
前回改修 ([改修①]) では「設定画面への表示用プレビュー」だけを生成する
``build_launch_preview`` を新設したが、実際の起動処理 (services/minecraft.py)
はこのモジュールを使わず独自にコマンドを組み立てていた。
その結果、以下の乖離が生じ「設定に表示される起動コマンド」と
「実際に使われる起動コマンド」が一致しない不具合となっていた。

  - ForgeProcess / NeoForgeProcess は argfile (unix_args.txt / win_args.txt) や
    run.sh / run.bat 経由で起動する分岐を持つが、プレビューは常に
    ``java ... -jar <launch_file> --nogui`` 形式を表示していた。
  - さらに minecraft.py 側のパッチ適用ミス (インデント崩れ) により、
    Forge / NeoForge では argfile / run.sh 経由の起動コマンド末尾にも
    無条件で ``-jar <launch_file> --nogui`` が追記されていた。

本モジュールは「実際に起動で使う argv」を生成する ``build_launch_argv`` を
単一ソース (Single Source of Truth) として提供し、
services/minecraft.py (実起動) と routers/servers.py (プレビュー表示) の
双方が同じ関数を呼ぶ構成に統一する。これにより表示と実起動は常に一致する。

プラットフォーム互換
--------------------
- Windows / Ubuntu / Termux 共通の純粋ロジックのみで構成する。
  実行ファイル名判定のみ Windows: bedrock_server.exe / それ以外: bedrock_server。
- argfile 検出は OS ごとのファイル名 (win_args.txt / unix_args.txt) を使い分ける。

戻り値
------
build_launch_argv(server_type, launch_file, min_mem, max_mem, jvm_args,
                  *, jar_file="", java_path="java", server_dir="")
    -> List[str]   # 実起動でそのまま使う argv (要素は個別トークン)

build_launch_preview(...)  # 後方互換ラッパー
    -> {
        "argv": [str, ...],
        "command": str,       # 表示用に shlex.quote 済みトークンを join
        "edition": "java" | "bedrock",
        "notes": {"memory_relevant": bool, "jvm_args_relevant": bool},
      }

launch_file_exists(directory, server_type, launch_file, jar_file)
    -> bool        # 指定された起動ファイルがサーバーディレクトリに存在するか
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

# プロキシサーバー (Velocity / BungeeCord は JOptSimple により --nogui 引数を拒否するため付与しない)
_PROXY_TYPES = {"velocity", "bungeecord"}

# JVM 引数として渡してはいけないメタ情報プレフィックス
# (services/minecraft.py:FabricProcess._clean_jvm_args と整合)
_META_PREFIXES = ("fabric_loader=", "fabric_installer=", "bedrock_manual_url=")


def _is_bedrock(server_type: str | None) -> bool:
    return (server_type or "").strip().lower() in _BEDROCK_TYPES


def _is_windows() -> bool:
    return platform.system().lower() == "windows"


def _bedrock_default_exe() -> str:
    """OS に応じた Bedrock 実行ファイル名 (拡張子付き) を返す。"""
    return "bedrock_server.exe" if _is_windows() else "bedrock_server"


def _normalize_launch_file(server_type: str, launch_file: str | None) -> str:
    """起動ファイル名を正規化する。

    - Bedrock: 空欄なら OS ごとの既定実行ファイル名。
    - Java 版: 空欄なら "server.jar" を既定値とする。
    - どちらもユーザー指定を尊重する。前後空白のみ除去。
    """
    lf = (launch_file or "").strip()
    if _is_bedrock(server_type):
        return lf or _bedrock_default_exe()
    return lf or "server.jar"


def _split_jvm_args(jvm_args: str | None) -> List[str]:
    """JVM 引数文字列をトークン化する。

    - 空 / None は空リスト。
    - fabric_loader= / fabric_installer= / bedrock_manual_url= といった
      "メタ情報プレフィックス" は起動コマンドとしては渡されないため除外する
      (services/minecraft.py:FabricProcess._clean_jvm_args と整合)。
    """
    if not jvm_args:
        return []
    try:
        tokens = shlex.split(jvm_args)
    except ValueError:
        # 引用符が閉じていない等の場合は素朴に split
        tokens = jvm_args.split()
    return [t for t in tokens if not any(t.startswith(p) for p in _META_PREFIXES)]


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
    """Forge / NeoForge の argfile (win_args.txt / unix_args.txt) を検出する。

    services/minecraft.py の ForgeProcess._find_forge_argfile /
    NeoForgeProcess._find_forge_argfile と同一の探索手順:
      1. ランタイム識別子が特定できれば、そのバージョン直下の argfile を優先
      2. ダメなら libraries 以下を glob して最新 (ソート末尾) を使う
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
    """argfile のパスをサーバーディレクトリ基準の相対パス (\"/\" 区切り) にする。"""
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
        "vanilla" / "paper" / "forge" / "neoforge" / "fabric" / "bedrock"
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
            if os.path.isfile(user_jvm_args):
                cmd.append(f"@{_to_rel_argfile(user_jvm_args, server_dir)}")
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
    cmd.extend(_split_jvm_args(jvm_args))
    if stype in _PROXY_TYPES:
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
    """起動コマンドのプレビュー (表示用) を生成する。

    [改修①-2] 内部で build_launch_argv (実起動と同一ロジック) を呼ぶため、
    設定画面の表示と実際の起動コマンドは常に一致する。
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
    """指定された起動ファイルがサーバーディレクトリに実在するかを返す。

    起動前チェック (実起動) と設定画面プレビュー (表示) の双方で同じ判定を
    使うための共通ヘルパー。空欄は既定値 (Bedrock=OS既定exe / Java=jar_file
    または "server.jar") に正規化してから判定する。
    """
    if not directory or not os.path.isdir(directory):
        return False
    stype = (server_type or "").strip().lower()
    lf = _normalize_launch_file(stype, (launch_file or "").strip() or ("" if _is_bedrock(stype) else jar_file))
    path = os.path.join(directory, lf)
    return os.path.isfile(path) and os.path.getsize(path) > 0
