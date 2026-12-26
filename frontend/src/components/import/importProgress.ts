// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Numbers and sentences that describe how far a folder upload has come.
 * JA: フォルダのアップロードの進み具合を表す数値と文。
 */
import type { FolderUploadState } from '@/lib/import/folderUpload'

type Translate = (key: string, params?: Record<string, any>) => string

/** EN: Rounded down, so 100% appears only when everything has arrived. JA: 切り捨てにし、すべて届くまで 100% と表示しない。 */
export function uploadPercent({ files, bytes, receivedFiles, receivedBytes }: FolderUploadState): number {
  if (files === 0) return 0
  return Math.min(100, Math.floor((bytes > 0 ? receivedBytes / bytes : receivedFiles / files) * 100))
}

export function formatRemaining(seconds: number, t: Translate): string {
  const rounded = Math.max(1, Math.round(seconds))
  if (rounded < 60) return t('import.duration_seconds', { seconds: rounded })
  if (rounded < 3600) return t('import.duration_minutes', { minutes: Math.round(rounded / 60) })
  const minutes = Math.round(rounded / 60)
  return t('import.duration_hours', { hours: Math.floor(minutes / 60), minutes: minutes % 60 })
}

/** EN: One sentence on what is happening now. JA: いま何をしているかを表す 1 文。 */
export function describeUpload(folder: FolderUploadState, t: Translate): string {
  if (folder.phase === 'paused') return t(folder.pausedBy === 'paused' ? 'import.phase_paused' : 'import.phase_stopped')
  if (folder.phase === 'sending' && folder.waiting) return t('import.phase_waiting')
  return t(`import.phase_${folder.phase}`)
}
