'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dedicated Datapacks management tab showing world folder status, Modrinth search, uploads, and live controls.
 * JA: ワールド別データパックの一覧・Modrinth検索・アップロード・稼働中ライブ反映を提供する専用タブUI。
 */

import { useState } from 'react'
import { FileArchive, FolderOpen, Layers, Plus, Power, PowerOff, RefreshCw, Terminal, Trash2, Upload } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import DatapackLiveApplyModal from '@/components/server/datapacks/DatapackLiveApplyModal'
import DatapackSearchModal from '@/components/server/datapacks/DatapackSearchModal'
import ActionMenu from '@/components/ui/ActionMenu'
import EmptyState from '@/components/ui/EmptyState'
import { useI18n } from '@/contexts/I18nContext'
import { useServerDatapacks } from '@/hooks/useServerDatapacks'
import { cn, formatBytes } from '@/lib/utils'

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

    return <EmptyState title={t('datapacks.unsupported_title')} description={reasonText} />
  }

  const items = data?.items || []

  const levelName = data?.level_name || 'world'
  const openSearch = () => setSearchOpen(true)

  return (
    <div className="space-y-4">
      <input ref={uploadInputRef} type="file" accept=".zip" onChange={(event) => void handleUploadChange(event)} className="hidden" />
      <div className="flex flex-wrap items-center gap-2.5">
        {canWrite && (
          <button type="button" onClick={openSearch} className="btn-puffy inline-flex min-h-11 w-full items-center justify-center gap-2 px-5 py-2 text-sm sm:w-auto">
            <Plus size={17} aria-hidden="true" />
            {t('datapacks.search_modrinth')}
          </button>
        )}
        {canWrite && (
          <button type="button" disabled={uploading} onClick={() => uploadInputRef.current?.click()} className="btn-plain inline-flex min-h-11 flex-1 items-center justify-center gap-2 whitespace-nowrap px-3 py-2 text-sm disabled:opacity-50 sm:flex-none sm:px-4">
            <Upload size={16} aria-hidden="true" />
            {t('datapacks.upload_zip')}
          </button>
        )}
        {data?.server_running && canConsoleWrite && (
          <button type="button" onClick={() => setLivePrompt({ action: 'reload' })} className="btn-plain inline-flex min-h-11 flex-1 items-center justify-center gap-2 whitespace-nowrap px-3 py-2 text-sm sm:flex-none sm:px-4">
            <Terminal size={16} aria-hidden="true" />
            {t('datapacks.reload_live_btn')}
          </button>
        )}
      </div>

      <div className="flex items-center gap-2.5 px-1 text-sm text-gray-600 dark:text-gray-300">
        <Layers size={16} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
        <p className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-2.5">
          <span className="font-bold">{t('datapacks.world_badge', { level: levelName })}</span>
          <span className="break-all font-mono text-xs">{data?.datapacks_dir || `${levelName}/datapacks`}</span>
        </p>
        <button type="button" onClick={() => void refresh()} aria-label={t('common.refresh')} title={t('common.refresh')} className="inline-flex min-h-10 min-w-10 shrink-0 items-center justify-center rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-border/50">
          <RefreshCw size={16} aria-hidden="true" />
        </button>
      </div>

      {items.length === 0 ? (
        <EmptyState
          title={t('datapacks.empty')}
          description={t('datapacks.empty_desc')}
          actions={canWrite && (
            <button type="button" onClick={openSearch} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-6 text-sm">
              <Plus size={17} aria-hidden="true" />
              {t('datapacks.search_modrinth')}
            </button>
          )}
        />
      ) : (
        <ul className="card-puffy divide-y divide-pastel-blue/20 overflow-hidden dark:divide-dream-border">
          {items.map((item) => {
            const Icon = item.kind === 'directory' ? FolderOpen : FileArchive
            const isBusy = busyName === item.name
            return (
              <li key={item.name} className="flex items-center gap-3 px-4 py-3.5">
                <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-pastel-blue/25 text-blue-600 dark:bg-dream-bg dark:text-dream-neon-blue">
                  <Icon size={20} aria-hidden="true" />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                    <h3 className="max-w-full truncate text-base font-bold text-gray-800 dark:text-white" title={item.name}>{item.base_name}</h3>
                    <span className={cn('rounded-full px-2.5 py-0.5 text-xs font-bold', item.enabled ? 'bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300' : 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-dream-neon-yellow')}>
                      {item.enabled ? t('api.mods.status_enabled') : t('api.mods.status_disabled')}
                    </span>
                  </div>
                  {item.description && <p className="mt-0.5 line-clamp-2 text-sm text-gray-600 dark:text-gray-300">{item.description}</p>}
                  <p className="truncate text-xs text-gray-500 dark:text-gray-400">
                    {[formatBytes(item.size_bytes), item.pack_format !== null && `pack_format: ${item.pack_format}`, item.name !== item.base_name && item.name].filter(Boolean).join(' ・ ')}
                  </p>
                </div>
                <ActionMenu
                  label={t('mods.item_actions', { name: item.base_name })}
                  items={[
                    {
                      key: 'toggle',
                      label: item.enabled ? t('api.mods.disable_btn') : t('api.mods.enable_btn'),
                      icon: item.enabled ? PowerOff : Power,
                      onSelect: () => void handleToggle(item),
                      disabled: isBusy,
                      hidden: !canWrite,
                    },
                    { key: 'delete', label: t('api.mods.delete_btn'), icon: Trash2, onSelect: () => setPendingDelete(item), danger: true, disabled: isBusy, hidden: !canDelete },
                  ]}
                />
              </li>
            )
          })}
        </ul>
      )}

      {searchOpen && (
        <DatapackSearchModal
          serverId={serverId}
          serverVersion={serverVersion}
          onClose={() => setSearchOpen(false)}
          onInstalled={(running) => handleInstalled(running)}
        />
      )}
      <DatapackLiveApplyModal
        prompt={livePrompt}
        loading={applyingLive}
        onApplyNow={() => { if (livePrompt) void handleApplyLive(livePrompt) }}
        onDefer={() => setLivePrompt(null)}
      />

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
