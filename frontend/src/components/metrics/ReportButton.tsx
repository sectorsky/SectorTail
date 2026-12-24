'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Daily and weekly reports, shown on the page or downloaded as PDF.
 * JA: 1 日分・1 週間分のレポート。画面で見るか、PDF で保存する。
 */
import { useState } from 'react'
import { Download, FileText } from 'lucide-react'
import toast from 'react-hot-toast'
import ReportPreviewModal from '@/components/metrics/ReportPreviewModal'
import ActionMenu from '@/components/ui/ActionMenu'
import { useI18n } from '@/contexts/I18nContext'
import { metricsApi } from '@/lib/api'

export default function ReportButton({ serverId, timezone }: { serverId: string; timezone: string }) {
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

  const busy = busyKey !== null

  return (
    <>
      <ActionMenu
        showLabel
        label={busy ? t('analytics.report_preparing') : t('analytics.report_title')}
        items={[
          { key: 'daily', label: t('analytics.report_view_daily'), icon: FileText, onSelect: () => void openHtml('daily'), disabled: busy },
          { key: 'weekly', label: t('analytics.report_view_weekly'), icon: FileText, onSelect: () => void openHtml('weekly'), disabled: busy },
          { key: 'daily-pdf', label: t('analytics.report_pdf_daily'), icon: Download, onSelect: () => void downloadPdf('daily'), disabled: busy },
          { key: 'weekly-pdf', label: t('analytics.report_pdf_weekly'), icon: Download, onSelect: () => void downloadPdf('weekly'), disabled: busy },
        ]}
      />
      {preview && (
        <ReportPreviewModal
          kind={preview.kind}
          html={preview.html}
          downloadingPdf={busyKey === `pdf:${preview.kind}`}
          onDownloadPdf={() => void downloadPdf(preview.kind)}
          onClose={() => setPreview(null)}
        />
      )}
    </>
  )
}
