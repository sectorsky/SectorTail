'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Folder picker for a backup destination. A tap opens a folder; the folder being shown is the one that gets used.
 * JA: コピー先のフォルダを選ぶダイアログ。押すとフォルダを開き、表示中のフォルダが保存先になる。
 */
import { ArrowUp, Check, ChevronRight, File as FileIcon, Folder, RefreshCw, Search, ShieldAlert } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useStorageTypeLabel } from '@/components/backup/destination/DestinationForms'
import Dialog from '@/components/ui/Dialog'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { useDestinationBrowser } from '@/hooks/useDestinationBrowser'
import { cn } from '@/lib/utils'
import type { BackupStorageTarget } from '@/types'

interface Props {
  title: string
  target: BackupStorageTarget
  serverId: string
  profileId: string | null
  /** EN: Gives the path or ID to store and the readable name. JA: 保存するパスまたは ID と、表示用の名前を渡す。 */
  onConfirm: (path: string, displayPath: string) => void
  onClose: () => void
}

export default function DestinationBrowserModal({ title, target, serverId, profileId, onConfirm, onClose }: Props) {
  const { t } = useI18n()
  const typeLabel = useStorageTypeLabel()
  const browser = useDestinationBrowser({ target, serverId, profileId })
  const chosen = browser.chosenName || browser.chosenPath

  return (
    <Dialog
      open
      onClose={onClose}
      size="lg"
      title={title}
      description={t('backup.destination.browserSubtitle', { type: typeLabel(target.storage_type) })}
      footer={browser.blocked ? (
        <button type="button" onClick={onClose} className="btn-puffy min-h-12 flex-1 px-5 text-base">{t('backup.destination.browserClose')}</button>
      ) : (
        <>
          <div className="w-full min-w-0 text-sm sm:w-auto sm:flex-1">
            <p className="font-bold text-gray-600 dark:text-gray-300">{t('backup.destination.browserSelected')}</p>
            <p className="break-all font-bold text-gray-800 dark:text-white">{chosen || t('backup.destination.browserUnselected')}</p>
            {browser.chosenName && browser.chosenPath && <p className="break-all font-mono text-xs text-gray-500 dark:text-gray-300">{t('backup.destination.rootIdHint', { id: browser.chosenPath })}</p>}
          </div>
          <button type="button" onClick={onClose} className="btn-plain min-h-12 flex-1 px-5 text-base sm:flex-none">{t('common.cancel')}</button>
          <button type="button" disabled={!browser.chosenPath} onClick={() => { onConfirm(browser.chosenPath, browser.chosenName); onClose() }} className="btn-puffy inline-flex min-h-12 flex-1 items-center justify-center gap-2 px-5 text-base disabled:opacity-50 sm:flex-none">
            <Check size={18} aria-hidden="true" /> {t('backup.destination.browserConfirm')}
          </button>
        </>
      )}
    >
      {browser.blocked ? (
        <div className="flex flex-col items-center gap-3 py-10 text-center">
          <ShieldAlert size={36} aria-hidden="true" className="text-amber-500" />
          <p className="text-base font-extrabold text-gray-800 dark:text-white">{t('backup.destination.browserUnavailable')}</p>
          <p className="max-w-md text-sm text-gray-600 dark:text-gray-300">{browser.blocked}</p>
        </div>
      ) : (
        <div className="space-y-3">
          <form role="search" onSubmit={(event) => { event.preventDefault(); browser.reload() }} className="flex flex-wrap items-center gap-2.5">
            <button type="button" onClick={browser.goUp} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm"><ArrowUp size={17} aria-hidden="true" /> {t('backup.destination.browserUp')}</button>
            <button type="button" onClick={browser.reload} aria-label={t('backup.destination.browserRefresh')} title={t('backup.destination.browserRefresh')} className="btn-plain inline-flex min-h-11 min-w-11 items-center justify-center"><RefreshCw size={17} aria-hidden="true" /></button>
            <input type="search" value={browser.search} onChange={(event) => browser.setSearch(event.target.value)} aria-label={t('backup.destination.browserSearch')} placeholder={t('backup.destination.browserSearchPlaceholder')} className={cn(INPUT_CLASS, 'w-auto min-w-0 flex-1 basis-48')} />
            <button type="submit" aria-label={t('backup.destination.browserSearch')} title={t('backup.destination.browserSearch')} className="btn-plain inline-flex min-h-11 min-w-11 items-center justify-center"><Search size={17} aria-hidden="true" /></button>
          </form>
          <p className="flex flex-wrap items-center gap-1 text-sm font-bold text-gray-700 dark:text-gray-100">
            <span className="text-gray-600 dark:text-gray-300">{t('backup.destination.browserPathLabel')}</span>
            {(browser.segments.length > 0 ? browser.segments : ['/']).map((name, index) => (
              <span key={`${index}-${name}`} className="flex items-center gap-1 break-all">
                {index > 0 && <ChevronRight size={14} aria-hidden="true" className="shrink-0 text-gray-400" />}
                {name}
              </span>
            ))}
          </p>
          {browser.loading ? (
            <LoadingSpinner className="py-12" message={t('backup.destination.browserLoading')} />
          ) : browser.error ? (
            <p role="alert" className="rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-700 dark:bg-red-500/10 dark:text-red-200">{browser.error}</p>
          ) : !browser.data?.entries.length ? (
            <p className="py-12 text-center text-sm font-semibold text-gray-600 dark:text-gray-300">{t('backup.destination.browserEmpty')}</p>
          ) : (
            <ul className="grid gap-1.5 sm:grid-cols-2">
              {browser.data.entries.map((entry) => {
                const Icon = entry.is_dir ? Folder : FileIcon
                return (
                  <li key={entry.path}>
                    <button
                      type="button"
                      disabled={!entry.is_dir}
                      onClick={() => browser.enter(entry)}
                      className="flex min-h-12 w-full items-center gap-3 rounded-2xl bg-pastel-blue/15 px-3.5 py-2 text-left text-sm font-bold text-gray-800 hover:bg-pastel-blue/30 disabled:cursor-default disabled:opacity-60 dark:bg-dream-bg/60 dark:text-gray-100 dark:hover:bg-dream-border/50"
                    >
                      <Icon size={18} aria-hidden="true" className={cn('shrink-0', entry.is_dir ? 'text-amber-500' : 'text-gray-500 dark:text-gray-300')} />
                      <span className="min-w-0 flex-1 break-all">{entry.name}</span>
                      {entry.is_dir && <ChevronRight size={17} aria-hidden="true" className="shrink-0 text-gray-500 dark:text-gray-300" />}
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      )}
    </Dialog>
  )
}
