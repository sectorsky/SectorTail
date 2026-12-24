'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shows a finished report. The report is isolated in a sandboxed frame.
 * JA: できあがったレポートを表示する。レポートは、画面から切り離した枠の中に表示する。
 */
import { Download, ExternalLink } from 'lucide-react'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  kind: 'daily' | 'weekly'
  html: string
  downloadingPdf: boolean
  onDownloadPdf: () => void
  onClose: () => void
}

export default function ReportPreviewModal({
  kind,
  html,
  downloadingPdf,
  onDownloadPdf,
  onClose,
}: Props) {
  const { t } = useI18n()

  function openInNewTab() {
    const blob = new Blob([html], { type: 'text/html;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    window.open(url, '_blank', 'noopener,noreferrer')
    window.setTimeout(() => URL.revokeObjectURL(url), 10000)
  }

  const title = t(`analytics.report_view_${kind}`)

  return (
    <Dialog
      open
      fill
      size="xl"
      onClose={onClose}
      title={title}
      footer={
        <>
          <button type="button" onClick={openInNewTab} className="btn-plain inline-flex min-h-11 items-center gap-2 px-5 text-sm">
            <ExternalLink size={16} aria-hidden="true" /> {t('analytics.report_open')}
          </button>
          <button type="button" disabled={downloadingPdf} onClick={onDownloadPdf} className="btn-puffy ml-auto inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
            <Download size={16} aria-hidden="true" /> {t('analytics.report_format_pdf')}
          </button>
        </>
      }
    >
      <iframe title={title} srcDoc={html} sandbox="allow-same-origin" className="w-full flex-1 rounded-2xl border border-pastel-blue/40 bg-white dark:border-dream-border" />
    </Dialog>
  )
}
