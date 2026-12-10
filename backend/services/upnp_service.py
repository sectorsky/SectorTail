# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pure Python UPnP IGD (SSDP + SOAP), NAT-PMP (RFC 6886), and PCP (RFC 6887) LAN router port mapping client.
JA: Pure Python による UPnP IGD (SSDP + SOAP)・NAT-PMP (RFC 6886)・PCP (RFC 6887) ルーターポート開放クライアント。
"""

from __future__ import annotations

import asyncio
import ipaddress
import os
import secrets
import socket
import struct
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any, Callable, Optional
from urllib.parse import urljoin, urlparse
from xml.sax.saxutils import escape as xml_escape

import httpx
from core.config import APP_VERSION
from core.logging import get_logger

from services.webhook_guard import resolve_host_ips

logger = get_logger(__name__)

_SSDP_ADDR = ("239.255.255.250", 1900)
_NATPMP_PORT = 5351
_MAX_XML_BYTES = 512 * 1024

_RFC1918_NETWORKS = (
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
)
_CGNAT_NETWORK = ipaddress.IPv4Network("100.64.0.0/10")

_IGD_SERVICE_TYPES = (
    "urn:schemas-upnp-org:service:WANIPConnection:2",
    "urn:schemas-upnp-org:service:WANIPConnection:1",
    "urn:schemas-upnp-org:service:WANPPPConnection:1",
)

_USER_AGENT = f"SectorTail/{APP_VERSION}"


@dataclass(frozen=True)
class UpnpGateway:
    """
    EN: Validated LAN UPnP Internet Gateway Device control endpoint descriptor.
    JA: 検証済みの LAN 内 UPnP IGD ゲートウェイ制御エンドポイント情報。
    """

    gateway_ip: str
    control_url: str
    service_type: str
    friendly_name: str = ""
    location_url: str = ""


def is_rfc1918_gateway_ip(ip_str: str) -> bool:
    """
    EN: Verify whether an IP address is a strict RFC 1918 private unicast IPv4 LAN gateway address.
    JA: 指定された IP アドレスが RFC 1918 に準拠する LAN プライベートユニキャスト IPv4 であるかを厳格に判定する。
    """
    cleaned = str(ip_str or "").strip()
    if "%" in cleaned:
        cleaned = cleaned.split("%", 1)[0]
    try:
        addr = ipaddress.ip_address(cleaned)
    except ValueError:
        return False
    if not isinstance(addr, ipaddress.IPv4Address):
        return False
    return any(addr in net for net in _RFC1918_NETWORKS)


def is_cgnat_or_private_external_ip(ip_str: str) -> bool:
    """
    EN: Detect whether a router's reported WAN IP lies in CGNAT (100.64.0.0/10) or non-public ranges.
    JA: ルーターが報告した WAN IP が CGNAT (100.64.0.0/10) またはプライベート・予約領域かを判定する。
    """
    cleaned = str(ip_str or "").strip()
    if not cleaned:
        return False
    try:
        addr = ipaddress.ip_address(cleaned)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv4Address) and addr in _CGNAT_NETWORK:
        return True
    return bool(addr.is_private or addr.is_reserved or addr.is_loopback or addr.is_link_local or addr.is_multicast)


async def validate_igd_url(
    url: str,
    *,
    expected_ip: Optional[str] = None,
    resolve_dns: bool = True,
) -> str:
    """
    EN: Enforce strict RFC 1918 LAN target restrictions on SSDP LOCATION and IGD control URLs to block SSRF.
    JA: SSDP LOCATION および IGD 制御 URL が厳密に RFC 1918 LAN アドレスを指すことを検証し SSRF を遮断する。
    """
    raw = str(url or "").strip()
    if not raw or len(raw) > 2048 or any(ord(c) < 32 for c in raw):
        raise ValueError("i18n:api.network.invalid_gateway_url")

    parsed = urlparse(raw)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise ValueError("i18n:api.network.invalid_gateway_url")
    if parsed.username or parsed.password:
        raise ValueError("i18n:api.network.invalid_gateway_url")

    host = parsed.hostname.strip().rstrip(".").lower()
    if is_rfc1918_gateway_ip(host):
        resolved_ips = [host]
    else:
        if not resolve_dns:
            raise ValueError("i18n:api.network.invalid_gateway_url")
        resolved_ips = await resolve_host_ips(host)
        if not resolved_ips or not all(is_rfc1918_gateway_ip(ip) for ip in resolved_ips):
            raise ValueError("i18n:api.network.invalid_gateway_url")

    if expected_ip:
        norm_expected = str(expected_ip).strip()
        if not is_rfc1918_gateway_ip(norm_expected) or norm_expected not in resolved_ips:
            raise ValueError("i18n:api.network.invalid_gateway_url")

    return raw


def parse_xml_safe(xml_bytes: bytes) -> ET.Element:
    """
    EN: Parse XML payloads safely after rejecting DOCTYPE, ENTITY declarations, and oversized documents.
    JA: DOCTYPE・ENTITY 宣言および過大ペイロードを事前に拒否したうえで XML を安全にパースする。
    """
    if not xml_bytes or len(xml_bytes) > _MAX_XML_BYTES:
        raise ValueError("i18n:api.network.invalid_gateway_xml")
    lower = xml_bytes.lower()
    if b"<!doctype" in lower or b"<!entity" in lower:
        raise ValueError("i18n:api.network.invalid_gateway_xml")
    try:
        return ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise ValueError("i18n:api.network.invalid_gateway_xml") from exc


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_igd_description_sync(xml_bytes: bytes, base_url: str, gateway_ip: str) -> tuple[str, str, str] | None:
    """
    EN: Extract (friendly_name, service_type, resolved_control_url) from an IGD device description XML.
    JA: IGD デバイス記述 XML からルーター名・サービス種別・解決済み制御 URL を抽出する。
    """
    root = parse_xml_safe(xml_bytes)
    friendly_name = ""
    candidates: dict[str, str] = {}

    for elem in root.iter():
        lname = _local_name(elem.tag)
        if lname == "friendlyName" and not friendly_name and elem.text:
            friendly_name = elem.text.strip()[:128]
        elif lname == "service":
            stype = ""
            ctrl = ""
            for child in elem:
                cname = _local_name(child.tag)
                if cname == "serviceType" and child.text:
                    stype = child.text.strip()
                elif cname == "controlURL" and child.text:
                    ctrl = child.text.strip()
            if stype and ctrl:
                candidates[stype] = ctrl

    for preferred_type in _IGD_SERVICE_TYPES:
        ctrl = candidates.get(preferred_type)
        if ctrl:
            return friendly_name, preferred_type, urljoin(base_url, ctrl)

    for stype, ctrl in candidates.items():
        if "WANIPConnection" in stype or "WANPPPConnection" in stype:
            return friendly_name, stype, urljoin(base_url, ctrl)
    return None


async def parse_igd_description(
    xml_bytes: bytes,
    base_url: str,
    gateway_ip: str,
    *,
    resolve_dns: bool = True,
) -> UpnpGateway | None:
    """
    EN: Validate and construct a UpnpGateway from fetched IGD description XML bytes.
    JA: 取得した IGD XML バイト列を検証し、安全な UpnpGateway インスタンスを構築する。
    """
    extracted = parse_igd_description_sync(xml_bytes, base_url, gateway_ip)
    if not extracted:
        return None
    friendly_name, service_type, raw_control_url = extracted
    safe_control = await validate_igd_url(raw_control_url, expected_ip=gateway_ip, resolve_dns=resolve_dns)
    return UpnpGateway(
        gateway_ip=gateway_ip,
        control_url=safe_control,
        service_type=service_type,
        friendly_name=friendly_name,
        location_url=base_url,
    )


def detect_local_lan_ip(target_ip: Optional[str] = None) -> str:
    """
    EN: Determine the host's outbound RFC 1918 LAN IPv4 address using a non-transmitting UDP socket route check.
    JA: 実際のパケット送信を伴わない UDP ソケット経路照会によりホストの LAN 側 IPv4 アドレスを取得する。
    """
    probe_target = target_ip if target_ip and is_rfc1918_gateway_ip(target_ip) else "192.0.2.1"
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect((probe_target, 9))
        ip = sock.getsockname()[0]
        if is_rfc1918_gateway_ip(ip):
            return ip
        return ip
    except OSError:
        return ""
    finally:
        sock.close()


def detect_default_gateway_ip() -> Optional[str]:
    """
    EN: Best-effort detection of the host's IPv4 default gateway address on Linux or via LAN heuristics.
    JA: Linux のルーティングテーブル等からホストの IPv4 デフォルトゲートウェイ IP をベストエフォートで検出する。
    """
    if os.name == "posix" and os.path.isfile("/proc/net/route"):
        try:
            with open("/proc/net/route", "r", encoding="utf-8", errors="replace") as f:
                for line in f.readlines()[1:]:
                    parts = line.strip().split()
                    if len(parts) < 8:
                        continue
                    dest_hex, gw_hex, flags_hex = parts[1], parts[2], parts[3]
                    if dest_hex == "00000000" and (int(flags_hex, 16) & 0x2):
                        raw = int(gw_hex, 16)
                        ip = socket.inet_ntoa(struct.pack("<I", raw))
                        if is_rfc1918_gateway_ip(ip):
                            return ip
        except (OSError, ValueError):
            pass

    lan_ip = detect_local_lan_ip()
    if lan_ip and is_rfc1918_gateway_ip(lan_ip):
        octets = lan_ip.split(".")
        if len(octets) == 4:
            cand = f"{octets[0]}.{octets[1]}.{octets[2]}.1"
            if cand != lan_ip and is_rfc1918_gateway_ip(cand):
                return cand
    return None


def _parse_ssdp_location(packet: bytes) -> Optional[str]:
    text = packet.decode("utf-8", errors="replace")
    for line in text.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        if k.strip().lower() == "location":
            return v.strip()
    return None


async def ssdp_msearch(timeout: float = 1.8) -> list[tuple[str, str]]:
    """
    EN: Broadcast SSDP M-SEARCH for UPnP IGD devices and collect (source_ip, location_url) candidates.
    JA: UPnP IGD 探索用 SSDP M-SEARCH を送出し、LAN ゲートウェイ候補 (送信元 IP, LOCATION URL) を収集する。
    """
    results: list[tuple[str, str]] = []
    seen_locs: set[str] = set()

    class _SsdpProto(asyncio.DatagramProtocol):
        def datagram_received(self, data: bytes, addr: tuple[Any, ...]) -> None:
            src_ip = str(addr[0]) if addr else ""
            if not is_rfc1918_gateway_ip(src_ip):
                return
            loc = _parse_ssdp_location(data)
            if loc and loc not in seen_locs:
                seen_locs.add(loc)
                results.append((src_ip, loc))

    loop = asyncio.get_running_loop()
    transport = None
    try:
        transport, _ = await loop.create_datagram_endpoint(
            _SsdpProto,
            local_addr=("0.0.0.0", 0),
        )
        for search_target in (
            "urn:schemas-upnp-org:device:InternetGatewayDevice:1",
            "urn:schemas-upnp-org:service:WANIPConnection:1",
        ):
            payload = (
                "M-SEARCH * HTTP/1.1\r\n"
                f"HOST: {_SSDP_ADDR[0]}:{_SSDP_ADDR[1]}\r\n"
                'MAN: "ssdp:discover"\r\n'
                "MX: 1\r\n"
                f"ST: {search_target}\r\n\r\n"
            ).encode("ascii")
            transport.sendto(payload, _SSDP_ADDR)
        await asyncio.sleep(timeout)
    except OSError as exc:
        logger.debug("SSDP M-SEARCH socket failed: %s", exc)
    finally:
        if transport is not None:
            transport.close()
    return results


def _make_http_client(client_factory: Optional[Callable[..., httpx.AsyncClient]]) -> httpx.AsyncClient:
    if client_factory is not None:
        return client_factory(timeout=3.0)
    return httpx.AsyncClient(timeout=3.0, follow_redirects=False)


async def discover_upnp_gateway(
    *,
    timeout: float = 1.8,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> UpnpGateway | None:
    """
    EN: Discover and validate an RFC 1918 UPnP Internet Gateway Device on the local network.
    JA: ローカルネットワーク上の RFC 1918 UPnP IGD ゲートウェイを探索・検証して返す。
    """
    candidates = await ssdp_msearch(timeout=timeout)
    if not candidates:
        return None
    async with _make_http_client(client_factory) as client:
        for src_ip, loc in candidates:
            try:
                safe_loc = await validate_igd_url(loc, expected_ip=src_ip, resolve_dns=True)
                resp = await client.get(safe_loc, headers={"User-Agent": _USER_AGENT})
                resp.raise_for_status()
                gw = await parse_igd_description(resp.content, safe_loc, src_ip, resolve_dns=True)
                if gw is not None:
                    return gw
            except Exception as exc:  # noqa: BLE001
                logger.debug("Skipped candidate IGD %s (%s): %s", src_ip, loc, exc)
    return None


async def _soap_call(
    gateway: UpnpGateway,
    action: str,
    body_inner_xml: str,
    *,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> ET.Element:
    safe_url = await validate_igd_url(gateway.control_url, expected_ip=gateway.gateway_ip, resolve_dns=True)
    envelope = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
        's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
        "<s:Body>"
        f'<u:{action} xmlns:u="{xml_escape(gateway.service_type)}">'
        f"{body_inner_xml}"
        f"</u:{action}>"
        "</s:Body>"
        "</s:Envelope>"
    ).encode("utf-8")

    headers = {
        "Content-Type": 'text/xml; charset="utf-8"',
        "SOAPAction": f'"{gateway.service_type}#{action}"',
        "User-Agent": _USER_AGENT,
    }
    async with _make_http_client(client_factory) as client:
        resp = await client.post(safe_url, content=envelope, headers=headers)
        resp.raise_for_status()
        return parse_xml_safe(resp.content)


async def upnp_get_external_ip(
    gateway: UpnpGateway,
    *,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> str:
    """
    EN: Query external WAN IPv4 address from a validated UPnP IGD router via GetExternalIPAddress SOAP.
    JA: 検証済み UPnP IGD ルーターから GetExternalIPAddress SOAP アクションで外部 IPv4 を取得する。
    """
    root = await _soap_call(gateway, "GetExternalIPAddress", "", client_factory=client_factory)
    for elem in root.iter():
        if _local_name(elem.tag) == "NewExternalIPAddress" and elem.text:
            return elem.text.strip()
    return ""


async def upnp_add_port_mapping(
    gateway: UpnpGateway,
    *,
    internal_ip: str,
    internal_port: int,
    external_port: int,
    protocol: str,
    lease_seconds: int = 3600,
    description: str = "SectorTail",
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> None:
    """
    EN: Request UPnP IGD AddPortMapping on the router with RFC-compliant protocol and bounded lease duration.
    JA: 検証済み UPnP IGD ルーターに対し AddPortMapping SOAP リクエストを送信してポート開放を行う。
    """
    proto = protocol.upper()
    if proto not in {"TCP", "UDP"}:
        raise ValueError("Protocol must be TCP or UDP")
    lease = max(60, min(int(lease_seconds), 86400))
    body = (
        "<NewRemoteHost></NewRemoteHost>"
        f"<NewExternalPort>{int(external_port)}</NewExternalPort>"
        f"<NewProtocol>{proto}</NewProtocol>"
        f"<NewInternalPort>{int(internal_port)}</NewInternalPort>"
        f"<NewInternalClient>{xml_escape(internal_ip)}</NewInternalClient>"
        "<NewEnabled>1</NewEnabled>"
        f"<NewPortMappingDescription>{xml_escape(description[:64])}</NewPortMappingDescription>"
        f"<NewLeaseDuration>{lease}</NewLeaseDuration>"
    )
    await _soap_call(gateway, "AddPortMapping", body, client_factory=client_factory)


async def upnp_delete_port_mapping(
    gateway: UpnpGateway,
    *,
    external_port: int,
    protocol: str,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> None:
    """
    EN: Release an active UPnP IGD port mapping lease on the router via DeletePortMapping SOAP.
    JA: ルーター上の UPnP IGD ポートマッピングを DeletePortMapping SOAP リクエストにより解放する。
    """
    proto = protocol.upper()
    if proto not in {"TCP", "UDP"}:
        raise ValueError("Protocol must be TCP or UDP")
    body = (
        "<NewRemoteHost></NewRemoteHost>"
        f"<NewExternalPort>{int(external_port)}</NewExternalPort>"
        f"<NewProtocol>{proto}</NewProtocol>"
    )
    await _soap_call(gateway, "DeletePortMapping", body, client_factory=client_factory)


# ────────────────────────────────────────────────────────────
# EN: RFC 6886 NAT-PMP and RFC 6887 PCP UDP packet builders/parsers
# JA: RFC 6886 NAT-PMP および RFC 6887 PCP UDP パケット構築・解析ヘルパー
# ────────────────────────────────────────────────────────────
def build_natpmp_external_ip_request() -> bytes:
    """
    EN: Construct a 2-byte RFC 6886 NAT-PMP external IP address discovery datagram.
    JA: RFC 6886 NAT-PMP の 2 バイト外部 IP アドレス取得リクエストパケットを構築する。
    """
    return struct.pack("!BB", 0, 0)


def parse_natpmp_external_ip_response(data: bytes) -> str:
    """
    EN: Parse a 12-byte RFC 6886 NAT-PMP external IP response and validate result code.
    JA: RFC 6886 NAT-PMP の 12 バイト外部 IP 応答を検証・解析して IPv4 文字列を返す。
    """
    if len(data) < 12:
        raise ValueError("Invalid NAT-PMP external IP response length")
    version, opcode, result_code, _epoch, ip_raw = struct.unpack("!BBHI4s", data[:12])
    if version != 0 or opcode != 128 or result_code != 0:
        raise ValueError(f"NAT-PMP external IP error: version={version}, opcode={opcode}, result={result_code}")
    return socket.inet_ntoa(ip_raw)


def build_natpmp_map_request(protocol: str, internal_port: int, external_port: int, lease_seconds: int) -> bytes:
    """
    EN: Construct a 12-byte RFC 6886 NAT-PMP TCP or UDP port mapping request datagram.
    JA: RFC 6886 NAT-PMP の 12 バイトポートマッピング要求（または lifetime=0 で解除）パケットを構築する。
    """
    proto = protocol.upper()
    opcode = 2 if proto == "TCP" else 1 if proto == "UDP" else 0
    if opcode == 0:
        raise ValueError("NAT-PMP supports only TCP or UDP")
    return struct.pack("!BBHHHI", 0, opcode, 0, int(internal_port), int(external_port), max(0, int(lease_seconds)))


def parse_natpmp_map_response(data: bytes, expected_protocol: str) -> tuple[int, int, int]:
    """
    EN: Parse a 16-byte RFC 6886 NAT-PMP map response returning (internal_port, external_port, lease_seconds).
    JA: RFC 6886 NAT-PMP の 16 バイトマッピング応答を解析し (内部ポート, 外部ポート, リース秒) を返す。
    """
    if len(data) < 16:
        raise ValueError("Invalid NAT-PMP map response length")
    version, opcode, result_code, _epoch, int_port, ext_port, lifetime = struct.unpack("!BBHIHHI", data[:16])
    expected_op = 130 if expected_protocol.upper() == "TCP" else 129
    if version != 0 or opcode != expected_op or result_code != 0:
        raise ValueError(f"NAT-PMP mapping failed: result={result_code}, opcode={opcode}")
    return int_port, ext_port, lifetime


def _ipv4_mapped_v6(ip_str: str) -> bytes:
    v4 = ipaddress.IPv4Address(ip_str)
    return b"\x00" * 10 + b"\xff\xff" + v4.packed


def build_pcp_map_request(
    client_ip: str,
    protocol: str,
    internal_port: int,
    external_port: int,
    lease_seconds: int,
    *,
    nonce: Optional[bytes] = None,
) -> tuple[bytes, bytes]:
    """
    EN: Construct a 60-byte RFC 6887 PCP MAP opcode request datagram and return (packet, nonce).
    JA: RFC 6887 PCP の 60 バイト MAP オペコード要求パケットと 12 バイト nonce を構築して返す。
    """
    proto_num = 6 if protocol.upper() == "TCP" else 17 if protocol.upper() == "UDP" else 0
    if proto_num == 0:
        raise ValueError("PCP MAP supports only TCP or UDP")
    tok = nonce if nonce and len(nonce) == 12 else secrets.token_bytes(12)
    header = struct.pack("!BBHI16s", 2, 1, 0, max(0, int(lease_seconds)), _ipv4_mapped_v6(client_ip))
    suggested_ip = b"\x00" * 16
    payload = struct.pack(
        "!12sB3sHH16s",
        tok,
        proto_num,
        b"\x00\x00\x00",
        int(internal_port),
        int(external_port),
        suggested_ip,
    )
    return header + payload, tok


def parse_pcp_map_response(data: bytes, expected_nonce: bytes) -> tuple[int, int, int, str]:
    """
    EN: Parse a 60-byte RFC 6887 PCP MAP response verifying nonce and returning (int_port, ext_port, lease, ext_ip).
    JA: RFC 6887 PCP の 60 バイト MAP 応答を検証・解析し (内部ポート, 外部ポート, リース秒, 外部IP) を返す。
    """
    if len(data) < 60:
        raise ValueError("Invalid PCP response length")
    version, r_opcode, _reserved, result_code, lifetime, _epoch, _rsvd2 = struct.unpack("!BBBBII12s", data[:24])
    if version != 2 or r_opcode != 129 or result_code != 0:
        raise ValueError(f"PCP MAP failed: version={version}, opcode={r_opcode}, result={result_code}")
    resp_nonce, _proto, _pad, int_port, ext_port, ext_ip_raw = struct.unpack("!12sB3sHH16s", data[24:60])
    if resp_nonce != expected_nonce:
        raise ValueError("PCP MAP response nonce mismatch")
    v6 = ipaddress.IPv6Address(ext_ip_raw)
    ext_ip = str(v6.ipv4_mapped or v6)
    return int_port, ext_port, lifetime, ext_ip


async def _udp_exchange(host: str, port: int, packet: bytes, timeout: float = 1.5) -> bytes:
    if not is_rfc1918_gateway_ip(host):
        raise ValueError("i18n:api.network.invalid_gateway_url")

    loop = asyncio.get_running_loop()
    fut: asyncio.Future[bytes] = loop.create_future()

    class _Proto(asyncio.DatagramProtocol):
        def connection_made(self, transport: asyncio.BaseTransport) -> None:
            transport.sendto(packet)  # type: ignore[attr-defined]

        def datagram_received(self, data: bytes, addr: tuple[Any, ...]) -> None:
            if not fut.done():
                fut.set_result(data)

        def error_received(self, exc: Exception) -> None:
            if not fut.done():
                fut.set_exception(exc)

    transport = None
    try:
        transport, _ = await loop.create_datagram_endpoint(_Proto, remote_addr=(host, port))
        return await asyncio.wait_for(fut, timeout=timeout)
    finally:
        if transport is not None:
            transport.close()


async def natpmp_get_external_ip(gateway_ip: str, timeout: float = 1.5) -> str:
    """
    EN: Query external IPv4 address from a NAT-PMP gateway over UDP/5351.
    JA: UDP/5351 の NAT-PMP ゲートウェイから外部 IPv4 アドレスを取得する。
    """
    raw = await _udp_exchange(gateway_ip, _NATPMP_PORT, build_natpmp_external_ip_request(), timeout=timeout)
    return parse_natpmp_external_ip_response(raw)


async def natpmp_map_port(
    gateway_ip: str,
    *,
    protocol: str,
    internal_port: int,
    external_port: int,
    lease_seconds: int = 3600,
    timeout: float = 1.5,
) -> tuple[int, int, int]:
    """
    EN: Create, renew, or delete (lease_seconds=0) a NAT-PMP port mapping on the LAN gateway.
    JA: LAN ゲートウェイ上で NAT-PMP ポートマッピングを作成・更新・解除（lease_seconds=0）する。
    """
    pkt = build_natpmp_map_request(protocol, internal_port, external_port, lease_seconds)
    raw = await _udp_exchange(gateway_ip, _NATPMP_PORT, pkt, timeout=timeout)
    return parse_natpmp_map_response(raw, protocol)


async def pcp_map_port(
    gateway_ip: str,
    *,
    client_ip: str,
    protocol: str,
    internal_port: int,
    external_port: int,
    lease_seconds: int = 3600,
    timeout: float = 1.5,
) -> tuple[int, int, int, str]:
    """
    EN: Send an RFC 6887 PCP MAP request over UDP/5351 when NAT-PMP returns unsupported version/protocol.
    JA: RFC 6887 PCP MAP リクエストを UDP/5351 経由で送信し、ポートマッピングを作成する。
    """
    pkt, nonce = build_pcp_map_request(client_ip, protocol, internal_port, external_port, lease_seconds)
    raw = await _udp_exchange(gateway_ip, _NATPMP_PORT, pkt, timeout=timeout)
    return parse_pcp_map_response(raw, nonce)
