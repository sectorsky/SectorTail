# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Admin network diagnostics, UPnP/NAT-PMP settings, tunnel binary/endpoint CRUD, and per-server network status routers.
JA: 管理者向けネットワーク診断・UPnP 設定・トンネルバイナリ/エンドポイント管理・サーバー別ネットワーク状態ルーター。
"""

from __future__ import annotations

from typing import Annotated

from core.dependencies import AdminUser, DbSession, ReauthDep
from core.security import require_server_permission
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from models import MinecraftServer, ServerPortMapping, TunnelEndpoint, User
from schemas_network import (
    GatewayDiagnosticsOut,
    NetworkSettingsOut,
    NetworkSettingsUpdate,
    PublicAddressOut,
    PublicAddressRequest,
    ServerNetworkStatusOut,
    ServerPortMappingOut,
    ServerTunnelSummaryOut,
    TunnelBinaryStatusOut,
    TunnelEndpointCreate,
    TunnelEndpointOut,
    TunnelEndpointUpdate,
)
from services import (
    audit_service,
    port_mapping_manager,
    public_ip_service,
    tunnel_binary_service,
    tunnel_manager,
)
from services.audit_service import AuditAction
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()
server_network_router = APIRouter()


def _http_err(status_code: int, exc: Exception, fallback_key: str) -> HTTPException:
    detail = str(exc) or ""
    if detail.startswith("i18n:"):
        return HTTPException(status_code=status_code, detail=detail)
    return HTTPException(status_code=status_code, detail=f"i18n:{fallback_key}")


@router.get("/diagnostics", response_model=GatewayDiagnosticsOut)
async def get_network_diagnostics(_admin: AdminUser):
    """
    EN: Inspect LAN UPnP/NAT-PMP capability, CGNAT suspicion, and container/Termux guidance.
    JA: LAN ルーターの UPnP/NAT-PMP 対応状況・CGNAT 疑い・Docker/Termux 環境案内を診断して返す。
    """
    return await port_mapping_manager.run_gateway_diagnostics()


@router.get("/settings", response_model=NetworkSettingsOut)
async def get_network_settings(db: DbSession, _admin: AdminUser):
    """
    EN: Retrieve global management panel UPnP opt-in state and lease renewal interval.
    JA: 管理パネル UPnP 有効化設定およびリース更新間隔のグローバル設定を取得する。
    """
    return await port_mapping_manager.get_network_settings(db)


@router.put("/settings", response_model=NetworkSettingsOut)
async def update_network_settings(
    payload: NetworkSettingsUpdate,
    request: Request,
    db: DbSession,
    admin: AdminUser,
    _reauth: ReauthDep,
):
    """
    EN: Update global panel UPnP exposure policy (step-up reauth required) and sync port state.
    JA: 再認証検証のもと管理パネル UPnP 設定を更新し、ポート開放状態を同期する。
    """
    updated = await port_mapping_manager.save_network_settings(
        db,
        panel_upnp_enabled=payload.panel_upnp_enabled,
        lease_seconds=payload.lease_seconds,
        public_ip_lookup_enabled=payload.public_ip_lookup_enabled,
    )
    audit_service.record(
        db,
        AuditAction.NETWORK_SETTINGS_UPDATE,
        actor=admin,
        target="network.settings",
        request=request,
        detail=updated,
    )
    await db.commit()
    if not updated["public_ip_lookup_enabled"]:
        public_ip_service.clear_cache()
    await port_mapping_manager.sync_panel_upnp(db=db)
    return updated


@router.post("/public-address", response_model=PublicAddressOut)
async def find_public_address(payload: PublicAddressRequest, response: Response, db: DbSession, _admin: AdminUser):
    """
    EN: Ask an outside service for the home's global IPv4 address, unless an administrator turned lookups off.
    JA: 自宅のグローバル IPv4 アドレスを外部サービスに問い合わせる。管理者がオフにしている場合は通信しない。
    """
    response.headers["Cache-Control"] = "no-store"
    if not (await port_mapping_manager.get_network_settings(db))["public_ip_lookup_enabled"]:
        return PublicAddressOut(status="disabled")
    found = await public_ip_service.lookup_public_address(refresh=payload.refresh)
    return PublicAddressOut(
        status="found" if found.address else "failed",
        address=found.address,
        provider=found.provider,
        checked_at=found.checked_at,
    )


@router.get("/binaries", response_model=list[TunnelBinaryStatusOut])
async def list_tunnel_binaries(_admin: AdminUser):
    """
    EN: Inspect installation and OS compatibility status for playit, cloudflared, and frpc binaries.
    JA: playit・cloudflared・frpc バイナリの導入有無・検出元・OS 互換状態を一覧取得する。
    """
    return tunnel_binary_service.list_binary_statuses()


@router.post("/binaries/{provider}/install", response_model=TunnelBinaryStatusOut)
async def install_tunnel_binary(
    provider: str,
    request: Request,
    db: DbSession,
    admin: AdminUser,
    _reauth: ReauthDep,
):
    """
    EN: Download official release binary with SHA-256 verification into protected data/tunnels/bin/.
    JA: 再認証のもと公式 GitHub Releases から SHA-256 検証付きでトンネルバイナリを導入する。
    """
    try:
        res = await tunnel_binary_service.install_provider_binary(provider)
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.network.binary_download_failed") from None
    except Exception as exc:  # noqa: BLE001
        raise _http_err(status.HTTP_502_BAD_GATEWAY, exc, "api.network.binary_download_failed") from None

    audit_service.record(
        db,
        AuditAction.TUNNEL_BINARY_INSTALL,
        actor=admin,
        target=provider,
        request=request,
        detail={"source": res.get("source"), "path": res.get("path")},
    )
    await db.commit()
    return res


@router.get("/tunnels", response_model=list[TunnelEndpointOut])
async def list_tunnels(db: DbSession, _admin: AdminUser):
    """
    EN: List all configured tunnel endpoints with secret fields masked cleanly.
    JA: シークレット項目をマスクした状態で登録済みトンネルエンドポイント一覧を返す。
    """
    res = await db.execute(select(TunnelEndpoint).order_by(TunnelEndpoint.created_at.desc()))
    rows = list(res.scalars().all())
    return [tunnel_manager.serialize_tunnel_endpoint(r) for r in rows]


@router.post("/tunnels", response_model=TunnelEndpointOut, status_code=status.HTTP_201_CREATED)
async def create_tunnel(
    payload: TunnelEndpointCreate,
    request: Request,
    db: DbSession,
    admin: AdminUser,
    _reauth: ReauthDep,
):
    """
    EN: Register a new playit.gg, cloudflared, or frpc tunnel endpoint with encrypted secret storage.
    JA: 再認証のもと設定シークレットを暗号化して新規トンネルエンドポイントを登録する。
    """
    if payload.server_id:
        srv_res = await db.execute(select(MinecraftServer.id).where(MinecraftServer.id == payload.server_id))
        if srv_res.scalar_one_or_none() is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="i18n:api.servers.not_found")

    try:
        validated_cfg = tunnel_manager.validate_tunnel_config(payload.provider, payload.config)
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.network.invalid_tunnel_config") from None

    row = TunnelEndpoint(
        name=payload.name.strip(),
        provider=payload.provider,
        target_type=payload.target_type,
        server_id=payload.server_id if payload.target_type == "server" else None,
        protocol=payload.protocol,
        local_port=int(payload.local_port),
        enabled=bool(payload.enabled),
        auto_start=bool(payload.auto_start),
        config_encrypted=tunnel_manager.encrypt_tunnel_config(validated_cfg),
        status="stopped",
    )
    db.add(row)
    await db.flush()

    audit_service.record(
        db,
        AuditAction.TUNNEL_CREATE,
        actor=admin,
        target=row.name,
        server_id=row.server_id,
        request=request,
        detail={"provider": row.provider, "target_type": row.target_type, "local_port": row.local_port},
    )
    await db.commit()
    await db.refresh(row)
    return tunnel_manager.serialize_tunnel_endpoint(row)


@router.put("/tunnels/{tunnel_id}", response_model=TunnelEndpointOut)
async def update_tunnel(
    tunnel_id: str,
    payload: TunnelEndpointUpdate,
    request: Request,
    db: DbSession,
    admin: AdminUser,
    _reauth: ReauthDep,
):
    """
    EN: Update tunnel endpoint settings while preserving existing encrypted secrets if omitted.
    JA: 再認証のもとトンネルエンドポイント設定を更新し、シークレット未入力時は既存暗号化値を維持する。
    """
    res = await db.execute(select(TunnelEndpoint).where(TunnelEndpoint.id == tunnel_id))
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="i18n:api.network.tunnel_not_found")

    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.target_type is not None:
        row.target_type = payload.target_type
    if "server_id" in payload.model_fields_set:
        if payload.server_id:
            srv_res = await db.execute(select(MinecraftServer.id).where(MinecraftServer.id == payload.server_id))
            if srv_res.scalar_one_or_none() is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, detail="i18n:api.servers.not_found")
            row.server_id = payload.server_id
        else:
            row.server_id = None
    if row.target_type == "panel":
        row.server_id = None
    if payload.protocol is not None:
        row.protocol = payload.protocol
    if payload.local_port is not None:
        row.local_port = int(payload.local_port)
    if payload.enabled is not None:
        row.enabled = bool(payload.enabled)
    if payload.auto_start is not None:
        row.auto_start = bool(payload.auto_start)
    if payload.config is not None:
        try:
            row.config_encrypted = tunnel_manager.merge_tunnel_config(
                row.provider,
                row.config_encrypted or "",
                payload.config,
            )
        except ValueError as exc:
            raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.network.invalid_tunnel_config") from None

    audit_service.record(
        db,
        AuditAction.TUNNEL_UPDATE,
        actor=admin,
        target=row.name,
        server_id=row.server_id,
        request=request,
        detail={"provider": row.provider},
    )
    await db.commit()
    await db.refresh(row)
    return tunnel_manager.serialize_tunnel_endpoint(row)


@router.delete("/tunnels/{tunnel_id}")
async def delete_tunnel(
    tunnel_id: str,
    request: Request,
    db: DbSession,
    admin: AdminUser,
    _reauth: ReauthDep,
):
    """
    EN: Stop and permanently remove a tunnel endpoint configuration.
    JA: 稼働中の場合は停止したうえでトンネルエンドポイント構成を削除する。
    """
    res = await db.execute(select(TunnelEndpoint).where(TunnelEndpoint.id == tunnel_id))
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="i18n:api.network.tunnel_not_found")

    await tunnel_manager.stop_tunnel(tunnel_id, db=db)
    name = row.name
    srv_id = row.server_id
    await db.delete(row)
    audit_service.record(
        db,
        AuditAction.TUNNEL_DELETE,
        actor=admin,
        target=name,
        server_id=srv_id,
        request=request,
    )
    await db.commit()
    return {"message": "i18n:api.network.tunnel_deleted"}


@router.post("/tunnels/{tunnel_id}/start", response_model=TunnelEndpointOut)
async def start_tunnel_endpoint(
    tunnel_id: str,
    request: Request,
    db: DbSession,
    admin: AdminUser,
    _reauth: ReauthDep,
):
    """
    EN: Launch a configured external tunnel subprocess (step-up reauth required).
    JA: 再認証のもと設定済み外部トンネルサブプロセスを起動する。
    """
    try:
        out = await tunnel_manager.start_tunnel(tunnel_id, db=db)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="i18n:api.network.tunnel_not_found") from None
    except ValueError as exc:
        raise _http_err(status.HTTP_400_BAD_REQUEST, exc, "api.network.tunnel_start_failed") from None

    audit_service.record(
        db,
        AuditAction.TUNNEL_START,
        actor=admin,
        target=out["name"],
        server_id=out.get("server_id"),
        request=request,
        detail={"provider": out["provider"]},
    )
    await db.commit()
    return out


@router.post("/tunnels/{tunnel_id}/stop", response_model=TunnelEndpointOut)
async def stop_tunnel_endpoint(
    tunnel_id: str,
    request: Request,
    db: DbSession,
    admin: AdminUser,
    _reauth: ReauthDep,
):
    """
    EN: Stop an active external tunnel subprocess cleanly.
    JA: 再認証のもと稼働中の外部トンネルサブプロセスを安全に停止する。
    """
    out = await tunnel_manager.stop_tunnel(tunnel_id, db=db)
    if out is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="i18n:api.network.tunnel_not_found")

    audit_service.record(
        db,
        AuditAction.TUNNEL_STOP,
        actor=admin,
        target=out["name"],
        server_id=out.get("server_id"),
        request=request,
    )
    await db.commit()
    return out


async def _load_server_network_status(db: AsyncSession, server: MinecraftServer) -> ServerNetworkStatusOut:
    map_res = await db.execute(
        select(ServerPortMapping)
        .where(ServerPortMapping.server_id == str(server.id))
        .order_by(ServerPortMapping.internal_port.asc())
    )
    mappings = [
        ServerPortMappingOut(
            id=str(m.id),
            protocol=m.protocol,
            internal_port=int(m.internal_port),
            external_port=int(m.external_port),
            mechanism=m.mechanism,
            gateway_ip=m.gateway_ip or "",
            external_ip=m.external_ip or "",
            status=m.status,
            lease_seconds=int(m.lease_seconds),
            expires_at=m.expires_at,
            last_error=m.last_error or "",
            updated_at=m.updated_at,
        )
        for m in map_res.scalars().all()
    ]

    tun_res = await db.execute(
        select(TunnelEndpoint).where(TunnelEndpoint.server_id == str(server.id)).order_by(TunnelEndpoint.name.asc())
    )
    tunnels = [
        ServerTunnelSummaryOut(
            id=str(t.id),
            name=t.name,
            provider=t.provider,
            protocol=t.protocol,
            status=t.status or "stopped",
            public_address=t.public_address or "",
        )
        for t in tun_res.scalars().all()
    ]

    return ServerNetworkStatusOut(
        server_id=str(server.id),
        upnp_enabled=bool(getattr(server, "upnp_enabled", False)),
        mappings=mappings,
        tunnels=tunnels,
    )


@server_network_router.get("/{server_id}/network/status", response_model=ServerNetworkStatusOut)
async def get_server_network_status(
    server_id: str,
    db: DbSession,
    _user: Annotated[User, Depends(require_server_permission("server.settings.read"))],
):
    """
    EN: Return router port mappings and linked tunnel summaries for one server instance.
    JA: サーバーインスタンス単位のルーターポート開放状況および紐付きトンネル要約を返す。
    """
    res = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = res.scalar_one_or_none()
    if server is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="i18n:api.servers.not_found")
    return await _load_server_network_status(db, server)


@server_network_router.post("/{server_id}/network/sync", response_model=ServerNetworkStatusOut)
async def sync_server_network_ports(
    server_id: str,
    request: Request,
    db: DbSession,
    user: Annotated[User, Depends(require_server_permission("server.settings.write"))],
):
    """
    EN: Synchronize (map or release) router UPnP / NAT-PMP ports immediately according to server settings.
    JA: サーバーの upnp_enabled 設定に応じてルーターのポート開放または解放を即時実行・同期する。
    """
    res = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = res.scalar_one_or_none()
    if server is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="i18n:api.servers.not_found")

    if bool(getattr(server, "upnp_enabled", False)):
        await port_mapping_manager.ensure_server_mappings(server_id, db=db)
    else:
        await port_mapping_manager.release_server_mappings(server_id, db=db)

    audit_service.record(
        db,
        AuditAction.NETWORK_UPNP_SYNC,
        actor=user,
        target=server.name,
        server_id=server_id,
        request=request,
        detail={"upnp_enabled": bool(getattr(server, "upnp_enabled", False))},
    )
    await db.commit()
    return await _load_server_network_status(db, server)
