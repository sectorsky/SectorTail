'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Installed mods and plugins management tab panel extracted from ServerModsPage.
 * JA: ServerModsPage から分離したインストール済み MOD・プラグイン管理タブコンポーネント。
 */

import React, { useState } from 'react'
import { useRouter } from 'next/navigation'
import { motion, AnimatePresence } from 'framer-motion'
import { Upload, Plus, CheckSquare, Square, RefreshCw, DownloadCloud } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import ModSearchModal from '@/components/server/ModSearchModal'
import ModRestartBanner from '@/components/server/ModRestartBanner'
import ModConfigSelectModal from '@/components/server/ModConfigSelectModal'
import ModListItem from '@/components/server/ModListItem'
import InstalledModFilterBar from '@/components/server/InstalledModFilterBar'
import ProxyModsNotice from '@/components/server/ProxyModsNotice'
import ModTaskProgressList from '@/components/server/ModTaskProgressList'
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

      {selectedMods.size > 0 && (
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="card-puffy flex flex-col justify-between bg-pastel-blue/10 p-3 dark:bg-dream-surface lg:flex-row lg:items-center"
        >
          <div className="font-bold text-gray-800 dark:text-gray-200">
            {t('api.mods.items_selected', { count: selectedMods.size })}
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-2 lg:mt-0">
            <button type="button" onClick={bulkUpdate} className="btn-puffy flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-800 dark:text-gray-900">
              <DownloadCloud size={14} />
              <span>{t('api.mods.update_btn')}</span>
            </button>
            {canWrite && (
              <button type="button" onClick={() => bulkAction('enable')} className="btn-puffy btn-puffy-green px-3 py-1.5 text-xs font-bold text-gray-800 dark:text-gray-900">
                {t('api.mods.enable_btn')}
              </button>
            )}
            {canWrite && (
              <button type="button" onClick={() => bulkAction('disable')} className="btn-puffy btn-puffy-pink px-3 py-1.5 text-xs font-bold text-gray-800 dark:text-gray-900">
                {t('api.mods.disable_btn')}
              </button>
            )}
            {canDelete && (
              <button type="button" onClick={() => bulkAction('delete')} className="btn-puffy btn-puffy-danger px-3 py-1.5 text-xs font-bold">
                {t('api.mods.delete_btn')}
              </button>
            )}
          </div>
        </motion.div>
      )}

      {!loading && mods.length > 0 && (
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

      <div className="card-puffy overflow-hidden">
        {loading ? (
          <LoadingSpinner size="md" className="py-12" />
        ) : mods.length === 0 || filteredMods.length === 0 ? (
          <div className="p-12 text-center font-bold text-gray-500">{t('common.empty')}</div>
        ) : (
          <div>
            <div className="flex items-center gap-4 border-b border-pastel-blue/20 bg-pastel-blue/10 px-3 py-3 text-sm font-bold text-gray-500 dark:border-dream-border dark:bg-black/20 dark:text-gray-400 md:px-4">
              <button type="button" onClick={handleToggleAll} className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200">
                {allFilteredSelected ? <CheckSquare size={18} /> : <Square size={18} />}
              </button>
              <div className="flex-1">{t('api.mods.th_filename')}</div>
              <div className="hidden w-24 shrink-0 md:block">{t('api.mods.th_status')}</div>
              <div className="hidden w-44 shrink-0 text-right md:block">{t('api.mods.th_actions')}</div>
            </div>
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
      </div>

      <AnimatePresence>
        {searchOpen && (
          <ModSearchModal
            serverId={serverId}
            serverVersion={server?.mc_version}
            serverType={server?.server_type}
            onClose={() => setSearchOpen(false)}
            onInstalled={() => setSearchOpen(false)}
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {configCandidatesData && (
          <ModConfigSelectModal
            filename={configCandidatesData.filename}
            candidates={configCandidatesData.candidates}
            onSelect={(path) => {
              setConfigCandidatesData(null)
              router.push(`/servers/${serverId}/edit?file=${encodeURIComponent(path)}`)
            }}
            onClose={() => setConfigCandidatesData(null)}
          />
        )}
      </AnimatePresence>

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
