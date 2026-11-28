# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Bytecode Constant Pool scanner for extracting asset paths from compiled Java classes without decompilation.
JA: 逆コンパイルを行わずにコンパイル済み Java クラスの Constant Pool からアセットパスを抽出するバイナリスキャナ。
"""

from __future__ import annotations

import re
import struct
from typing import List

_ASSET_PATH_PATTERN = re.compile(
    r"(?:(?:[a-z0-9_.-]+:)?(?:textures|geo|models)/[a-zA-Z0-9_./-]+\.(?:png|geo\.json|json|obj))"
)


def extract_constant_pool_strings(raw: bytes) -> List[str]:
    """
    EN: Parse compiled Java .class binary and return all UTF-8 strings in the Constant Pool.
    JA: コンパイルされた Java .class バイナリを解析し、Constant Pool 内の全 UTF-8 文字列を抽出する。
    """
    if len(raw) < 10 or raw[:4] != b"\xca\xfe\xba\xbe":
        return []

    try:
        count = struct.unpack(">H", raw[8:10])[0]
    except struct.error:
        return []

    idx = 10
    strings: List[str] = []
    i = 1

    while i < count and idx < len(raw):
        tag = raw[idx]
        idx += 1
        if tag == 1:  # CONSTANT_Utf8
            if idx + 2 > len(raw):
                break
            length = struct.unpack(">H", raw[idx : idx + 2])[0]
            idx += 2
            if idx + length > len(raw):
                break
            val = raw[idx : idx + length].decode("utf-8", errors="replace")
            idx += length
            strings.append(val)
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            # 4-byte entries (Integer, Float, Fieldref, Methodref, InterfaceMethodref, NameAndType, Dynamic, InvokeDynamic)
            idx += 4
        elif tag in (5, 6):
            # 8-byte entries (Long, Double) - occupy two constant pool slots
            idx += 8
            i += 1
        elif tag in (7, 8, 16, 19, 20):
            # 2-byte entries (Class, String, MethodType, Module, Package)
            idx += 2
        elif tag == 15:
            # 3-byte entry (MethodHandle)
            idx += 3
        else:
            # Unknown tag or corrupted constant pool; abort cleanly
            break
        i += 1

    return strings


def scan_class_for_asset_paths(raw: bytes) -> List[str]:
    """
    EN: Scan Java class constant pool for texture, model, and geometry resource path references.
    JA: Java クラスの Constant Pool を走査し、テクスチャ、モデル、およびジオメトリのリソースパス参照を抽出する。
    """
    all_strings = extract_constant_pool_strings(raw)
    found_paths: List[str] = []

    for s in all_strings:
        matches = _ASSET_PATH_PATTERN.findall(s)
        for m in matches:
            if m not in found_paths:
                found_paths.append(m)

    return found_paths
