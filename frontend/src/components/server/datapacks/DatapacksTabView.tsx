'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dedicated Datapacks management tab showing world folder status, Modrinth search, uploads, and live controls.
 * JA: ワールド別データパックの一覧・Modrinth検索・アップロード・稼働中ライブ反映を提供する専用タブUI。
 */

import React, { useState } from 'react'
import { AnimatePresence } from 'framer-motion'
import {
  Layers,
  Upload,
  Plus,
  RefreshCw,
  Power,
  PowerOff,
  Trash2,
  Terminal,
  Info,
  FolderOpen,
  FileArchive,
} from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import DatapackLiveApplyModal from '@/components/server/datapacks/DatapackLiveApplyModal'
import DatapackSearchModal from '@/components/server/datapacks/DatapackSearchModal'
import { useI18n } from '@/contexts/I18nContext'
import { useServerDatapacks } from '@/hooks/useServerDatapacks'
import { formatBytes } from '@/lib/utils'

interface DatapacksTabViewProps {
  serverId: string
  serverVersion?: string
  canWrite: boolean
  canDelete: boolean
  canConsoleWrite: boolean
}

export default function DatapacksTabView({
  serverId,
  serverVersion,
  canWrite,
  canDelete,
  canConsoleWrite,
}: DatapacksTabViewProps) {
  const { t } = useI18n()
  const [searchOpen, setSearchOpen] = useState(false)
  const {
    data,
    loading,
    uploading,
    busyName,
    applyingLive,
    pendingDelete,
    setPendingDelete,
    livePrompt,
    setLivePrompt,
    uploadInputRef,
    refresh,
    handleUploadChange,
    handleToggle,
    handleConfirmDelete,
    handleApplyLive,
    handleInstalled,
  } = useServerDatapacks(serverId, true, canConsoleWrite)

  if (loading) {
    return (
      <div className="card-puffy p-12">
        <LoadingSpinner size="md" />
      </div>
    )
  }

  if (data && !data.supported) {
    const reasonText = data.unsupported_reason?.startsWith('i18n:')
      ? t(data.unsupported_reason.slice(5))
      : data.unsupported_reason || t('datapacks.unsupported_desc')

    return (
      <div className="card-puffy flex flex-col items-center gap-3 p-10 text-center">
        <div className="rounded-2xl bg-pastel-blue/25 p-3 text-blue-600 dark:bg-dream-surface dark:text-dream-neon-blue">
          <Info size={28} />
        </div>
        <h3 className="text-lg font-black text-gray-800 dark:text-white">
          {t('datapacks.unsupported_title')}
        </h3>
        <p className="max-w-lg text-sm font-bold text-gray-600 dark:text-gray-300">
          {reasonText}
        </p>
      </div>
    )
  }

  const items = data?.items || []

  return (
    <div className="space-y-4">
      <div className="card-puffy flex flex-col gap-3 p-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-2 text-xs font-bold text-gray-600 dark:text-gray-300">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-pastel-blue/25 px-3 py-1 text-blue-700 dark:bg-dream-surface dark:text-dream-neon-blue">
            <Layers size={14} />
            <span>{t('datapacks.world_badge', { level: data?.level_name || 'world' })}</span>
          </span>
          <span className="font-mono text-gray-500 dark:text-gray-400">
            {data?.datapacks_dir || `${data?.level_name || 'world'}/datapacks`}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={uploadInputRef}
            type="file"
            accept=".zip"
            onChange={(e) => void handleUploadChange(e)}
            className="hidden"
          />
          {canWrite && (
            <button
              type="button"
              onClick={() => setSearchOpen(true)}
              className="btn-puffy inline-flex min-h-11 w-full items-center justify-center gap-2 px-5 py-2 text-sm sm:w-auto"
            >
              <Plus size={17} aria-hidden="true" />
              <span>{t('datapacks.search_modrinth')}</span>
            </button>
          )}
          {canWrite && (
            <button
              type="button"
              disabled={uploading}
              onClick={() => uploadInputRef.current?.click()}
              className="btn-plain inline-flex min-h-11 flex-1 items-center justify-center gap-2 whitespace-nowrap px-3 py-2 text-sm sm:flex-none sm:px-4"
            >
              <Upload size={16} aria-hidden="true" />
              <span>{t('datapacks.upload_zip')}</span>
            </button>
          )}
          {data?.server_running && canConsoleWrite && (
            <button
              type="button"
              onClick={() => setLivePrompt({ action: 'reload' })}
              className="btn-plain inline-flex min-h-11 flex-1 items-center justify-center gap-2 whitespace-nowrap px-3 py-2 text-sm sm:flex-none sm:px-4"
            >
              <Terminal size={16} aria-hidden="true" />
              <span>{t('datapacks.reload_live_btn')}</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => void refresh()}
            aria-label={t('common.refresh')}
            title={t('common.refresh')}
            className="btn-plain inline-flex min-h-11 min-w-11 items-center justify-center px-3"
          >
            <RefreshCw size={16} aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="card-puffy overflow-hidden">
        {items.length === 0 ? (
          <div className="p-12 text-center text-sm font-bold text-gray-500 dark:text-gray-400">
            {t('datapacks.empty')}
          </div>
        ) : (
          <div className="divide-y divide-pastel-blue/20 dark:divide-dream-border">
            {items.map((item) => {
              const isBusy = busyName === item.name
              return (
                <div
                  key={item.name}
                  className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex min-w-0 items-start gap-3">
                    <div
                      className={`flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl ${
                        item.enabled
                          ? 'bg-pastel-green/40 text-emerald-700 dark:bg-dream-neon-green/20 dark:text-dream-neon-green'
                          : 'bg-pastel-blue/20 text-gray-500 dark:bg-dream-surface dark:text-gray-400'
                      }`}
                    >
                      {item.kind === 'directory' ? <FolderOpen size={18} /> : <FileArchive size={18} />}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="truncate font-black text-gray-800 dark:text-white">
                          {item.base_name}
                        </span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-xs font-bold ${
                            item.enabled
                              ? 'bg-pastel-green/35 text-emerald-700 dark:bg-dream-neon-green/20 dark:text-dream-neon-green'
                              : 'bg-pastel-pink/35 text-rose-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink'
                          }`}
                        >
                          {item.enabled ? t('api.mods.status_enabled') : t('api.mods.status_disabled')}
                        </span>
                        {item.pack_format !== null && (
                          <span className="rounded-full bg-pastel-blue/20 px-2 py-0.5 text-xs font-bold text-blue-700 dark:bg-dream-surface dark:text-dream-neon-blue">
                            pack_format: {item.pack_format}
                          </span>
                        )}
                      </div>
                      <div className="mt-0.5 flex flex-wrap items-center gap-x-2 text-xs font-bold text-gray-500 dark:text-gray-400">
                        <span className="font-mono">{item.name}</span>
                        <span>{formatBytes(item.size_bytes)}</span>
                      </div>
                      {item.description && (
                        <p className="mt-1 truncate text-xs font-semibold text-gray-600 dark:text-gray-300">
                          {item.description}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-shrink-0 items-center justify-end gap-1.5">
                    {canWrite && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleToggle(item)}
                        className={`btn-puffy p-2 disabled:opacity-50 ${
                          item.enabled
                            ? 'text-emerald-700 dark:text-emerald-900'
                            : 'text-amber-700 dark:text-amber-900'
                        }`}
                        title={item.enabled ? t('api.mods.disable_btn') : t('api.mods.enable_btn')}
                      >
                        {item.enabled ? <PowerOff size={16} /> : <Power size={16} />}
                      </button>
                    )}
                    {canDelete && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => setPendingDelete(item)}
                        className="btn-puffy p-2 text-rose-700 disabled:opacity-50 dark:text-rose-900"
                        title={t('api.mods.delete_btn')}
                      >
                        <Trash2 size={16} />
                      </button>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      <AnimatePresence>
        {searchOpen && (
          <DatapackSearchModal
            serverId={serverId}
            serverVersion={serverVersion}
            onClose={() => setSearchOpen(false)}
            onInstalled={(running) => handleInstalled(running)}
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {livePrompt && (
          <DatapackLiveApplyModal
            prompt={livePrompt}
            loading={applyingLive}
            onApplyNow={() => void handleApplyLive(livePrompt)}
            onDefer={() => setLivePrompt(null)}
          />
        )}
      </AnimatePresence>

      <ConfirmActionModal
        open={Boolean(pendingDelete)}
        title={t('datapacks.delete_confirm_title')}
        description={t('datapacks.delete_confirm_desc', { name: pendingDelete?.name || '' })}
        confirmLabel={t('api.mods.delete_btn')}
        tone="danger"
        loading={Boolean(pendingDelete && busyName === pendingDelete.name)}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  )
}
