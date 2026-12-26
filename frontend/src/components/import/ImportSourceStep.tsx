'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The part of an upload before its settings: choosing the source, counting, confirming, or continuing an earlier one.
 * JA: アップロードの設定より前の部分。送るものの選択・集計・確認、または以前の続きの再開を扱う。
 */
import { useState } from 'react'
import { History, Loader2, Upload } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { startFolderUpload } from '@/lib/import/folderUpload'
import { cn, formatBytes } from '@/lib/utils'
import FolderSourcePicker from './FolderSourcePicker'
import LargeFolderNotice from './LargeFolderNotice'
import type { useImportUpload } from './useImportUpload'

type State = ReturnType<typeof useImportUpload>

export default function ImportSourceStep({ state, onUseLocal }: { state: State; onUseLocal: () => void }) {
  const { t } = useI18n()
  const { folder, unfinished, busy } = state

  if (state.kind === 'archive') return <ArchivePicker state={state} />
  if (folder.phase === 'scanning') {
    return (
      <div className="surface-inset flex flex-wrap items-center gap-4 rounded-3xl p-5">
        <Loader2 size={22} aria-hidden="true" className="animate-spin text-blue-600 dark:text-dream-neon-blue" />
        <div role="status" className="min-w-0 flex-1">
          <p className="text-sm font-extrabold text-gray-800 dark:text-white">{t('import.phase_scanning')}</p>
          <p className="text-sm font-medium tabular-nums text-gray-600 dark:text-gray-300">
            {t('import.amount', { count: folder.files.toLocaleString(), size: formatBytes(folder.bytes) })}
          </p>
        </div>
        <button type="button" onClick={() => { void state.stopChoosing() }} className="btn-plain min-h-11 px-4 text-sm">{t('common.cancel')}</button>
      </div>
    )
  }
  if (folder.phase === 'confirm') {
    return (
      <LargeFolderNotice
        folder={folder}
        onStart={() => { void startFolderUpload() }}
        onUseLocal={() => { void state.discard().then(onUseLocal) }}
        onCancel={() => { void state.discard() }}
      />
    )
  }
  if (folder.phase !== 'idle') return null
  return (
    <div className="space-y-4">
      {unfinished && (
        <div className="surface-inset space-y-3 rounded-3xl p-4">
          <p className="flex items-center gap-2 text-base font-extrabold text-gray-800 dark:text-white">
            <History size={19} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
            {t('import.unfinished_title', { name: unfinished.display_name || unfinished.target_server_name })}
          </p>
          <p className="text-sm text-gray-700 dark:text-gray-200">
            {t('import.unfinished_desc', { done: formatBytes(unfinished.received_bytes), total: formatBytes(unfinished.total_bytes) })}
          </p>
          <button type="button" disabled={busy} onClick={() => { void state.discard() }} className="btn-plain min-h-11 px-4 text-sm disabled:opacity-50">
            {t('import.unfinished_delete')}
          </button>
        </div>
      )}
      <FolderSourcePicker onSelect={state.selectFolder} />
    </div>
  )
}

function ArchivePicker({ state }: { state: State }) {
  const { t } = useI18n()
  const [dragOver, setDragOver] = useState(false)
  const choose = (file: File | undefined) => { if (file) void state.selectArchive(file) }
  return (
    <div
      onDragOver={(event) => { event.preventDefault(); setDragOver(true) }}
      onDragLeave={() => setDragOver(false)}
      onDrop={(event) => { event.preventDefault(); setDragOver(false); choose(event.dataTransfer.files?.[0]) }}
      className={cn('space-y-3 rounded-3xl border-2 border-dashed p-6 text-center transition-colors', dragOver ? 'border-pastel-blue bg-pastel-blue/20' : 'border-line')}
    >
      <p className="text-base font-bold text-gray-700 dark:text-gray-100">{t('import.drop_archive')}</p>
      <p className="break-all text-sm text-gray-600 dark:text-gray-300">{state.archiveFile?.name ?? t('import.drop_or_pick')}</p>
      <label className="btn-puffy inline-flex min-h-12 cursor-pointer items-center gap-2 px-5 text-sm focus-within:ring-2 focus-within:ring-pastel-blue">
        <Upload size={16} aria-hidden="true" /> {t('import.pick_file')}
        <input type="file" className="sr-only" accept=".zip,.7z,.tar,.tar.gz,.tgz,.tar.bz2,.tar.xz" onChange={(event) => choose(event.target.files?.[0])} />
      </label>
    </div>
  )
}
