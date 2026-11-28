'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server mods and plugins management page (/servers/[id]/mods) for search, installation, updates, and config editing.
 * JA: MOD・プラグインの検索、インストール、更新、有効化切替、および設定編集を提供するサーバーMOD管理画面 (/servers/[id]/mods)。
 */

import React, { useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import { motion, AnimatePresence } from 'framer-motion'
import { Package, Upload, Plus, CheckSquare, Square, RefreshCw, DownloadCloud } from 'lucide-react'

import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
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
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { isPluginCapableProxy, isProxyServerType, isVanillaOrBedrockType } from '@/lib/serverTypes'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { useServerMods } from '@/hooks/useServerMods'
import { useInstalledModsFilter } from '@/hooks/useInstalledModsFilter'

/**
 * EN: Server mods management page component.
 * JA: サーバーMOD管理ページコンポーネント。
 */
export default function ServerModsPage() {
  const { id: serverId } = useParams() as { id: string }
  const router = useRouter()
  const { t } = useI18n()
  const { title: pageTitle } = useServerPageTitle(serverId, 'nav.mods')

  const { hasPermission, hasServerPermission } = useAuth()
  const canRead = hasPermission(PERM.MENU_MODS_READ) && hasServerPermission(PERM.FILE_READ, serverId)
  const canWrite = hasServerPermission(PERM.FILE_WRITE, serverId)
  const canDelete = hasServerPermission(PERM.FILE_DELETE, serverId)

  const [searchOpen, setSearchOpen] = useState(false)

  const {
    server, mods, updates, loading, checkingUpdates, uploading, uploadProgress, uploadFilename,
    uploadTargetDir, setUploadTargetDir, selectedMods, activeTasks, dismissTask, fileInputRef,
    needsRestart, restarting, configCandidatesData, setConfigCandidatesData, pendingConfirm, confirmBusy, closeConfirm, executePendingConfirm, checkUpdates,
    handleFileUpload, toggleSelection, bulkAction, bulkUpdate, performSingleUpdate, rollbackMod,
    openConfig, handleRestartServer,
  } = useServerMods(serverId, canRead, canWrite, canDelete)

  const {
    searchQuery, setSearchQuery, statusFilter, setStatusFilter, sortBy, setSortBy,
    filteredMods, allFilteredSelected, handleToggleAll,
  } = useInstalledModsFilter(mods, updates, selectedMods, toggleSelection)

  if (!canRead) {
    return (
      <AppLayout title={pageTitle} maxWidth="standard">
        <div className="mx-auto max-w-6xl space-y-6">
          <BackButton serverId={serverId} />
          <h2 className="text-2xl font-black text-gray-800 dark:text-white">{t('nav.mods')}</h2>
          <div className="card-puffy p-12 text-center text-gray-500 font-bold">{t('common.access_denied')}</div>
        </div>
      </AppLayout>
    )
  }

  const noticeMode =
    isProxyServerType(server?.server_type) && !isPluginCapableProxy(server?.server_type)
      ? 'proxy'
      : isVanillaOrBedrockType(server?.server_type)
        ? (server?.server_type?.toLowerCase() === 'bedrock' ? 'bedrock' : 'vanilla')
        : null

  if (noticeMode) {
    return (
      <AppLayout title={pageTitle} maxWidth="standard">
        <div className="mx-auto max-w-6xl space-y-6">
          <BackButton serverId={serverId} />
          <ProxyModsNotice serverId={serverId} mode={noticeMode} />
        </div>
      </AppLayout>
    )
  }

  return (
    <AppLayout title={pageTitle} maxWidth="standard">
      <div className="mx-auto max-w-6xl space-y-6">
        <BackButton serverId={serverId} />

        <div className="flex flex-col lg:flex-row lg:items-center justify-between">
          <div className="flex items-center gap-4">
            <h2 className="text-2xl font-black text-gray-800 dark:text-white flex items-center gap-2">
              <Package className="text-blue-600 dark:text-dream-neon-blue" />
              <span>{t('nav.mods')}</span>
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-2 mt-4 lg:mt-0">
            <input type="file" ref={fileInputRef} onChange={handleFileUpload} className="hidden" accept=".jar" multiple />
            <button
              type="button"
              onClick={checkUpdates}
              disabled={checkingUpdates}
              className="btn-puffy px-4 py-2 flex items-center gap-2 text-sm font-bold text-gray-800 dark:text-gray-900 disabled:opacity-50"
            >
              <RefreshCw size={16} className={checkingUpdates ? 'animate-spin' : ''} />
              <span>{t('common.check_update')}</span>
            </button>
            {canWrite && !uploading && server?.server_type?.toLowerCase() === 'youer' && (
              <select
                aria-label={t('api.mods.target_dir_label')}
                value={uploadTargetDir}
                onChange={(e) => setUploadTargetDir(e.target.value as 'auto' | 'mods' | 'plugins')}
                className="px-3 py-2 rounded-xl border border-pastel-blue/40 dark:border-dream-border bg-white/85 dark:bg-dream-surface text-xs font-bold text-gray-800 dark:text-white shadow-soft"
              >
                <option value="auto">{t('api.mods.target_dir_auto')}</option>
                <option value="mods">mods/</option>
                <option value="plugins">plugins/</option>
              </select>
            )}
            {canWrite && !uploading && (
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="btn-puffy px-4 py-2 flex items-center gap-2 text-sm font-black text-gray-800 dark:text-gray-900"
              >
                <Upload size={16} />
                <span>{t('common.upload')} (.jar)</span>
              </button>
            )}
            <button
              type="button"
              onClick={() => setSearchOpen(true)}
              className="btn-puffy px-4 py-2 flex items-center gap-2 text-sm font-black text-gray-800 dark:text-gray-900 shadow-btn"
            >
              <Plus size={16} />
              <span>{t('api.mods.search_and_add')}</span>
            </button>
          </div>
        </div>

        {/* EN: Server restart intelligence banner. / JA: サーバー再起動インテリジェンスバナー。 */}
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
          <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="card-puffy p-3 flex flex-col lg:flex-row lg:items-center justify-between bg-pastel-blue/10 dark:bg-dream-surface">
            <div className="font-bold text-gray-800 dark:text-gray-200">{t('api.mods.items_selected', { count: selectedMods.size })}</div>
            <div className="flex flex-wrap items-center gap-2 mt-2 lg:mt-0">
              <button type="button" onClick={bulkUpdate} className="btn-puffy px-3 py-1.5 text-xs font-bold text-gray-800 dark:text-gray-900 flex items-center gap-1.5">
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
                <button type="button" onClick={() => bulkAction('delete')} className="btn-puffy btn-puffy-danger px-3 py-1.5 text-xs font-bold text-white">
                  {t('api.mods.delete_btn')}
                </button>
              )}
            </div>
          </motion.div>
        )}

        {/* EN: Filter and sort toolbar. / JA: フィルター・ソートツールバー。 */}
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
          ) : mods.length === 0 ? (
            <div className="p-12 text-center text-gray-500 font-bold">{t('common.empty')}</div>
          ) : filteredMods.length === 0 ? (
            <div className="p-12 text-center text-gray-500 font-bold">{t('common.empty')}</div>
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

      {/* EN: Configuration file candidate selection modal. / JA: 設定ファイル複数候補選択モーダル。 */}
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
    </AppLayout>
  )
}
