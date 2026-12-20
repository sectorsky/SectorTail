# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Zero-log-pollution protocol ping probes for Java Edition (Server List Ping TCP)
    and Bedrock Edition (RakNet Unconnected Ping UDP) using only the Python standard library.
JA: Python 標準ライブラリのみで実装した、ログ無汚染の Java 版 SLP (TCP) および
    Bedrock 版 RakNet Unconnected Ping (UDP) ステータス取得モジュール。
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import socket
import struct
import time
from dataclasses import dataclass, field
from typing import Optional

from services.server_capabilities import get_server_capabilities

# EN: Official RakNet offline message magic bytes required in Unconnected Ping/Pong packets.
# JA: RakNet Unconnected Ping/Pong パケットで必須となる固定マジックバイト列。
RAKNET_MAGIC = bytes.fromhex("00ffff00fefefefefdfdfdfd12345678")
_SLP_PROTOCOL_VERSION = 767
_MAX_SLP_JSON_BYTES = 262144


@dataclass
class ProtocolPingResult:
    """
    EN: Parsed player count and optional sample player names returned by SLP or RakNet ping.
    JA: SLP または RakNet Ping 応答から解析されたプレイヤー数およびサンプル名一覧。
    """

    online: int
    max_players: Optional[int] = None
    sample_names: list[str] = field(default_factory=list)
    protocol: str = ""


def _encode_varint(value: int) -> bytes:
    """
    EN: Encode a non-negative integer as Minecraft VarInt bytes.
    JA: 非負整数を Minecraft プロトコルの VarInt バイト列へエンコードする。
    """
    out = bytearray()
    num = value & 0xFFFFFFFF
    while True:
        temp = num & 0x7F
        num >>= 7
        if num:
            out.append(temp | 0x80)
        else:
            out.append(temp)
            break
    return bytes(out)


async def _read_varint(reader: asyncio.StreamReader, timeout: float) -> Optional[int]:
    """
    EN: Decode a Minecraft VarInt (bounded strictly to 5 bytes) from an asyncio stream.
    JA: asyncio ストリームから最大 5 バイト上限付きで Minecraft VarInt をデコードする。
    """
    num_read = 0
    result = 0
    while num_read < 5:
        raw = await asyncio.wait_for(reader.readexactly(1), timeout=timeout)
        byte = raw[0]
        result |= (byte & 0x7F) << (7 * num_read)
        num_read += 1
        if (byte & 0x80) == 0:
            return result
    return None


def parse_java_slp_json(payload_text: str) -> Optional[ProtocolPingResult]:
    """
    EN: Parse a Java Server List Ping JSON status payload into player counts and sample names.
    JA: Java Server List Ping の JSON 応答から人数・最大人数・サンプル名を抽出する。
    """
    try:
        data = json.loads(payload_text)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    players = data.get("players")
    if not isinstance(players, dict):
        return None
    raw_online = players.get("online")
    if isinstance(raw_online, bool) or not isinstance(raw_online, (int, float)):
        return None
    online = max(0, int(raw_online))
    raw_max = players.get("max")
    max_players = (
        max(0, int(raw_max)) if not isinstance(raw_max, bool) and isinstance(raw_max, (int, float)) else None
    )
    names: list[str] = []
    seen: set[str] = set()
    raw_sample = players.get("sample")
    if isinstance(raw_sample, list):
        for entry in raw_sample:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name") or "").strip()
            low = name.lower()
            if name and low not in seen:
                seen.add(low)
                names.append(name)
    return ProtocolPingResult(online=online, max_players=max_players, sample_names=names, protocol="java_slp")


def parse_bedrock_raknet_pong(packet: bytes) -> Optional[ProtocolPingResult]:
    """
    EN: Parse a RakNet Unconnected Pong packet (0x1C) into player counts.
    JA: RakNet Unconnected Pong (0x1C) 応答パケットからオンライン人数および最大人数を抽出する。
    """
    if not packet or len(packet) < 35 or packet[0] != 0x1C:
        return None
    if packet[17:33] != RAKNET_MAGIC:
        return None
    str_len = struct.unpack(">H", packet[33:35])[0]
    if 35 + str_len > len(packet):
        return None
    try:
        info = packet[35 : 35 + str_len].decode("utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return None
    parts = info.split(";")
    if len(parts) < 6:
        return None
    try:
        online = max(0, int(parts[4].strip()))
        max_players = max(0, int(parts[5].strip())) if parts[5].strip() else None
    except ValueError:
        return None
    return ProtocolPingResult(online=online, max_players=max_players, sample_names=[], protocol="bedrock_raknet")


async def ping_java_slp(
    host: str = "127.0.0.1",
    port: int = 25565,
    timeout: float = 2.0,
) -> Optional[ProtocolPingResult]:
    """
    EN: Query a Java Edition server or proxy using Server List Ping over TCP without console output.
    JA: コンソール出力を一切発生させずに TCP Server List Ping で Java 版サーバー/プロキシを照会する。
    """
    port_num = int(port or 0)
    if not (1 <= port_num <= 65535):
        return None
    writer: Optional[asyncio.StreamWriter] = None
    try:
        deadline = max(0.2, float(timeout))
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port_num), timeout=deadline)

        host_bytes = host.encode("utf-8")
        handshake_body = (
            b"\x00"
            + _encode_varint(_SLP_PROTOCOL_VERSION)
            + _encode_varint(len(host_bytes))
            + host_bytes
            + struct.pack(">H", port_num)
            + _encode_varint(1)
        )
        writer.write(_encode_varint(len(handshake_body)) + handshake_body)
        writer.write(b"\x01\x00")
        await asyncio.wait_for(writer.drain(), timeout=deadline)

        pkt_len = await _read_varint(reader, deadline)
        if pkt_len is None or pkt_len <= 0 or pkt_len > _MAX_SLP_JSON_BYTES + 64:
            return None
        pkt_id = await _read_varint(reader, deadline)
        if pkt_id != 0x00:
            return None
        json_len = await _read_varint(reader, deadline)
        if json_len is None or json_len <= 0 or json_len > _MAX_SLP_JSON_BYTES:
            return None
        raw_json = await asyncio.wait_for(reader.readexactly(json_len), timeout=deadline)
        return parse_java_slp_json(raw_json.decode("utf-8", errors="replace"))
    except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, ValueError):
        return None
    finally:
        if writer is not None:
            writer.close()
            try:
                await writer.wait_closed()
            except (OSError, asyncio.TimeoutError):
                pass


def _ping_bedrock_raknet_sync(host: str, port: int, timeout: float) -> Optional[ProtocolPingResult]:
    """
    EN: Synchronous UDP exchange for RakNet Unconnected Ping/Pong wrapped in deterministic socket closing.
    JA: ソケットを確実にクローズしつつ RakNet Unconnected Ping/Pong を送受信する同期処理。
    """
    now_ms = int(time.time() * 1000) & 0xFFFFFFFFFFFFFFFF
    client_guid = 0x534543544F525441
    ping_pkt = b"\x01" + struct.pack(">Q", now_ms) + RAKNET_MAGIC + struct.pack(">Q", client_guid)
    with contextlib.closing(socket.socket(socket.AF_INET, socket.SOCK_DGRAM)) as sock:
        sock.settimeout(max(0.2, float(timeout)))
        try:
            sock.sendto(ping_pkt, (host, port))
            data, _addr = sock.recvfrom(4096)
        except OSError:
            return None
    return parse_bedrock_raknet_pong(data)


async def ping_bedrock_raknet(
    host: str = "127.0.0.1",
    port: int = 19132,
    timeout: float = 2.0,
) -> Optional[ProtocolPingResult]:
    """
    EN: Query a Bedrock Edition server or proxy via RakNet Unconnected Ping over UDP without console output.
    JA: コンソール出力を一切発生させずに UDP RakNet Unconnected Ping で Bedrock サーバー/プロキシを照会する。
    """
    port_num = int(port or 0)
    if not (1 <= port_num <= 65535):
        return None
    return await asyncio.to_thread(_ping_bedrock_raknet_sync, host, port_num, timeout)


async def probe_server_protocol(
    server_type: str,
    port: int,
    *,
    host: str = "127.0.0.1",
    timeout: float = 2.0,
) -> Optional[ProtocolPingResult]:
    """
    EN: Dispatch protocol ping matching the server type capability definition, or return None if unsupported.
    JA: サーバー種別ケイパビリティに応じて SLP / RakNet Ping を実行し、非対応時は None を返す。
    """
    caps = get_server_capabilities(server_type)
    if not caps.is_listening or caps.ping_protocol == "none":
        return None
    if caps.ping_protocol == "java_slp":
        return await ping_java_slp(host=host, port=port, timeout=timeout)
    if caps.ping_protocol == "bedrock_raknet":
        return await ping_bedrock_raknet(host=host, port=port, timeout=timeout)
    return None
