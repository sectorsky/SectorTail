'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing version, build, and loader candidate fetching for server creation.
 * JA: サーバー新規作成時におけるバージョン、ビルド、およびローダー候補の取得と選択状態を管理するカスタムフック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { serverApi } from '@/lib/api'
import type { ServerType } from '@/types'
import { isProxyServerType } from '@/lib/serverTypes'
import { useVersionBuildPair } from '@/components/server/useVersionBuildPair'
import { useProxyServerVersions } from '@/components/server/useProxyServerVersions'

export type NeoForgeVersionItem = { version: string; stable: boolean }
export type NeoForgeMeta = {
  mc_versions: string[]
  by_mc_version: Record<string, NeoForgeVersionItem[]>
  latest_stable: string | null
}
export type BuildChannelItem = { build: number; channel: string; promoted?: boolean }

export function useCreateServerVersions(
  serverType: ServerType,
  mcVersion: string,
  setMcVersion: (nextVer: string) => void,
) {
  const [allMcVersions, setAllMcVersions] = useState<{ id: string; type: string }[]>([])
  const [mcVersions, setMcVersions] = useState<string[]>([])
  const [versionsLoading, setVersionsLoading] = useState(true)
  const [showSnapshot, setShowSnapshot] = useState(false)

  // Forge / NeoForge / Fabric
  const [forgeVersions, setForgeVersions] = useState<{ latest: string | null; recommended: string | null; versions: string[] }>({
    latest: null, recommended: null, versions: [],
  })
  const [forgeVersion, setForgeVersion] = useState('')
  const [forgeLoading, setForgeLoading] = useState(false)

  const [neoforgeMeta, setNeoforgeMeta] = useState<NeoForgeMeta>({ mc_versions: [], by_mc_version: {}, latest_stable: null })
  const [neoforgeMcVersion, setNeoforgeMcVersion] = useState('')
  const [neoforgeVersion, setNeoforgeVersion] = useState('')
  const [neoforgeLoading, setNeoforgeLoading] = useState(false)
  const [showNeoforgeUnstable, setShowNeoforgeUnstable] = useState(false)

  const [fabricLoaders, setFabricLoaders] = useState<{ version: string; stable: boolean }[]>([])
  const [fabricInstallers, setFabricInstallers] = useState<{ version: string; stable: boolean }[]>([])
  const [fabricLoaderVer, setFabricLoaderVer] = useState('')
  const [fabricInstallerVer, setFabricInstallerVer] = useState('')
  const [showFabricUnstable, setShowFabricUnstable] = useState(false)
  const [fabricLoading, setFabricLoading] = useState(false)

  // EN: Track active serverType in a ref so async Java version manifest responses never overwrite other cores.
  // JA: 非同期の Java バージョン一覧応答が他サーバー種別の選択値を上書きしないよう ref で現在種別を参照する。
  const serverTypeRef = useRef<ServerType>(serverType)
  useEffect(() => {
    serverTypeRef.current = serverType
  }, [serverType])

  // Bedrock release channel, latest resolved version, and manual URL state.
  const [bedrockChannel, setBedrockChannel] = useState<'stable' | 'preview'>('stable')
  const [bedrockLatestVersion, setBedrockLatestVersion] = useState('')
  const [bedrockLoading, setBedrockLoading] = useState(false)
  const [bedrockManualUrl, setBedrockManualUrl] = useState('')
  const [showBedrockManual, setShowBedrockManual] = useState(false)
  const [bedrockFetchFailed, setBedrockFetchFailed] = useState(false)

  // Paper / Purpur / Folia / Youer (共通フック利用)
  const paper = useVersionBuildPair<BuildChannelItem>({
    enabled: serverType === 'paper',
    selectedVersion: mcVersion,
    onSelectVersion: setMcVersion,
    fetchVersions: async () => {
      const res = await serverApi.getPaperVersions()
      return res.data?.stable_versions || res.data?.versions || []
    },
    fetchBuilds: async (ver) => {
      const res = await serverApi.getPaperBuilds(ver)
      const list: BuildChannelItem[] = res.data?.builds || []
      const def = res.data?.latest ? String(res.data.latest) : list[0] ? String(list[0].build) : ''
      return { builds: list, defaultBuild: def }
    },
  })

  const purpur = useVersionBuildPair<string>({
    enabled: serverType === 'purpur',
    selectedVersion: mcVersion,
    onSelectVersion: setMcVersion,
    fetchVersions: async () => (await serverApi.getPurpurVersions()).data?.versions || [],
    fetchBuilds: async (ver) => {
      const res = await serverApi.getPurpurBuilds(ver)
      const list: string[] = res.data?.builds || []
      return { builds: list, defaultBuild: res.data?.latest || list[0] || '' }
    },
  })

  const folia = useVersionBuildPair<BuildChannelItem>({
    enabled: serverType === 'folia',
    selectedVersion: mcVersion,
    onSelectVersion: setMcVersion,
    fetchVersions: async () => (await serverApi.getFoliaVersions()).data?.versions || [],
    fetchBuilds: async (ver) => {
      const res = await serverApi.getFoliaBuilds(ver)
      const list: BuildChannelItem[] = res.data?.builds || []
      const def = res.data?.latest ? String(res.data.latest) : list[0] ? String(list[0].build) : ''
      return { builds: list, defaultBuild: def }
    },
  })

  const youer = useVersionBuildPair<never>({
    enabled: serverType === 'youer',
    selectedVersion: mcVersion,
    onSelectVersion: setMcVersion,
    fetchVersions: async () => (await serverApi.getYouerVersions()).data?.versions || [],
  })

  // プロキシおよび補助サーバー（Velocity, BungeeCord, Geyser, BedrockConnect, MCXboxBroadcast, WaterdogPE, ViaProxy）
  const proxy = useProxyServerVersions(serverType, mcVersion, setMcVersion)

  useEffect(() => {
    serverApi
      .getMcVersions(true)
      .then((res) => {
        const list = res.data?.versions || []
        setAllMcVersions(list)
        const releases = list.filter((v: any) => v.type === 'release').map((v: any) => v.id)
        const safeReleases = releases.length > 0 ? releases : ['1.21.11', '1.21.4', '1.21.1', '1.20.4']
        setMcVersions(safeReleases)
        const curType = serverTypeRef.current
        if (curType === 'vanilla' || curType === 'forge' || curType === 'fabric') {
          setMcVersion(res.data?.latest_release || safeReleases[0] || '1.21.11')
        }
      })
      .catch(() => {
        const fallback = ['1.21.11', '1.21.4', '1.21.1', '1.20.4', '1.20.1', '1.19.4', '1.18.2']
        setAllMcVersions(fallback.map((id) => ({ id, type: 'release' })))
        setMcVersions(fallback)
        const curType = serverTypeRef.current
        if (curType === 'vanilla' || curType === 'forge' || curType === 'fabric') {
          setMcVersion(fallback[0])
        }
      })
      .finally(() => setVersionsLoading(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (serverType !== 'bedrock') return
    let cancelled = false
    setBedrockLoading(true)
    setBedrockFetchFailed(false)
    serverApi
      .getBedrockVersion(bedrockChannel)
      .then((res) => {
        if (cancelled) return
        const resolvedVer = String(res.data?.version || '').trim()
        setBedrockLatestVersion(resolvedVer)
        if (!resolvedVer) {
          setBedrockFetchFailed(true)
        }
      })
      .catch(() => {
        if (cancelled) return
        setBedrockLatestVersion('')
        setBedrockFetchFailed(true)
      })
      .finally(() => {
        if (!cancelled) setBedrockLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [serverType, bedrockChannel])

  useEffect(() => {
    if (allMcVersions.length === 0) return
    const allowSnap = showSnapshot && (serverType === 'vanilla' || serverType === 'fabric')
    const filtered = allowSnap
      ? allMcVersions.map((v) => v.id)
      : allMcVersions.filter((v) => v.type === 'release').map((v) => v.id)
    setMcVersions(filtered)
    if (
      (serverType === 'vanilla' || serverType === 'forge' || serverType === 'fabric') &&
      filtered.length > 0 &&
      !filtered.includes(mcVersion)
    ) {
      setMcVersion(filtered[0])
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showSnapshot, allMcVersions, serverType])

  useEffect(() => {
    if (serverType !== 'forge' || !mcVersion) return
    setForgeLoading(true)
    serverApi
      .getForgeVersions(mcVersion)
      .then((res) => {
        setForgeVersions(res.data)
        setForgeVersion(res.data?.latest || res.data?.versions?.[0] || '')
      })
      .catch(() => setForgeVersions({ latest: null, recommended: null, versions: [] }))
      .finally(() => setForgeLoading(false))
  }, [serverType, mcVersion])

  useEffect(() => {
    if (serverType !== 'neoforge' || neoforgeMeta.mc_versions.length > 0) return
    setNeoforgeLoading(true)
    serverApi
      .getNeoForgeVersions()
      .then((res) => {
        const data = res.data as NeoForgeMeta
        setNeoforgeMeta(data)
        const initMc =
          data.mc_versions.find((mc) =>
            (data.by_mc_version[mc] || []).some((v) => v.version === data.latest_stable),
          ) ||
          data.mc_versions[0] ||
          ''
        setNeoforgeMcVersion(initMc)
        const list = data.by_mc_version[initMc] || []
        const firstStable = list.find((v) => v.stable) || list[0]
        setNeoforgeVersion(firstStable ? firstStable.version : '')
      })
      .catch(() => setNeoforgeMeta({ mc_versions: [], by_mc_version: {}, latest_stable: null }))
      .finally(() => setNeoforgeLoading(false))
  }, [serverType, neoforgeMeta.mc_versions.length])

  useEffect(() => {
    if (serverType !== 'neoforge') return
    const visible = (neoforgeMeta.by_mc_version[neoforgeMcVersion] || []).filter(
      (v) => showNeoforgeUnstable || v.stable,
    )
    if (visible.length === 0) setNeoforgeVersion('')
    else if (!visible.some((v) => v.version === neoforgeVersion)) setNeoforgeVersion(visible[0].version)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverType, neoforgeMcVersion, showNeoforgeUnstable, neoforgeMeta])

  useEffect(() => {
    if (serverType !== 'fabric' || !mcVersion) return
    setFabricLoading(true)
    setFabricLoaders([])
    setFabricInstallers([])
    serverApi
      .getFabricVersions(mcVersion)
      .then((res) => {
        const loaders = res.data?.loaders || []
        const installers = res.data?.installers || []
        setFabricLoaders(loaders)
        setFabricInstallers(installers)
        setFabricLoaderVer((loaders.find((l: any) => l.stable) || loaders[0])?.version || '')
        setFabricInstallerVer((installers.find((i: any) => i.stable) || installers[0])?.version || '')
      })
      .catch(() => {
        setFabricLoaders([])
        setFabricInstallers([])
      })
      .finally(() => setFabricLoading(false))
  }, [serverType, mcVersion])

  const getDefaultVersionForType = useCallback(
    (nextType: ServerType): string => {
      if (isProxyServerType(nextType)) {
        return proxy.getDefaultVersionForProxyType(nextType)
      }
      if (nextType === 'paper') return paper.versions[0] || ''
      if (nextType === 'purpur') return purpur.versions[0] || ''
      if (nextType === 'folia') return folia.versions[0] || ''
      if (nextType === 'youer') return youer.versions[0] || ''
      if (nextType === 'bedrock') return ''
      if (nextType === 'neoforge') return neoforgeMcVersion || mcVersions[0] || ''
      return mcVersions[0] || ''
    },
    [paper.versions, purpur.versions, folia.versions, youer.versions, proxy, neoforgeMcVersion, mcVersions],
  )

  const isAnyVersionLoading =
    versionsLoading ||
    (serverType === 'bedrock' && bedrockLoading) ||
    (serverType === 'forge' && forgeLoading) ||
    (serverType === 'neoforge' && neoforgeLoading) ||
    (serverType === 'fabric' && fabricLoading) ||
    (serverType === 'paper' && (paper.versionsLoading || paper.buildsLoading)) ||
    (serverType === 'purpur' && (purpur.versionsLoading || purpur.buildsLoading)) ||
    (serverType === 'folia' && (folia.versionsLoading || folia.buildsLoading)) ||
    (serverType === 'youer' && youer.versionsLoading) ||
    proxy.isProxyLoading

  return {
    mcVersions, versionsLoading, showSnapshot, setShowSnapshot,
    forgeVersions, forgeVersion, setForgeVersion, forgeLoading,
    neoforgeMeta, neoforgeMcVersion, setNeoforgeMcVersion, neoforgeVersion, setNeoforgeVersion, neoforgeLoading, showNeoforgeUnstable, setShowNeoforgeUnstable,
    fabricLoaders, fabricInstallers, fabricLoaderVer, setFabricLoaderVer, fabricInstallerVer, setFabricInstallerVer, showFabricUnstable, setShowFabricUnstable, fabricLoading,
    paper, purpur, folia, youer,
    velocity: proxy.velocity,
    bungeecord: proxy.bungeecord,
    proxy,
    bedrockChannel, setBedrockChannel, bedrockLatestVersion, bedrockLoading,
    bedrockManualUrl, setBedrockManualUrl, showBedrockManual, setShowBedrockManual, bedrockFetchFailed, setBedrockFetchFailed,
    getDefaultVersionForType, isAnyVersionLoading,
  }
}
