# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Centralized capability registry defining monitoring protocols, stdin command support,
    and telemetry boundaries across all 16 supported server types plus legacy aliases.
JA: 対応する全 16 サーバー種別（およびレガシー別名）の監視プロトコル、stdin コマンド可否、
    およびテレメトリ収集境界を一元管理するケイパビリティレジストリ。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

PingProtocol = Literal["java_slp", "bedrock_raknet", "none"]


@dataclass(frozen=True)
class ServerTypeCapabilities:
    """
    EN: Immutable monitoring and control capability flags for a single server type.
    JA: 単一サーバー種別の監視・制御ケイパビリティを表す不変フラグ定義。
    """

    server_type: str
    is_proxy_or_aux: bool
    is_listening: bool
    ping_protocol: PingProtocol
    supports_console_list: bool
    supports_player_tracking: bool
    supports_player_names: bool
    supports_rcon: bool
    supports_tps_probe: bool
    supports_entity_probe: bool
    supports_world_metrics: bool
    supports_local_jcmd: bool


def _java_game(server_type: str, *, tps: bool = True, entity: bool = False) -> ServerTypeCapabilities:
    return ServerTypeCapabilities(
        server_type=server_type,
        is_proxy_or_aux=False,
        is_listening=True,
        ping_protocol="java_slp",
        supports_console_list=True,
        supports_player_tracking=True,
        supports_player_names=True,
        supports_rcon=True,
        supports_tps_probe=tps,
        supports_entity_probe=entity,
        supports_world_metrics=True,
        supports_local_jcmd=True,
    )


def _java_proxy(server_type: str) -> ServerTypeCapabilities:
    return ServerTypeCapabilities(
        server_type=server_type,
        is_proxy_or_aux=True,
        is_listening=True,
        ping_protocol="java_slp",
        supports_console_list=False,
        supports_player_tracking=True,
        supports_player_names=False,
        supports_rcon=False,
        supports_tps_probe=False,
        supports_entity_probe=False,
        supports_world_metrics=False,
        supports_local_jcmd=True,
    )


def _bedrock_proxy(server_type: str) -> ServerTypeCapabilities:
    return ServerTypeCapabilities(
        server_type=server_type,
        is_proxy_or_aux=True,
        is_listening=True,
        ping_protocol="bedrock_raknet",
        supports_console_list=False,
        supports_player_tracking=True,
        supports_player_names=False,
        supports_rcon=False,
        supports_tps_probe=False,
        supports_entity_probe=False,
        supports_world_metrics=False,
        supports_local_jcmd=True,
    )


SERVER_CAPABILITIES: dict[str, ServerTypeCapabilities] = {
    "vanilla": _java_game("vanilla", tps=False, entity=False),
    "paper": _java_game("paper", tps=True, entity=False),
    "spigot": _java_game("spigot", tps=True, entity=False),
    "purpur": _java_game("purpur", tps=True, entity=False),
    "folia": _java_game("folia", tps=True, entity=False),
    "youer": _java_game("youer", tps=True, entity=False),
    "forge": _java_game("forge", tps=True, entity=True),
    "neoforge": _java_game("neoforge", tps=True, entity=True),
    "fabric": _java_game("fabric", tps=True, entity=False),
    "bedrock": ServerTypeCapabilities(
        server_type="bedrock",
        is_proxy_or_aux=False,
        is_listening=True,
        ping_protocol="bedrock_raknet",
        supports_console_list=True,
        supports_player_tracking=True,
        supports_player_names=True,
        supports_rcon=False,
        supports_tps_probe=False,
        supports_entity_probe=False,
        supports_world_metrics=True,
        supports_local_jcmd=False,
    ),
    "velocity": _java_proxy("velocity"),
    "bungeecord": _java_proxy("bungeecord"),
    "viaproxy": _java_proxy("viaproxy"),
    "waterdogpe": _bedrock_proxy("waterdogpe"),
    "geyser_standalone": _bedrock_proxy("geyser_standalone"),
    "bedrock_connect": _bedrock_proxy("bedrock_connect"),
    "mc_xbox_broadcast": ServerTypeCapabilities(
        server_type="mc_xbox_broadcast",
        is_proxy_or_aux=True,
        is_listening=False,
        ping_protocol="none",
        supports_console_list=False,
        supports_player_tracking=False,
        supports_player_names=False,
        supports_rcon=False,
        supports_tps_probe=False,
        supports_entity_probe=False,
        supports_world_metrics=False,
        supports_local_jcmd=False,
    ),
}

_DEFAULT_CAPABILITIES = SERVER_CAPABILITIES["vanilla"]


def get_server_capabilities(server_type: Optional[str]) -> ServerTypeCapabilities:
    """
    EN: Return monitoring capabilities for a server type, defaulting safely to Vanilla game server flags.
    JA: 指定されたサーバー種別の監視ケイパビリティを返し、未知の種別は安全側として Vanilla 定義を返す。
    """
    key = (server_type or "").strip().lower()
    return SERVER_CAPABILITIES.get(key, _DEFAULT_CAPABILITIES)
