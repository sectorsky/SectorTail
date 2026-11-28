'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Metrics report launcher opening in-app HTML previews or downloading daily/weekly PDF reports.
 * JA: 日次および週次のメトリクスレポートをアプリ内 HTML プレビュー表示または PDF ダウンロードするボタンコンポーネント。
 */

import { useState } from 'react'
import { FileText, Download } from 'lucide-react'
import { AnimatePresence } from 'framer-motion'
import toast from 'react-hot-toast'
import { metricsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'
import ReportPreviewModal from './ReportPreviewModal'

export default function ReportButton({
  serverId,
  timezone,
}: {
  serverId: string
  timezone: string
}) {
  const { t, lang } = useI18n()
  const langCode = lang.split('_')[0]
  const [busyKey, setBusyKey] = useState<string | null>(null)
  const [preview, setPreview] = useState<{ kind: 'daily' | 'weekly'; html: string } | null>(null)

  async function openHtml(kind: 'daily' | 'weekly') {
    setBusyKey(`html:${kind}`)
    try {
      const res = await metricsApi.report(serverId, { kind, lang: langCode, tz: timezone })
      setPreview({ kind, html: String(res.data || '') })
    } catch {
      toast.error(t('analytics.report_failed'))
    } finally {
      setBusyKey(null)
    }
  }

  async function downloadPdf(kind: 'daily' | 'weekly') {
    setBusyKey(`pdf:${kind}`)
    try {
      const res = await metricsApi.reportPdf(serverId, { kind, lang: langCode, tz: timezone })
      const cd: string = res.headers?.['content-disposition'] || ''
      const match = /filename="?([^";]+)"?/.exec(cd)
      const filename = match?.[1] || `sectortail-${kind}-report-${serverId}.pdf`
      const url = URL.createObjectURL(res.data as Blob)
      const a = document.createElement('a')
      a.href = url
      a.download = filename
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
      toast.success(t('analytics.report_download_success'))
    } catch {
      toast.error(t('analytics.report_failed'))
    } finally {
      setBusyKey(null)
    }
  }

  const isBusy = busyKey !== null

  return (
    <>
      <div className="inline-flex flex-wrap items-center gap-1.5 text-xs">
        <span className="inline-flex items-center gap-1 font-bold text-gray-500 dark:text-gray-300">
          <FileText size={14} />
          {t('analytics.report_title')}:
        </span>
        {(['daily', 'weekly'] as const).map((kind) => (
          <span
            key={kind}
            className="inline-flex items-center overflow-hidden rounded-xl border-2 border-pastel-blue/40 bg-white shadow-sm dark:border-dream-border dark:bg-dream-surface"
          >
            <button
              type="button"
              disabled={isBusy}
              onClick={() => openHtml(kind)}
              title={t('analytics.report_format_html')}
              className="px-2.5 py-1 font-bold text-gray-700 hover:bg-pastel-blue/20 disabled:opacity-40 dark:text-gray-200 dark:hover:bg-dream-bg"
            >
              {kind === 'daily' ? t('analytics.report_daily') : t('analytics.report_weekly')} HTML
            </button>
            <button
              type="button"
              disabled={isBusy}
              onClick={() => downloadPdf(kind)}
              title={t('analytics.report_format_pdf')}
              className="border-l border-pastel-blue/30 px-2 py-1 font-bold text-gray-600 hover:bg-pastel-pink/25 disabled:opacity-40 dark:border-dream-border dark:text-gray-300 dark:hover:bg-dream-bg"
            >
              <span className="inline-flex items-center gap-1">
                <Download size={12} />
                PDF
              </span>
            </button>
          </span>
        ))}
        {isBusy && <LoadingSpinner hideText className="py-0 inline-block" />}
      </div>

      <AnimatePresence>
        {preview && (
          <ReportPreviewModal
            kind={preview.kind}
            html={preview.html}
            downloadingPdf={busyKey === `pdf:${preview.kind}`}
            onDownloadPdf={() => downloadPdf(preview.kind)}
            onClose={() => setPreview(null)}
          />
        )}
      </AnimatePresence>
    </>
  )
}
