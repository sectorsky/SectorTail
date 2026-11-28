'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook coordinating two-stage version and build fetching across Minecraft server platforms.
 * JA: バージョン一覧およびビルド一覧の2段階 API 取得を共通化するカスタムフック。
 */

import { useEffect, useState } from 'react'

export interface UseVersionBuildPairOptions<TBuild> {
  enabled: boolean
  selectedVersion: string
  onSelectVersion: (v: string) => void
  fetchVersions: () => Promise<string[]>
  fetchBuilds?: (version: string) => Promise<{ builds: TBuild[]; defaultBuild: string }>
}

export function useVersionBuildPair<TBuild = string>({
  enabled,
  selectedVersion,
  onSelectVersion,
  fetchVersions,
  fetchBuilds,
}: UseVersionBuildPairOptions<TBuild>) {
  const [versions, setVersions] = useState<string[]>([])
  const [versionsLoading, setVersionsLoading] = useState(false)
  const [builds, setBuilds] = useState<TBuild[]>([])
  const [selectedBuild, setSelectedBuild] = useState('')
  const [buildsLoading, setBuildsLoading] = useState(false)

  useEffect(() => {
    if (!enabled) {
      setBuilds([])
      setSelectedBuild('')
      return
    }
    if (versions.length > 0) {
      if (!selectedVersion || !versions.includes(selectedVersion)) {
        onSelectVersion(versions[0])
      }
      return
    }
    let cancelled = false
    setVersionsLoading(true)
    fetchVersions()
      .then((list) => {
        if (cancelled) return
        setVersions(list)
        if (list.length > 0 && (!selectedVersion || !list.includes(selectedVersion))) {
          onSelectVersion(list[0])
        }
      })
      .catch(() => {
        if (!cancelled) setVersions([])
      })
      .finally(() => {
        if (!cancelled) setVersionsLoading(false)
      })
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled])

  useEffect(() => {
    if (!enabled || !fetchBuilds || !selectedVersion) return
    // バージョン一覧がまだロード中、空、または選択中バージョンが含まれていない場合はビルド取得しない
    if (versionsLoading || versions.length === 0 || !versions.includes(selectedVersion)) {
      setBuilds([])
      setSelectedBuild('')
      return
    }
    let cancelled = false
    setBuildsLoading(true)
    setBuilds([])
    fetchBuilds(selectedVersion)
      .then(({ builds: list, defaultBuild }) => {
        if (cancelled) return
        setBuilds(list)
        setSelectedBuild(defaultBuild)
      })
      .catch(() => {
        if (!cancelled) {
          setBuilds([])
          setSelectedBuild('')
        }
      })
      .finally(() => {
        if (!cancelled) setBuildsLoading(false)
      })
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, selectedVersion, versions, versionsLoading])

  return {
    versions,
    versionsLoading,
    builds,
    selectedBuild,
    setSelectedBuild,
    buildsLoading,
  }
}
