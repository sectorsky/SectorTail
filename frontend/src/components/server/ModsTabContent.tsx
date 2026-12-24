'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Installed mods and plugins management tab panel extracted from ServerModsPage.
 * JA: ServerModsPage から分離したインストール済み MOD・プラグイン管理タブコンポーネント。
 */

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { AnimatePresence } from 'framer-motion'
import { DownloadCloud, Plus, Power, PowerOff, RefreshCw, Trash2, Upload } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import ModSearchModal from '@/components/server/ModSearchModal'
import ModRestartBanner from '@/components/server/ModRestartBanner'
import ModConfigSelectModal from '@/components/server/ModConfigSelectModal'
import ModListItem from '@/components/server/ModListItem'
import InstalledModFilterBar from '@/components/server/InstalledModFilterBar'
import ProxyModsNotice from '@/components/server/ProxyModsNotice'
import ModTaskProgressList from '@/components/server/ModTaskProgressList'
import ActionMenu from '@/components/ui/ActionMenu'
import EmptyState from '@/components/ui/EmptyState'
import { useI18n } from '@/contexts/I18nContext'
import { isPluginCapableProxy, isProxyServerType, isVanillaOrBedrockType } from '@/lib/serverTypes'
import { useServerMods } from '@/hooks/useServerMods'
import { useInstalledModsFilter } from '@/hooks/useInstalledModsFilter'

interface ModsTabContentProps {
  serverId: string
  canRead: boolean
  canWrite: boolean
  canDelete: boolean
}

export default function ModsTabContent({
  serverId,
  canRead,
  canWrite,
  canDelete,
}: ModsTabContentProps) {
  const router = useRouter()
  const { t } = useI18n()
  const [searchOpen, setSearchOpen] = useState(false)

  const {
    server, mods, updates, loading, checkingUpdates, uploading, uploadProgress, uploadFilename,
    uploadTargetDir, setUploadTargetDir, selectedMods, activeTasks, dismissTask, fileInputRef,
    needsRestart, restarting, configCandidatesData, setConfigCandidatesData, pendingConfirm,
    confirmBusy, closeConfirm, executePendingConfirm, checkUpdates, handleFileUpload,
    toggleSelection, bulkAction, bulkUpdate, performSingleUpdate, rollbackMod,
    openConfig, handleRestartServer,
  } = useServerMods(serverId, canRead, canWrite, canDelete)

  const {
    searchQuery, setSearchQuery, statusFilter, setStatusFilter, sortBy, setSortBy,
    filteredMods, allFilteredSelected, handleToggleAll,
  } = useInstalledModsFilter(mods, updates, selectedMods, toggleSelection)

  const noticeMode =
    isProxyServerType(server?.server_type) && !isPluginCapableProxy(server?.server_type)
      ? 'proxy'
      : isVanillaOrBedrockType(server?.server_type)
        ? (server?.server_type?.toLowerCase() === 'bedrock' ? 'bedrock' : 'vanilla')
        : null

  if (noticeMode) {
    return <ProxyModsNotice serverId={serverId} mode={noticeMode} />
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2.5">
        <input type="file" ref={fileInputRef} onChange={handleFileUpload} className="hidden" accept=".jar" multiple />
        <button
          type="button"
          onClick={() => setSearchOpen(true)}
          className="btn-puffy inline-flex min-h-11 w-full items-center justify-center gap-2 px-5 py-2 text-sm sm:w-auto"
        >
          <Plus size={17} aria-hidden="true" />
          <span>{t('api.mods.search_and_add')}</span>
        </button>
        <button
          type="button"
          onClick={checkUpdates}
          disabled={checkingUpdates}
          className="btn-plain inline-flex min-h-11 flex-1 items-center justify-center gap-2 whitespace-nowrap px-3 py-2 text-sm sm:flex-none sm:px-4"
        >
          <RefreshCw size={16} aria-hidden="true" className={checkingUpdates ? 'animate-spin' : ''} />
          <span>{t('common.check_update')}</span>
        </button>
        {canWrite && !uploading && (
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="btn-plain inline-flex min-h-11 flex-1 items-center justify-center gap-2 whitespace-nowrap px-3 py-2 text-sm sm:flex-none sm:px-4"
          >
            <Upload size={16} aria-hidden="true" />
            <span>{t('common.upload')} (.jar)</span>
          </button>
        )}
        {canWrite && !uploading && server?.server_type?.toLowerCase() === 'youer' && (
          <select
            aria-label={t('api.mods.target_dir_label')}
            value={uploadTargetDir}
            onChange={(e) => setUploadTargetDir(e.target.value as 'auto' | 'mods' | 'plugins')}
            className="min-h-11 rounded-2xl border-2 border-pastel-blue/50 bg-white px-3 text-sm font-bold text-gray-800 dark:border-dream-border dark:bg-dream-surface dark:text-white"
          >
            <option value="auto">{t('api.mods.target_dir_auto')}</option>
            <option value="mods">mods/</option>
            <option value="plugins">plugins/</option>
          </select>
        )}
      </div>

      <AnimatePresence>
        {needsRestart && server?.status === 'running' && (
          <ModRestartBanner onRestart={handleRestartServer} restarting={restarting} />
        )}
      </AnimatePresence>

      <ModTaskProgressList
        uploadProgress={uploadProgress}
        uploadFilename={uploadFilename}
        activeTasks={activeTasks}
        onDismissTask={dismissTask}
      />

      {mods.length > 0 && (
        <InstalledModFilterBar
          searchQuery={searchQuery}
          setSearchQuery={setSearchQuery}
          statusFilter={statusFilter}
          setStatusFilter={setStatusFilter}
          sortBy={sortBy}
          setSortBy={setSortBy}
          totalCount={mods.length}
          filteredCount={filteredMods.length}
        />
      )}

      {loading && mods.length === 0 ? (
        <div className="card-puffy"><LoadingSpinner size="md" className="py-12" /></div>
      ) : mods.length === 0 ? (
        <EmptyState
          title={t('mods.empty_title')}
          description={t('mods.empty_desc')}
          actions={
            <button type="button" onClick={() => setSearchOpen(true)} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-6 text-sm">
              <Plus size={17} aria-hidden="true" />
              {t('api.mods.search_and_add')}
            </button>
          }
        />
      ) : (
        <div className="card-puffy overflow-hidden">
          <div className="flex min-h-14 flex-wrap items-center gap-x-3 gap-y-2 border-b border-pastel-blue/30 bg-pastel-blue/10 px-4 py-2 dark:border-dream-border dark:bg-dream-bg/50">
            <label className="flex min-h-10 cursor-pointer items-center gap-3 text-sm font-bold text-gray-700 dark:text-gray-200">
              <input type="checkbox" checked={allFilteredSelected} onChange={handleToggleAll} className="h-5 w-5 accent-blue-500" />
              {selectedMods.size > 0 ? t('api.mods.items_selected', { count: selectedMods.size }) : t('mods.select_all')}
            </label>
            {selectedMods.size > 0 && (
              <div className="ml-auto flex items-center gap-2">
                <button type="button" onClick={bulkUpdate} className="btn-plain inline-flex min-h-10 items-center gap-1.5 px-4 text-sm">
                  <DownloadCloud size={16} aria-hidden="true" />
                  {t('mods.update_selected')}
                </button>
                <ActionMenu
                  label={t('mods.selected_actions')}
                  items={[
                    { key: 'enable', label: t('api.mods.enable_btn'), icon: Power, onSelect: () => bulkAction('enable'), hidden: !canWrite },
                    { key: 'disable', label: t('api.mods.disable_btn'), icon: PowerOff, onSelect: () => bulkAction('disable'), hidden: !canWrite },
                    { key: 'delete', label: t('api.mods.delete_btn'), icon: Trash2, onSelect: () => bulkAction('delete'), danger: true, hidden: !canDelete },
                  ]}
                />
              </div>
            )}
          </div>
          {filteredMods.length === 0 && <p className="px-6 py-12 text-center text-sm text-gray-600 dark:text-gray-300">{t('mods.no_match')}</p>}
          <div className="divide-y divide-pastel-blue/20 dark:divide-dream-border">
            {filteredMods.map((mod) => (
              <ModListItem
                key={mod.filename}
                mod={mod}
                selected={selectedMods.has(mod.filename)}
                updateInfo={updates[mod.filename]}
                canWrite={canWrite}
                canDelete={canDelete}
                onToggleSelect={() => toggleSelection(mod.filename)}
                onUpdate={() => performSingleUpdate(mod.filename)}
                onRollback={() => rollbackMod(mod.filename)}
                onOpenConfig={() => openConfig(mod.filename)}
                onToggleEnable={() => bulkAction(mod.status === 'enabled' ? 'disable' : 'enable', [mod.filename])}
                onDelete={() => bulkAction('delete', [mod.filename])}
              />
            ))}
          </div>
        </div>
      )}

      {searchOpen && (
        <ModSearchModal
          serverId={serverId}
          serverVersion={server?.mc_version}
          serverType={server?.server_type}
          onClose={() => setSearchOpen(false)}
          onInstalled={() => setSearchOpen(false)}
        />
      )}

      <ModConfigSelectModal
        open={Boolean(configCandidatesData)}
        filename={configCandidatesData?.filename ?? ''}
        candidates={configCandidatesData?.candidates ?? []}
        onSelect={(path) => {
          setConfigCandidatesData(null)
          router.push(`/servers/${serverId}/edit?file=${encodeURIComponent(path)}`)
        }}
        onClose={() => setConfigCandidatesData(null)}
      />

      <ConfirmActionModal
        open={Boolean(pendingConfirm)}
        title={pendingConfirm?.title || ''}
        description={pendingConfirm?.description || ''}
        confirmLabel={pendingConfirm?.confirmLabel || t('common.confirm')}
        tone={pendingConfirm?.tone || 'warning'}
        loading={confirmBusy}
        onConfirm={() => void executePendingConfirm()}
        onCancel={closeConfirm}
      />
    </div>
  )
}
