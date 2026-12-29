'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dialogs for downloading an encrypted backup and for deleting a backup together with its copies.
 * JA: 暗号化したバックアップのダウンロードと、コピー先も含めた削除を確認するダイアログ。
 */
import { useState } from 'react'
import { Download, Lock, Trash2 } from 'lucide-react'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import type { Backup } from '@/types'

interface DecryptDownloadModalProps {
  backup: Backup
  downloading: boolean
  onDownload: (backup: Backup, options: { decrypt: boolean; password?: string }) => Promise<void> | void
  onClose: () => void
}

export function DecryptDownloadModal({ backup, downloading, onDownload, onClose }: DecryptDownloadModalProps) {
  const { t } = useI18n()
  const [password, setPassword] = useState('')
  return (
    <Dialog
      open
      onClose={() => { if (!downloading) onClose() }}
      closeOnBackdrop={false}
      size="sm"
      title={t('backup.download_decrypt_title')}
      description={<span className="break-all">{backup.name}</span>}
      footer={(
        <div className="flex w-full flex-col gap-2.5">
          <button type="button" disabled={downloading} onClick={() => void onDownload(backup, { decrypt: true, password: password.trim() || undefined })} className="btn-puffy inline-flex min-h-12 items-center justify-center gap-2 px-5 text-base disabled:opacity-50">
            <Lock size={18} aria-hidden="true" /> {t(downloading ? 'common.loading' : 'backup.download_decrypt')}
          </button>
          <button type="button" disabled={downloading} onClick={() => void onDownload(backup, { decrypt: false })} className="btn-plain inline-flex min-h-12 items-center justify-center gap-2 px-5 text-base disabled:opacity-50">
            <Download size={18} aria-hidden="true" /> {t('backup.download_raw')}
          </button>
        </div>
      )}
    >
      <Field label={t('backup.decryption_password_label')} hint={t('backup.download_password_hint')}>
        <input type="password" autoComplete="off" value={password} onChange={(event) => setPassword(event.target.value)} placeholder={t('backup.decryption_password_placeholder')} disabled={downloading} className={INPUT_CLASS} />
      </Field>
    </Dialog>
  )
}

interface BackupDeleteModalProps {
  backup: Backup
  deleting: boolean
  /** EN: Resolves to the places that still have the backup. JA: まだバックアップが残っている場所を返す。 */
  onConfirm: (backup: Backup, deleteRemote: boolean, historyOnly?: boolean) => Promise<string[] | null>
  onClose: () => void
}

export function BackupDeleteModal({ backup, deleting, onConfirm, onClose }: BackupDeleteModalProps) {
  const { t } = useI18n()
  const externalOnly = backup.local_state === 'none'
  const [deleteRemote, setDeleteRemote] = useState(externalOnly)
  const [remaining, setRemaining] = useState<string[]>([])
  const hasRemote = (backup.sources || []).some((source) => source.kind !== 'local' && source.unavailable_reason !== 'disconnected')
  const stuck = remaining.length > 0

  const submit = async (remote: boolean, historyOnly = false) => {
    const left = await onConfirm(backup, remote, historyOnly)
    if (left?.length) setRemaining(left)
    else if (left) onClose()
  }

  return (
    <Dialog
      open
      onClose={() => { if (!deleting) onClose() }}
      size="sm"
      title={t(stuck ? 'backup.delete_remaining_title' : 'backup.delete_title')}
      description={stuck ? t('backup.delete_remaining_desc', { names: remaining.join(t('ui.list_separator')) }) : t('backup.delete_confirm')}
      footer={(
        <>
          <button type="button" onClick={() => { if (stuck) void submit(false, true); else onClose() }} disabled={deleting} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">
            {t(stuck ? 'backup.history_only' : 'common.cancel')}
          </button>
          <button type="button" onClick={() => void submit(hasRemote && deleteRemote, externalOnly && !deleteRemote)} disabled={deleting} className="btn-puffy btn-puffy-danger inline-flex min-h-12 flex-1 items-center justify-center gap-2 px-5 text-base disabled:opacity-50">
            <Trash2 size={18} aria-hidden="true" /> {t(deleting ? 'common.deleting' : stuck ? 'backup.delete_retry' : externalOnly && !deleteRemote ? 'backup.history_only' : 'common.delete')}
          </button>
        </>
      )}
    >
      <div className="space-y-4">
        <p className="break-all rounded-2xl surface-inset px-4 py-3 text-sm font-bold text-gray-700 dark:text-gray-100">{backup.name}</p>
        {!stuck && externalOnly && deleteRemote && <p className="text-sm text-gray-600 dark:text-gray-300">{t('backup.delete_external_only')}</p>}
        {!stuck && hasRemote && <Switch checked={deleteRemote} onChange={setDeleteRemote} disabled={deleting} label={t('backup.delete_remote_label')} description={t('backup.delete_remote_hint')} />}
      </div>
    </Dialog>
  )
}
