'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Turns on automatic backups for an existing server with the same single question asked at creation.
 * JA: 既存のサーバーで、作成時と同じ 1 つの質問に答えて自動バックアップを始めるダイアログ。
 */
import { useState } from 'react'
import toast from 'react-hot-toast'
import AutoBackupQuestion from '@/components/server/care/AutoBackupQuestion'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import { setUpAutoBackup, supportsAfterPlayBackup, type AutoBackupMode } from '@/lib/autoBackup'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

interface AutoBackupDialogProps {
  server: MinecraftServer
  onClose: () => void
  onDone: () => void
}

export default function AutoBackupDialog({ server, onClose, onDone }: AutoBackupDialogProps) {
  const { t } = useI18n()
  const asks = supportsAfterPlayBackup(server.server_type)
  const [mode, setMode] = useState<AutoBackupMode>(asks ? 'after_play' : 'nightly')
  const [busy, setBusy] = useState(false)

  const start = async () => {
    setBusy(true)
    try {
      await setUpAutoBackup(server.id, mode, t)
      toast.success(t('care.backup_started'))
      onDone()
      onClose()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      title={t('care.backup_title')}
      description={t('care.backup_desc')}
      footer={
        <>
          <button type="button" onClick={onClose} className="btn-plain min-h-12 px-5 text-sm">{t('common.cancel')}</button>
          <button type="button" disabled={busy} onClick={() => void start()} className="btn-puffy ml-auto min-h-12 px-6 text-sm">{t('care.backup_start')}</button>
        </>
      }
    >
      {asks ? <AutoBackupQuestion value={mode} onChange={setMode} /> : <p className="text-base font-bold text-gray-700 dark:text-gray-100">{t('care.night_yes_desc')}</p>}
    </Dialog>
  )
}
