# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pydantic v2 schemas for router port mapping diagnostics, UPnP settings, tunnel binaries, and endpoints.
JA: ルーターポート開放診断・UPnP 設定・トンネルバイナリ管理・エンドポイント CRUD 向け Pydantic v2 スキーマ定義。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class GatewayDiagnosticsOut(BaseModel):
    """
    EN: Host environment, LAN router UPnP/NAT-PMP capability, and external CGNAT diagnostic snapshot.
    JA: ホスト実行環境・LAN ルーターの UPnP/NAT-PMP 対応状況・CGNAT 疑い判定の診断スナップショット。
    """

    is_container: bool = False
    docker_bridge_suspected: bool = False
    is_termux: bool = False
    is_windows: bool = False
    local_lan_ip: str = ""
    gateway_ip: Optional[str] = None
    gateway_name: str = ""
    upnp_available: bool = False
    natpmp_available: bool = False
    external_ip: str = ""
    cgnat_suspected: bool = False
    guidance_keys: list[str] = Field(default_factory=list)


class NetworkSettingsOut(BaseModel):
    """
    EN: Global UPnP / NAT-PMP panel exposure and lease duration policy.
    JA: Web パネル用 UPnP 自動開放およびリース更新秒数のグローバル設定レスポンス。
    """

    panel_upnp_enabled: bool = False
    lease_seconds: int = 3600
    public_ip_lookup_enabled: bool = True


class NetworkSettingsUpdate(BaseModel):
    """
    EN: Request payload updating global panel UPnP exposure and lease renewal duration.
    JA: Web パネル用 UPnP 自動開放およびリース時間設定を更新するリクエストペイロード。
    """

    panel_upnp_enabled: bool
    lease_seconds: int = Field(default=3600, ge=300, le=86400)
    public_ip_lookup_enabled: Optional[bool] = None


class PublicAddressRequest(BaseModel):
    """
    EN: Request for the home's global address; refresh asks the services again instead of reusing a recent answer.
    JA: 自宅のグローバル IP アドレスを調べるリクエスト。refresh では直近の結果を使わずに問い合わせ直す。
    """

    refresh: bool = False


class PublicAddressOut(BaseModel):
    """
    EN: Lookup result naming the service that answered.
    JA: 応答した確認サービスの名前を含む、グローバル IP アドレスの確認結果。
    """

    status: Literal["found", "failed", "disabled"]
    address: str = ""
    provider: str = ""
    checked_at: Optional[datetime] = None


class TunnelBinaryStatusOut(BaseModel):
    """
    EN: Detection and availability state for an external tunneling provider binary.
    JA: 外部トンネリングプロバイダのバイナリ検出状況および導入可否情報。
    """

    provider: Literal["playit", "cloudflared", "frpc"]
    installed: bool
    source: Literal["system_path", "managed", "missing"]
    path: str = ""
    installable: bool = True
    platform_note: str = ""
    official_url: str = ""


class TunnelEndpointCreate(BaseModel):
    """
    EN: Request payload registering a new playit.gg, cloudflared, or frpc tunnel endpoint.
    JA: playit.gg・cloudflared・frpc トンネルエンドポイントを新規登録するリクエストペイロード。
    """

    name: str = Field(..., min_length=1, max_length=128)
    provider: Literal["playit", "cloudflared", "frpc"]
    target_type: Literal["server", "panel"] = "server"
    server_id: Optional[str] = None
    protocol: Literal["tcp", "udp", "both", "https"] = "tcp"
    local_port: int = Field(..., ge=1, le=65535)
    enabled: bool = True
    auto_start: bool = False
    config: dict[str, Any] = Field(default_factory=dict)


class TunnelEndpointUpdate(BaseModel):
    """
    EN: Request payload updating an existing tunnel endpoint while preserving secrets when omitted.
    JA: 既存トンネルエンドポイント設定を更新するリクエストペイロード（秘密項目未指定時は既存値を維持）。
    """

    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    target_type: Optional[Literal["server", "panel"]] = None
    server_id: Optional[str] = None
    protocol: Optional[Literal["tcp", "udp", "both", "https"]] = None
    local_port: Optional[int] = Field(default=None, ge=1, le=65535)
    enabled: Optional[bool] = None
    auto_start: Optional[bool] = None
    config: Optional[dict[str, Any]] = None


class TunnelEndpointOut(BaseModel):
    """
    EN: Masked representation of a managed tunnel endpoint omitting secret tokens.
    JA: シークレットトークンを除外・マスクしたトンネルエンドポイント出力モデル。
    """

    id: str
    name: str
    provider: str
    target_type: str
    server_id: Optional[str] = None
    protocol: str
    local_port: int
    enabled: bool
    auto_start: bool
    has_secret: bool = False
    config_summary: dict[str, Any] = Field(default_factory=dict)
    public_address: str = ""
    status: str = "stopped"
    last_error: str = ""
    created_at: datetime
    updated_at: datetime


class ServerPortMappingOut(BaseModel):
    """
    EN: Active or last-attempted router port mapping status for a Minecraft server port.
    JA: Minecraft サーバーポートに対するルーター開放状態およびリース有効期限レスポンス。
    """

    id: str
    protocol: str
    internal_port: int
    external_port: int
    mechanism: str
    gateway_ip: str = ""
    external_ip: str = ""
    status: str
    lease_seconds: int = 3600
    expires_at: Optional[datetime] = None
    last_error: str = ""
    updated_at: datetime


class ServerTunnelSummaryOut(BaseModel):
    """
    EN: Brief summary of a tunnel endpoint bound to a specific Minecraft server.
    JA: 指定 Minecraft サーバーに紐付けられたトンネルエンドポイントの要約情報。
    """

    id: str
    name: str
    provider: str
    protocol: str
    status: str
    public_address: str = ""


class ServerNetworkStatusOut(BaseModel):
    """
    EN: Combined UPnP/NAT-PMP mapping and linked tunnel overview for one server instance.
    JA: サーバー単位の自動 UPnP/NAT-PMP 開放状況および紐付け済みトンネルサマリー。
    """

    server_id: str
    upnp_enabled: bool
    mappings: list[ServerPortMappingOut] = Field(default_factory=list)
    tunnels: list[ServerTunnelSummaryOut] = Field(default_factory=list)
