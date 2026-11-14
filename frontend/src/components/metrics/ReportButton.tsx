'use client'

/**
 * EN: Report generation button initiating on-demand HTML viewing or native PDF report download.
 * JA: HTML 表示またはネイティブ PDF 形式での定期メトリクスレポート出力を実行するボタンコンポーネント。
 */

import { useState } from 'react'
import { getApiBase, metricsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import Cookies from 'js-cookie'

export default function ReportButton({
  serverId,
  timezone,
}: {
  serverId: string
  timezone: string
}) {
  const { t, lang } = useI18n()
  const [loadingKind, setLoadingKind] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState('')

  async function openHtml(kind: 'daily' | 'weekly') {
    setErrorMsg('')
    try {
      // 認証ヘッダ付きで取得するため fetch → Blob → object URL で開く。
      const params = new URLSearchParams({
        kind,
        lang: lang.split('_')[0],
        tz: timezone,
        format: 'html',
      })
      const token = Cookies.get('token')
      const res = await fetch(
        `${getApiBase()}/api/metrics/${encodeURIComponent(serverId)}/report?${params}`,
        token ? { headers: { Authorization: `Bearer ${token}` } } : {},
      )
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const html = await res.text()
      const url = URL.createObjectURL(new Blob([html], { type: 'text/html' }))
      window.open(url, '_blank', 'noopener')
      setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch {
      setErrorMsg(t('analytics.report_failed'))
    }
  }

  async function downloadPdf(kind: 'daily' | 'weekly') {
    setErrorMsg('')
    setLoadingKind(kind)
    try {
      const res = await metricsApi.reportPdf(serverId, {
        kind,
        lang: lang.split('_')[0],
        tz: timezone,
      })
      const cd: string = res.headers?.['content-disposition'] || ''
      const m = /filename="?([^";]+)"?/.exec(cd)
      const filename = m?.[1] || `report_${serverId}_${kind}.pdf`
      const url = URL.createObjectURL(res.data as Blob)
      const a = document.createElement('a')
      a.href = url
      a.download = filename
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    } catch (e: any) {
      setErrorMsg(t('analytics.report_failed'))
    } finally {
      setLoadingKind(null)
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2 text-xs">
      <span className="font-semibold text-gray-500 dark:text-gray-400">{t('analytics.report_title')}:</span>

      {/* 日次レポート (HTML / PDF) */}
      <div className="inline-flex rounded-xl shadow-sm border-2 border-pastel-blue/40 dark:border-dream-border overflow-hidden">
        <button
          onClick={() => openHtml('daily')}
          className="px-2.5 py-1 bg-white dark:bg-dream-surface text-gray-700 dark:text-gray-200 font-bold hover:bg-pastel-blue/20 dark:hover:bg-dream-border transition-colors border-r border-pastel-blue/30"
          title={`${t('analytics.report_daily')} (${t('analytics.report_format_html')})`}
        >
          {t('analytics.report_daily')} HTML
        </button>
        <button
          onClick={() => downloadPdf('daily')}
          disabled={loadingKind === 'daily'}
          className="px-2.5 py-1 bg-pastel-blue/40 dark:bg-dream-surface text-gray-700 dark:text-gray-200 font-bold hover:bg-pastel-blue/60 transition-colors disabled:opacity-50 flex items-center gap-1"
          title={`${t('analytics.report_daily')} (${t('analytics.report_format_pdf')})`}
        >
          {loadingKind === 'daily' ? (
            <div className="h-3 w-3 border-2 border-gray-600/30 border-t-gray-600 rounded-full animate-spin" />
          ) : (
            'PDF'
          )}
        </button>
      </div>

      {/* 週次レポート (HTML / PDF) */}
      <div className="inline-flex rounded-xl shadow-sm border-2 border-pastel-blue/40 dark:border-dream-border overflow-hidden">
        <button
          onClick={() => openHtml('weekly')}
          className="px-2.5 py-1 bg-white dark:bg-dream-surface text-gray-700 dark:text-gray-200 font-bold hover:bg-pastel-blue/20 dark:hover:bg-dream-border transition-colors border-r border-pastel-blue/30"
          title={`${t('analytics.report_weekly')} (${t('analytics.report_format_html')})`}
        >
          {t('analytics.report_weekly')} HTML
        </button>
        <button
          onClick={() => downloadPdf('weekly')}
          disabled={loadingKind === 'weekly'}
          className="px-2.5 py-1 bg-pastel-blue/40 dark:bg-dream-surface text-gray-700 dark:text-gray-200 font-bold hover:bg-pastel-blue/60 transition-colors disabled:opacity-50 flex items-center gap-1"
          title={`${t('analytics.report_weekly')} (${t('analytics.report_format_pdf')})`}
        >
          {loadingKind === 'weekly' ? (
            <div className="h-3 w-3 border-2 border-gray-600/30 border-t-gray-600 rounded-full animate-spin" />
          ) : (
            'PDF'
          )}
        </button>
      </div>

      {errorMsg && (
        <span role="status" className="text-red-500 dark:text-dream-neon-pink font-semibold">
          {errorMsg}
        </span>
      )}
    </div>
  )
}
