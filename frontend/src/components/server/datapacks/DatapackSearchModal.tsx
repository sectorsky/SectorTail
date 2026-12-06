'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modrinth Data Pack search and version installation modal for server worlds.
 * JA: サーバーワールド向けに Modrinth Data Pack を検索して導入するモーダルコンポーネント。
 */

import React, { useCallback, useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { Search, Download, ExternalLink, X, ArrowLeft, Layers } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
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
  const [filterVersion, setFilterVersion] = useState(Boolean(serverVersion))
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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: 12 }}
        className="card-puffy flex max-h-[85vh] w-full max-w-3xl flex-col overflow-hidden"
      >
        <div className="flex items-center justify-between border-b border-pastel-blue/20 px-5 py-4 dark:border-dream-border">
          <div className="flex items-center gap-2.5">
            {selected && (
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="btn-puffy p-1.5 text-gray-700 dark:text-gray-800"
                aria-label={t('common.back')}
              >
                <ArrowLeft size={16} />
              </button>
            )}
            <Layers className="text-blue-600 dark:text-dream-neon-blue" size={20} />
            <h3 className="text-lg font-black text-gray-800 dark:text-white">
              {selected ? selected.title : t('datapacks.search_title')}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl p-1.5 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
            aria-label={t('common.close')}
          >
            <X size={20} />
          </button>
        </div>

        {!selected && (
          <div className="space-y-3 border-b border-pastel-blue/20 p-4 dark:border-dream-border">
            <form
              onSubmit={(e) => {
                e.preventDefault()
                void runSearch()
              }}
              className="flex flex-col gap-2 sm:flex-row"
            >
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={t('datapacks.search_placeholder')}
                className="flex-1 rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-sm font-bold text-gray-800 shadow-soft focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
              />
              <button
                type="submit"
                disabled={searching}
                className="btn-puffy flex items-center justify-center gap-1.5 px-4 py-2 text-sm font-black text-gray-800 disabled:opacity-50 dark:text-gray-900"
              >
                <Search size={16} />
                <span>{t('common.search')}</span>
              </button>
            </form>
            {serverVersion && (
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-bold text-gray-600 dark:text-gray-300">
                <input
                  type="checkbox"
                  checked={filterVersion}
                  onChange={(e) => setFilterVersion(e.target.checked)}
                  className="rounded border-pastel-blue/50"
                />
                <span>{t('datapacks.filter_mc_version', { version: serverVersion })}</span>
              </label>
            )}
          </div>
        )}

        <div className="flex-1 overflow-y-auto p-4">
          {searching || loadingDetail ? (
            <LoadingSpinner size="md" className="py-12" />
          ) : selected ? (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-bold text-gray-500 dark:text-gray-400">
                <span>{selected.author}</span>
                {/^https?:\/\//i.test(selected.website_url) && (
                  <a
                    href={selected.website_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-blue-600 hover:underline dark:text-dream-neon-blue"
                  >
                    <span>{t('mods.open_official_page')}</span>
                    <ExternalLink size={13} />
                  </a>
                )}
              </div>
              <p className="text-sm font-semibold text-gray-700 dark:text-gray-300">
                {selected.description}
              </p>
              <div className="space-y-2">
                {selected.versions.length === 0 ? (
                  <p className="py-6 text-center text-sm font-bold text-gray-500">
                    {t('common.empty')}
                  </p>
                ) : (
                  selected.versions.slice(0, 15).map((ver) => (
                    <div
                      key={ver.id}
                      className="flex flex-col justify-between gap-2 rounded-xl border border-pastel-blue/25 bg-pastel-blue/5 p-3 dark:border-dream-border dark:bg-dream-surface sm:flex-row sm:items-center"
                    >
                      <div className="min-w-0">
                        <div className="truncate font-bold text-gray-800 dark:text-white">
                          {ver.name || ver.version_number}
                        </div>
                        <div className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                          {ver.game_versions.slice(0, 5).join(', ')}
                        </div>
                      </div>
                      <button
                        type="button"
                        disabled={Boolean(installingId) || ver.files.length === 0}
                        onClick={() => void installVersion(ver)}
                        className="btn-puffy btn-puffy-green flex items-center justify-center gap-1.5 px-3 py-1.5 text-xs font-black text-gray-800 disabled:opacity-50 dark:text-gray-900"
                      >
                        {installingId === ver.id ? (
                          <LoadingSpinner size="sm" />
                        ) : (
                          <Download size={14} />
                        )}
                        <span>{t('datapacks.install_btn')}</span>
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>
          ) : hits.length === 0 ? (
            <div className="py-12 text-center text-sm font-bold text-gray-500">
              {t('common.empty')}
            </div>
          ) : (
            <div className="space-y-2.5">
              {hits.map((hit) => (
                <button
                  key={hit.id}
                  type="button"
                  onClick={() => void openDetails(hit.id)}
                  className="flex w-full items-start gap-3 rounded-xl border border-pastel-blue/25 bg-white/70 p-3 text-left transition hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface/70 dark:hover:bg-dream-surface"
                >
                  {hit.icon_url ? (
                    <img
                      src={hit.icon_url}
                      alt={hit.title}
                      className="h-11 w-11 flex-shrink-0 rounded-xl object-cover"
                    />
                  ) : (
                    <div className="flex h-11 w-11 flex-shrink-0 items-center justify-center rounded-xl bg-pastel-blue/25 text-blue-600 dark:bg-dream-bg dark:text-dream-neon-blue">
                      <Layers size={20} />
                    </div>
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="truncate font-black text-gray-800 dark:text-white">
                        {hit.title}
                      </span>
                      <span className="text-xs font-bold text-gray-400">{hit.author}</span>
                    </div>
                    <p className="line-clamp-2 text-xs font-semibold text-gray-600 dark:text-gray-300">
                      {hit.description}
                    </p>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </motion.div>
    </div>
  )
}
