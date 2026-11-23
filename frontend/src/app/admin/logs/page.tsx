'use client'

/**
 * EN: Administrator system logs console page supporting active logs, inline ZIP archive inspection, bulk export, and retention settings.
 * JA: カテゴリフィルタ、通常ログ/ZIP アーカイブのその場プレビュー、一括ダウンロード、および保持ポリシー設定を備えた管理者用システムログ画面。
 */

import { Archive, Download, Eye, FileText, RefreshCw, SlidersHorizontal } from 'lucide-react'

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import AdminLogPreviewPanel, { AdminLogSettingsModal } from '@/components/logs/AdminLogPreviewPanel'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { ADMIN_LOG_CATEGORIES, useAdminLogs } from '@/hooks/useAdminLogs'
import { cn, formatBytes } from '@/lib/utils'

export default function AdminLogsPage() {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const {
    category,
    setCategory,
    files,
    loadingList,
    selectedFile,
    archiveEntries,
    selectedArchiveEntry,
    lineLimit,
    tailData,
    filteredLines,
    loadingTail,
    downloadingZip,
    downloadingFile,
    settings,
    setSettings,
    showSettingsModal,
    setShowSettingsModal,
    autoRefreshMs,
    setAutoRefreshMs,
    searchQuery,
    setSearchQuery,
    levelFilter,
    setLevelFilter,
    loadFiles,
    loadTail,
    selectPreview,
    selectArchiveEntry,
    changeLineLimit,
    downloadFile,
    downloadArchiveEntry,
    downloadZip,
    openSettingsModal,
    copyVisibleLines,
  } = useAdminLogs(t)

  const localizeCategory = (rawCat: string): string => {
    const key = `admin_logs.cat_${rawCat}`
    const label = t(key)
    return label === key ? rawCat : label
  }

  return (
    <AppLayout title={t('admin_logs.title')} adminOnly>
      <div className="space-y-5">
        <div className="card-puffy flex flex-wrap items-center justify-between gap-4 p-5">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-pastel-blue/25 text-blue-500 dark:bg-pastel-blue/20 dark:text-dream-neon-blue">
              <FileText size={22} />
            </div>
            <div>
              <h1 className="text-xl font-black text-gray-800 dark:text-white">
                {t('admin_logs.title')}
              </h1>
              <p className="text-xs font-semibold text-gray-500 dark:text-gray-300">
                {t('admin_logs.subtitle')}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => void loadFiles(category)}
              disabled={loadingList}
              className="btn-puffy inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-bold text-gray-800 disabled:opacity-40"
            >
              <RefreshCw size={14} className={loadingList ? 'animate-spin' : ''} />
              <span>{t('admin_logs.refresh')}</span>
            </button>

            <button
              type="button"
              onClick={() => void openSettingsModal()}
              className="btn-puffy btn-puffy-pink inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-bold text-gray-800"
            >
              <SlidersHorizontal size={14} />
              <span>{t('admin_logs.settings_btn')}</span>
            </button>

            <button
              type="button"
              disabled={downloadingZip || files.length === 0}
              onClick={() => void downloadZip()}
              className="btn-puffy inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-bold text-gray-800 disabled:opacity-40"
            >
              <Archive size={14} />
              <span>{downloadingZip ? t('admin_logs.downloading') : t('admin_logs.download_zip')}</span>
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {ADMIN_LOG_CATEGORIES.map((cat) => {
            const active = category === cat
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={cn(
                  'rounded-2xl border-2 px-3.5 py-1.5 text-xs font-bold transition-all',
                  active
                    ? 'border-pastel-blue bg-pastel-blue/30 text-gray-800 shadow-sm dark:border-pastel-blue dark:bg-pastel-blue/25 dark:text-white'
                    : 'border-pastel-blue/25 bg-white/80 text-gray-600 hover:border-pastel-blue/60 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300',
                )}
              >
                {t(`admin_logs.cat_${cat}`)}
              </button>
            )
          })}
        </div>

        <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
          <section className="card-puffy overflow-hidden xl:col-span-5">
            <div className="max-h-[472px] overflow-auto">
              {loadingList ? (
                <div className="flex h-64 items-center justify-center">
                  <LoadingSpinner />
                </div>
              ) : files.length === 0 ? (
                <div className="flex h-64 items-center justify-center text-sm font-semibold text-gray-400 dark:text-gray-400">
                  {t('admin_logs.no_files')}
                </div>
              ) : (
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-pastel-blue/15 text-[11px] font-black uppercase text-gray-600 backdrop-blur dark:bg-dream-surface dark:text-gray-300">
                    <tr>
                      <th className="px-3 py-2.5">{t('admin_logs.col_file')}</th>
                      <th className="px-2 py-2.5">{t('admin_logs.col_size')}</th>
                      <th className="px-2 py-2.5">{t('admin_logs.col_modified')}</th>
                      <th className="px-3 py-2.5 text-right">{t('admin_logs.col_actions')}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-pastel-blue/15 dark:divide-dream-border">
                    {files.map((item) => {
                      const isZip = item.filename.toLowerCase().endsWith('.zip')
                      const isSelected = selectedFile?.filename === item.filename
                      return (
                        <tr
                          key={item.filename}
                          className={cn(
                            'transition-colors hover:bg-pastel-blue/10 dark:hover:bg-white/5',
                            isSelected && 'bg-pastel-pink/15 dark:bg-pastel-pink/10',
                          )}
                        >
                          <td className="px-3 py-2.5">
                            <div className="break-all font-mono font-bold text-gray-800 dark:text-white">
                              {item.filename}
                            </div>
                            <span
                              className={cn(
                                'mt-0.5 inline-flex items-center gap-1 rounded-lg px-1.5 py-0.5 text-[10px] font-bold',
                                isZip
                                  ? 'bg-pastel-pink/25 text-pink-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink'
                                  : 'bg-pastel-blue/20 text-gray-600 dark:bg-dream-bg dark:text-gray-300',
                              )}
                            >
                              {isZip && <Archive size={10} />}
                              <span>{localizeCategory(item.category)}</span>
                            </span>
                          </td>
                          <td className="whitespace-nowrap px-2 py-2.5 font-semibold text-gray-600 dark:text-gray-300">
                            {formatBytes(item.size_bytes)}
                          </td>
                          <td className="whitespace-nowrap px-2 py-2.5 text-[11px] text-gray-500 dark:text-gray-400">
                            {formatDateTZ(item.modified_at)}
                          </td>
                          <td className="whitespace-nowrap px-3 py-2.5 text-right">
                            <div className="inline-flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={() => selectPreview(item)}
                                title={t('admin_logs.preview_btn')}
                                className="rounded-xl border border-pastel-blue/40 bg-white px-2 py-1 text-[11px] font-bold text-gray-700 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
                              >
                                <Eye size={13} />
                              </button>
                              <button
                                type="button"
                                disabled={downloadingFile === item.filename}
                                onClick={() => void downloadFile(item.filename)}
                                title={t('admin_logs.download_btn')}
                                className="rounded-xl border border-pastel-pink/40 bg-white px-2 py-1 text-[11px] font-bold text-gray-700 hover:bg-pastel-pink/20 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
                              >
                                <Download size={13} />
                              </button>
                            </div>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              )}
            </div>
          </section>

          <div className="xl:col-span-7">
            <AdminLogPreviewPanel
              selectedFile={selectedFile}
              archiveEntries={archiveEntries}
              selectedArchiveEntry={selectedArchiveEntry}
              tailData={tailData}
              filteredLines={filteredLines}
              loading={loadingTail}
              lineLimit={lineLimit}
              autoRefreshMs={autoRefreshMs}
              searchQuery={searchQuery}
              levelFilter={levelFilter}
              downloadingFile={downloadingFile}
              onSelectArchiveEntry={selectArchiveEntry}
              onLineLimitChange={changeLineLimit}
              onAutoRefreshChange={setAutoRefreshMs}
              onSearchQueryChange={setSearchQuery}
              onLevelFilterChange={setLevelFilter}
              onCopyVisible={() => void copyVisibleLines()}
              onRefresh={() => {
                if (selectedFile) void loadTail(selectedFile, lineLimit, selectedArchiveEntry)
              }}
              onDownload={(name) => void downloadFile(name)}
              onDownloadArchiveEntry={(name, entry) => void downloadArchiveEntry(name, entry)}
            />
          </div>
        </div>
      </div>

      {showSettingsModal && settings && (
        <AdminLogSettingsModal
          initialSettings={settings}
          onClose={() => setShowSettingsModal(false)}
          onSaved={(updated) => setSettings(updated)}
        />
      )}
    </AppLayout>
  )
}
