#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Verify and optionally add SectorSky copyright and SPDX-License-Identifier headers across tracked source files.
JA: ソースファイルおよびスクリプト先頭の SectorSky 著作権表記と SPDX ライセンス識別子を検査・補完するスクリプト。
"""

from __future__ import annotations

import argparse
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

EXPECTED_COPYRIGHT = "Copyright (C) 2026 SectorSky"
EXPECTED_SPDX = "SPDX-License-Identifier: GPL-3.0-or-later"
HEADER_SEARCH_LINES = 15

TARGET_EXTENSIONS = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".mjs",
    ".cjs",
    ".css",
    ".sh",
    ".bat",
    ".ps1",
}

EXCLUDED_EXACT = {
    "frontend/next-env.d.ts",
    "frontend/public/sw.js",
    "frontend/public/sw.js.map",
}

EXCLUDED_PREFIXES = (
    "frontend/src/generated/",
    "data/",
    "logs/",
    "servers/",
    "backups/",
    "java_runtimes/",
    "tmp/",
    "node_modules/",
    ".venv/",
    "venv/",
    "env/",
    "backend/.venv/",
    "backend/venv/",
    "backend/env/",
    "backend/logs/",
    "backend/servers/",
    "backend/backups/",
    "backend/java_runtimes/",
    "frontend/node_modules/",
    "frontend/.next/",
    ".tmp-release-qa/",
)

# EN: Universal VCS, build, and cache directory names excluded at any depth.
# JA: 全階層で除外する VCS・ビルド・キャッシュディレクトリ名。
EXCLUDED_DIR_NAMES = {
    ".git",
    "node_modules",
    ".venv",
    ".next",
    "__pycache__",
    "dist",
    "build",
}

# EN: Runtime/environment directories excluded only at repository root (or backend/ top level)
#     so nested source folders such as frontend/src/app/servers/ and logs/ remain audited.
# JA: frontend/src/app/servers/ や logs/ 等のソースフォルダを誤除外しないよう、
#     リポジトリルート（および backend/ 直下）限定で除外する実行時・仮想環境ディレクトリ名。
ROOT_EXCLUDED_DIRS = {
    "data",
    "logs",
    "servers",
    "backups",
    "java_runtimes",
    "tmp",
    ".tmp-release-qa",
    "venv",
    "env",
}

BACKEND_TOP_EXCLUDED_DIRS = {
    "logs",
    "servers",
    "backups",
    "java_runtimes",
    "venv",
    "env",
}

PYTHON_CODING_RE = re.compile(r"^[ \t\f]*#.*?coding[:=][ \t]*[-_.a-zA-Z0-9]+")
JS_DIRECTIVE_RE = re.compile(r"""^(['"])use (client|strict)\1;?$""")
CSS_CHARSET_RE = re.compile(r"^@charset\b", re.IGNORECASE)
HEADER_BANNER_RE = re.compile(r"^(#|//|REM)\s*={3,}")


def _repo_root() -> Path:
    """
    EN: Resolve repository root directory from this script's location.
    JA: 本スクリプトの配置パスからリポジトリルートディレクトリを解決する。
    """
    return Path(__file__).resolve().parent.parent


def _should_check(rel_posix: str, path: Path) -> bool:
    """
    EN: Return True when a relative file path matches target extensions and is not excluded.
    JA: 相対パスが対象拡張子に一致し、かつ除外対象でない場合に True を返す。
    """
    if not path.is_file():
        return False
    if rel_posix in EXCLUDED_EXACT:
        return False
    if rel_posix.startswith(EXCLUDED_PREFIXES):
        return False
    if "generated/" in rel_posix and rel_posix.startswith("frontend/src/"):
        return False
    return path.suffix.lower() in TARGET_EXTENSIONS


def collect_target_files(root: Path) -> list[Path]:
    """
    EN: Collect source and script files in the repository that require SPDX headers.
    JA: リポジトリ内で SPDX ヘッダーを必要とするソースおよびスクリプトファイルを収集する。
    """
    files: list[Path] = []
    seen: set[Path] = set()

    if (root / ".git").exists():
        try:
            raw = subprocess.check_output(
                ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                cwd=root,
            )
            for chunk in raw.split(b"\x00"):
                if not chunk:
                    continue
                rel_posix = chunk.decode("utf-8")
                candidate = root / rel_posix
                if _should_check(rel_posix, candidate) and candidate not in seen:
                    seen.add(candidate)
                    files.append(candidate)
            return sorted(files)
        except (OSError, subprocess.SubprocessError):
            pass

    for dirpath, dirnames, filenames in os.walk(root):
        current_dir = Path(dirpath)
        rel_dir = current_dir.relative_to(root).as_posix() if current_dir != root else ""
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d not in EXCLUDED_DIR_NAMES
            and not (current_dir == root and d in ROOT_EXCLUDED_DIRS)
            and not (rel_dir == "backend" and d in BACKEND_TOP_EXCLUDED_DIRS)
        )
        for filename in sorted(filenames):
            candidate = current_dir / filename
            rel_posix = candidate.relative_to(root).as_posix()
            if _should_check(rel_posix, candidate) and candidate not in seen:
                seen.add(candidate)
                files.append(candidate)

    return sorted(files)


def check_file(path: Path) -> tuple[bool, bool]:
    """
    EN: Inspect the first lines of a file for copyright and SPDX header lines.
    JA: ファイル冒頭行に著作権表記および SPDX ヘッダーが存在するかを検査する。
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    top = "\n".join(text.splitlines()[:HEADER_SEARCH_LINES])
    return (EXPECTED_COPYRIGHT in top, EXPECTED_SPDX in top)


def _find_insertion_index(lines: list[str], suffix: str) -> int:
    """
    EN: Determine the safest line index to insert SPDX headers without displacing shebangs or directives.
    JA: shebang・文字コード宣言・use directive 等を壊さずに SPDX ヘッダーを挿入できる行位置を決定する。
    """
    idx = 0
    if not lines:
        return 0

    ext = suffix.lower()
    if ext == ".py":
        if lines[0].startswith("#!"):
            idx = 1
        while idx < min(len(lines), 3) and PYTHON_CODING_RE.match(lines[idx]):
            idx += 1
        return idx

    if ext in {".ts", ".tsx", ".js", ".mjs", ".cjs"}:
        if lines[0].startswith("#!"):
            idx = 1
        probe = idx
        while probe < len(lines):
            stripped = lines[probe].strip()
            if stripped == "":
                probe += 1
                continue
            if JS_DIRECTIVE_RE.match(stripped):
                idx = probe + 1
                probe = idx
                continue
            break
        return idx

    if ext == ".sh":
        if lines[0].startswith("#!"):
            idx = 1
        return idx

    if ext == ".bat":
        if lines[0].strip().lower() == "@echo off":
            idx = 1
        return idx

    if ext == ".css":
        if CSS_CHARSET_RE.match(lines[0].strip()):
            idx = 1
        return idx

    return 0


def _build_header_lines(suffix: str, need_copy: bool, need_spdx: bool) -> list[str]:
    """
    EN: Format copyright and SPDX header comment lines according to the target file extension.
    JA: ファイル拡張子に応じたコメント形式で著作権表記および SPDX 行を生成する。
    """
    ext = suffix.lower()
    if ext == ".css":
        inner: list[str] = ["/*"]
        if need_copy:
            inner.append(f" * {EXPECTED_COPYRIGHT}")
        if need_spdx:
            inner.append(f" * {EXPECTED_SPDX}")
        inner.append(" */")
        return inner

    prefix = "// " if ext in {".ts", ".tsx", ".js", ".mjs", ".cjs"} else ("REM " if ext == ".bat" else "# ")
    header: list[str] = []
    if need_copy:
        header.append(f"{prefix}{EXPECTED_COPYRIGHT}")
    if need_spdx:
        header.append(f"{prefix}{EXPECTED_SPDX}")
    return header


def fix_file(path: Path) -> bool:
    """
    EN: Insert missing copyright or SPDX header lines into a file while preserving mode and line endings.
    JA: ファイルのパーミッションと改行コードを保持しつつ、不足している著作権表記または SPDX 行を補完する。
    """
    has_copy, has_spdx = check_file(path)
    if has_copy and has_spdx:
        return False

    orig_mode = stat.S_IMODE(path.stat().st_mode)
    raw_bytes = path.read_bytes()
    has_crlf = b"\r\n" in raw_bytes
    eol = "\r\n" if has_crlf else "\n"
    trailing_nl = raw_bytes.endswith((b"\r\n", b"\n"))

    decoded = raw_bytes.decode("utf-8")
    normalized = decoded.replace("\r\n", "\n")
    lines = normalized.split("\n")
    if trailing_nl and lines and lines[-1] == "":
        lines.pop()

    idx = _find_insertion_index(lines, path.suffix)
    header_lines = _build_header_lines(path.suffix, need_copy=not has_copy, need_spdx=not has_spdx)

    insert_block = list(header_lines)
    if idx < len(lines):
        next_stripped = lines[idx].strip()
        if next_stripped != "" and not HEADER_BANNER_RE.match(next_stripped):
            insert_block.append("")

    updated_lines = lines[:idx] + insert_block + lines[idx:]
    rebuilt = eol.join(updated_lines)
    if trailing_nl or updated_lines:
        rebuilt += eol

    path.write_bytes(rebuilt.encode("utf-8"))
    os.chmod(path, orig_mode)
    return True


def main(argv: list[str] | None = None) -> int:
    """
    EN: CLI entrypoint checking or fixing SPDX license headers across SectorTail source files.
    JA: SectorTail のソースファイル群に対する SPDX ライセンスヘッダー検証・修復の CLI エントリポイント。
    """
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Check or insert SectorSky GPL-3.0-or-later copyright and SPDX headers.",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Automatically insert missing copyright and SPDX header lines.",
    )
    args = parser.parse_args(argv)

    root = _repo_root()
    targets = collect_target_files(root)

    fixed_count = 0
    missing: list[tuple[str, bool, bool]] = []
    for path in targets:
        if args.fix and fix_file(path):
            fixed_count += 1
        has_copy, has_spdx = check_file(path)
        if not (has_copy and has_spdx):
            rel = path.relative_to(root).as_posix()
            missing.append((rel, has_copy, has_spdx))

    if args.fix:
        print(f"[check_spdx] Fixed {fixed_count} file(s).")

    if missing:
        for rel, has_copy, has_spdx in missing:
            details = []
            if not has_copy:
                details.append("missing copyright")
            if not has_spdx:
                details.append("missing SPDX")
            print(f"[check_spdx] ERROR: {rel} ({', '.join(details)})", file=sys.stderr)
        print(
            f"[check_spdx] FAILED: {len(missing)} of {len(targets)} file(s) lack required headers.",
            file=sys.stderr,
        )
        return 1

    print(f"[check_spdx] OK: All {len(targets)} target file(s) contain copyright and SPDX headers.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
