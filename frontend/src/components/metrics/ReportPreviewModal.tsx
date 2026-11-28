'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Yumekawa modal presenting an in-app HTML metrics report preview with PDF download and new-tab launch.
 * JA: メトリクスレポートの HTML プレビューをアプリ内で表示し、PDF ダウンロードや別タブ展開を提供するモーダル。
 */

import { motion } from 'framer-motion'
import { Download, ExternalLink, X } from 'lucide-react'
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

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.9, y: 20, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy flex h-[85vh] w-full max-w-4xl flex-col overflow-hidden p-5"
      >
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-black text-gray-800 dark:text-white">
            {t('analytics.report_title')} — {kind === 'daily' ? t('analytics.report_daily') : t('analytics.report_weekly')}
          </h3>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={openInNewTab}
              className="flex items-center gap-1 rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
            >
              <ExternalLink size={13} />
              {t('analytics.report_open')}
            </button>
            <button
              type="button"
              disabled={downloadingPdf}
              onClick={onDownloadPdf}
              className="btn-puffy flex items-center gap-1 px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-40"
            >
              <Download size={13} />
              {t('analytics.report_format_pdf')}
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label={t('common.close')}
              className="rounded-xl p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg"
            >
              <X size={16} />
            </button>
          </div>
        </div>

        <iframe
          title={`${t('analytics.report_title')} (${kind})`}
          srcDoc={html}
          sandbox="allow-same-origin"
          className="h-full w-full flex-1 rounded-2xl border-2 border-pastel-blue/30 bg-white dark:border-dream-border"
        />
      </motion.div>
    </div>
  )
}
