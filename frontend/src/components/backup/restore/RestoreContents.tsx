'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: How much of a backup to restore. Everything can be chosen without waiting for the list of files; choosing some
 *     files first loads that list, which may mean fetching the backup.
 * JA: バックアップのどこまでを戻すか。すべて戻す場合は一覧の表示を待たずに選べる。一部だけ戻す場合は一覧を読み込み、
 *     必要ならバックアップを取り出す。
 */
import { Download } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import RestoreFileTree from '@/components/backup/restore/RestoreFileTree'
import ChoiceCard from '@/components/ui/ChoiceCard'
import { useI18n } from '@/contexts/I18nContext'
import type { useRestoreArchive } from '@/hooks/useRestoreArchive'

interface Props {
  archive: ReturnType<typeof useRestoreArchive>
  partial: boolean
  onPartialChange: (partial: boolean) => void
  selected: Set<string>
  onSelectedChange: (selected: Set<string>) => void
}

export default function RestoreContents({ archive, partial, onPartialChange, selected, onSelectedChange }: Props) {
  const { t } = useI18n()
  const { loading, error, needsFetch, fetchPercent, totals, tree } = archive
  const summary = loading ? t('backup.preview_loading') : needsFetch || error ? undefined : t('backup.preview_summary', totals)

  return (
    <section role="radiogroup" aria-label={t('backup.restore_scope')} className="space-y-2.5">
      <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('backup.restore_scope')}</h3>
      <ChoiceCard selected={!partial} onSelect={() => onPartialChange(false)} title={t('backup.restore_scope_all')} description={summary} />
      <ChoiceCard selected={partial} onSelect={() => onPartialChange(true)} title={t('backup.restore_scope_some')} description={t('backup.preview_hint')} disabled={error !== null} />
      {partial && (loading ? (
        <LoadingSpinner className="py-8" message={t('backup.preview_loading')} />
      ) : needsFetch ? (
        <div className="flex flex-wrap items-center gap-3 rounded-3xl surface-inset p-4">
          <p aria-live="polite" className="min-w-0 flex-1 basis-56 text-sm font-medium text-gray-700 dark:text-gray-100">
            {fetchPercent === null ? t('backup.preview_needs_fetch') : t('backup.preview_fetching', { percent: fetchPercent })}
          </p>
          <button type="button" onClick={() => void archive.fetchContents()} disabled={fetchPercent !== null} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
            <Download size={16} aria-hidden="true" /> {t('backup.preview_fetch')}
          </button>
        </div>
      ) : (
        <RestoreFileTree tree={tree} selected={selected} onChange={onSelectedChange} />
      ))}
    </section>
  )
}
