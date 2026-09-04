'use client'
/**
 * [第5回追加: 監査 Phase4 / 改修5] 日次・週次レポートボタン。
 *
 * バックエンドが生成する自己完結 HTML (稼働率 / 傾向 / アラート / 欠測率 /
 * 容量推移) を新しいタブで開く。文言は ja/en、日時は表示タイムゾーンに従う。
 * 失敗・権限不足を i18n メッセージで表示する。
 */
import { useState } from 'react'
import { getApiBase } from '@/lib/api'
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
  const [failed, setFailed] = useState(false)

  async function open(kind: 'daily' | 'weekly') {
    setFailed(false)
    try {
      // 認証ヘッダ付きで取得するため fetch → Blob → object URL で開く。
      const params = new URLSearchParams({
        kind, lang: lang.split('_')[0], tz: timezone,
      })
      const res = await fetch(
        `${getApiBase()}/api/metrics/${serverId}/report?${params}`,
        { headers: { Authorization: `Bearer ${Cookies.get('token') || ''}` } },
      )
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const html = await res.text()
      const url = URL.createObjectURL(new Blob([html], { type: 'text/html' }))
      window.open(url, '_blank', 'noopener')
    } catch {
      setFailed(true)
    }
  }

  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="font-semibold text-gray-500">{t('analytics.report_title')}</span>
      <button onClick={() => open('daily')}
        className="px-3 py-1.5 rounded-xl bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-200 font-bold border-2 border-pastel-blue/40">
        {t('analytics.report_daily')}
      </button>
      <button onClick={() => open('weekly')}
        className="px-3 py-1.5 rounded-xl bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-200 font-bold border-2 border-pastel-blue/40">
        {t('analytics.report_weekly')}
      </button>
      {failed && <span role="status" className="text-red-500 font-semibold">{t('analytics.report_failed')}</span>}
    </div>
  )
}
