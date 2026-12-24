# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automatic UPnP / NAT-PMP / PCP port mapping lifecycle, lease renewal, and router diagnostics manager.
JA: 自動 UPnP / NAT-PMP / PCP ポート開放のライフサイクル・定期リース更新・環境診断マネージャー。
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import database
from core.config import is_container_environment, settings
from core.logging import get_logger
from core.platform_utils import is_termux, is_windows
from models import AppSetting, MinecraftServer, ServerPortMapping
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from services import upnp_service
from services.server_lifecycle_service import NON_LISTENING_TYPES

logger = get_logger(__name__)

_PANEL_SERVER_ID = "__panel__"
_KEY_PANEL_UPNP_ENABLED = "network_panel_upnp_enabled"
_KEY_UPNP_LEASE_SECONDS = "network_upnp_lease_seconds"
_KEY_PUBLIC_IP_LOOKUP = "network_public_ip_lookup_enabled"
_DEFAULT_LEASE_SECONDS = 3600
_MAPPING_OP_TIMEOUT = 5.0

_bg_tasks: set[asyncio.Task[Any]] = set()


def get_server_upnp_ports(server: Any) -> list[tuple[str, int]]:
    """
    EN: Return deduplicated game-only (protocol, port) pairs for automatic router exposure, excluding RCON.
    JA: RCON 管理ポートを除外し、自動ルーター開放対象となるゲームポートの (protocol, port) 一覧を返す。
    """
    stype = str(getattr(server, "server_type", "") or "").lower()
    if stype in NON_LISTENING_TYPES:
        return []

    pairs: list[tuple[str, int]] = []
    seen: set[tuple[str, int]] = set()

    def _add(proto: str, raw_port: Any) -> None:
        if raw_port is None:
            return
        try:
            port_val = int(raw_port)
        except (TypeError, ValueError):
            return
        if not (1 <= port_val <= 65535):
            return
        key = (proto.upper(), port_val)
        if key not in seen:
            seen.add(key)
            pairs.append(key)

    primary = getattr(server, "port", None)
    secondary = getattr(server, "port_secondary", None)
    rcon_port = getattr(server, "rcon_port", None)

    if stype == "bedrock":
        _add("UDP", primary)
        if secondary is not None:
            _add("UDP", secondary)
        elif primary is not None:
            try:
                v6_port = int(primary) + 1
                if 1 <= v6_port <= 65535:
                    _add("UDP", v6_port)
            except (TypeError, ValueError):
                pass
        return pairs

    _add("TCP", primary)
    # EN: Expose explicit secondary UDP ports (e.g., Geyser/query) while never exposing RCON management ports.
    # JA: RCON ポートは絶対に開放せず、明示的な副 UDP ポートのみを追加対象とする。
    if secondary is not None and secondary != rcon_port and secondary != primary:
        _add("UDP", secondary)
    return pairs


async def get_network_settings(db: Optional[AsyncSession] = None) -> dict[str, Any]:
    """
    EN: Load global panel UPnP exposure policy and lease renewal interval from AppSetting.
    JA: AppSetting からグローバルの Web パネル UPnP 公開設定およびリース秒数を読み込む。
    """
    async def _load(session: AsyncSession) -> dict[str, Any]:
        res = await session.execute(
            select(AppSetting).where(
                AppSetting.key.in_([_KEY_PANEL_UPNP_ENABLED, _KEY_UPNP_LEASE_SECONDS, _KEY_PUBLIC_IP_LOOKUP])
            )
        )
        rows = {row.key: row.value for row in res.scalars().all()}
        enabled = str(rows.get(_KEY_PANEL_UPNP_ENABLED, "false")).strip().lower() in {"1", "true", "yes", "on"}
        try:
            lease = int(rows.get(_KEY_UPNP_LEASE_SECONDS, str(_DEFAULT_LEASE_SECONDS)))
        except (TypeError, ValueError):
            lease = _DEFAULT_LEASE_SECONDS
        lease = max(300, min(lease, 86400))
        lookup = str(rows.get(_KEY_PUBLIC_IP_LOOKUP, "true")).strip().lower() in {"1", "true", "yes", "on"}
        return {"panel_upnp_enabled": enabled, "lease_seconds": lease, "public_ip_lookup_enabled": lookup}

    if db is not None:
        return await _load(db)
    async with database.AsyncSessionLocal() as session:
        return await _load(session)


async def save_network_settings(
    db: AsyncSession,
    *,
    panel_upnp_enabled: bool,
    lease_seconds: int,
    public_ip_lookup_enabled: Optional[bool] = None,
) -> dict[str, Any]:
    """
    EN: Persist the panel UPnP setting, the bounded lease duration, and whether global address lookups are allowed.
    JA: Web パネル用 UPnP の設定、リース秒数、グローバル IP アドレスの問い合わせを許可するかを保存する。
    """
    clamped_lease = max(300, min(int(lease_seconds), 86400))
    updates = {
        _KEY_PANEL_UPNP_ENABLED: "true" if panel_upnp_enabled else "false",
        _KEY_UPNP_LEASE_SECONDS: str(clamped_lease),
    }
    if public_ip_lookup_enabled is not None:
        updates[_KEY_PUBLIC_IP_LOOKUP] = "true" if public_ip_lookup_enabled else "false"
    for k, v in updates.items():
        res = await db.execute(select(AppSetting).where(AppSetting.key == k))
        row = res.scalar_one_or_none()
        if row is None:
            db.add(AppSetting(key=k, value=v))
        else:
            row.value = v
    await db.flush()
    return await get_network_settings(db)


async def _map_single_port(
    *,
    protocol: str,
    port: int,
    lease_seconds: int,
    gateway: Optional[upnp_service.UpnpGateway],
    natpmp_gateway_ip: Optional[str],
    local_ip: str,
    description: str,
) -> tuple[str, int, str, str, str, str]:
    """
    EN: Attempt UPnP IGD then NAT-PMP/PCP mapping; returns (mechanism, ext_port, gw_ip, ext_ip, status, error).
    JA: UPnP IGD と NAT-PMP/PCP を順に試行し、(方式, 外部ポート, GW IP, 外部 IP, 状態, エラー) を返す。
    """
    errors: list[str] = []

    if gateway is not None and local_ip:
        try:
            await upnp_service.upnp_add_port_mapping(
                gateway,
                internal_ip=local_ip,
                internal_port=port,
                external_port=port,
                protocol=protocol,
                lease_seconds=lease_seconds,
                description=description,
            )
            ext_ip = ""
            try:
                ext_ip = await upnp_service.upnp_get_external_ip(gateway)
            except Exception:  # noqa: BLE001
                pass
            return "upnp", port, gateway.gateway_ip, ext_ip, "active", ""
        except Exception as exc:  # noqa: BLE001
            errors.append(f"UPnP: {exc}")

    if natpmp_gateway_ip:
        try:
            _ip_in, ext_port, _lease = await upnp_service.natpmp_map_port(
                natpmp_gateway_ip,
                protocol=protocol,
                internal_port=port,
                external_port=port,
                lease_seconds=lease_seconds,
            )
            ext_ip = ""
            try:
                ext_ip = await upnp_service.natpmp_get_external_ip(natpmp_gateway_ip)
            except Exception:  # noqa: BLE001
                pass
            return "natpmp", ext_port, natpmp_gateway_ip, ext_ip, "active", ""
        except Exception as exc:  # noqa: BLE001
            errors.append(f"NAT-PMP: {exc}")

        if local_ip and upnp_service.is_rfc1918_gateway_ip(local_ip):
            try:
                _in, ext_port, _lease, ext_ip = await upnp_service.pcp_map_port(
                    natpmp_gateway_ip,
                    client_ip=local_ip,
                    protocol=protocol,
                    internal_port=port,
                    external_port=port,
                    lease_seconds=lease_seconds,
                )
                return "pcp", ext_port, natpmp_gateway_ip, ext_ip, "active", ""
            except Exception as exc:  # noqa: BLE001
                errors.append(f"PCP: {exc}")

    err_text = "; ".join(errors) if errors else "No UPnP IGD or NAT-PMP gateway detected on LAN"
    return "upnp", port, natpmp_gateway_ip or "", "", "failed", err_text[:500]


async def _upsert_mapping_row(
    db: AsyncSession,
    *,
    server_id: str,
    protocol: str,
    internal_port: int,
    external_port: int,
    mechanism: str,
    gateway_ip: str,
    external_ip: str,
    status: str,
    lease_seconds: int,
    last_error: str,
) -> ServerPortMapping:
    res = await db.execute(
        select(ServerPortMapping).where(
            ServerPortMapping.server_id == server_id,
            ServerPortMapping.protocol == protocol,
            ServerPortMapping.internal_port == internal_port,
        )
    )
    row = res.scalar_one_or_none()
    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(seconds=lease_seconds)) if status == "active" else None
    if row is None:
        row = ServerPortMapping(
            server_id=server_id,
            protocol=protocol,
            internal_port=internal_port,
            external_port=external_port,
            mechanism=mechanism,
            gateway_ip=gateway_ip,
            external_ip=external_ip,
            status=status,
            lease_seconds=lease_seconds,
            expires_at=expires_at,
            last_error=last_error,
        )
        db.add(row)
    else:
        row.external_port = external_port
        row.mechanism = mechanism
        row.gateway_ip = gateway_ip
        row.external_ip = external_ip
        row.status = status
        row.lease_seconds = lease_seconds
        row.expires_at = expires_at
        row.last_error = last_error
    return row


async def _release_single_mapping(row: ServerPortMapping, gateway: Optional[upnp_service.UpnpGateway]) -> None:
    if row.status != "active":
        row.status = "released"
        return
    try:
        if row.mechanism == "upnp":
            gw = gateway or await upnp_service.discover_upnp_gateway(timeout=1.2)
            if gw is not None:
                await upnp_service.upnp_delete_port_mapping(
                    gw,
                    external_port=row.external_port,
                    protocol=row.protocol,
                )
        elif row.mechanism == "natpmp" and row.gateway_ip:
            await upnp_service.natpmp_map_port(
                row.gateway_ip,
                protocol=row.protocol,
                internal_port=row.internal_port,
                external_port=0,
                lease_seconds=0,
            )
        elif row.mechanism == "pcp" and row.gateway_ip:
            local_ip = upnp_service.detect_local_lan_ip(row.gateway_ip)
            if local_ip:
                await upnp_service.pcp_map_port(
                    row.gateway_ip,
                    client_ip=local_ip,
                    protocol=row.protocol,
                    internal_port=row.internal_port,
                    external_port=row.external_port,
                    lease_seconds=0,
                )
    except Exception as exc:  # noqa: BLE001
        logger.debug("Router port release failed for %s %s/%s: %s", row.server_id, row.protocol, row.internal_port, exc)
    row.status = "released"
    row.expires_at = None
    row.last_error = ""


async def ensure_server_mappings(server_id: str, db: Optional[AsyncSession] = None) -> list[ServerPortMapping]:
    """
    EN: Discover LAN router and map all eligible game ports for an upnp_enabled server, updating DB status.
    JA: upnp_enabled が有効なサーバーのゲームポートをルーターに自動開放し、DB マッピング状態を記録する。
    """
    async def _run(session: AsyncSession) -> list[ServerPortMapping]:
        res = await session.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
        server = res.scalar_one_or_none()
        if server is None or not getattr(server, "upnp_enabled", False):
            return []

        ports = get_server_upnp_ports(server)
        if not ports:
            return []

        net_cfg = await get_network_settings(session)
        lease_seconds = int(net_cfg["lease_seconds"])

        gateway = await upnp_service.discover_upnp_gateway(timeout=1.5)
        gw_ip = gateway.gateway_ip if gateway else upnp_service.detect_default_gateway_ip()
        local_ip = upnp_service.detect_local_lan_ip(gw_ip)

        rows: list[ServerPortMapping] = []
        for proto, port in ports:
            mech, ext_port, used_gw, ext_ip, status_val, err = await _map_single_port(
                protocol=proto,
                port=port,
                lease_seconds=lease_seconds,
                gateway=gateway,
                natpmp_gateway_ip=gw_ip,
                local_ip=local_ip,
                description=f"SectorTail-{server.name[:24]}",
            )
            row = await _upsert_mapping_row(
                session,
                server_id=str(server.id),
                protocol=proto,
                internal_port=port,
                external_port=ext_port,
                mechanism=mech,
                gateway_ip=used_gw,
                external_ip=ext_ip,
                status=status_val,
                lease_seconds=lease_seconds,
                last_error=err,
            )
            rows.append(row)

        await session.commit()
        return rows

    try:
        if db is not None:
            return await _run(db)
        async with database.AsyncSessionLocal() as session:
            return await _run(session)
    except Exception as exc:  # noqa: BLE001
        logger.warning("ensure_server_mappings failed cleanly for %s: %s", server_id, exc)
        return []


async def release_server_mappings(server_id: str, db: Optional[AsyncSession] = None) -> None:
    """
    EN: Release all active router port mappings bound to a stopped or deleted server instance.
    JA: 停止または削除されたサーバーに紐づくすべての有効なルーターポート開放リースを解放する。
    """
    async def _run(session: AsyncSession) -> None:
        res = await session.execute(select(ServerPortMapping).where(ServerPortMapping.server_id == server_id))
        rows = list(res.scalars().all())
        if not rows:
            return
        gateway = None
        if any(r.status == "active" and r.mechanism == "upnp" for r in rows):
            gateway = await upnp_service.discover_upnp_gateway(timeout=1.2)
        for row in rows:
            await _release_single_mapping(row, gateway)
        await session.commit()

    try:
        if db is not None:
            await _run(db)
        else:
            async with database.AsyncSessionLocal() as session:
                await _run(session)
    except Exception as exc:  # noqa: BLE001
        logger.warning("release_server_mappings failed cleanly for %s: %s", server_id, exc)


async def sync_panel_upnp(db: Optional[AsyncSession] = None) -> None:
    """
    EN: Apply or release UPnP forwarding for the management panel HTTP/HTTPS port (opt-in only, off by default).
    JA: 管理パネル待受ポートに対する UPnP 開放状態をグローバル設定（既定無効）に同期する。
    """
    async def _run(session: AsyncSession) -> None:
        cfg = await get_network_settings(session)
        panel_port = int(getattr(settings, "BACKEND_PORT", 11443) or 11443)
        if not cfg["panel_upnp_enabled"]:
            gateway = await upnp_service.discover_upnp_gateway(timeout=1.0)
            if gateway is not None:
                try:
                    await upnp_service.upnp_delete_port_mapping(gateway, external_port=panel_port, protocol="TCP")
                except Exception:  # noqa: BLE001
                    pass
            return

        gateway = await upnp_service.discover_upnp_gateway(timeout=1.5)
        gw_ip = gateway.gateway_ip if gateway else upnp_service.detect_default_gateway_ip()
        local_ip = upnp_service.detect_local_lan_ip(gw_ip)
        await _map_single_port(
            protocol="TCP",
            port=panel_port,
            lease_seconds=int(cfg["lease_seconds"]),
            gateway=gateway,
            natpmp_gateway_ip=gw_ip,
            local_ip=local_ip,
            description="SectorTail-Panel",
        )

    try:
        if db is not None:
            await _run(db)
        else:
            async with database.AsyncSessionLocal() as session:
                await _run(session)
    except Exception as exc:  # noqa: BLE001
        logger.debug("sync_panel_upnp skipped: %s", exc)


def _track_bg_task(coro: Any, label: str) -> None:
    async def _guarded() -> None:
        try:
            await asyncio.wait_for(coro, timeout=_MAPPING_OP_TIMEOUT)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Background network task %s finished with warning: %s", label, exc)

    task = asyncio.create_task(_guarded())
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)


def schedule_server_mappings(server_id: str) -> None:
    """
    EN: Schedule non-blocking router port mapping asynchronously so server startup latency stays unaffected.
    JA: サーバー起動処理を遅延させないよう非同期バックグラウンドタスクでルーター開放をスケジュールする。
    """
    _track_bg_task(ensure_server_mappings(server_id), f"ensure:{server_id}")


def schedule_release_server_mappings(server_id: str) -> None:
    """
    EN: Schedule asynchronous router port mapping cleanup cleanly on server stop or force-kill.
    JA: サーバー停止・強制終了時にルーター開放リースの解放処理をバックグラウンドでスケジュールする。
    """
    _track_bg_task(release_server_mappings(server_id), f"release:{server_id}")


async def run_gateway_diagnostics() -> dict[str, Any]:
    """
    EN: Inspect LAN UPnP/NAT-PMP availability, external IP CGNAT risk, and Docker Bridge / Termux hints.
    JA: LAN 内 UPnP/NAT-PMP 対応状況、外部 IP の CGNAT 疑い、Docker Bridge / Termux 環境制約を診断する。
    """
    in_container = is_container_environment()
    termux_env = is_termux()
    windows_env = is_windows()

    gateway = await upnp_service.discover_upnp_gateway(timeout=1.4)
    gw_ip = gateway.gateway_ip if gateway else upnp_service.detect_default_gateway_ip()
    local_ip = upnp_service.detect_local_lan_ip(gw_ip)

    # EN: Detect typical Docker default bridge subnets (172.17-31.x.1) where LAN SSDP multicast cannot reach host router.
    # JA: LAN への SSDP マルチキャストが届かない Docker デフォルト Bridge 構成を推定検出する。
    docker_bridge = bool(
        in_container
        and not gateway
        and (
            local_ip.startswith("172.17.")
            or local_ip.startswith("172.18.")
            or (gw_ip and gw_ip.startswith("172."))
        )
    )

    ext_ip = ""
    if gateway is not None:
        try:
            ext_ip = await upnp_service.upnp_get_external_ip(gateway)
        except Exception:  # noqa: BLE001
            pass

    natpmp_available = False
    if gw_ip:
        try:
            natpmp_ext = await upnp_service.natpmp_get_external_ip(gw_ip, timeout=1.0)
            natpmp_available = True
            if not ext_ip:
                ext_ip = natpmp_ext
        except Exception:  # noqa: BLE001
            natpmp_available = False

    cgnat = upnp_service.is_cgnat_or_private_external_ip(ext_ip) if ext_ip else False
    guidance: list[str] = []
    if docker_bridge:
        guidance.append("network.diag.guidance_docker_bridge")
    if termux_env:
        guidance.append("network.diag.guidance_termux")
    if cgnat:
        guidance.append("network.diag.guidance_cgnat")
    if not gateway and not natpmp_available and not docker_bridge:
        guidance.append("network.diag.guidance_no_upnp")

    return {
        "is_container": in_container,
        "docker_bridge_suspected": docker_bridge,
        "is_termux": termux_env,
        "is_windows": windows_env,
        "local_lan_ip": local_ip,
        "gateway_ip": gw_ip,
        "gateway_name": gateway.friendly_name if gateway else "",
        "upnp_available": gateway is not None,
        "natpmp_available": natpmp_available,
        "external_ip": ext_ip,
        "cgnat_suspected": cgnat,
        "guidance_keys": guidance,
    }


async def delete_server_mappings_records(db: AsyncSession, server_id: str) -> None:
    """
    EN: Remove persisted port mapping rows when a server record is deleted.
    JA: サーバーレコード削除時に永続化されたポートマッピング行を削除する。
    """
    await db.execute(delete(ServerPortMapping).where(ServerPortMapping.server_id == server_id))


async def lease_renewal_loop(interval_seconds: int = 1800) -> None:
    """
    EN: Periodically renew UPnP / NAT-PMP leases for running servers with upnp_enabled=True.
    JA: upnp_enabled が有効な稼働中サーバーの UPnP / NAT-PMP リースを定期的に更新するループ。
    """
    while True:
        try:
            await asyncio.sleep(max(60, interval_seconds))
            async with database.AsyncSessionLocal() as session:
                res = await session.execute(
                    select(MinecraftServer.id).where(
                        MinecraftServer.upnp_enabled.is_(True),
                        MinecraftServer.status == "running",
                    )
                )
                server_ids = list(res.scalars().all())
            for sid in server_ids:
                await ensure_server_mappings(str(sid))
            await sync_panel_upnp()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.debug("lease_renewal_loop iteration warning: %s", exc)


async def shutdown_all_mappings() -> None:
    """
    EN: Release all active router port mappings and cancel pending background tasks during backend shutdown.
    JA: バックエンド終了時に有効なルーターポートマッピングを解放し待機中タスクを停止する。
    """
    for t in list(_bg_tasks):
        t.cancel()
    if _bg_tasks:
        await asyncio.gather(*_bg_tasks, return_exceptions=True)
    _bg_tasks.clear()
    try:
        async with database.AsyncSessionLocal() as session:
            res = await session.execute(
                select(ServerPortMapping.server_id).where(ServerPortMapping.status == "active").distinct()
            )
            sids = list(res.scalars().all())
        for sid in sids:
            await release_server_mappings(str(sid))
    except Exception as exc:  # noqa: BLE001
        logger.debug("shutdown_all_mappings warning: %s", exc)
