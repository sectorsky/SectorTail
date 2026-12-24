'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook searching mods and plugins across Modrinth and CurseForge upstream APIs.
 * JA: ModrinthおよびCurseForge上流APIを通じてModやプラグインを検索するカスタムフック。
 */

import { useState, useCallback, useEffect } from 'react'
import toast from 'react-hot-toast'
import { buildCsrfHeaders, getApiBase } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage, extractFetchError } from '@/lib/utils'
import { dispatchModTaskStarted, readTaskIdFromResponse } from '@/lib/modTasks'
import { ModProvider, ModHitItem, ModDetailData, ModVersionItem, DependencyItem } from '@/types/mods'
import { useModVersions } from '@/hooks/useModVersions'

export function useModSearch(
  serverId: string,
  onInstalled: () => void,
  initialServerVersion?: string,
  serverType?: string,
) {
  const { t } = useI18n()

  const [provider, setProviderState] = useState<ModProvider>('modrinth')
  const [projectType, setProjectType] = useState<'auto' | 'modpack'>('auto')
  const [query, setQuery] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [hits, setHits] = useState<ModHitItem[]>([])
  const [loading, setLoading] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [totalHits, setTotalHits] = useState(0)
  const [offset, setOffset] = useState(0)

  const [sort, setSort] = useState('relevance')
  const [category, setCategory] = useState('')
  const [envClient, setEnvClient] = useState('')
  const [envServer, setEnvServer] = useState('compatible')
  const [filterLoader, setFilterLoader] = useState(false)

  const versionsState = useModVersions(serverId, initialServerVersion, serverType)
  const { version } = versionsState

  const [selectedModId, setSelectedModId] = useState<string | null>(null)
  const [modDetails, setModDetails] = useState<ModDetailData | null>(null)
  const [detailsLoading, setDetailsLoading] = useState(false)
  const [confirmVersion, setConfirmVersion] = useState<ModVersionItem | null>(null)
  const [installing, setInstalling] = useState(false)
  const [resolvedDeps, setResolvedDeps] = useState<DependencyItem[]>([])
  const [resolvingDeps, setResolvingDeps] = useState(false)
  const [depSelection, setDepSelection] = useState<Record<string, boolean>>({})

  // EN: An open project belongs to one catalogue; keeping it after a switch would install it under the wrong provider.
  // JA: 開いている項目は検索元ごとのもの。検索元を変えたあとも残すと、別の検索元の項目として導入してしまう。
  const setProvider = useCallback((next: ModProvider) => {
    setProviderState(next)
    setSelectedModId(null)
    setModDetails(null)
    if (next === 'hangar' || next === 'spigotmc') setProjectType('auto')
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(query), 300)
    return () => clearTimeout(timer)
  }, [query])

  const search = useCallback(
    async (isLoadMore = false) => {
      if (isLoadMore && (loading || loadingMore)) return
      const currentOffset = isLoadMore ? offset + 50 : 0
      if (!isLoadMore) { setLoading(true); setHits([]); setOffset(0) } else { setLoadingMore(true) }
      try {
        const url = new URL(`${getApiBase()}/api/servers/${encodeURIComponent(serverId)}/mods/search`)
        if (debouncedQuery.trim()) url.searchParams.set('query', debouncedQuery.trim())
        url.searchParams.set('provider', provider)
        url.searchParams.set('offset', String(currentOffset))
        if (projectType !== 'auto') url.searchParams.set('project_type', projectType)
        if (sort) url.searchParams.set('sort', sort)
        if (category) url.searchParams.set('category', category)
        if (envClient) url.searchParams.set('env_client', envClient)
        if (envServer) url.searchParams.set('env_server', envServer)
        if (version) url.searchParams.set('version', version)
        if (provider === 'curseforge' && filterLoader) url.searchParams.set('filter_loader', 'true')

        const res = await fetch(url.toString(), { credentials: 'include' })
        if (!res.ok) throw await extractFetchError(res, t('mods.search_error'), t)
        const data = await res.json()
        setHits((prev) => (isLoadMore ? [...prev, ...(data.hits || [])] : data.hits || []))
        setTotalHits(data.total || 0)
        setOffset(currentOffset)
      } catch (e: any) {
        toast.error(extractErrorMessage(e, t('mods.search_error'), t))
      } finally {
        setLoading(false)
        setLoadingMore(false)
      }
    },
    [debouncedQuery, provider, projectType, sort, category, envClient, envServer, filterLoader, version, offset, serverId, loading, loadingMore, t],
  )

  useEffect(() => {
    void search(false)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedQuery, provider, projectType, sort, category, envClient, envServer, filterLoader, version])

  const fetchDetails = useCallback(
    async (id: string) => {
      setDetailsLoading(true)
      setSelectedModId(id)
      try {
        const res = await fetch(
          `${getApiBase()}/api/servers/${encodeURIComponent(serverId)}/mods/search/${encodeURIComponent(provider)}/${encodeURIComponent(id)}`,
          { credentials: 'include' },
        )
        if (!res.ok) throw await extractFetchError(res, t('common.error'), t)
        setModDetails(await res.json())
      } catch (e: any) {
        toast.error(extractErrorMessage(e, t('common.error'), t))
        setSelectedModId(null)
      } finally {
        setDetailsLoading(false)
      }
    },
    [provider, serverId, t],
  )

  const handleInstallClick = useCallback(
    async (targetVersion: ModVersionItem) => {
      setConfirmVersion(targetVersion)
      setResolvedDeps([])
      setDepSelection({})
      if (projectType === 'modpack') return
      const hasDeps = Boolean(targetVersion.dependencies?.length)
      if (!hasDeps && provider !== 'curseforge' && provider !== 'hangar') return
      setResolvingDeps(true)
      try {
        const res = await fetch(
          `${getApiBase()}/api/servers/${encodeURIComponent(serverId)}/mods/resolve_dependencies`,
          {
            method: 'POST',
            credentials: 'include',
            headers: buildCsrfHeaders('POST', { 'Content-Type': 'application/json' }),
            body: JSON.stringify({ provider, dependencies: targetVersion.dependencies || [], mod_id: selectedModId }),
          },
        )
        if (!res.ok) throw await extractFetchError(res, t('common.error'), t)
        const resolved: DependencyItem[] = (await res.json()).resolved || []
        setResolvedDeps(resolved)
        const sel: Record<string, boolean> = {}
        resolved.forEach((d) => { sel[d.project_id || d.filename] = !d.already_installed })
        setDepSelection(sel)
      } catch (e: any) {
        toast.error(extractErrorMessage(e, t('common.error'), t))
      } finally {
        setResolvingDeps(false)
      }
    },
    [projectType, provider, serverId, selectedModId, t],
  )

  const toggleDep = useCallback((key: string) => setDepSelection((prev) => ({ ...prev, [key]: !prev[key] })), [])

  const confirmInstall = useCallback(async () => {
    if (!confirmVersion?.files?.length) return
    const file = confirmVersion.files.find((f) => f.primary) || confirmVersion.files[0]
    if (!file.url) { toast.error(t('api.mods.external_download_required')); return }
    setInstalling(true)
    try {
      const encodedId = encodeURIComponent(serverId)
      if (projectType === 'modpack') {
        const res = await fetch(`${getApiBase()}/api/servers/${encodedId}/mods/install_modpack`, {
          method: 'POST',
          credentials: 'include',
          headers: buildCsrfHeaders('POST', { 'Content-Type': 'application/json' }),
          body: JSON.stringify({ file_url: file.url, filename: file.filename, provider }),
        })
        if (!res.ok) throw await extractFetchError(res, t('mods.install_error'), t)
        const taskId = await readTaskIdFromResponse(res)
        toast.success(t('api.mods.modpack_started'))
        dispatchModTaskStarted(serverId, taskId ? [taskId] : [])
        onInstalled()
        return
      }
      const postInstall = (file_url: string, filename: string) =>
        fetch(`${getApiBase()}/api/servers/${encodedId}/mods/install`, {
          method: 'POST',
          credentials: 'include',
          headers: buildCsrfHeaders('POST', { 'Content-Type': 'application/json' }),
          body: JSON.stringify({
            file_url,
            filename,
            provider,
            project_id: modDetails?.id,
            version_id: confirmVersion.id,
            version_number: confirmVersion.version_number || confirmVersion.name,
            project_type: modDetails?.project_type,
            loaders: confirmVersion.loaders,
          }),
        })
      const reqs = [postInstall(file.url, file.filename)]
      for (const dep of resolvedDeps) {
        if (depSelection[dep.project_id || dep.filename] && dep.file_url) reqs.push(postInstall(dep.file_url, dep.filename))
      }
      const responses = await Promise.all(reqs)
      const taskIds: string[] = []
      let firstErrorRes: Response | null = null
      for (const res of responses) {
        if (!res.ok) { if (!firstErrorRes) firstErrorRes = res; continue }
        const tid = await readTaskIdFromResponse(res)
        if (tid) taskIds.push(tid)
      }
      if (firstErrorRes) {
        if (taskIds.length > 0) dispatchModTaskStarted(serverId, taskIds)
        throw await extractFetchError(firstErrorRes, t('mods.install_error'), t)
      }
      toast.success(t('api.mods.download_started', { key: file.filename }))
      dispatchModTaskStarted(serverId, taskIds)
      onInstalled()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('mods.install_error'), t))
    } finally {
      setInstalling(false)
    }
  }, [confirmVersion, projectType, serverId, provider, modDetails, resolvedDeps, depSelection, t, onInstalled])

  const isClientOnly = Boolean(modDetails?.client_side === 'required' && modDetails?.server_side === 'unsupported')

  return {
    provider, setProvider, projectType, setProjectType, query, setQuery, hits, loading, loadingMore, totalHits,
    sort, setSort, category, setCategory, envClient, setEnvClient, envServer, setEnvServer,
    filterLoader, setFilterLoader,
    ...versionsState,
    selectedModId, setSelectedModId, modDetails, detailsLoading, confirmVersion, setConfirmVersion,
    installing, resolvedDeps, resolvingDeps, depSelection, isClientOnly,
    search, fetchDetails, handleInstallClick, toggleDep, confirmInstall,
  }
}
