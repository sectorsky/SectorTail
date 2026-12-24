'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Finds datapacks on Modrinth and installs the chosen version into the server's world.
 * JA: Modrinth でデータパックを探し、選んだバージョンをサーバーのワールドへ導入するダイアログ。
 */

import { useCallback, useEffect, useState } from 'react'
import { ChevronLeft, Download, ExternalLink, Layers, Search } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import Dialog from '@/components/ui/Dialog'
import { INPUT_CLASS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import {
  datapacksApi,
  type DatapackDetailsResponse,
  type DatapackSearchHit,
  type DatapackVersionItem,
} from '@/lib/api/datapacks'
import { extractErrorMessage, translateI18nText } from '@/lib/utils'

interface DatapackSearchModalProps {
  serverId: string
  serverVersion?: string
  onClose: () => void
  onInstalled: (serverRunning: boolean) => void | Promise<void>
}

export default function DatapackSearchModal({
  serverId,
  serverVersion,
  onClose,
  onInstalled,
}: DatapackSearchModalProps) {
  const { t } = useI18n()
  const [query, setQuery] = useState('')
  const [versionChoice, setFilterVersion] = useState<boolean | null>(null)
  const filterVersion = versionChoice ?? Boolean(serverVersion)
  const [hits, setHits] = useState<DatapackSearchHit[]>([])
  const [searching, setSearching] = useState(false)
  const [selected, setSelected] = useState<DatapackDetailsResponse | null>(null)
  const [loadingDetail, setLoadingDetail] = useState(false)
  const [installingId, setInstallingId] = useState<string | null>(null)

  const runSearch = useCallback(async () => {
    setSearching(true)
    try {
      const res = await datapacksApi.search(serverId, {
        query,
        version: filterVersion && serverVersion ? serverVersion : '',
        sort: query.trim() ? 'relevance' : 'downloads',
        limit: 20,
      })
      setHits(res.data.hits || [])
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSearching(false)
    }
  }, [filterVersion, query, serverId, serverVersion, t])

  useEffect(() => {
    void runSearch()
  }, [runSearch])

  const openDetails = async (projectId: string) => {
    setLoadingDetail(true)
    try {
      const res = await datapacksApi.details(serverId, projectId)
      setSelected(res.data)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setLoadingDetail(false)
    }
  }

  const installVersion = async (ver: DatapackVersionItem) => {
    const file = ver.files.find((f) => f.primary) || ver.files[0]
    if (!file) {
      toast.error(t('datapacks.no_zip_file'))
      return
    }
    setInstallingId(ver.id)
    try {
      const res = await datapacksApi.install(serverId, {
        file_url: file.url,
        filename: file.filename,
        project_id: selected?.id,
      })
      toast.success(translateI18nText(res.data.message, t, t('datapacks.install_success')))
      onClose()
      await onInstalled(res.data.server_running)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setInstallingId(null)
    }
  }

  return (
    <Dialog
      open
      fill
      size="lg"
      onClose={onClose}
      closeOnBackdrop={false}
      title={selected ? selected.title : t('datapacks.search_title')}
      eyebrow={selected && (
        <button type="button" onClick={() => setSelected(null)} className="-ml-2 inline-flex min-h-10 items-center gap-1 rounded-xl px-2 text-sm font-bold text-blue-700 hover:bg-pastel-blue/20 dark:text-dream-neon-blue">
          <ChevronLeft size={18} aria-hidden="true" />
          {t('api.mods.back_to_list')}
        </button>
      )}
    >
      {!selected && (
        <div className="shrink-0 space-y-3 pb-4">
          <form role="search" className="flex gap-2" onSubmit={(event) => { event.preventDefault(); void runSearch() }}>
            <input
              type="text"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              aria-label={t('datapacks.search_placeholder')}
              placeholder={t('datapacks.search_placeholder')}
              className={`${INPUT_CLASS} min-w-0 flex-1`}
            />
            <button type="submit" disabled={searching} aria-label={t('common.search')} title={t('common.search')} className="btn-puffy inline-flex min-h-11 min-w-12 items-center justify-center px-3 disabled:opacity-50">
              <Search size={19} aria-hidden="true" />
            </button>
          </form>
          {serverVersion && (
            <Switch checked={filterVersion} onChange={setFilterVersion} label={<span className="text-sm">{t('datapacks.filter_mc_version', { version: serverVersion })}</span>} />
          )}
        </div>
      )}

      <div className="custom-scrollbar min-h-0 flex-1 overflow-y-auto overscroll-contain pr-1">
        {searching || loadingDetail ? (
          <LoadingSpinner size="md" className="py-12" />
        ) : selected ? (
          <div className="space-y-4">
            <p className="text-sm text-gray-700 dark:text-gray-200">{selected.description}</p>
            <div className="flex flex-wrap items-center gap-3">
              {selected.author && <span className="text-sm text-gray-600 dark:text-gray-300">{t('api.mods.by_author', { author: selected.author })}</span>}
              {/^https?:\/\//i.test(selected.website_url) && (
                <a href={selected.website_url} target="_blank" rel="noopener noreferrer" className="btn-plain inline-flex min-h-10 items-center gap-2 px-4 text-sm">
                  <ExternalLink size={16} aria-hidden="true" />
                  {t('mods.open_official_page')}
                </a>
              )}
            </div>
            {selected.versions.length === 0 ? (
              <p className="py-8 text-center text-sm text-gray-600 dark:text-gray-300">{t('api.mods.no_compatible_versions')}</p>
            ) : (
              <ul className="space-y-2">
                {selected.versions.slice(0, 15).map((ver) => (
                  <li key={ver.id} className="flex flex-wrap items-center gap-3 rounded-2xl border border-pastel-blue/40 px-4 py-3 dark:border-dream-border">
                    <div className="min-w-0 flex-1 basis-44">
                      <p className="break-words text-sm font-bold text-gray-800 dark:text-white">{ver.name || ver.version_number}</p>
                      <p className="text-xs text-gray-600 dark:text-gray-300">Minecraft {ver.game_versions.slice(0, 5).join(', ')}</p>
                    </div>
                    <button
                      type="button"
                      disabled={Boolean(installingId) || ver.files.length === 0}
                      onClick={() => void installVersion(ver)}
                      className="btn-puffy inline-flex min-h-10 items-center gap-1.5 px-4 text-sm disabled:opacity-50"
                    >
                      {installingId === ver.id ? <LoadingSpinner size="sm" hideText className="py-0" /> : <Download size={16} aria-hidden="true" />}
                      {t('datapacks.install_btn')}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ) : hits.length === 0 ? (
          <p className="py-12 text-center text-sm text-gray-600 dark:text-gray-300">{t('mods.catalogue_empty')}</p>
        ) : (
          <ul className="space-y-2">
            {hits.map((hit) => (
              <li key={hit.id}>
                <button type="button" onClick={() => void openDetails(hit.id)} className="flex w-full items-center gap-3 rounded-2xl border-2 border-pastel-blue/30 p-3 text-left transition-colors hover:bg-pastel-blue/10 dark:border-dream-border dark:hover:bg-dream-bg/50">
                  {hit.icon_url ? (
                    <img src={hit.icon_url} alt="" className="h-12 w-12 shrink-0 rounded-xl object-cover" />
                  ) : (
                    <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-pastel-blue/25 text-blue-600 dark:bg-dream-bg dark:text-dream-neon-blue">
                      <Layers size={21} aria-hidden="true" />
                    </span>
                  )}
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-base font-bold text-gray-800 dark:text-white">{hit.title}</span>
                    <span className="line-clamp-2 text-sm text-gray-600 dark:text-gray-300">{hit.description}</span>
                    {hit.author && <span className="block truncate text-xs text-gray-500 dark:text-gray-400">{t('api.mods.by_author', { author: hit.author })}</span>}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Dialog>
  )
}
