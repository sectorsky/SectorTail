'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Asks how to continue when the server is running, since files in use cannot be replaced safely.
 * JA: サーバーが動いている場合の進め方を聞く。使用中のファイルは安全に置き換えられないため。
 */
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  open: boolean
  busy: boolean
  onStop: () => void
  onForce: () => void
  onCancel: () => void
}

export default function RestoreStopDialog({ open, busy, onStop, onForce, onCancel }: Props) {
  const { t } = useI18n()
  return (
    <Dialog
      open={open}
      onClose={() => { if (!busy) onCancel() }}
      size="sm"
      title={t('backup.stop_confirm_title')}
      description={t('backup.stop_confirm_message')}
      footer={(
        <div className="flex w-full flex-col gap-2.5">
          <button type="button" onClick={onStop} disabled={busy} className="btn-puffy min-h-12 px-5 text-base disabled:opacity-50">{t('backup.stop_confirm_yes')}</button>
          <button type="button" onClick={onCancel} disabled={busy} className="btn-plain min-h-12 px-5 text-base disabled:opacity-50">{t('backup.stop_confirm_cancel')}</button>
          <button type="button" onClick={onForce} disabled={busy} className="min-h-11 rounded-2xl px-4 text-sm font-bold text-red-600 hover:bg-red-50 disabled:opacity-50 dark:text-red-300 dark:hover:bg-red-500/10">{t('backup.stop_confirm_force')}</button>
        </div>
      )}
    >
      <p className="text-sm text-gray-600 dark:text-gray-300">{t('backup.stop_confirm_note')}</p>
    </Dialog>
  )
}
