'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Hook managing version and build candidate fetching for proxy and auxiliary servers.
 * JA: プロキシおよびネットワーク補助サーバー向けバージョン・ビルド候補取得を管理するカスタムフック。
 */

import { useCallback } from 'react'
import { serverApi } from '@/lib/api'
import type { ServerType } from '@/types'
import { useVersionBuildPair } from '@/components/server/useVersionBuildPair'

export type ProxyBuildItem = { build: number; channel: string; promoted?: boolean }

export function useProxyServerVersions(
  serverType: ServerType,
  mcVersion: string,
  setMcVersion: (nextVer: string) => void,
) {
  const velocity = useVersionBuildPair<ProxyBuildItem>({
    enabled: serverType === 'velocity',
    selectedVersion: mcVersion,
    onSelectVersion: setMcVersion,
    fetchVersions: async () => (await serverApi.getVelocityVersions()).data?.versions || [],
    fetchBuilds: async (ver) => {
      const res = await serverApi.getVelocityBuilds(ver)
      const list: ProxyBuildItem[] = res.data?.builds || []
      const def = res.data?.latest ? String(res.data.latest) : list[0] ? String(list[0].build) : ''
      return { builds: list, defaultBuild: def }
    },
  })

  const bungeecord = useVersionBuildPair<never>({
    enabled: serverType === 'bungeecord',
    selectedVersion: mcVersion,
    onSelectVersion: setMcVersion,
    fetchVersions: async () => (await serverApi.getBungeeCordVersions()).data?.versions || ['latest'],
  })

  const geyser = useVersionBuildPair<string>({
    enabled: serverType === 'geyser_standalone',
    selectedVersion: mcVersion,
    onSelectVersion: setMcVersion,
    fetchVersions: async () => (await serverApi.getGeyserVersions()).data?.versions || [],
    fetchBuilds: async (ver) => {
      const res = await serverApi.getGeyserBuilds(ver)
      const list: string[] = res.data?.builds || []
      return { builds: list, defaultBuild: res.data?.latest || list[0] || '' }
    },
  })

  const bedrockConnect = useVersionBuildPair<never>({
    enabled: serverType === 'bedrock_connect',
    selectedVersion: mcVersion,
    onSelectVersion: setMcVersion,
    fetchVersions: async () => (await serverApi.getBedrockConnectVersions()).data?.versions || [],
  })

  const mcXboxBroadcast = useVersionBuildPair<never>({
    enabled: serverType === 'mc_xbox_broadcast',
    selectedVersion: mcVersion,
    onSelectVersion: setMcVersion,
    fetchVersions: async () => (await serverApi.getMcXboxBroadcastVersions()).data?.versions || [],
  })

  const waterdogpe = useVersionBuildPair<never>({
    enabled: serverType === 'waterdogpe',
    selectedVersion: mcVersion,
    onSelectVersion: setMcVersion,
    fetchVersions: async () => (await serverApi.getWaterdogpeVersions()).data?.versions || [],
  })

  const viaproxy = useVersionBuildPair<never>({
    enabled: serverType === 'viaproxy',
    selectedVersion: mcVersion,
    onSelectVersion: setMcVersion,
    fetchVersions: async () => (await serverApi.getViaproxyVersions()).data?.versions || [],
  })

  const getDefaultVersionForProxyType = useCallback(
    (nextType: ServerType): string => {
      if (nextType === 'velocity') return velocity.versions[0] || ''
      if (nextType === 'bungeecord') return bungeecord.versions[0] || 'latest'
      if (nextType === 'geyser_standalone') return geyser.versions[0] || ''
      if (nextType === 'bedrock_connect') return bedrockConnect.versions[0] || ''
      if (nextType === 'mc_xbox_broadcast') return mcXboxBroadcast.versions[0] || ''
      if (nextType === 'waterdogpe') return waterdogpe.versions[0] || ''
      if (nextType === 'viaproxy') return viaproxy.versions[0] || ''
      return ''
    },
    [velocity.versions, bungeecord.versions, geyser.versions, bedrockConnect.versions, mcXboxBroadcast.versions, waterdogpe.versions, viaproxy.versions],
  )

  const isProxyLoading =
    (serverType === 'velocity' && (velocity.versionsLoading || velocity.buildsLoading)) ||
    (serverType === 'bungeecord' && bungeecord.versionsLoading) ||
    (serverType === 'geyser_standalone' && (geyser.versionsLoading || geyser.buildsLoading)) ||
    (serverType === 'bedrock_connect' && bedrockConnect.versionsLoading) ||
    (serverType === 'mc_xbox_broadcast' && mcXboxBroadcast.versionsLoading) ||
    (serverType === 'waterdogpe' && waterdogpe.versionsLoading) ||
    (serverType === 'viaproxy' && viaproxy.versionsLoading)

  return {
    velocity,
    bungeecord,
    geyser,
    bedrockConnect,
    mcXboxBroadcast,
    waterdogpe,
    viaproxy,
    getDefaultVersionForProxyType,
    isProxyLoading,
  }
}
