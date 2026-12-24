'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Makes the daily and weekly reports of one server, to view on the page or to save as PDF.
 * JA: 1 台のサーバーの 1 日分・1 週間分のレポートを作り、画面で見るか PDF で保存する。
 */
import { useState, type ReactNode } from 'react'
import { Download, FileText, type LucideIcon } from 'lucide-react'
import toast from 'react-hot-toast'
import ReportPreviewModal from '@/components/metrics/ReportPreviewModal'
import { useI18n } from '@/contexts/I18nContext'
import { metricsApi } from '@/lib/api'

type ReportKind = 'daily' | 'weekly'

interface ReportChoice {
  key: string
  label: string
  icon: LucideIcon
  onSelect: () => void
}

interface ReportOptions {
  serverId: string
  timezone: string
  /** EN: After a report was saved or its preview was closed. JA: レポートを保存したとき、または表示を閉じたときに呼ぶ。 */
  onDone?: () => void
}

export function useReport({ serverId, timezone, onDone }: ReportOptions): { busy: boolean; choices: ReportChoice[]; preview: ReactNode } {
  const { t, lang } = useI18n()
  const langCode = lang.split('_')[0]
  const [busyKey, setBusyKey] = useState<string | null>(null)
  const [shown, setShown] = useState<{ kind: ReportKind; html: string } | null>(null)

  async function openHtml(kind: ReportKind) {
    setBusyKey(`html:${kind}`)
    try {
      const res = await metricsApi.report(serverId, { kind, lang: langCode, tz: timezone })
      setShown({ kind, html: String(res.data || '') })
    } catch {
      toast.error(t('analytics.report_failed'))
    } finally {
      setBusyKey(null)
    }
  }

  async function downloadPdf(kind: ReportKind): Promise<boolean> {
    setBusyKey(`pdf:${kind}`)
    try {
      const res = await metricsApi.reportPdf(serverId, { kind, lang: langCode, tz: timezone })
      const cd: string = res.headers?.['content-disposition'] || ''
      const match = /filename="?([^";]+)"?/.exec(cd)
      const url = URL.createObjectURL(res.data as Blob)
      const a = document.createElement('a')
      a.href = url
      a.download = match?.[1] || `sectortail-${kind}-report-${serverId}.pdf`
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
      toast.success(t('analytics.report_download_success'))
      return true
    } catch {
      toast.error(t('analytics.report_failed'))
      return false
    } finally {
      setBusyKey(null)
    }
  }
  const saveAndFinish = async (kind: ReportKind) => {
    if (await downloadPdf(kind)) onDone?.()
  }

  return {
    busy: busyKey !== null,
    choices: [
      { key: 'daily', label: t('analytics.report_view_daily'), icon: FileText, onSelect: () => void openHtml('daily') },
      { key: 'weekly', label: t('analytics.report_view_weekly'), icon: FileText, onSelect: () => void openHtml('weekly') },
      { key: 'daily-pdf', label: t('analytics.report_pdf_daily'), icon: Download, onSelect: () => void saveAndFinish('daily') },
      { key: 'weekly-pdf', label: t('analytics.report_pdf_weekly'), icon: Download, onSelect: () => void saveAndFinish('weekly') },
    ],
    preview: shown && (
      <ReportPreviewModal
        kind={shown.kind}
        html={shown.html}
        downloadingPdf={busyKey === `pdf:${shown.kind}`}
        onDownloadPdf={() => void downloadPdf(shown.kind)}
        onClose={() => {
          setShown(null)
          onDone?.()
        }}
      />
    ),
  }
}
