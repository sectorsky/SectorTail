'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Small progress display on every screen while a folder is being sent, leading back to the import dialog.
 * JA: フォルダの送信中にどの画面にも出す小さな進捗表示。押すと取り込みのダイアログへ戻る。
 */
import { useRouter } from 'next/navigation'
import { FolderUp } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { describeUpload, uploadPercent } from './importProgress'
import { useFolderUpload } from './useFolderUpload'

export default function ImportProgressPill() {
  const { t } = useI18n()
  const router = useRouter()
  const folder = useFolderUpload()
  if (folder.phase === 'idle' || folder.dialogOpen) return null
  const percent = uploadPercent(folder)
  const counted = ['sending', 'paused', 'unsent'].includes(folder.phase)

  return (
    <button
      type="button"
      onClick={() => router.push('/servers?openImport=1')}
      className="card-puffy fixed right-4 z-30 bottom-tabbar flex max-w-[calc(100vw-2rem)] items-center gap-3 rounded-2xl px-4 py-3 text-left lg:bottom-6 lg:right-6"
    >
      <FolderUp size={20} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
      <span className="min-w-0">
        <span className="block truncate text-sm font-bold text-gray-800 dark:text-white">
          {describeUpload(folder, t)}{counted && <span className="tabular-nums"> {percent}%</span>}
        </span>
        {counted && (
          <span aria-hidden="true" className="surface-groove mt-1.5 block h-2 w-44 max-w-full overflow-hidden rounded-full">
            <span className="progress-bar block h-2" style={{ width: `${percent}%` }} />
          </span>
        )}
      </span>
    </button>
  )
}
