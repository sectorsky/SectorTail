'use client';

/**
 * EN: Custom hook searching mods and plugins across Modrinth and CurseForge upstream APIs.
 * JA: ModrinthおよびCurseForge上流APIを通じてModやプラグインを検索するカスタムフック。
 */

import { useState, useCallback, useEffect } from 'react'
import Cookies from 'js-cookie'
import toast from 'react-hot-toast'
import { getApiBase } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage, extractFetchError } from '@/lib/utils'
import { dispatchModTaskStarted, readTaskIdFromResponse } from '@/lib/modTasks'
import { ModHitItem, ModDetailData, ModVersionItem, DependencyItem } from '@/types/mods'
import { useModVersions } from '@/hooks/useModVersions'

function buildAuthHeaders(extra?: Record<string, string>): Record<string, string> {
  const token = Cookies.get('token')
  return {
    ...(extra || {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  }
}

export function useModSearch(serverId: string, onInstalled: () => void, initialServerVersion?: string) {
  const { t } = useI18n()

  const [provider, setProvider] = useState<'modrinth' | 'curseforge'>('modrinth')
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
  const [envServer, setEnvServer] = useState('')

  const {
    version,
    setVersion,
    serverVersion,
    availableVersions,
    isServerVersionOnly,
    toggleServerVersionOnly,
    handleVersionChange,
  } = useModVersions(serverId, initialServerVersion)

  const [selectedModId, setSelectedModId] = useState<string | null>(null)
  const [modDetails, setModDetails] = useState<ModDetailData | null>(null)
  const [detailsLoading, setDetailsLoading] = useState(false)

  const [confirmVersion, setConfirmVersion] = useState<ModVersionItem | null>(null)
  const [installing, setInstalling] = useState(false)
  const [resolvedDeps, setResolvedDeps] = useState<DependencyItem[]>([])
  const [resolvingDeps, setResolvingDeps] = useState(false)
  const [depSelection, setDepSelection] = useState<Record<string, boolean>>({})

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(query), 300)
    return () => clearTimeout(timer)
  }, [query])

  const search = useCallback(
    async (isLoadMore = false) => {
      if (isLoadMore && (loading || loadingMore)) return
      const currentOffset = isLoadMore ? offset + 50 : 0
      if (!isLoadMore) {
        setLoading(true)
        setHits([])
        setOffset(0)
      } else {
        setLoadingMore(true)
      }

      try {
        const encodedServerId = encodeURIComponent(serverId)
        const url = new URL(`${getApiBase()}/api/servers/${encodedServerId}/mods/search`)
        if (debouncedQuery.trim()) url.searchParams.set('query', debouncedQuery.trim())
        url.searchParams.set('provider', provider)
        url.searchParams.set('offset', currentOffset.toString())
        if (projectType !== 'auto') url.searchParams.set('project_type', projectType)
        if (sort) url.searchParams.set('sort', sort)
        if (category) url.searchParams.set('category', category)
        if (envClient) url.searchParams.set('env_client', envClient)
        if (envServer) url.searchParams.set('env_server', envServer)
        if (version) url.searchParams.set('version', version)

        const res = await fetch(url.toString(), {
          headers: buildAuthHeaders(),
        })
        if (!res.ok) {
          throw await extractFetchError(res, t('mods.search_error'), t)
        }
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
    [debouncedQuery, provider, projectType, sort, category, envClient, envServer, version, offset, serverId, loading, loadingMore, t]
  )

  useEffect(() => {
    search(false)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedQuery, provider, projectType, sort, category, envClient, envServer, version])

  const fetchDetails = useCallback(
    async (id: string) => {
      setDetailsLoading(true)
      setSelectedModId(id)
      try {
        const res = await fetch(
          `${getApiBase()}/api/servers/${encodeURIComponent(serverId)}/mods/search/${encodeURIComponent(provider)}/${encodeURIComponent(id)}`,
          {
            headers: buildAuthHeaders(),
          }
        )
        if (!res.ok) {
          throw await extractFetchError(res, t('common.error'), t)
        }
        const data = await res.json()
        setModDetails(data)
      } catch (e: any) {
        toast.error(extractErrorMessage(e, t('common.error'), t))
        setSelectedModId(null)
      } finally {
        setDetailsLoading(false)
      }
    },
    [provider, serverId, t]
  )

  const handleInstallClick = useCallback(
    async (targetVersion: ModVersionItem) => {
      setConfirmVersion(targetVersion)
      setResolvedDeps([])
      setDepSelection({})

      if (projectType === 'modpack') return

      const hasDeps = targetVersion.dependencies && targetVersion.dependencies.length > 0
      if (hasDeps || provider === 'curseforge') {
        setResolvingDeps(true)
        try {
          const res = await fetch(
            `${getApiBase()}/api/servers/${encodeURIComponent(serverId)}/mods/resolve_dependencies`,
            {
              method: 'POST',
              headers: buildAuthHeaders({ 'Content-Type': 'application/json' }),
              body: JSON.stringify({
                provider,
                dependencies: targetVersion.dependencies || [],
                mod_id: selectedModId,
              }),
            }
          )
          if (!res.ok) {
            throw await extractFetchError(res, t('common.error'), t)
          }
          const data = await res.json()
          const resolved: DependencyItem[] = data.resolved || []
          setResolvedDeps(resolved)
          const sel: Record<string, boolean> = {}
          resolved.forEach((d) => {
            const key = d.project_id || d.filename
            sel[key] = !d.already_installed
          })
          setDepSelection(sel)
        } catch (e: any) {
          toast.error(extractErrorMessage(e, t('common.error'), t))
        } finally {
          setResolvingDeps(false)
        }
      }
    },
    [projectType, provider, serverId, selectedModId, t]
  )

  const toggleDep = useCallback((key: string) => {
    setDepSelection((prev) => ({ ...prev, [key]: !prev[key] }))
  }, [])

  const confirmInstall = useCallback(async () => {
    if (!confirmVersion || !confirmVersion.files || confirmVersion.files.length === 0) return
    const file = confirmVersion.files.find((f) => f.primary) || confirmVersion.files[0]
    if (!file.url) {
      toast.error(t('api.mods.external_download_required'))
      return
    }

    setInstalling(true)
    try {
      const encodedServerId = encodeURIComponent(serverId)
      if (projectType === 'modpack') {
        const res = await fetch(`${getApiBase()}/api/servers/${encodedServerId}/mods/install_modpack`, {
          method: 'POST',
          headers: buildAuthHeaders({ 'Content-Type': 'application/json' }),
          body: JSON.stringify({ file_url: file.url, filename: file.filename, provider }),
        })
        if (!res.ok) throw await extractFetchError(res, t('mods.install_error'), t)
        const taskId = await readTaskIdFromResponse(res)
        toast.success(t('api.mods.modpack_started'))
        dispatchModTaskStarted(serverId, taskId ? [taskId] : [])
        onInstalled()
        return
      }

      const reqs = [
        fetch(`${getApiBase()}/api/servers/${encodedServerId}/mods/install`, {
          method: 'POST',
          headers: buildAuthHeaders({ 'Content-Type': 'application/json' }),
          body: JSON.stringify({
            file_url: file.url,
            filename: file.filename,
            provider,
            project_type: modDetails?.project_type,
            loaders: confirmVersion.loaders,
          }),
        }),
      ]

      for (const dep of resolvedDeps) {
        if (depSelection[dep.project_id || dep.filename] && dep.file_url) {
          reqs.push(
            fetch(`${getApiBase()}/api/servers/${encodedServerId}/mods/install`, {
              method: 'POST',
              headers: buildAuthHeaders({ 'Content-Type': 'application/json' }),
              body: JSON.stringify({
                file_url: dep.file_url,
                filename: dep.filename,
                provider,
                project_type: modDetails?.project_type,
                loaders: confirmVersion.loaders,
              }),
            })
          )
        }
      }

      const responses = await Promise.all(reqs)
      const taskIds: string[] = []
      let firstErrorRes: Response | null = null
      for (const res of responses) {
        if (!res.ok) {
          if (!firstErrorRes) firstErrorRes = res
          continue
        }
        const taskId = await readTaskIdFromResponse(res)
        if (taskId) taskIds.push(taskId)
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

  const isClientOnly = Boolean(
    modDetails?.client_side === 'required' && modDetails?.server_side === 'unsupported'
  )

  return {
    provider,
    setProvider,
    projectType,
    setProjectType,
    query,
    setQuery,
    hits,
    loading,
    loadingMore,
    totalHits,
    sort,
    setSort,
    category,
    setCategory,
    envClient,
    setEnvClient,
    envServer,
    setEnvServer,
    version,
    setVersion,
    serverVersion,
    availableVersions,
    isServerVersionOnly,
    toggleServerVersionOnly,
    handleVersionChange,
    selectedModId,
    setSelectedModId,
    modDetails,
    detailsLoading,
    confirmVersion,
    setConfirmVersion,
    installing,
    resolvedDeps,
    resolvingDeps,
    depSelection,
    isClientOnly,
    search,
    fetchDetails,
    handleInstallClick,
    toggleDep,
    confirmInstall,
  }
}
