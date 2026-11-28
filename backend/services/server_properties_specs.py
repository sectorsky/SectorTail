# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server properties specification catalog defining fields, types, and categories for Java and Bedrock editions.
JA: Java版および統合版 (Bedrock) の server.properties 設定項目、データ型、カテゴリ分類を定義する仕様カタログ。
"""

from __future__ import annotations

from typing import Any, Dict, List

# EN: Specification for Java edition server.properties fields.
# JA: Java 版 server.properties 設定項目の仕様定義。
JAVA_PROPERTIES_SPEC: List[Dict[str, Any]] = [
    # ── 基本ゲームプレイ (Gameplay) ──
    {
        "key": "difficulty",
        "category": "gameplay",
        "type": "enum",
        "options": ["peaceful", "easy", "normal", "hard"],
        "default": "easy",
    },
    {
        "key": "gamemode",
        "category": "gameplay",
        "type": "enum",
        "options": ["survival", "creative", "adventure", "spectator"],
        "default": "survival",
    },
    {"key": "hardcore", "category": "gameplay", "type": "bool", "default": False},
    {"key": "pvp", "category": "gameplay", "type": "bool", "default": True},
    {"key": "allow-flight", "category": "gameplay", "type": "bool", "default": False},
    {"key": "enable-command-block", "category": "gameplay", "type": "bool", "default": False},
    {"key": "force-gamemode", "category": "gameplay", "type": "bool", "default": False},
    # ── ワールド・生成・描画 (World & Spawning) ──
    {"key": "level-name", "category": "world", "type": "string", "default": "world"},
    {"key": "level-seed", "category": "world", "type": "string", "default": ""},
    {
        "key": "level-type",
        "category": "world",
        "type": "enum",
        "options": ["minecraft:normal", "minecraft:flat", "minecraft:large_biomes", "minecraft:amplified"],
        "default": "minecraft:normal",
    },
    {"key": "allow-nether", "category": "world", "type": "bool", "default": True},
    {"key": "generate-structures", "category": "world", "type": "bool", "default": True},
    {"key": "spawn-monsters", "category": "world", "type": "bool", "default": True},
    {"key": "spawn-animals", "category": "world", "type": "bool", "default": True},
    {"key": "spawn-npcs", "category": "world", "type": "bool", "default": True},
    {"key": "view-distance", "category": "world", "type": "int", "min": 3, "max": 32, "default": 10},
    {"key": "simulation-distance", "category": "world", "type": "int", "min": 3, "max": 32, "default": 10},
    # ── ネットワーク・アクセス制限 (Network & Access) ──
    {"key": "online-mode", "category": "network", "type": "bool", "default": True},
    {"key": "white-list", "category": "network", "type": "bool", "default": False},
    {"key": "enforce-whitelist", "category": "network", "type": "bool", "default": False},
    {"key": "max-players", "category": "network", "type": "int", "min": 1, "max": 10000, "default": 20},
    {"key": "player-idle-timeout", "category": "network", "type": "int", "min": 0, "max": 1440, "default": 0},
    {"key": "spawn-protection", "category": "network", "type": "int", "min": 0, "max": 64, "default": 16},
    {"key": "rate-limit", "category": "network", "type": "int", "min": 0, "max": 1000, "default": 0},
    {
        "key": "network-compression-threshold",
        "category": "network",
        "type": "int",
        "min": -1,
        "max": 1024,
        "default": 256,
    },
]

# EN: Specification for Bedrock Dedicated Server server.properties fields.
# JA: 統合版 (Bedrock Dedicated Server) server.properties 設定項目の仕様定義。
BEDROCK_PROPERTIES_SPEC: List[Dict[str, Any]] = [
    # ── 基本ゲームプレイ (Gameplay) ──
    {
        "key": "difficulty",
        "category": "gameplay",
        "type": "enum",
        "options": ["peaceful", "easy", "normal", "hard"],
        "default": "easy",
    },
    {
        "key": "gamemode",
        "category": "gameplay",
        "type": "enum",
        "options": ["survival", "creative", "adventure"],
        "default": "survival",
    },
    {"key": "allow-cheats", "category": "gameplay", "type": "bool", "default": False},
    {
        "key": "default-player-permission-level",
        "category": "gameplay",
        "type": "enum",
        "options": ["visitor", "member", "operator"],
        "default": "member",
    },
    # ── ワールド・描画 (World & Spawning) ──
    {"key": "server-name", "category": "world", "type": "string", "default": "Dedicated Server"},
    {"key": "level-name", "category": "world", "type": "string", "default": "Bedrock level"},
    {"key": "level-seed", "category": "world", "type": "string", "default": ""},
    {"key": "tick-distance", "category": "world", "type": "int", "min": 4, "max": 12, "default": 4},
    {"key": "view-distance", "category": "world", "type": "int", "min": 5, "max": 32, "default": 32},
    {"key": "texturepack-required", "category": "world", "type": "bool", "default": False},
    {"key": "content-log-file-enabled", "category": "world", "type": "bool", "default": False},
    # ── ネットワーク・アクセス制限 (Network & Access) ──
    {"key": "online-mode", "category": "network", "type": "bool", "default": True},
    {"key": "allow-list", "category": "network", "type": "bool", "default": False},
    {"key": "max-players", "category": "network", "type": "int", "min": 1, "max": 10000, "default": 10},
    {"key": "player-idle-timeout", "category": "network", "type": "int", "min": 0, "max": 1440, "default": 30},
    {"key": "max-threads", "category": "network", "type": "int", "min": 0, "max": 64, "default": 8},
    {
        "key": "server-authoritative-movement",
        "category": "network",
        "type": "enum",
        "options": ["server-auth", "client-auth", "server-auth-with-rewind"],
        "default": "server-auth",
    },
]

# EN: Mapping from proxy / auxiliary server type to its primary configuration filename.
# JA: プロキシおよびネットワーク補助サーバー種別と主要設定ファイル名のマッピング。
PROXY_PRIMARY_CONFIG_FILES: Dict[str, str] = {
    "velocity": "velocity.toml",
    "bungeecord": "config.yml",
    "waterdogpe": "config.yml",
    "viaproxy": "config.yml",
    "geyser_standalone": "config.yml",
    "bedrock_connect": "serverlist.json",
    "mc_xbox_broadcast": "config.json",
}
