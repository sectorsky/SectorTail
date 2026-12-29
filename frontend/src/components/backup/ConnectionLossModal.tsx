'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirms removing settings or a place. It says that connections are kept for backups that exist only there, and
 *     offers to delete them at once instead.
 * JA: 設定や保存先を外す前の確認。そこにしかないバックアップのために接続情報を残すことを伝え、今すぐ消す選択肢も示す。
 */
import { useState } from 'react'
import { Trash2 } from 'lucide-react'
import Dialog from '@/components/ui/Dialog'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  title: string
  description: string
  confirmLabel: string
  /** EN: Backups that exist only elsewhere. JA: 別の場所にだけあるバックアップの件数。 */
  count: number
  details?: string[]
  busy?: boolean
  onConfirm: (forgetConnection: boolean) => void
  onClose: () => void
}

export default function ConnectionLossModal({ title, description, confirmLabel, count, details = [], busy = false, onConfirm, onClose }: Props) {
  const { t } = useI18n()
  const [forget, setForget] = useState(false)
  return (
    <Dialog
      open
      onClose={() => { if (!busy) onClose() }}
      size="sm"
      title={title}
      description={description}
      footer={(
        <>
          <button type="button" onClick={onClose} disabled={busy} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="button" onClick={() => onConfirm(forget)} disabled={busy} className="btn-puffy btn-puffy-danger inline-flex min-h-12 flex-1 items-center justify-center gap-2 px-5 text-base disabled:opacity-50">
            <Trash2 size={18} aria-hidden="true" /> {busy ? t('common.deleting') : confirmLabel}
          </button>
        </>
      )}
    >
      <div className="space-y-4">
        {details.length > 0 && (
          <ul className="list-disc space-y-1 pl-5 text-sm text-gray-700 dark:text-gray-200">
            {details.map((detail) => <li key={detail}>{detail}</li>)}
          </ul>
        )}
        {count > 0 && (
          <>
            {!forget && <p className="rounded-2xl surface-inset px-4 py-3 text-sm font-medium text-gray-700 dark:text-gray-100">{t('backup.connection_kept', { count })}</p>}
            <Switch checked={forget} onChange={setForget} disabled={busy} label={t('backup.connection_purge')} description={t('backup.connection_purge_desc')} />
          </>
        )}
      </div>
    </Dialog>
  )
}
