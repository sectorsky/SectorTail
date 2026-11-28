#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: SectorTail code comment quality and bilingual (EN/JA) compliance audit linter.
JA: SectorTail ソースコード・コメント品質および日英2言語（EN/JA）併記監査リンター。

Usage / 使用方法:
  python scripts/check_comments.py [--scope <path> ...] [--strict]
"""

from __future__ import annotations

import argparse
import ast
import io
import re
import sys
import tokenize
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_SCAN_TARGETS: tuple[str, ...] = (
    "backend",
    "frontend/src",
    "frontend/scripts",
    "scripts",
)

EXCLUDED_DIR_NAMES: frozenset[str] = frozenset(
    {
        ".git",
        ".next",
        ".venv",
        "venv",
        "env",
        "node_modules",
        "__pycache__",
        "dist",
        "build",
        "coverage",
    }
)

ROOT_EXCLUDED_DIRS: frozenset[str] = frozenset(
    {
        "servers",
        "backups",
        "logs",
    }
)

TARGET_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".ts",
        ".tsx",
        ".js",
        ".mjs",
        ".cjs",
    }
)

# EN: Regular expression rules to detect temporary development labels and phase numbers.
# JA: 開発時の仮番号やフェーズ管理番号を検出する正規表現ルール。
PHASE_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bPhase\s*\d+\b", re.IGNORECASE), "Development phase label (e.g. 'Phase 1')"),
    (re.compile(r"フェーズ\s*\d+"), "Development phase label (e.g. 'フェーズ1')"),
    (re.compile(r"\bPrompt\s*\d+\b", re.IGNORECASE), "Development prompt label (e.g. 'Prompt 1')"),
    (re.compile(r"\bStep\s*\d+[-A-Za-z0-9]*\b", re.IGNORECASE), "Development step label (e.g. 'Step 1-A')"),
    (re.compile(r"\b(?:Issue|PR)\s*#\s*\d+\b", re.IGNORECASE), "Issue/PR reference label"),
    (re.compile(r"\b[RBFT]-\d{1,3}\b"), "Development ticket prefix (e.g. 'R-01', 'B-1')"),
    (re.compile(r"\bTSK-[A-Za-z0-9_./\-]+\b"), "Development ticket prefix ('TSK-')"),
]

# EN: Regular expression rules to detect pre-release modification history or past comparison expressions.
# JA: リリース前の改修履歴や過去仕様との比較表現を検出する正規表現ルール。
CHANGELOG_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"旧仕様"), "Legacy implementation reference ('旧仕様')"),
    (re.compile(r"旧実装"), "Legacy implementation reference ('旧実装')"),
    (re.compile(r"以前は"), "Past comparison reference ('以前は')"),
    (re.compile(r"から変更"), "Change history reference ('から変更')"),
    (re.compile(r"対応で追加"), "Changelog reference ('対応で追加')"),
    (re.compile(r"不具合\s*\d+"), "Bugfix reference ('不具合1')"),
    (re.compile(r"\[Fix(?:\s|#|\d|②|③|④|⑤|⑥).*?\]", re.IGNORECASE), "Fix reference label (e.g. '[Fix②]')"),
    (re.compile(r"改修"), "Modification/changelog reference ('改修')"),
    (re.compile(r"\bAdded\s+in\b", re.IGNORECASE), "Changelog phrase ('Added in ...')"),
    (re.compile(r"\bChanged\s+from\b", re.IGNORECASE), "Changelog phrase ('Changed from ...')"),
    (re.compile(r"\bPreviously\s+used\b", re.IGNORECASE), "Past comparison phrase ('Previously used')"),
    (re.compile(r"\bLegacy\s+implementation\b", re.IGNORECASE), "Legacy reference ('Legacy implementation')"),
]

# EN: Allowlist for checking comments script itself or regex definitions to avoid self-flagging.
# JA: 当スクリプト自身の正規表現定義やドキュメント文字列による自己誤検知を防止するための許可リスト。
SELF_ALLOW_FILE_NAMES: frozenset[str] = frozenset({"check_comments.py"})


class CommentItem(NamedTuple):
    lineno: int
    text: str
    kind: str  # "header", "docstring", "comment"


class FileAuditResult(NamedTuple):
    path: Path
    has_header: bool
    header_is_bilingual: bool
    violations: list[str]
    missing_bilingual_count: int


def _extract_python_comments(source: str) -> list[CommentItem]:
    """
    EN: Extract comments and docstrings from Python source code using standard tokenize and ast.
    JA: 標準のtokenizeおよびastを用いてPythonソースコードからコメントとDocstringを抽出する。
    """
    items: list[CommentItem] = []
    # 1. AST-based Docstrings
    try:
        parsed = ast.parse(source)
        for node in ast.walk(parsed):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                doc = ast.get_docstring(node, clean=False)
                if doc:
                    lineno = getattr(node, "lineno", 1)
                    kind = "header" if isinstance(node, ast.Module) else "docstring"
                    items.append(CommentItem(lineno=lineno, text=doc, kind=kind))
    except SyntaxError:
        pass

    # 2. Tokenize-based line comments
    try:
        tokens = tokenize.tokenize(io.BytesIO(source.encode("utf-8")).readline)
        for tok in tokens:
            if tok.type == tokenize.COMMENT:
                items.append(CommentItem(lineno=tok.start[0], text=tok.string, kind="comment"))
    except (tokenize.TokenError, IndentationError):
        pass

    return items


def _extract_js_ts_comments(source: str) -> list[CommentItem]:
    """
    EN: Extract line comments and block comments (including JSDoc) from JS/TS source code.
    JA: JS/TSソースコードから1行コメントおよびブロックコメント（JSDoc含む）を抽出する。
    """
    items: list[CommentItem] = []
    lines = source.splitlines()
    in_block = False
    block_start_line = 0
    block_lines: list[str] = []

    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()

        if in_block:
            end_idx = line.find("*/")
            if end_idx != -1:
                block_lines.append(line[: end_idx + 2])
                full_block = "\n".join(block_lines)
                kind = (
                    "header" if block_start_line <= 10 and ("EN:" in full_block or "JA:" in full_block) else "docstring"
                )
                items.append(CommentItem(lineno=block_start_line, text=full_block, kind=kind))
                in_block = False
                block_lines = []
            else:
                block_lines.append(line)
            continue

        if stripped.startswith("/*"):
            in_block = True
            block_start_line = lineno
            block_lines = [line]
            end_idx = line.find("*/", line.find("/*") + 2)
            if end_idx != -1:
                in_block = False
                full_block = "\n".join(block_lines)
                kind = (
                    "header" if block_start_line <= 10 and ("EN:" in full_block or "JA:" in full_block) else "docstring"
                )
                items.append(CommentItem(lineno=block_start_line, text=full_block, kind=kind))
                block_lines = []
            continue

        if "//" in line:
            # Check if // is not within quotes
            idx = line.find("//")
            # Simple heuristic: ignore if preceded by http: or https:
            if idx > 0 and line[idx - 1] == ":":
                continue
            comment_part = line[idx:]
            kind = "comment"
            items.append(CommentItem(lineno=lineno, text=comment_part, kind=kind))

    return items


def is_bilingual(text: str) -> bool:
    """
    EN: Check whether the comment or docstring contains both English and Japanese markers or contents.
    JA: コメントまたはDocstringに英語と日本語の両方の記述（EN/JAタグまたは日英文字）が含まれているかを判定する。
    """
    has_en_tag = "EN:" in text or "en:" in text
    has_ja_tag = "JA:" in text or "ja:" in text
    if has_en_tag and has_ja_tag:
        return True

    # Check presence of Japanese characters (Hiragana / Katakana / Kanji)
    has_ja_chars = bool(re.search(r"[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FFF]", text))
    # Check presence of English alphabets (at least two words)
    has_en_words = bool(re.search(r"[A-Za-z]{3,}\s+[A-Za-z]{3,}", text))
    return has_ja_chars and has_en_words


def audit_file(path: Path) -> FileAuditResult:
    """
    EN: Inspect a single source file for comment quality, prohibited terms, and bilingual compliance.
    JA: 単一のソースファイルを検査し、コメント品質、禁止表現、および日英併記の遵守状況を確認する。
    """
    violations: list[str] = []
    rel_path = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path

    try:
        source = path.read_text(encoding="utf-8-sig")
    except (UnicodeDecodeError, OSError) as exc:
        return FileAuditResult(
            path=rel_path,
            has_header=False,
            header_is_bilingual=False,
            violations=[f"Failed to read file: {exc}"],
            missing_bilingual_count=0,
        )

    is_self = path.name in SELF_ALLOW_FILE_NAMES

    if path.suffix == ".py":
        comments = _extract_python_comments(source)
    else:
        comments = _extract_js_ts_comments(source)

    has_header = False
    header_is_bilingual = False
    missing_bilingual_count = 0

    for item in comments:
        # Check header
        if item.kind == "header" or (item.lineno <= 5 and ("EN:" in item.text or "JA:" in item.text)):
            has_header = True
            if is_bilingual(item.text):
                header_is_bilingual = True

        # Check prohibited terms
        if not is_self:
            for rule, label in PHASE_RULES:
                for match in rule.finditer(item.text):
                    violations.append(
                        f"{rel_path}:{item.lineno}: Prohibited temporary phase tag '{match.group(0)}' ({label})"
                    )

            for rule, label in CHANGELOG_RULES:
                for match in rule.finditer(item.text):
                    violations.append(
                        f"{rel_path}:{item.lineno}: Prohibited changelog reference '{match.group(0)}' ({label})"
                    )

        # EN: Check bilingual adherence for significant docstrings (skip pure JSDoc type annotations).
        # JA: 実質的なDocstringの日英併記を検証 (純粋なJSDoc型アノテーションのみのブロックは除外)。
        if item.kind in ("header", "docstring") and len(item.text.strip()) > 20:
            cleaned = re.sub(r"/\*\*|\*/|\*|\s+", " ", item.text).strip()
            if cleaned.startswith("@type") and not re.search(
                r"[A-Za-z]{3,}\s+[A-Za-z]{3,}", re.sub(r"@type\s*\{[^}]*\}", "", cleaned)
            ):
                continue
            if not is_bilingual(item.text):
                missing_bilingual_count += 1

    return FileAuditResult(
        path=rel_path,
        has_header=has_header,
        header_is_bilingual=header_is_bilingual,
        violations=violations,
        missing_bilingual_count=missing_bilingual_count,
    )


def collect_target_files(scopes: list[str]) -> list[Path]:
    """
    EN: Collect target source files matching the given scopes or default scan targets.
    JA: 指定されたスコープまたは既定の走査対象に合致する対象ソースファイルを収集する。
    """
    targets: list[Path] = []
    base_dirs = [ROOT / s for s in scopes] if scopes else [ROOT / s for s in DEFAULT_SCAN_TARGETS]

    for base in base_dirs:
        if base.is_file():
            if base.suffix in TARGET_EXTENSIONS:
                targets.append(base)
            continue
        if not base.is_dir():
            continue

        for p in base.rglob("*"):
            if not p.is_file() or p.suffix not in TARGET_EXTENSIONS:
                continue
            try:
                rel_parts = p.resolve().relative_to(ROOT.resolve()).parts
                if rel_parts and rel_parts[0] in ROOT_EXCLUDED_DIRS:
                    continue
            except ValueError:
                pass
            if any(part in EXCLUDED_DIR_NAMES for part in p.parts):
                continue
            targets.append(p)

    return sorted(set(targets))


def main() -> int:
    """
    EN: Main entrypoint for comment quality audit CLI.
    JA: コメント品質監査CLIのメインエントリーポイント。
    """
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="SectorTail Code Comment Quality and Bilingual (EN/JA) Audit Linter")
    parser.add_argument(
        "--scope",
        action="append",
        default=[],
        help="Specific file or directory scope to inspect (can be repeated).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat missing bilingual docstrings as fatal errors.",
    )
    args = parser.parse_args()

    files = collect_target_files(args.scope)
    if not files:
        print("[check_comments] No matching source files found for the given scope.")
        return 0

    total_violations: list[str] = []
    missing_bilingual_files: list[tuple[Path, int]] = []
    missing_header_files: list[Path] = []

    for f in files:
        res = audit_file(f)
        if res.violations:
            total_violations.extend(res.violations)
        if not res.has_header or not res.header_is_bilingual:
            missing_header_files.append(res.path)
        if res.missing_bilingual_count > 0:
            missing_bilingual_files.append((res.path, res.missing_bilingual_count))

    print(f"[check_comments] Audited {len(files)} file(s).")

    # Report results
    if total_violations:
        print(f"\n❌ FAILED: Found {len(total_violations)} prohibited comment pattern(s):", file=sys.stderr)
        for v in total_violations:
            print(f"  - {v}", file=sys.stderr)

    if missing_header_files and args.strict:
        print(f"\n⚠️  {len(missing_header_files)} file(s) lack a bilingual module header:", file=sys.stderr)
        for path in missing_header_files:
            print(f"  - {path}", file=sys.stderr)

    if missing_bilingual_files and args.strict:
        print(f"\n⚠️  {len(missing_bilingual_files)} file(s) contain monolingual docstrings:", file=sys.stderr)
        for path, count in missing_bilingual_files:
            print(f"  - {path} ({count} docstring(s))", file=sys.stderr)

    is_failed = bool(total_violations) or (args.strict and (bool(missing_header_files) or bool(missing_bilingual_files)))
    if is_failed:
        print(
            "\nPlease fix the above violations in accordance with docs/en/development.md (or docs/ja/development.md).",
            file=sys.stderr,
        )
        return 1

    print("✅ OK: No prohibited comment patterns found. All comments adhere to initial release standards.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
