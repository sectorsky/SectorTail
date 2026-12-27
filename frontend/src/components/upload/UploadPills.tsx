'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Small progress display on every screen while files are being sent, leading back to where they are managed.
 * JA: ファイルの送信中にどの画面にも出す小さな進捗表示。押すと、その送信を操作できる画面へ戻る。
 */
import { useSyncExternalStore } from 'react'
import { useRouter } from 'next/navigation'
import { FolderUp } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { fileUploads } from '@/lib/upload/fileUploads'
import { importUpload } from '@/lib/upload/importUpload'
import type { UploadState } from '@/lib/upload/uploadJob'
import { describeUpload, uploadPercent } from './uploadProgress'
import { useUpload } from './useUpload'

export default function UploadPills() {
  const { t } = useI18n()
  const router = useRouter()
  const importing = useUpload(importUpload)
  useSyncExternalStore(fileUploads.subscribe, fileUploads.getVersion, () => 0)
  const showImport = importing.phase !== 'idle' && !importing.dialogOpen
  const elsewhere = fileUploads.elsewhere()
  if (!showImport && elsewhere.length === 0) return null
  return (
    <div className="fixed right-4 z-30 bottom-tabbar flex max-w-[calc(100vw-2rem)] flex-col items-end gap-2 lg:bottom-6 lg:right-6">
      {elsewhere.map((upload) => (
        <Pill
          key={upload.key}
          state={upload.getState()}
          text={`${upload.serverName}: ${describeUpload(upload.getState(), t)}`}
          onOpen={() => router.push(`/servers/${upload.serverId}/files${upload.path ? `?path=${encodeURIComponent(upload.path)}` : ''}`)}
        />
      ))}
      {showImport && <Pill state={importing} text={describeUpload(importing, t)} onOpen={() => router.push('/servers?openImport=1')} />}
    </div>
  )
}

function Pill({ state, text, onOpen }: { state: UploadState; text: string; onOpen: () => void }) {
  const percent = uploadPercent(state)
  const counted = ['sending', 'paused', 'unsent'].includes(state.phase)
  return (
    <button type="button" onClick={onOpen} className="card-puffy flex max-w-full items-center gap-3 rounded-2xl px-4 py-3 text-left">
      <FolderUp size={20} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
      <span className="min-w-0">
        <span className="block truncate text-sm font-bold text-gray-800 dark:text-white">
          {text}{counted && <span className="tabular-nums"> {percent}%</span>}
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
