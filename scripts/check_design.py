#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_design.py — Sector-Tail デザイン一貫性リンター

DESIGN.md / AGENTS.md で定めた禁止パターンを frontend/src から検出し、
違反があれば終了コード 1 で失敗させる。GitHub Actions (design-lint) から実行される想定。

許可される HEX (外部サービス固定色など):
  - Minecraft カラーコード (#55FF55 など) … 行内に 'minecraft' / 'motd' を含む場合は許可
  - Discord ブランド色 #5865F2 系 … 行内に 'discord' を含む場合は許可
  - 行末コメントに 'design-allow' を含む場合は許可 (理由明記必須)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "frontend" / "src"

# globals.css はトークン定義の正なので検査対象外
EXCLUDE_FILES = {"globals.css"}
EXCLUDE_DIRS = {"node_modules", ".next"}

# HEX 直書き (#abc, #aabbcc, #aabbccdd)
HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
# Tailwind 任意値での色指定 bg-[#...] text-[#...] border-[#...] 等
ARB_COLOR_RE = re.compile(r"(?:bg|text|border|from|to|via|ring|shadow)-\[#")
ALLOW_HINTS = ("design-allow", "minecraft", "motd", "discord")
# ファイル名にこれらを含む場合は「外部固定色ファイル」とみなし HEX を許可
# (例: lib/motd.ts = Minecraft カラーコード定義, lib/scheduler/discordTemplates.ts = Discord ブランド色)
ALLOW_FILE_HINTS = ("motd", "minecraft", "discord", "chart")

SCAN_EXTS = {".tsx", ".ts", ".css"}


def is_allowed_line(line: str) -> bool:
    low = line.lower()
    return any(h in low for h in ALLOW_HINTS)


def is_allowed_file(path: Path) -> bool:
    name = path.name.lower()
    return any(h in name for h in ALLOW_FILE_HINTS)


def main() -> int:
    violations: list[str] = []

    for path in sorted(SRC.rglob("*")):
        if path.suffix not in SCAN_EXTS:
            continue
        if path.name in EXCLUDE_FILES:
            continue
        if any(part in EXCLUDE_DIRS for part in path.parts):
            continue

        if is_allowed_file(path):
            continue

        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError) as exc:
            print(f"[warn] 読み取り失敗: {path}: {exc}")
            continue

        for lineno, line in enumerate(lines, start=1):
            # コメント行はスキップ (CSS ブロックコメント内の色定義など)
            stripped = line.strip()
            if stripped.startswith(("//", "/*", "*")):
                continue
            if is_allowed_line(line):
                continue

            rel = path.relative_to(ROOT)
            for m in ARB_COLOR_RE.finditer(line):
                violations.append(
                    f"{rel}:{lineno}: Tailwind 任意色クラス '{m.group(0)}...' は禁止です。"
                    f"@theme トークンを使ってください (DESIGN.md §8)"
                )
            for m in HEX_RE.finditer(line):
                violations.append(
                    f"{rel}:{lineno}: HEX 直書き '{m.group(0)}' は禁止です。"
                    f"@theme トークンを使うか、外部固定色なら行内に理由を明記してください (DESIGN.md §8)"
                )

    if violations:
        print("❌ デザイン一貫性違反を検出しました:\n")
        for v in violations:
            print(f"  - {v}")
        print(f"\n計 {len(violations)} 件。DESIGN.md / AGENTS.md を参照して修正してください。")
        return 1

    print("✅ デザイン一貫性チェックをパスしました。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
