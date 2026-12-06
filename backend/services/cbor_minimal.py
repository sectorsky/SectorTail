# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Hardened pure-Python RFC 8949 CBOR codec tailored for WebAuthn attestation and COSE key parsing.
JA: WebAuthn アテステーションおよび COSE 公開鍵解析向けに境界制限を備えた Pure Python RFC 8949 CBOR コーデック。
"""

from __future__ import annotations

import math
import struct
from typing import Any


class CborDecodeError(ValueError):
    """
    EN: Exception raised when CBOR input is malformed, truncated, or exceeds structural limits.
    JA: CBOR 入力の形式不正・データ欠損・構造上限超過時に送出される例外。
    """


class _Decoder:
    def __init__(self, data: bytes, *, max_depth: int, max_items: int, max_bytes: int) -> None:
        if len(data) > max_bytes:
            raise CborDecodeError("CBOR payload exceeds byte budget")
        self.data = data
        self.pos = 0
        self.max_depth = max_depth
        self.max_items = max_items
        self.items_seen = 0

    def _consume_item_budget(self) -> None:
        self.items_seen += 1
        if self.items_seen > self.max_items:
            raise CborDecodeError("CBOR item count exceeds limit")

    def _read_bytes(self, count: int) -> bytes:
        if count < 0 or self.pos + count > len(self.data):
            raise CborDecodeError("Unexpected end of CBOR buffer")
        chunk = self.data[self.pos : self.pos + count]
        self.pos += count
        return chunk

    def _read_uint(self, ai: int) -> int:
        if ai < 24:
            return ai
        if ai == 24:
            return self._read_bytes(1)[0]
        if ai == 25:
            return struct.unpack("!H", self._read_bytes(2))[0]
        if ai == 26:
            return struct.unpack("!I", self._read_bytes(4))[0]
        if ai == 27:
            return struct.unpack("!Q", self._read_bytes(8))[0]
        raise CborDecodeError(f"Unsupported CBOR additional info: {ai}")

    def decode(self, depth: int = 0) -> Any:
        if depth > self.max_depth:
            raise CborDecodeError("CBOR nesting depth exceeds limit")
        self._consume_item_budget()

        initial = self._read_bytes(1)[0]
        major = initial >> 5
        ai = initial & 0x1F

        if ai == 31:
            # EN: Reject indefinite-length streams to guarantee bounded memory allocation on untrusted payloads.
            # JA: 非信頼入力でのメモリ枯渇を防ぐため不定長ストリーム形式を拒否する。
            raise CborDecodeError("Indefinite-length CBOR items are not supported")

        if major == 0:
            return self._read_uint(ai)
        if major == 1:
            return -1 - self._read_uint(ai)
        if major == 2:
            length = self._read_uint(ai)
            return self._read_bytes(length)
        if major == 3:
            length = self._read_uint(ai)
            raw = self._read_bytes(length)
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise CborDecodeError("Invalid UTF-8 in CBOR text string") from exc
        if major == 4:
            length = self._read_uint(ai)
            return [self.decode(depth + 1) for _ in range(length)]
        if major == 5:
            length = self._read_uint(ai)
            result: dict[Any, Any] = {}
            for _ in range(length):
                key = self.decode(depth + 1)
                if not isinstance(key, (int, str, bytes)):
                    raise CborDecodeError("Unhashable or disallowed CBOR map key type")
                result[key] = self.decode(depth + 1)
            return result
        if major == 6:
            # EN: Unwrap semantic tags with depth increment while decoding tagged value safely.
            # JA: タグ付き値を安全に復号するため深度を増やしてタグ本体を読み取る。
            _ = self._read_uint(ai)
            return self.decode(depth + 1)
        if major == 7:
            if ai == 20:
                return False
            if ai == 21:
                return True
            if ai == 22 or ai == 23:
                return None
            if ai == 25:
                val = struct.unpack("!e", self._read_bytes(2))[0]
                if not math.isfinite(val):
                    raise CborDecodeError("Non-finite CBOR float")
                return val
            if ai == 26:
                val = struct.unpack("!f", self._read_bytes(4))[0]
                if not math.isfinite(val):
                    raise CborDecodeError("Non-finite CBOR float")
                return val
            if ai == 27:
                val = struct.unpack("!d", self._read_bytes(8))[0]
                if not math.isfinite(val):
                    raise CborDecodeError("Non-finite CBOR float")
                return val
            raise CborDecodeError(f"Unsupported CBOR simple/float value: {ai}")

        raise CborDecodeError(f"Unknown CBOR major type: {major}")


def loads_prefix(
    data: bytes,
    *,
    max_depth: int = 16,
    max_items: int = 256,
    max_bytes: int = 65536,
) -> tuple[Any, int]:
    """
    EN: Decode a single CBOR item from a buffer prefix and return (value, bytes_consumed).
    JA: バイト列の先頭から単一の CBOR 項目を復号し、(復号結果, 消費バイト数) を返す。
    """
    if not isinstance(data, (bytes, bytearray)):
        raise CborDecodeError("CBOR input must be bytes")
    decoder = _Decoder(bytes(data), max_depth=max_depth, max_items=max_items, max_bytes=max_bytes)
    value = decoder.decode(0)
    return value, decoder.pos


def loads(
    data: bytes,
    *,
    max_depth: int = 16,
    max_items: int = 256,
    max_bytes: int = 65536,
) -> Any:
    """
    EN: Decode an exact CBOR buffer, rejecting trailing unparsed bytes.
    JA: バイト列全体を CBOR として厳密復号し、末尾に未消費データが残る場合は拒否する。
    """
    value, consumed = loads_prefix(data, max_depth=max_depth, max_items=max_items, max_bytes=max_bytes)
    if consumed != len(data):
        raise CborDecodeError("Trailing bytes after CBOR object")
    return value


def _encode_head(major: int, count: int) -> bytes:
    prefix = major << 5
    if count < 24:
        return bytes([prefix | count])
    if count < 0x100:
        return bytes([prefix | 24, count])
    if count < 0x10000:
        return bytes([prefix | 25]) + struct.pack("!H", count)
    if count < 0x100000000:
        return bytes([prefix | 26]) + struct.pack("!I", count)
    return bytes([prefix | 27]) + struct.pack("!Q", count)


def dumps(value: Any) -> bytes:
    """
    EN: Encode basic Python primitives, lists, bytes, strings, and dicts into canonical CBOR bytes.
    JA: 基本的な Python プリミティブ・配列・バイト列・文字列・辞書を CBOR バイト列へエンコードする。
    """
    if value is False:
        return b"\xf4"
    if value is True:
        return b"\xf5"
    if value is None:
        return b"\xf6"
    if isinstance(value, int):
        if value >= 0:
            return _encode_head(0, value)
        return _encode_head(1, -1 - value)
    if isinstance(value, (bytes, bytearray)):
        raw = bytes(value)
        return _encode_head(2, len(raw)) + raw
    if isinstance(value, str):
        raw = value.encode("utf-8")
        return _encode_head(3, len(raw)) + raw
    if isinstance(value, (list, tuple)):
        return _encode_head(4, len(value)) + b"".join(dumps(item) for item in value)
    if isinstance(value, dict):
        return _encode_head(5, len(value)) + b"".join(dumps(k) + dumps(v) for k, v in value.items())
    raise TypeError(f"Unsupported type for minimal CBOR encoder: {type(value).__name__}")
