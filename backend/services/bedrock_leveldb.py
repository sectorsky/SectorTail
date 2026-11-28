# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pure-Python read-only Bedrock Dedicated Server LevelDB and Little-Endian NBT reader.
JA: Bedrock Dedicated Server 向けピュア Python 読み取り専用 LevelDB およびリトルエンディアン NBT リーダー。
"""

from __future__ import annotations

import os
import struct
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.logging import get_logger

logger = get_logger(__name__)

_LEVELDB_BLOCK_SIZE = 32768
_LEVELDB_MAGIC = b"\x57\xfb\x80\x8b\x24\x75\x47\xdb"
_DEFAULT_PLAYER_PREFIXES: Tuple[bytes, ...] = (b"player_", b"~local_player")
_MAX_NBT_DEPTH = 256


class BedrockLevelDBError(Exception):
    """
    EN: Exception raised when Bedrock LevelDB or Little-Endian NBT decoding fails.
    JA: Bedrock LevelDB またはリトルエンディアン NBT の解析に失敗した際に送出される例外。
    """


def parse_le_nbt_bytes(raw_data: bytes) -> Dict[str, Any]:
    """
    EN: Parse uncompressed Little-Endian NBT compound payload used inside Bedrock LevelDB entries.
    JA: Bedrock LevelDB エントリ内で使用される非圧縮リトルエンディアン NBT コンパウンドを解析する。
    """
    if not raw_data:
        raise BedrockLevelDBError("Empty Bedrock NBT payload")

    # EN: Handle BDS level.dat 8-byte [version, length] prefix when root TAG_Compound follows header.
    # JA: 先頭に BDS level.dat 形式の 8 バイトヘッダ [version, length] がある場合は本体オフセットへ進める。
    pos = 0
    if len(raw_data) > 8 and raw_data[0] != 10 and raw_data[8] == 10:
        pos = 8

    length = len(raw_data)

    def _require(size: int) -> None:
        if pos + size > length:
            raise BedrockLevelDBError(f"Unexpected EOF at offset {pos} needing {size} bytes")

    def _u8() -> int:
        nonlocal pos
        _require(1)
        val = raw_data[pos]
        pos += 1
        return val

    def _i8() -> int:
        nonlocal pos
        _require(1)
        val = struct.unpack_from("<b", raw_data, pos)[0]
        pos += 1
        return val

    def _i16() -> int:
        nonlocal pos
        _require(2)
        val = struct.unpack_from("<h", raw_data, pos)[0]
        pos += 2
        return val

    def _u16() -> int:
        nonlocal pos
        _require(2)
        val = struct.unpack_from("<H", raw_data, pos)[0]
        pos += 2
        return val

    def _i32() -> int:
        nonlocal pos
        _require(4)
        val = struct.unpack_from("<i", raw_data, pos)[0]
        pos += 4
        return val

    def _i64() -> int:
        nonlocal pos
        _require(8)
        val = struct.unpack_from("<q", raw_data, pos)[0]
        pos += 8
        return val

    def _f32() -> float:
        nonlocal pos
        _require(4)
        val = struct.unpack_from("<f", raw_data, pos)[0]
        pos += 4
        return val

    def _f64() -> float:
        nonlocal pos
        _require(8)
        val = struct.unpack_from("<d", raw_data, pos)[0]
        pos += 8
        return val

    def _string() -> str:
        nonlocal pos
        slen = _u16()
        _require(slen)
        text = raw_data[pos : pos + slen].decode("utf-8", errors="replace")
        pos += slen
        return text

    def _read_tag(tag_type: int, depth: int) -> Any:
        nonlocal pos
        if depth > _MAX_NBT_DEPTH:
            raise BedrockLevelDBError("Exceeded maximum NBT nesting depth")
        if tag_type == 1:
            return _i8()
        if tag_type == 2:
            return _i16()
        if tag_type == 3:
            return _i32()
        if tag_type == 4:
            return _i64()
        if tag_type == 5:
            return _f32()
        if tag_type == 6:
            return _f64()
        if tag_type == 7:
            count = max(0, _i32())
            _require(count)
            val = raw_data[pos : pos + count]
            pos += count
            return val
        if tag_type == 8:
            return _string()
        if tag_type == 9:
            elem_type = _u8()
            count = max(0, _i32())
            return [_read_tag(elem_type, depth + 1) for _ in range(count)]
        if tag_type == 10:
            compound: Dict[str, Any] = {}
            while True:
                next_type = _u8()
                if next_type == 0:
                    break
                name = _string()
                compound[name] = _read_tag(next_type, depth + 1)
            return compound
        if tag_type == 11:
            count = max(0, _i32())
            _require(4 * count)
            arr = list(struct.unpack_from(f"<{count}i", raw_data, pos))
            pos += 4 * count
            return arr
        if tag_type == 12:
            count = max(0, _i32())
            _require(8 * count)
            arr = list(struct.unpack_from(f"<{count}q", raw_data, pos))
            pos += 8 * count
            return arr
        raise BedrockLevelDBError(f"Unknown NBT tag type: {tag_type}")

    root_type = _u8()
    if root_type != 10:
        raise BedrockLevelDBError(f"Expected root TAG_Compound (10), got {root_type}")
    _string()
    return _read_tag(10, 0)


def _read_varint(buf: bytes, pos: int) -> Tuple[int, int]:
    """
    EN: Decode unsigned LEB128 varint used in LevelDB records and SSTables.
    JA: LevelDB レコードおよび SSTable で使用される符号なし LEB128 バルイントをデコードする。
    """
    val = 0
    shift = 0
    limit = len(buf)
    while pos < limit:
        byte = buf[pos]
        pos += 1
        val |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            return val, pos
        shift += 7
        if shift > 63:
            raise BedrockLevelDBError("Malformed LevelDB varint")
    raise BedrockLevelDBError("Unexpected EOF while reading LevelDB varint")


def _matches_prefixes(key: bytes, prefixes: Tuple[bytes, ...]) -> bool:
    return any(key.startswith(prefix) for prefix in prefixes)


def _block_may_contain_prefixes(prev_idx_ukey: Optional[bytes], idx_ukey: bytes, prefixes: Tuple[bytes, ...]) -> bool:
    """
    EN: Prune SSTable data blocks outside sorted target key prefix bounds to skip chunk reads.
    JA: ソート済みインデックス境界を用いて対象プレフィックス外のデータブロック展開を省略する。
    """
    for prefix in prefixes:
        too_low = bool(idx_ukey and idx_ukey < prefix)
        too_high = bool(prev_idx_ukey and prev_idx_ukey > prefix and not prev_idx_ukey.startswith(prefix))
        if not too_low and not too_high:
            return True
    return False


def _decompress_ldb_block(data: bytes, offset: int, size: int) -> bytes:
    """
    EN: Read and decompress a LevelDB SSTable block supporting raw, zlib, and BDS raw-deflate codecs.
    JA: 非圧縮、zlib、および BDS の生 deflate 圧縮形式に対応して LevelDB SSTable ブロックを展開する。
    """
    if offset + size + 1 > len(data):
        raise BedrockLevelDBError("SSTable block extends past end of file")
    raw = data[offset : offset + size]
    comp_type = data[offset + size]
    if comp_type == 0:
        return raw
    if comp_type == 2:
        try:
            return zlib.decompress(raw)
        except zlib.error:
            return zlib.decompress(raw, -zlib.MAX_WBITS)
    if comp_type == 4:
        try:
            return zlib.decompress(raw, -zlib.MAX_WBITS)
        except zlib.error:
            return zlib.decompress(raw)
    raise BedrockLevelDBError(f"Unsupported LevelDB block compression type: {comp_type}")


def _parse_ldb_data_block(blk: bytes) -> List[Tuple[bytes, bytes]]:
    """
    EN: Decode prefix-compressed LevelDB data/index block entries before trailer restarts table.
    JA: 再スタートテーブル手前のプレフィックス圧縮済み LevelDB ブロックエントリを復号する。
    """
    if len(blk) < 4:
        return []
    n_restarts = struct.unpack_from("<I", blk, len(blk) - 4)[0]
    restarts_off = len(blk) - 4 - 4 * n_restarts
    if restarts_off < 0:
        return []
    pos = 0
    prev_key = b""
    entries: List[Tuple[bytes, bytes]] = []
    while pos < restarts_off:
        shared, pos = _read_varint(blk, pos)
        unshared, pos = _read_varint(blk, pos)
        vlen, pos = _read_varint(blk, pos)
        if pos + unshared + vlen > restarts_off:
            break
        delta = blk[pos : pos + unshared]
        pos += unshared
        val = blk[pos : pos + vlen]
        pos += vlen
        key = prev_key[:shared] + delta
        prev_key = key
        entries.append((key, val))
    return entries


def _parse_ldb_file(path: Path, key_prefixes: Tuple[bytes, ...], state: Dict[bytes, Tuple[int, int, bytes]]) -> None:
    """
    EN: Merge entries matching key_prefixes from a single .ldb SSTable tracking highest sequence number.
    JA: 単一 .ldb SSTable から対象プレフィックスに一致するキーを最大シーケンス番号で統合する。
    """
    try:
        data = path.read_bytes()
    except OSError:
        return
    if len(data) < 48 or data[-8:] != _LEVELDB_MAGIC:
        return

    try:
        footer = data[-48:]
        _meta_off, p = _read_varint(footer, 0)
        _meta_sz, p = _read_varint(footer, p)
        idx_off, p = _read_varint(footer, p)
        idx_sz, _ = _read_varint(footer, p)
        idx_blk = _decompress_ldb_block(data, idx_off, idx_sz)
        idx_entries = _parse_ldb_data_block(idx_blk)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Skipping unreadable Bedrock LDB %s: %s", path.name, exc)
        return

    prev_idx_ukey: Optional[bytes] = None
    for idx_key, handle_bytes in idx_entries:
        idx_ukey = idx_key[:-8] if len(idx_key) >= 8 else idx_key
        should_scan = _block_may_contain_prefixes(prev_idx_ukey, idx_ukey, key_prefixes)
        prev_idx_ukey = idx_ukey
        if not should_scan:
            continue
        try:
            blk_off, hp = _read_varint(handle_bytes, 0)
            blk_sz, _ = _read_varint(handle_bytes, hp)
            dblk = _decompress_ldb_block(data, blk_off, blk_sz)
            for k, val in _parse_ldb_data_block(dblk):
                if len(k) < 8:
                    continue
                ukey = k[:-8]
                if not _matches_prefixes(ukey, key_prefixes):
                    continue
                trailer = struct.unpack_from("<Q", k, len(k) - 8)[0]
                seq, vtype = trailer >> 8, trailer & 0xFF
                existing = state.get(ukey)
                if existing is None or seq >= existing[0]:
                    state[ukey] = (seq, vtype, val)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Skipping unreadable Bedrock LDB block in %s: %s", path.name, exc)
            continue


def _parse_wal_file(path: Path, key_prefixes: Tuple[bytes, ...], state: Dict[bytes, Tuple[int, int, bytes]]) -> None:
    """
    EN: Replay write-ahead log (.log) batches tolerating partial active tails written by live servers.
    JA: 稼働中サーバーの書き込み途中末尾を許容しつつ WAL (.log) バッチを再生して最新値を反映する。
    """
    try:
        data = path.read_bytes()
    except OSError:
        return

    records: List[bytes] = []
    cur = bytearray()
    pos = 0
    total = len(data)
    while pos + 7 <= total:
        rem = _LEVELDB_BLOCK_SIZE - (pos % _LEVELDB_BLOCK_SIZE)
        if rem < 7:
            pos += rem
            continue
        crc, length, rtype = struct.unpack_from("<IHB", data, pos)
        if crc == 0 and length == 0 and rtype == 0:
            pos += rem
            continue
        if pos + 7 + length > total:
            # EN: Live BDS process may leave an in-progress record at the tail; stop safely.
            # JA: 稼働中 BDS が末尾レコードをフラッシュ中の場合は破損を誤検知せず安全に停止する。
            break
        pos += 7
        payload = data[pos : pos + length]
        pos += length
        if rtype == 1:
            records.append(payload)
        elif rtype == 2:
            cur = bytearray(payload)
        elif rtype == 3:
            cur.extend(payload)
        elif rtype == 4:
            cur.extend(payload)
            records.append(bytes(cur))
            cur.clear()

    for rec in records:
        if len(rec) < 12:
            continue
        base_seq, count = struct.unpack_from("<QI", rec, 0)
        p = 12
        for idx in range(count):
            if p >= len(rec):
                break
            ktype = rec[p]
            p += 1
            try:
                klen, p = _read_varint(rec, p)
                if p + klen > len(rec):
                    break
                key = rec[p : p + klen]
                p += klen
                val = b""
                if ktype == 1:
                    vlen, p = _read_varint(rec, p)
                    if p + vlen > len(rec):
                        break
                    val = rec[p : p + vlen]
                    p += vlen
            except BedrockLevelDBError:
                break

            if not _matches_prefixes(key, key_prefixes):
                continue
            seq = base_seq + idx
            existing = state.get(key)
            if existing is None or seq >= existing[0]:
                state[key] = (seq, ktype, val)


def _file_seq_num(path: Path) -> int:
    try:
        return int(path.stem)
    except ValueError:
        return -1


def read_bedrock_db_keys(
    db_dir: str | Path, key_prefixes: Tuple[bytes, ...] = _DEFAULT_PLAYER_PREFIXES
) -> Dict[bytes, bytes]:
    """
    EN: Read latest active key/value pairs matching key_prefixes from Bedrock world LevelDB directory.
    JA: Bedrock ワールド LevelDB ディレクトリから指定プレフィックスに一致する最新の有効キー群を読み取る。
    """
    db_path = Path(db_dir)
    if not db_path.is_dir():
        return {}

    state: Dict[bytes, Tuple[int, int, bytes]] = {}
    ldb_files = sorted(db_path.glob("*.ldb"), key=_file_seq_num)
    for ldb_path in ldb_files:
        _parse_ldb_file(ldb_path, key_prefixes, state)

    wal_files = sorted(db_path.glob("*.log"), key=_file_seq_num)
    for wal_path in wal_files:
        _parse_wal_file(wal_path, key_prefixes, state)

    return {k: val for k, (_seq, ktype, val) in state.items() if ktype == 1}


def resolve_bedrock_world_db_dir(server_dir: str | Path) -> Optional[Path]:
    """
    EN: Locate active Bedrock world LevelDB db directory via server.properties or worlds/ scan.
    JA: server.properties または worlds/ 配下走査により稼働中の Bedrock ワールド LevelDB を特定する。
    """
    srv = Path(server_dir)
    level_name = "Bedrock level"
    props_path = srv / "server.properties"
    if props_path.is_file():
        try:
            for line in props_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                stripped = line.strip()
                if stripped.startswith("level-name="):
                    candidate = stripped.split("=", 1)[1].strip()
                    if candidate:
                        level_name = candidate
                    break
        except OSError:
            pass

    preferred = srv / "worlds" / level_name / "db"
    if preferred.is_dir():
        return preferred

    worlds_dir = srv / "worlds"
    if worlds_dir.is_dir():
        try:
            for child in sorted(worlds_dir.iterdir()):
                cand = child / "db"
                if cand.is_dir():
                    return cand
        except OSError:
            pass
    return None


def load_bedrock_world_players(server_dir: str | Path) -> Dict[str, Any]:
    """
    EN: Extract pointer mappings and server-side NBT player records from Bedrock world LevelDB storage.
    JA: Bedrock ワールド LevelDB からクライアント参照マップとサーバー側 NBT プレイヤーデータを抽出する。
    """
    db_dir = resolve_bedrock_world_db_dir(server_dir)
    if db_dir is None:
        return {"pointer_map": {}, "server_players": {}}

    raw_kv = read_bedrock_db_keys(db_dir, _DEFAULT_PLAYER_PREFIXES)
    pointer_map: Dict[str, str] = {}
    server_players: Dict[str, Dict[str, Any]] = {}

    for key_bytes, val_bytes in raw_kv.items():
        key_str = key_bytes.decode("utf-8", errors="replace")
        try:
            nbt_doc = parse_le_nbt_bytes(val_bytes)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Failed to parse Bedrock NBT for key %s: %s", key_str, exc)
            continue

        if key_str == "~local_player" or key_str.startswith("player_server_"):
            server_players[key_str] = nbt_doc
        elif key_str.startswith("player_"):
            server_ref = str(nbt_doc.get("ServerId") or "").strip()
            if server_ref:
                pointer_map[key_str] = server_ref
                client_uuid = key_str[len("player_") :]
                if client_uuid:
                    pointer_map[client_uuid] = server_ref
                for id_field in ("MsaId", "SelfSignedId"):
                    fval = str(nbt_doc.get(id_field) or "").strip()
                    if fval:
                        pointer_map[fval] = server_ref

    return {
        "pointer_map": pointer_map,
        "server_players": server_players,
        "db_mtime": os.path.getmtime(db_dir) if db_dir.is_dir() else None,
    }
