'use client';

/**
 * EN: Custom hook fetching and selecting compatible versions for a specific mod or plugin project.
 * JA: 特定Mod・プラグインプロジェクトの互換バージョン一覧取得と選択を行うカスタムフック。
 */

import { useState, useCallback, useEffect } from 'react'
import { serverApi } from '@/lib/api'

export function useModVersions(serverId: string, initialServerVersion?: string) {
  const [serverVersion, setServerVersion] = useState(initialServerVersion || '')
  const [version, setVersion] = useState(initialServerVersion || '')
  const [availableVersions, setAvailableVersions] = useState<string[]>([])
  const [isServerVersionOnly, setIsServerVersionOnly] = useState(Boolean(initialServerVersion))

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
        if (srvRes?.data?.mc_version) {
          const srvVer = srvRes.data.mc_version
          setServerVersion(srvVer)
          setVersion(srvVer)
          setIsServerVersionOnly(true)
        }
      } catch {}
    }
    initVersions()
    return () => {
      active = false
    }
  }, [serverId, initialServerVersion])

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
    [serverVersion]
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
