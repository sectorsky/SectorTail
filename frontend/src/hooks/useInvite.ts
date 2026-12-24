'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Works out which address each friend should use. The address in the browser only suits the same network, and is
 *     useless to others when this screen was opened as "localhost", so the machine's own address is looked up then.
 * JA: 友達が使う接続先を調べる。ブラウザに表示中のアドレスは同じネットワークでしか使えず、「localhost」で開いている
 *     場合はほかの人には役に立たないため、そのときは端末自身のアドレスを調べる。
 */
import { useCallback, useEffect, useState } from 'react'
import { useAuth } from '@/contexts/AuthContext'
import { serverApi } from '@/lib/api'
import { networkApi, type GatewayDiagnostics, type PublicAddress, type ServerNetworkStatus } from '@/lib/api/network'
import { logger } from '@/lib/logger'
import { PERM } from '@/lib/permissions'
import type { MinecraftServer } from '@/types'

const LOOPBACK = /^(localhost|127(\.\d+){3}|\[?::1\]?)$/i
/** EN: Private and carrier-shared addresses cannot be reached from outside. JA: 外から到達できない、家庭内や回線事業者内のアドレス。 */
const UNREACHABLE = /^(10\.|127\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.)/

export interface InviteAddress {
  key: string
  host: string
  port: number | null
  kind: 'router' | 'tunnel'
}

export function remoteAddresses(status: ServerNetworkStatus | null, serverPort: number): InviteAddress[] {
  if (!status) return []
  const routers = (status.mappings ?? [])
    .filter((mapping) => mapping.status === 'active' && mapping.internal_port === serverPort && mapping.external_ip && !UNREACHABLE.test(mapping.external_ip))
    .map<InviteAddress>((mapping) => ({ key: mapping.id, host: mapping.external_ip, port: mapping.external_port, kind: 'router' }))
  const tunnels = (status.tunnels ?? [])
    .filter((tunnel) => tunnel.status === 'running' && tunnel.public_address)
    .map<InviteAddress>((tunnel) => {
      const [, host, port] = /^(.*?)(?::(\d+))?$/.exec(tunnel.public_address.replace(/^\w+:\/\//, '')) ?? []
      return { key: tunnel.id, host: host || tunnel.public_address, port: port ? Number(port) : null, kind: 'tunnel' }
    })
  // EN: TCP and UDP are opened separately but lead to the same address. JA: TCP と UDP は別々に開放されるが、接続先は同じ。
  return [...tunnels, ...routers].filter((item, index, all) => all.findIndex((other) => other.host === item.host && other.port === item.port) === index)
}

export function useInvite(server: MinecraftServer) {
  const { user, hasServerPermission } = useAuth()
  const isAdmin = user?.role === 'admin'
  const canRead = hasServerPermission(PERM.SERVER_SETTINGS_READ, server.id)
  const canOpenPort = isAdmin && hasServerPermission(PERM.SERVER_SETTINGS_WRITE, server.id)
  const [hostname, setHostname] = useState('')
  const [status, setStatus] = useState<ServerNetworkStatus | null>(null)
  const [diagnostics, setDiagnostics] = useState<GatewayDiagnostics | null>(null)
  const [diagnosing, setDiagnosing] = useState(false)
  const [publicAddress, setPublicAddress] = useState<PublicAddress | null>(null)
  const [findingAddress, setFindingAddress] = useState(false)

  const loadStatus = useCallback(async () => {
    if (!canRead) return
    try {
      setStatus((await networkApi.getServerNetworkStatus(server.id)).data)
    } catch (err) {
      logger.warn('[invite] network status unavailable', err)
    }
  }, [canRead, server.id])

  const diagnose = useCallback(async () => {
    if (!isAdmin) return
    setDiagnosing(true)
    try {
      setDiagnostics((await networkApi.getDiagnostics()).data)
    } catch (err) {
      logger.warn('[invite] network diagnostics unavailable', err)
    } finally {
      setDiagnosing(false)
    }
  }, [isAdmin])

  /**
   * EN: Ask an outside service for the home's address. Callers run this only when a person opens the guide or asks.
   * JA: 自宅の IP アドレスを外部サービスに問い合わせる。利用者が案内を開いたときか、求めたときにだけ呼び出す。
   */
  const findAddress = useCallback(async (refresh = false) => {
    if (!isAdmin) return
    setFindingAddress(true)
    try {
      setPublicAddress((await networkApi.findPublicAddress(refresh)).data)
    } catch (err) {
      logger.warn('[invite] public address lookup failed', err)
      setPublicAddress({ status: 'failed', address: '', provider: '', checked_at: null })
    } finally {
      setFindingAddress(false)
    }
  }, [isAdmin])

  const openedLocally = LOOPBACK.test(hostname)
  useEffect(() => { setHostname(window.location.hostname) }, [])
  useEffect(() => { void loadStatus() }, [loadStatus])
  useEffect(() => { if (openedLocally) void diagnose() }, [diagnose, openedLocally])

  /**
   * EN: Ask the router to open the port, returning the reason when it did not work.
   * JA: ルーターにポートの開放を依頼し、うまくいかなかった場合はその理由を返す。
   */
  const openPort = useCallback(async (): Promise<string | null> => {
    await serverApi.update(server.id, { upnp_enabled: true })
    const { data } = await networkApi.syncServerNetworkPorts(server.id)
    setStatus(data)
    if (remoteAddresses(data, server.port).length > 0) return null
    return data.mappings.find((mapping) => mapping.last_error)?.last_error || ''
  }, [server.id, server.port])

  const lanIp = diagnostics && !diagnostics.is_container ? diagnostics.local_lan_ip : ''
  const unreachable = Boolean(diagnostics?.cgnat_suspected)
  const routerAddress = unreachable ? '' : diagnostics?.external_ip ?? ''
  return {
    isAdmin,
    canOpenPort,
    lanIp,
    routerAddress,
    publicAddress,
    findingAddress,
    findAddress,
    externalHost: unreachable ? '' : routerAddress || publicAddress?.address || '',
    unreachable,
    sameNetworkHost: openedLocally ? lanIp : hostname,
    openedLocally,
    remote: remoteAddresses(status, server.port),
    diagnostics,
    diagnosing,
    diagnose,
    openPort,
  }
}
