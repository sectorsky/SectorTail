'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shows new recovery codes. They cannot be shown again, so the dialog closes only after the reader confirms that
 *     they were stored.
 * JA: 新しいリカバリーコードを表示する。二度と表示できないため、保存したことを確認するまで閉じられないようにする。
 */
import { useEffect, useState } from 'react'
import { Check, Copy, Download } from 'lucide-react'
import toast from 'react-hot-toast'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import { copyTextSafe } from '@/lib/serverDetailFormat'

interface RecoveryCodesModalProps {
  open: boolean
  codes: string[]
  onClose: () => void
  confirmLabel?: string
}

export default function RecoveryCodesModal({ open, codes, onClose, confirmLabel }: RecoveryCodesModalProps) {
  const { t } = useI18n()
  const [copied, setCopied] = useState(false)
  const [stored, setStored] = useState(false)
  const [reminded, setReminded] = useState(false)

  useEffect(() => {
    if (!open) return
    setStored(false)
    setCopied(false)
    setReminded(false)
  }, [open, codes])

  const copy = async () => {
    if (await copyTextSafe(codes.join('\n'))) setCopied(true)
    else toast.error(t('ui.copy_failed'))
  }
  const download = () => {
    const text = `${t('mfa.recovery_modal_title')}\n${new Date().toISOString()}\n\n${codes.join('\n')}\n`
    const url = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'sectortail-recovery-codes.txt'
    link.click()
    URL.revokeObjectURL(url)
  }

  return (
    <Dialog
      open={open}
      onClose={() => (stored ? onClose() : setReminded(true))}
      closeOnBackdrop={false}
      title={t('mfa.recovery_modal_title')}
      description={t('mfa.recovery_once_notice')}
      footer={<button type="button" disabled={!stored} onClick={onClose} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{confirmLabel || t('mfa.recovery_saved_btn')}</button>}
    >
      <div className="space-y-4">
        <ul className="grid grid-cols-2 gap-2">
          {codes.map((code) => <li key={code} className="rounded-xl bg-pastel-blue/20 px-3 py-2 text-center font-mono text-base font-bold text-gray-800 dark:bg-dream-bg dark:text-white">{code}</li>)}
        </ul>
        <div className="flex flex-wrap gap-2.5">
          <button type="button" onClick={() => void copy()} className="btn-plain inline-flex min-h-11 flex-1 items-center justify-center gap-2 px-4 text-sm">
            {copied ? <Check size={17} aria-hidden="true" /> : <Copy size={17} aria-hidden="true" />} {t(copied ? 'ui.copied' : 'mfa.recovery_copy_btn')}
          </button>
          <button type="button" onClick={download} className="btn-plain inline-flex min-h-11 flex-1 items-center justify-center gap-2 px-4 text-sm">
            <Download size={17} aria-hidden="true" /> {t('mfa.recovery_download_btn')}
          </button>
        </div>
        <label className="flex min-h-12 cursor-pointer items-center gap-3 rounded-2xl border-2 border-pastel-blue/50 px-4 py-2 text-sm font-bold text-gray-800 dark:border-dream-border dark:text-white">
          <input type="checkbox" checked={stored} onChange={(event) => setStored(event.target.checked)} className="h-5 w-5 shrink-0 accent-blue-500" />
          {t('mfa.recovery_save_ack')}
        </label>
        {reminded && !stored && <p role="alert" className="text-sm font-bold text-red-700 dark:text-red-300">{t('mfa.recovery_reminder')}</p>}
      </div>
    </Dialog>
  )
}
