# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Monotonically increasing time-ordered UUID version 7 generator (RFC 9562).
JA: RFC 9562 に準拠した単調増加・時刻順序付け UUID version 7 ジェネレータ。
"""

import os
import time
import uuid

# EN: Last generated millisecond timestamp for guaranteeing strictly monotonic IDs within the process.
# JA: プロセス内での厳格な単調増加を保証するための最終生成ミリ秒タイムスタンプ。
_last_ms: int = 0


def new_uuid7() -> str:
    """
    EN: Generate a new UUID v7 string based on current millisecond timestamp and cryptographically secure entropy.
    JA: 現在のミリ秒タイムスタンプと暗号学的に安全な乱数に基づき、新規 UUID v7 文字列を生成する。
    """
    global _last_ms
    ts_ms = int(time.time() * 1000)
    if ts_ms <= _last_ms:
        # EN: Guarantee monotonic progression even during clock skew or high-frequency invocations within the same ms.
        # JA: 同一ミリ秒内の高頻度呼び出しや時計逆行時でも単調増加を保証する。
        ts_ms = _last_ms + 1
    _last_ms = ts_ms

    # EN: 80 bits of cryptographic entropy: upper 12 bits for rand_a, lower 62 bits for rand_b.
    # JA: 80ビットの暗号学的乱数: 上位12ビットをrand_a、下位62ビットをrand_bに割り当て。
    rand = int.from_bytes(os.urandom(10), "big")
    rand_a = (rand >> 68) & 0xFFF
    rand_b = rand & 0x3FFFFFFFFFFFFFFF

    value = ((ts_ms & 0xFFFFFFFFFFFF) << 80) | (0x7 << 76) | (rand_a << 64) | (0x2 << 62) | rand_b
    return str(uuid.UUID(int=value))
