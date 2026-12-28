'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Uploads into the server on screen: those of this tab, and unfinished ones left behind by a closed tab.
 * JA: 表示中のサーバーへのアップロード。このタブのものと、閉じたタブが残した途中のものを表示する。
 */
import { useCallback, useEffect, useState, useSyncExternalStore } from 'react'
import { History } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { fileApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { fileUploads, type ServerUpload } from '@/lib/upload/fileUploads'
import { formatBytes } from '@/lib/utils'
import { KEPT_UNTIL_FORMAT } from '@/components/upload/uploadProgress'
import FileUploadCard from './FileUploadCard'

interface Props {
  serverId: string
  serverName: string
  /** EN: The upload that the next chosen files continue. JA: 次に選んだファイルで続きを送るアップロード。 */
  resuming: ServerUpload | null
  onResume: (upload: ServerUpload | null) => void
}

export default function FileUploadList({ serverId, serverName, resuming, onResume }: Props) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  useSyncExternalStore(fileUploads.subscribe, fileUploads.getVersion, () => 0)
  const uploads = fileUploads.into(serverId)
  const [earlier, setEarlier] = useState<ServerUpload[]>([])

  const load = useCallback(async () => {
    try {
      const { data } = await fileApi.listUploads(serverId)
      const known = new Set(fileUploads.into(serverId).map((upload) => upload.getState().session?.id))
      const unknown = (data.items as ServerUpload[]).filter((item) => !known.has(item.id))
      const complete = (item: ServerUpload) => item.status === 'commit_pending' || item.status === 'processing'
      unknown.filter(complete).forEach((item) => fileUploads.adopt(serverName, item))
      // EN: A session without data was given up before anything was sent. JA: データのないセッションは、何も送る前にやめたもの。
      setEarlier(unknown.filter((item) => !complete(item) && item.received_bytes > 0))
    } catch (error) {
      logger.warn('Could not load unfinished uploads', error)
    }
  }, [serverId, serverName])
  useEffect(() => { void load() }, [load])
  useEffect(() => {
    fileUploads.setShownServer(serverId)
    return () => fileUploads.setShownServer(null)
  }, [serverId])

  const inUse = new Set(uploads.map((upload) => upload.getState().session?.id))
  const waiting = earlier.filter((item) => !inUse.has(item.id))
  const remove = async (item: ServerUpload) => {
    await fileApi.cancelUpload(serverId, item.id).catch((error) => logger.warn('Could not cancel an unfinished upload', error))
    if (resuming?.id === item.id) onResume(null)
    await load()
  }

  if (uploads.length === 0 && waiting.length === 0) return null
  return (
    <div className="space-y-3">
      {uploads.map((upload) => <FileUploadCard key={upload.key} upload={upload} />)}
      {waiting.map((item) => (
        <section key={item.id} className="card-puffy space-y-3 p-4 sm:p-5">
          <p className="flex items-center gap-2 text-base font-extrabold text-gray-800 dark:text-white">
            <History size={19} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
            {t('files.upload_unfinished_title', { path: item.path || t('files.upload_top_folder') })}
          </p>
          <p className="text-sm text-gray-700 dark:text-gray-200">
            {t('files.upload_unfinished_desc', { done: formatBytes(item.received_bytes), total: formatBytes(item.total_bytes) })}
            {item.kept && ` ${t('files.upload_kept_until', { date: formatDateTZ(item.kept.until, KEPT_UNTIL_FORMAT) })}`}
          </p>
          {resuming?.id === item.id && <p role="status" className="rounded-2xl bg-pastel-blue/30 px-4 py-3 text-sm font-bold text-gray-800 dark:bg-dream-neon-blue/15 dark:text-white">{t('files.upload_choose_again')}</p>}
          <div className="flex flex-wrap gap-3">
            {resuming?.id === item.id
              ? <button type="button" onClick={() => onResume(null)} className="btn-plain min-h-11 px-4 text-sm">{t('common.cancel')}</button>
              : <button type="button" onClick={() => onResume(item)} className="btn-puffy min-h-11 px-4 text-sm">{t('files.upload_continue')}</button>}
            <button type="button" onClick={() => { void remove(item) }} className="btn-plain min-h-11 px-4 text-sm">{t('import.unfinished_delete')}</button>
          </div>
        </section>
      ))}
    </div>
  )
}
