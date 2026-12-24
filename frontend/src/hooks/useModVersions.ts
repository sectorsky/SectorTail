'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook fetching and selecting compatible versions for a specific mod or plugin project.
 * JA: 特定Mod・プラグインプロジェクトの互換バージョン一覧取得と選択を行うカスタムフック。
 */

import { useState, useCallback, useEffect } from 'react'
import { serverApi } from '@/lib/api'
import { isPluginCapableProxy } from '@/lib/serverTypes'

export function useModVersions(
  serverId: string,
  initialServerVersion?: string,
  serverType?: string,
) {
  const skipProxyLock = isPluginCapableProxy(serverType)
  const [serverVersion, setServerVersion] = useState(skipProxyLock ? '' : (initialServerVersion || ''))
  const [version, setVersion] = useState(skipProxyLock ? '' : (initialServerVersion || ''))
  const [availableVersions, setAvailableVersions] = useState<string[]>([])
  const [isServerVersionOnly, setIsServerVersionOnly] = useState(
    Boolean(!skipProxyLock && initialServerVersion),
  )

  // EN: The search can be opened before the server details arrive, so apply the version once it is known.
  // JA: サーバー情報が届く前に検索を開けるため、バージョンが分かった時点で絞り込みに反映する。
  useEffect(() => {
    if (skipProxyLock || !initialServerVersion) return
    setServerVersion(initialServerVersion)
    setVersion(initialServerVersion)
    setIsServerVersionOnly(true)
  }, [initialServerVersion, skipProxyLock])

  useEffect(() => {
    let active = true
    const initVersions = async () => {
      try {
        const [verRes, srvRes] = await Promise.all([
          serverApi.getMcVersions(),
          !initialServerVersion && serverId ? serverApi.get(serverId) : Promise.resolve(null),
        ])
        if (!active) return

        if (verRes?.data?.versions) {
          const releases = verRes.data.versions
            .filter((v: any) => typeof v === 'string' || v?.type === 'release')
            .map((v: any) => (typeof v === 'string' ? v : v.id))
          setAvailableVersions(releases)
        }
        const resolvedType = serverType || srvRes?.data?.server_type
        if (isPluginCapableProxy(resolvedType)) {
          setServerVersion('')
          setVersion('')
          setIsServerVersionOnly(false)
          return
        }
        if (srvRes?.data?.mc_version) {
          const srvVer = srvRes.data.mc_version
          setServerVersion(srvVer)
          setVersion(srvVer)
          setIsServerVersionOnly(true)
        }
      } catch {}
    }
    void initVersions()
    return () => {
      active = false
    }
  }, [serverId, initialServerVersion, serverType])

  const toggleServerVersionOnly = useCallback(() => {
    setIsServerVersionOnly((prev) => {
      const next = !prev
      setVersion(next && serverVersion ? serverVersion : '')
      return next
    })
  }, [serverVersion])

  const handleVersionChange = useCallback(
    (newVer: string) => {
      setVersion(newVer)
      setIsServerVersionOnly(Boolean(serverVersion && newVer === serverVersion))
    },
    [serverVersion],
  )

  return {
    version,
    setVersion,
    serverVersion,
    availableVersions,
    isServerVersionOnly,
    toggleServerVersionOnly,
    handleVersionChange,
  }
}
