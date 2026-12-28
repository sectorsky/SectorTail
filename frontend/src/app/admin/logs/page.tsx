'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Logs of SectorTail itself, for finding out why something does not work or for sending with a report.
 * JA: SectorTail 自身の動作の記録。うまく動かない原因を調べたり、問い合わせに添えたりするために使う。
 */
import { useEffect, useRef, useSyncExternalStore } from 'react'
import { Archive, Download, RefreshCw, SlidersHorizontal } from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import AdminLogPreviewPanel from '@/components/logs/AdminLogPreviewPanel'
import AdminLogSettingsModal from '@/components/logs/AdminLogSettingsModal'
import ActionMenu from '@/components/ui/ActionMenu'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import PageIntro from '@/components/ui/PageIntro'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { ADMIN_LOG_CATEGORIES, type LogCategoryFilter, useAdminLogs } from '@/hooks/useAdminLogs'
import { resolveAdminLogSource } from '@/lib/adminLogSource'
import { getEmptyServerList, getServerListSnapshot, subscribeServerList } from '@/lib/serverListStore'
import { cn, formatBytes, translateKeySafe } from '@/lib/utils'

export default function AdminLogsPage() {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const state = useAdminLogs(t)
  const previewRef = useRef<HTMLDivElement>(null)
  const { category, files, loadingList, selectedFile, openSettingsModal } = state
  // EN: The search on the shared settings page links straight to the log settings.
  // JA: 「全体の設定」の検索から、ログの設定を直接開けるようにする。
  const openOnArrival = useRef(openSettingsModal)
  useEffect(() => { if (window.location.hash === '#log_settings') void openOnArrival.current() }, [])
  const { servers } = useSyncExternalStore(subscribeServerList, getServerListSnapshot, getEmptyServerList)
  // EN: Minecraft logs are named after the server's ID, which nobody recognizes.
  // JA: Minecraft のログのファイル名はサーバーの ID で、見ても分からないため、名前を添える。
  const serverNameOf = (filename: string) => {
    const id = /^instances\/([^/.]+)\./.exec(filename)?.[1]
    const server = id ? servers.find((item) => item.id === id) : undefined
    return server && (server.display_name || server.name)
  }
  const categoryName = (key: string) => translateKeySafe(t, `admin_logs.cat_${key}`, key)

  return (
    <AppLayout title={t('admin_logs.title')} adminOnly maxWidth="wide">
      <div className="space-y-4 xl:flex xl:h-[calc(100vh-var(--shell-offset))] xl:flex-col">
        <PageIntro
          description={t('admin_logs.subtitle')}
          actions={(
            <>
              <button type="button" disabled={state.downloadingZip || files.length === 0} onClick={() => void state.downloadZip()} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
                <Archive size={17} aria-hidden="true" /> {t(state.downloadingZip ? 'admin_logs.downloading' : 'admin_logs.download_zip')}
              </button>
              <ActionMenu
                label={t('admin_logs.more_actions')}
                items={[
                  { key: 'refresh', label: t('admin_logs.refresh_list'), icon: RefreshCw, disabled: loadingList, onSelect: () => void state.loadFiles(category) },
                  { key: 'settings', label: t('admin_logs.settings_btn'), icon: SlidersHorizontal, onSelect: () => void openSettingsModal() },
                ]}
              />
            </>
          )}
        />
        <div className="grid gap-4 xl:min-h-0 xl:flex-1 xl:grid-cols-12">
          <section className="card-puffy flex flex-col overflow-hidden xl:col-span-4 xl:min-h-0">
            <Field label={t('admin_logs.category')} hint={translateKeySafe(t, `admin_logs.cat_hint_${category}`, '')} className="shrink-0 p-4">
              <select value={category} onChange={(event) => state.setCategory(event.target.value as LogCategoryFilter)} className={INPUT_CLASS}>
                {ADMIN_LOG_CATEGORIES.map((key) => <option key={key} value={key}>{categoryName(key)}</option>)}
              </select>
            </Field>
            <div className="max-h-80 overflow-y-auto border-t border-pastel-blue/30 dark:border-dream-border xl:max-h-none xl:min-h-0 xl:flex-1">
              {loadingList ? <LoadingSpinner size="sm" className="py-12" /> : files.length === 0 ? (
                <p className="px-4 py-12 text-center text-sm font-medium text-gray-700 dark:text-gray-200">{t('admin_logs.no_files')}</p>
              ) : (
                <ul className="divide-y divide-pastel-blue/30 dark:divide-dream-border">
                  {files.map((file) => {
                    const source = resolveAdminLogSource(file.category, file.filename)
                    const active = selectedFile?.filename === file.filename
                    return (
                      <li key={file.filename} className={cn('flex items-center gap-1 pr-2', active && 'bg-pastel-blue/25 dark:bg-dream-border/50')}>
                        <button
                          type="button"
                          aria-pressed={active}
                          onClick={() => {
                            state.selectPreview(file)
                            // EN: On narrow screens the content opens below the list. JA: 狭い画面では、内容が一覧の下に開く。
                            if (window.matchMedia('(max-width: 1279px)').matches) previewRef.current?.scrollIntoView({ behavior: 'smooth' })
                          }}
                          className="min-w-0 flex-1 px-4 py-3 text-left hover:bg-pastel-blue/10 dark:hover:bg-dream-border/40"
                        >
                          <span className="block break-all text-sm font-bold text-gray-800 dark:text-white">{serverNameOf(file.filename) ?? file.filename}</span>
                          {serverNameOf(file.filename) && <span className="block break-all text-xs text-gray-600 dark:text-gray-300">{file.filename}</span>}
                          <span className="block text-sm text-gray-600 dark:text-gray-300">{[t(`admin_logs.source_${source}`), formatDateTZ(file.modified_at), formatBytes(file.size_bytes)].join(' / ')}</span>
                        </button>
                        <button type="button" disabled={state.downloadingFile === file.filename} onClick={() => void state.downloadFile(file.filename)} aria-label={t('admin_logs.download_name', { name: file.filename })} className="inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-2xl text-gray-600 hover:bg-pastel-blue/20 disabled:opacity-50 dark:text-gray-200 dark:hover:bg-dream-border/50">
                          <Download size={18} aria-hidden="true" />
                        </button>
                      </li>
                    )
                  })}
                </ul>
              )}
            </div>
          </section>
          <div ref={previewRef} className="min-w-0 scroll-mt-20 xl:col-span-8 xl:min-h-0">
            <AdminLogPreviewPanel state={state} />
          </div>
        </div>
      </div>
      {state.showSettingsModal && state.settings && <AdminLogSettingsModal initialSettings={state.settings} onClose={() => state.setShowSettingsModal(false)} onSaved={state.setSettings} />}
    </AppLayout>
  )
}
