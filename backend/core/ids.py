"""[今回追加: インポート刷新 Part 01 基盤] UUID v7 ジェネレータ。

要件 REQ-001 / パート間契約 全体編 §H-1。
RFC 9562 の UUID version 7 を標準ライブラリのみで生成する
(外部依存なし、Windows / Ubuntu / Termux 共通)。

レイアウト (128bit, RFC 9562 §5.7):
  - bit  0..47 : Unix 時刻 (ミリ秒、big-endian)
  - bit 48..51 : version = 0b0111 (7)
  - bit 52..63 : rand_a (12bit 乱数)
  - bit 64..65 : variant = 0b10
  - bit 66..127: rand_b (62bit 乱数)

単調性: 同一ミリ秒内の連続呼び出し (および時計逆行) ではタイムスタンプを
+1ms ずつ進めて単調増加を保証する。import_sessions / import_tasks の
主キーとして、時刻ソート可能で衝突しない ID を提供する。
"""
import os
import time
import uuid

# 最後に払い出したタイムスタンプ (ms)。モジュール内で単調性を担保する。
_last_ms: int = 0


def new_uuid7() -> str:
    """UUID v7 (RFC 9562) を文字列で返す。os.urandom と時刻(ms)から生成。

    外部依存なし・全 OS 共通。
    """
    global _last_ms
    ts_ms = int(time.time() * 1000)
    if ts_ms <= _last_ms:
        # 同一ミリ秒 (または時計逆行) でも単調増加を保証する。
        ts_ms = _last_ms + 1
    _last_ms = ts_ms

    # 80bit 乱数: 上位 12bit を rand_a、下位 62bit を rand_b に割り当てる。
    rand = int.from_bytes(os.urandom(10), "big")
    rand_a = (rand >> 68) & 0xFFF
    rand_b = rand & 0x3FFFFFFFFFFFFFFF

    value = (
        ((ts_ms & 0xFFFFFFFFFFFF) << 80)
        | (0x7 << 76)
        | (rand_a << 64)
        | (0x2 << 62)
        | rand_b
    )
    return str(uuid.UUID(int=value))
