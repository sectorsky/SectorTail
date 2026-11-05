'use client'

/**
 * EN: Server mods and plugins management page (/servers/[id]/mods) for search, installation, updates, and config editing.
 * JA: MOD・プラグインの検索、インストール、更新、有効化切替、および設定編集を提供するサーバーMOD管理画面 (/servers/[id]/mods)。
 */

import React, { useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Package,
  Upload,
  Plus,
  CheckSquare,
  Square,
  RefreshCw,
  DownloadCloud,
} from 'lucide-react'

import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import LoadingSpinner from '@/components/LoadingSpinner'
import ModSearchModal from '@/components/server/ModSearchModal'
import ModRestartBanner from '@/components/server/ModRestartBanner'
import ModConfigSelectModal from '@/components/server/ModConfigSelectModal'
import ModListItem from '@/components/server/ModListItem'
import InstalledModFilterBar from '@/components/server/InstalledModFilterBar'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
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

  const { hasServerPermission } = useAuth()
  const canRead = hasServerPermission(PERM.FILE_READ, serverId)
  const canWrite = hasServerPermission(PERM.FILE_WRITE, serverId)
  const canDelete = hasServerPermission(PERM.FILE_DELETE, serverId)

  const [searchOpen, setSearchOpen] = useState(false)

  const {
    server,
    mods,
    updates,
    loading,
    checkingUpdates,
    uploading,
    uploadProgress,
    uploadFilename,
    selectedMods,
    activeTasks,
    fileInputRef,
    needsRestart,
    restarting,
    configCandidatesData,
    setConfigCandidatesData,
    fetchMods,
    checkUpdates,
    handleFileUpload,
    toggleSelection,
    bulkAction,
    bulkUpdate,
    performSingleUpdate,
    rollbackMod,
    openConfig,
    handleRestartServer,
    notifyChange,
  } = useServerMods(serverId, canRead, canWrite, canDelete)

  const {
    searchQuery,
    setSearchQuery,
    statusFilter,
    setStatusFilter,
    sortBy,
    setSortBy,
    filteredMods,
    allFilteredSelected,
    handleToggleAll,
  } = useInstalledModsFilter(mods, updates, selectedMods, toggleSelection)

  if (!canRead) {
    return (
      <AppLayout title={pageTitle}>
        <div className="p-4 lg:p-8 space-y-6 max-w-5xl mx-auto">
          <BackButton serverId={serverId} />
          <h2 className="text-2xl font-black text-gray-800 dark:text-white">{t('nav.mods')}</h2>
          <div className="card-puffy p-12 text-center text-gray-500 font-bold">{t('common.access_denied')}</div>
        </div>
      </AppLayout>
    )
  }

  return (
    <AppLayout title={pageTitle}>
      <div className="p-4 lg:p-8 space-y-6 max-w-5xl mx-auto">
        <BackButton serverId={serverId} />

        <div className="flex flex-col lg:flex-row lg:items-center justify-between">
          <div className="flex items-center gap-4">
            <h2 className="text-2xl font-black text-gray-800 dark:text-white flex items-center gap-2">
              <Package className="text-pastel-blue dark:text-dream-accent" />
              <span>{t('nav.mods')}</span>
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-2 mt-4 lg:mt-0">
            <input type="file" ref={fileInputRef} onChange={handleFileUpload} className="hidden" accept=".jar" multiple />
            <button
              type="button"
              onClick={checkUpdates}
              disabled={checkingUpdates}
              className="btn-puffy px-4 py-2 flex items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-200"
            >
              <RefreshCw size={16} className={checkingUpdates ? 'animate-spin' : ''} />
              <span>{t('common.check_update')}</span>
            </button>
            {canWrite && !uploading && (
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="btn-puffy px-4 py-2 flex items-center gap-2 text-sm font-black text-gray-700 dark:text-gray-200"
              >
                <Upload size={16} />
                <span>{t('common.upload')} (.jar)</span>
              </button>
            )}
            <button
              type="button"
              onClick={() => setSearchOpen(true)}
              className="btn-puffy btn-puffy-pastel px-4 py-2 flex items-center gap-2 text-sm font-black text-pastel-blue dark:text-dream-accent shadow-btn"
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

        {(activeTasks.length > 0 || uploadProgress !== null) && (
          <div className="space-y-2">
            {uploadProgress !== null && (
              <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="card-puffy p-3 flex items-center gap-4">
                <div className="w-5 h-5 text-pastel-blue dark:text-dream-accent flex-shrink-0"><LoadingSpinner /></div>
                <div className="flex-1 min-w-0 flex flex-col gap-1.5">
                  <div className="flex items-center justify-between">
                    <div className="font-bold text-sm text-gray-800 dark:text-gray-200 truncate pr-2">
                      {t('api.mods.uploading')}: {uploadFilename}
                    </div>
                    <div className="text-xs font-black text-gray-500 flex-shrink-0">{uploadProgress}%</div>
                  </div>
                  <div className="w-full bg-pastel-blue/20 dark:bg-dream-surface rounded-full h-1.5 overflow-hidden">
                    <div className="bg-pastel-blue dark:bg-dream-accent h-1.5 rounded-full transition-all duration-300" style={{ width: `${uploadProgress}%` }}></div>
                  </div>
                </div>
              </motion.div>
            )}
            {activeTasks.map((task) => (
              <motion.div key={task.id} initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="card-puffy p-3 flex items-center gap-4">
                <div className="w-5 h-5 text-pastel-blue dark:text-dream-accent flex-shrink-0"><LoadingSpinner /></div>
                <div className="flex-1 min-w-0 flex flex-col gap-1.5">
                  <div className="flex items-center justify-between">
                    <div className="font-bold text-sm text-gray-800 dark:text-gray-200 truncate pr-2">{task.label}</div>
                    <div className="text-xs font-black text-gray-500 flex-shrink-0">{task.progress}%</div>
                  </div>
                  <div className="w-full bg-pastel-blue/20 dark:bg-dream-surface rounded-full h-1.5 overflow-hidden">
                    <div className="bg-pastel-blue dark:bg-dream-accent h-1.5 rounded-full transition-all duration-300" style={{ width: `${task.progress}%` }}></div>
                  </div>
                  {task.detail && <div className="text-[11px] text-gray-500 font-bold truncate">{task.detail}</div>}
                </div>
              </motion.div>
            ))}
          </div>
        )}

        {selectedMods.size > 0 && (
          <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="card-puffy p-3 flex flex-col lg:flex-row lg:items-center justify-between bg-pastel-blue/10 dark:bg-dream-surface">
            <div className="font-bold text-gray-800 dark:text-gray-200">{t('api.mods.items_selected', { count: selectedMods.size })}</div>
            <div className="flex flex-wrap items-center gap-2 mt-2 lg:mt-0">
              <button type="button" onClick={bulkUpdate} className="btn-puffy px-3 py-1.5 text-xs font-bold flex items-center gap-1.5">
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
            <div className="p-12"><LoadingSpinner /></div>
          ) : mods.length === 0 ? (
            <div className="p-12 text-center text-gray-500 font-bold">{t('common.empty')}</div>
          ) : filteredMods.length === 0 ? (
            <div className="p-12 text-center text-gray-500 font-bold">{t('common.empty')}</div>
          ) : (
            <div>
              <div className="p-3 bg-pastel-blue/10 dark:bg-black/20 border-b border-pastel-blue/20 dark:border-dream-border flex items-center gap-4 text-sm font-bold text-gray-500 dark:text-gray-400">
                <button type="button" onClick={handleToggleAll} className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200">
                  {allFilteredSelected ? <CheckSquare size={18} /> : <Square size={18} />}
                </button>
                <div className="flex-1">{t('api.mods.th_filename')}</div>
                <div className="w-32 hidden md:block">{t('api.mods.th_status')}</div>
                <div className="w-28 text-right hidden md:block">{t('api.mods.th_actions')}</div>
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
            onClose={() => setSearchOpen(false)}
            onInstalled={() => {
              setSearchOpen(false)
              fetchMods()
              notifyChange()
            }}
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
              router.push(`/servers/${serverId}/files?path=${encodeURIComponent(path)}`)
            }}
            onClose={() => setConfigCandidatesData(null)}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}
