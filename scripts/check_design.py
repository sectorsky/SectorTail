#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: SectorTail UI design consistency linter.
JA: SectorTail デザイン一貫性リンター。

EN: Detects prohibited design patterns defined in DESIGN.md and AGENTS.md within frontend/src.
    Exits with code 1 if violations are found. Executed via GitHub Actions (design-lint).
JA: DESIGN.md / AGENTS.md で定めた禁止パターンを frontend/src から検出し、
    違反があれば終了コード 1 で失敗させる。GitHub Actions (design-lint) から実行される想定。

Allowed HEX values (external service fixed colors, etc.) / 許可される HEX:
  - Minecraft color codes (e.g. #55FF55) when line contains 'minecraft' or 'motd'.
  - Discord brand colors (#5865F2) when line contains 'discord'.
  - Inline exceptions when line contains 'design-allow' with explicit rationale.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# EN: Root directory and frontend source directory.
# JA: ルートディレクトリおよびフロントエンドソースディレクトリ。
ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "frontend" / "src"

# EN: globals.css is the Single Source of Truth for tokens and is excluded from linter scans.
# JA: globals.css はトークン定義の正であるため検査対象外。
EXCLUDE_FILES = {"globals.css"}
EXCLUDE_DIRS = {"node_modules", ".next"}

# EN: Raw HEX color regex pattern (#abc, #aabbcc, #aabbccdd).
# JA: HEX 直書き正規表現パターン (#abc, #aabbcc, #aabbccdd)。
HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")

# EN: Tailwind arbitrary value color syntax (bg-[#...], text-[#...], border-[#...], etc.).
# JA: Tailwind 任意値での色指定正規表現 (bg-[#...] text-[#...] border-[#...] 等)。
ARB_COLOR_RE = re.compile(r"(?:bg|text|border|from|to|via|ring|shadow)-\[#")

# EN: Text sizes below text-xs (13px), which are too small to read comfortably on phones.
# JA: スマホで読みにくい、text-xs（13px）より小さい文字サイズ指定。
SMALL_TEXT_RE = re.compile(r"text-\[(?:\d|1[0-2])(?:\.\d+)?px\]")

# EN: Weights that the bundled Japanese typeface does not have, which would leave Japanese and Latin text uneven.
# JA: 同梱の和文書体にない太さ。指定すると、和文と英数字の太さがそろわなくなる。
FONT_WEIGHT_RE = re.compile(r"(?<![\w-])font-(?:thin|extralight|light|normal|semibold|black)(?![\w-])")

# EN: Translucent page or pale blue fills disappear into the page, so panels and grooves use the surface roles.
# JA: 半透明の背景色や淡い水色の面は画面の背景に紛れるため、囲みと溝には役割ごとの面の色を使う。
FAINT_SURFACE_RE = re.compile(r"dark:bg-dream-bg/\d+|(?<![\w:-])bg-pastel-blue/\d+[^\"'`]*dark:bg-dream-(?:bg|surface)\b")

# EN: Hints allowed within line comments for external fixed colors.
# JA: 外部固定色として行内に許可されるヒント文字列。
ALLOW_HINTS = ("design-allow", "minecraft", "motd", "discord")

# EN: File name substrings considered dedicated to external fixed color mappings.
# JA: 外部固定色ファイルとみなされ HEX 指定が許可されるファイル名ヒント。
ALLOW_FILE_HINTS = ("motd", "minecraft", "discord", "chart")

# EN: Target file extensions for design linting.
# JA: デザインリンターの検査対象拡張子。
SCAN_EXTS = {".tsx", ".ts", ".css"}

# EN: Maximum number of lines allowed in one component file.
# JA: 1 つのコンポーネントファイルに許可する最大行数。
MAX_COMPONENT_LINES = 300

# EN: Files that exceed the limit, with their maximum allowed line counts. Lower or remove an entry
#     when a file shrinks; do not add entries or raise values.
# JA: 上限を超えているファイルと許容行数。ファイルが縮小したら値を下げるか削除し、
#     項目の追加や値の引き上げは行わない。
OVERSIZED_COMPONENT_BASELINE: dict[str, int] = {
}


def is_allowed_line(line: str) -> bool:
    """
    EN: Determine whether the line contains an explicit hint allowing external fixed colors.
    JA: 外部固定色を許可する明示的なヒントが行内に含まれているかを判定する。
    """
    low = line.lower()
    return any(h in low for h in ALLOW_HINTS)


def is_allowed_file(path: Path) -> bool:
    """
    EN: Determine whether the file is dedicated to external service fixed colors.
    JA: 外部サービス固定色定義に特化したファイルであるかを判定する。
    """
    name = path.name.lower()
    return any(h in name for h in ALLOW_FILE_HINTS)


def check_component_size(rel: str, line_count: int) -> str | None:
    """
    EN: Return an error when a component exceeds its limit or its baseline entry is outdated.
    JA: コンポーネントが上限を超過、または登録済みの許容行数が古い場合にエラー文を返す。
    """
    baseline = OVERSIZED_COMPONENT_BASELINE.get(rel)
    if line_count > (baseline or MAX_COMPONENT_LINES):
        return (
            f"{rel}: {line_count} lines exceeds the limit of {baseline or MAX_COMPONENT_LINES}. "
            f"Extract hooks or subcomponents (DESIGN.md §9)"
        )
    if baseline is not None and line_count < baseline:
        action = "remove its entry" if line_count <= MAX_COMPONENT_LINES else f"lower its entry to {line_count}"
        return f"{rel}: shrank to {line_count} lines; {action} in OVERSIZED_COMPONENT_BASELINE"
    return None


def main() -> int:
    """
    EN: Main entrypoint for scanning frontend source code for design violations.
    JA: フロントエンドソースコードを走査しデザイン違反を検出するメインエントリーポイント。
    """
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")

    violations: list[str] = [
        f"{rel}: listed in OVERSIZED_COMPONENT_BASELINE but not found; remove its entry"
        for rel in OVERSIZED_COMPONENT_BASELINE
        if not (ROOT / rel).is_file()
    ]

    for path in sorted(SRC.rglob("*")):
        if path.suffix not in SCAN_EXTS:
            continue
        if path.name in EXCLUDE_FILES:
            continue
        if any(part in EXCLUDE_DIRS for part in path.parts):
            continue

        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError) as exc:
            print(f"[warn] Failed to read {path}: {exc}")
            continue

        if path.suffix == ".tsx" and "__tests__" not in path.parts:
            size_error = check_component_size(path.relative_to(ROOT).as_posix(), len(lines))
            if size_error:
                violations.append(size_error)

        if is_allowed_file(path):
            continue

        for lineno, line in enumerate(lines, start=1):
            # EN: Skip comment lines (e.g. CSS block comments or JSDocs)
            # JA: コメント行はスキップ (CSS ブロックコメントや JSDoc など)
            stripped = line.strip()
            if stripped.startswith(("//", "/*", "*")):
                continue
            if is_allowed_line(line):
                continue

            rel = path.relative_to(ROOT)
            for m in ARB_COLOR_RE.finditer(line):
                violations.append(
                    f"{rel}:{lineno}: Tailwind arbitrary color class '{m.group(0)}...' is prohibited. "
                    f"Use @theme design tokens instead (DESIGN.md §9)"
                )
            for m in SMALL_TEXT_RE.finditer(line):
                violations.append(f"{rel}:{lineno}: '{m.group(0)}' is too small. Use text-xs or larger (DESIGN.md §3)")
            for m in FONT_WEIGHT_RE.finditer(line):
                violations.append(
                    f"{rel}:{lineno}: '{m.group(0)}' has no matching Japanese weight. "
                    f"Use font-medium, font-bold, or font-extrabold (DESIGN.md §3)"
                )
            for m in FAINT_SURFACE_RE.finditer(line):
                violations.append(
                    f"{rel}:{lineno}: '{m.group(0).split()[0]}' blends into the page. "
                    f"Use surface-inset, surface-groove, or bg-panel (DESIGN.md §5)"
                )
            for m in HEX_RE.finditer(line):
                violations.append(
                    f"{rel}:{lineno}: Raw HEX color '{m.group(0)}' is prohibited. "
                    f"Use @theme design tokens or specify external color rationale inline (DESIGN.md §9)"
                )

    if violations:
        print("❌ Design consistency violations detected:\n")
        for v in violations:
            print(f"  - {v}")
        print(f"\nTotal: {len(violations)} violation(s). Refer to DESIGN.md and AGENTS.md to resolve.")
        return 1

    print("✅ OK: All components strictly adhere to SectorTail design tokens.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
