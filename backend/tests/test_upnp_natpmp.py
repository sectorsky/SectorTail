# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and integration tests for UPnP IGD, NAT-PMP, PCP, SSRF/XXE guards, CGNAT detection, and lease lifecycle.
JA: UPnP IGD・NAT-PMP・PCP・SSRF/XXE 防御・CGNAT 検出・リース管理ライフサイクルの単体・統合テスト。
"""

from __future__ import annotations

import ipaddress
import socket
import struct
from pathlib import Path

import pytest
from models import MinecraftServer, ServerPortMapping
from services import port_mapping_manager, upnp_service
from sqlalchemy import select


def test_rfc1918_and_cgnat_ip_validators():
    assert upnp_service.is_rfc1918_gateway_ip("192.168.1.1") is True
    assert upnp_service.is_rfc1918_gateway_ip("10.0.0.1") is True
    assert upnp_service.is_rfc1918_gateway_ip("172.16.5.1") is True
    assert upnp_service.is_rfc1918_gateway_ip("127.0.0.1") is False
    assert upnp_service.is_rfc1918_gateway_ip("169.254.169.254") is False
    assert upnp_service.is_rfc1918_gateway_ip("100.64.0.1") is False
    assert upnp_service.is_rfc1918_gateway_ip("8.8.8.8") is False

    assert upnp_service.is_cgnat_or_private_external_ip("100.64.12.34") is True
    assert upnp_service.is_cgnat_or_private_external_ip("192.168.0.10") is True
    assert upnp_service.is_cgnat_or_private_external_ip("93.184.216.34") is False


@pytest.mark.asyncio
async def test_ssrf_location_and_xxe_guards():
    with pytest.raises(ValueError, match="invalid_gateway_url"):
        await upnp_service.validate_igd_url("http://169.254.169.254/latest/meta-data", resolve_dns=False)

    with pytest.raises(ValueError, match="invalid_gateway_url"):
        await upnp_service.validate_igd_url("http://192.168.1.2/rootDesc.xml", expected_ip="192.168.1.1", resolve_dns=False)

    safe = await upnp_service.validate_igd_url("http://192.168.1.1:5000/ctl/IPConn", expected_ip="192.168.1.1", resolve_dns=False)
    assert safe == "http://192.168.1.1:5000/ctl/IPConn"

    xxe_payload = b'<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><root>&xxe;</root>'
    with pytest.raises(ValueError, match="invalid_gateway_xml"):
        upnp_service.parse_xml_safe(xxe_payload)

    valid_igd = b"""<?xml version="1.0"?>
    <root xmlns="urn:schemas-upnp-org:device-1-0">
      <device>
        <friendlyName>Home Router</friendlyName>
        <serviceList>
          <service>
            <serviceType>urn:schemas-upnp-org:service:WANIPConnection:1</serviceType>
            <controlURL>/upnp/control/WANIPConn1</controlURL>
          </service>
        </serviceList>
      </device>
    </root>"""
    gw = await upnp_service.parse_igd_description(valid_igd, "http://192.168.1.1:5000/desc.xml", "192.168.1.1", resolve_dns=False)
    assert gw is not None
    assert gw.friendly_name == "Home Router"
    assert gw.control_url == "http://192.168.1.1:5000/upnp/control/WANIPConn1"


def test_natpmp_and_pcp_packet_roundtrip():
    ext_req = upnp_service.build_natpmp_external_ip_request()
    assert ext_req == b"\x00\x00"
    ext_resp = struct.pack("!BBHI4s", 0, 128, 0, 123, socket.inet_aton("198.51.100.7"))
    assert upnp_service.parse_natpmp_external_ip_response(ext_resp) == "198.51.100.7"

    map_req = upnp_service.build_natpmp_map_request("TCP", 25565, 25565, 3600)
    assert len(map_req) == 12
    map_resp = struct.pack("!BBHIHHI", 0, 130, 0, 100, 25565, 25565, 3600)
    assert upnp_service.parse_natpmp_map_response(map_resp, "TCP") == (25565, 25565, 3600)

    pcp_pkt, nonce = upnp_service.build_pcp_map_request("192.168.1.50", "UDP", 19132, 19132, 1800)
    assert len(pcp_pkt) == 60
    mapped_ext_ip = b"\x00" * 10 + b"\xff\xff" + ipaddress.IPv4Address("203.0.113.9").packed
    pcp_resp = struct.pack("!BBBBII12s", 2, 129, 0, 0, 1800, 99, b"\x00" * 12) + struct.pack(
        "!12sB3sHH16s", nonce, 17, b"\x00\x00\x00", 19132, 19132, mapped_ext_ip
    )
    assert upnp_service.parse_pcp_map_response(pcp_resp, nonce) == (19132, 19132, 1800, "203.0.113.9")

    with pytest.raises(ValueError, match="nonce mismatch"):
        upnp_service.parse_pcp_map_response(pcp_resp, b"\x01" * 12)


@pytest.mark.asyncio
async def test_port_mapping_manager_excludes_rcon_and_releases_on_stop(
    db_session, tmp_path: Path, monkeypatch
):
    server = MinecraftServer(
        id="upnp-srv-1",
        name="UPnP Java",
        directory=str(tmp_path / "srv"),
        server_type="paper",
        mc_version="1.21.1",
        port=25565,
        port_secondary=19132,
        rcon_enabled=True,
        rcon_port=25575,
        upnp_enabled=True,
        status="running",
    )
    db_session.add(server)
    await db_session.commit()

    ports = port_mapping_manager.get_server_upnp_ports(server)
    assert ("TCP", 25565) in ports
    assert ("UDP", 19132) in ports
    assert all(p != 25575 for _proto, p in ports)

    gw = upnp_service.UpnpGateway(
        gateway_ip="192.168.1.1",
        control_url="http://192.168.1.1:5000/ctl",
        service_type="urn:schemas-upnp-org:service:WANIPConnection:1",
        friendly_name="MockRouter",
    )
    added_calls: list[tuple[str, int]] = []
    deleted_calls: list[tuple[str, int]] = []

    async def _fake_discover(*, timeout: float = 1.5, client_factory=None):
        return gw

    async def _fake_add(gateway, *, internal_ip, internal_port, external_port, protocol, lease_seconds=3600, description="", client_factory=None):
        added_calls.append((protocol, internal_port))

    async def _fake_del(gateway, *, external_port, protocol, client_factory=None):
        deleted_calls.append((protocol, external_port))

    async def _fake_ext_ip(gateway, *, client_factory=None):
        return "203.0.113.88"

    monkeypatch.setattr(upnp_service, "discover_upnp_gateway", _fake_discover)
    monkeypatch.setattr(upnp_service, "upnp_add_port_mapping", _fake_add)
    monkeypatch.setattr(upnp_service, "upnp_delete_port_mapping", _fake_del)
    monkeypatch.setattr(upnp_service, "upnp_get_external_ip", _fake_ext_ip)
    monkeypatch.setattr(upnp_service, "detect_local_lan_ip", lambda _gw=None: "192.168.1.25")

    rows = await port_mapping_manager.ensure_server_mappings("upnp-srv-1", db=db_session)
    assert len(rows) == 2
    assert set(added_calls) == {("TCP", 25565), ("UDP", 19132)}
    assert all(r.status == "active" and r.external_ip == "203.0.113.88" for r in rows)

    await port_mapping_manager.release_server_mappings("upnp-srv-1", db=db_session)
    assert set(deleted_calls) == {("TCP", 25565), ("UDP", 19132)}

    stored = (
        await db_session.execute(select(ServerPortMapping).where(ServerPortMapping.server_id == "upnp-srv-1"))
    ).scalars().all()
    assert all(r.status == "released" for r in stored)
