#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Build the bundled Japanese UI font (Rounded M+ 1c, OFL-1.1) as compact WOFF2 subsets.
JA: 同梱する日本語 UI 書体（Rounded M+ 1c、OFL-1.1）を、小さな WOFF2 サブセットとして生成する。

EN: Usage: uv run --no-project --with fonttools --with brotli python scripts/build_ui_fonts.py <Medium.ttf> <Bold.ttf> <ExtraBold.ttf>
    Get the TTF files from https://github.com/google/fonts/tree/main/ofl/mplusrounded1c.
    The "ui" files hold the characters of the bundled dictionaries. The "ext" files hold the remaining JIS X 0208
    characters, and browsers fetch them only when a name or message needs one. Rebuilding after editing a
    dictionary is optional, because a new character is still found in the "ext" files.
JA: 使い方: 上のコマンドに、Google Fonts の mplusrounded1c から取得した Medium・Bold・ExtraBold の TTF を渡す。
    「ui」には同梱辞書で使う文字、「ext」には JIS X 0208 の残りの文字を収める。「ext」は、名前や文章に必要な
    文字があるときだけブラウザが取得する。辞書に増えた文字は「ext」から表示されるため、辞書を編集するたびに
    作り直す必要はない。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "frontend" / "src" / "app" / "fonts"
LANGUAGE_FILES = ("ja_JP.json", "en_US.json")
WEIGHTS = ("500", "700", "800")


def jis_x_0208() -> set[str]:
    """
    EN: Return every character defined in JIS X 0208.
    JA: JIS X 0208 で定義されるすべての文字を返す。
    """
    characters: set[str] = set()
    for row in range(1, 95):
        for cell in range(1, 95):
            try:
                characters.add(bytes((row + 0xA0, cell + 0xA0)).decode("euc_jp"))
            except UnicodeDecodeError:
                continue
    return characters


def dictionary_characters() -> set[str]:
    """
    EN: Return the characters used by the bundled language dictionaries, plus the kana rows.
    JA: 同梱する言語辞書で使う文字に、かなを加えて返す。
    """
    used = {chr(code) for code in range(0x3041, 0x3100)}
    for name in LANGUAGE_FILES:
        data = json.loads((ROOT / "data" / "lang" / name).read_text(encoding="utf-8"))
        used.update(json.dumps(data, ensure_ascii=False))
    return used


def build(source: str, target: Path, characters: set[str]) -> None:
    """
    EN: Write one subset. ASCII is left out because Nunito renders it.
    JA: サブセットを 1 つ書き出す。ASCII は Nunito で表示するため含めない。
    """
    from fontTools import subset

    text = "".join(sorted(char for char in characters if ord(char) > 0x7E))
    subset.main(
        [source, f"--text={text}", "--flavor=woff2", "--layout-features=kern,palt,liga,vert", f"--output-file={target}"]
    )
    sys.stdout.write(f"{target.name}: {target.stat().st_size // 1024} KB\n")


def main() -> int:
    """
    EN: Build the "ui" and "ext" subsets for every weight.
    JA: すべてのウェイトについて「ui」と「ext」のサブセットを生成する。
    """
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != len(WEIGHTS) + 1:
        sys.stderr.write("usage: build_ui_fonts.py <Medium.ttf> <Bold.ttf> <ExtraBold.ttf>\n")
        return 2
    used = dictionary_characters()
    rest = jis_x_0208() - used
    for weight, source in zip(WEIGHTS, sys.argv[1:], strict=True):
        build(source, OUTPUT_DIR / f"rounded-ui-{weight}.woff2", used)
        build(source, OUTPUT_DIR / f"rounded-ext-{weight}.woff2", rest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
