'use client'
/**
 * [第4回追加: 監査 Phase2 / 改修5] アラートのインシデント履歴画面。
 *
 * - open / acknowledged / in_progress / resolved / suppressed の状態フィルタ。
 * - 発生時刻・復旧時刻は UTC 保存値をユーザーの表示タイムゾーン (Intl) で表示。
 * - 権限不足 / エラー / 空状態を i18n キーで明示する (改修9)。
 */
import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { AlertTriangle, BellRing } from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import { alertApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { extractErrorMessage, langToBcp47 } from '@/lib/utils'

const STATUSES = ['', 'open', 'acknowledged', 'in_progress', 'resolved', 'suppressed'] as const

export default function AlertIncidentsPage() {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const [status, setStatus] = useState<string>('')
  const [items, setItems] = useState<any[]>([])
  const [total, setTotal] = useState(0)
  const [view, setView] = useState<'loading' | 'ready' | 'empty' | 'error'>('loading')
  const [error, setError] = useState('')

  const fmt = (iso: string | null) => {
    if (!iso) return '—'
    try {
      return new Intl.DateTimeFormat(locale, {
        timeZone: timezone, month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit', second: '2-digit',
      }).format(new Date(iso))
    } catch { return iso }
  }

  const load = useCallback(async () => {
    setView('loading')
    try {
      const res = await alertApi.listIncidents(status ? { status } : {})
      setItems(res.data.incidents || [])
      setTotal(res.data.total || 0)
      setView((res.data.incidents || []).length === 0 ? 'empty' : 'ready')
    } catch (e) {
      setView('error')
      setError(extractErrorMessage(e, t('alerts.error_load'), t))
    }
  }, [status, t])

  useEffect(() => { load() }, [load])

  const sevColor: Record<string, string> = {
    info: 'bg-pastel-blue text-gray-700',
    warning: 'bg-pastel-yellow text-gray-700',
    critical: 'bg-red-200 text-red-800',
  }
  const statusColor: Record<string, string> = {
    open: 'text-red-500', acknowledged: 'text-amber-500', in_progress: 'text-blue-500',
    resolved: 'text-green-500', suppressed: 'text-gray-400',
  }

  return (
    <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.title_incidents')}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
            <AlertTriangle size={22} /> {t('alerts.title_incidents')}
            <span className="text-sm font-bold text-gray-400">({total})</span>
          </h1>
          <Link href="/alerts" className="ml-auto flex items-center gap-1 rounded-xl bg-white px-3 py-2 text-sm font-bold text-gray-600 shadow-btn dark:bg-dream-surface dark:text-gray-300">
            <BellRing size={16} /> {t('alerts.title_rules')}
          </Link>
        </div>

        <div className="flex flex-wrap gap-2" role="group" aria-label={t('alerts.status_filter')}>
          {STATUSES.map(s => (
            <button
              key={s || 'all'}
              onClick={() => setStatus(s)}
              aria-pressed={status === s}
              className={`rounded-full px-3 py-1.5 text-xs font-bold ${
                status === s ? 'bg-pastel-blue text-gray-700' : 'bg-white text-gray-500 dark:bg-dream-surface'
              }`}
            >
              {s === '' ? t('alerts.all_statuses') : t(`alerts.status_${s}`)}
            </button>
          ))}
        </div>

        {view === 'loading' && <p className="text-sm font-semibold text-gray-400">{t('common.loading')}</p>}
        {view === 'error' && <div className="card-puffy p-6 text-center text-sm font-bold text-red-500" role="alert">{error}</div>}
        {view === 'empty' && (
          <div className="card-puffy p-10 text-center">
            <p className="font-black text-gray-500 dark:text-gray-300">{t('alerts.empty_incidents')}</p>
            <p className="mt-1 text-sm text-gray-400">{t('alerts.empty_incidents_desc')}</p>
          </div>
        )}
        {view === 'ready' && (
          <div className="space-y-3">
            {items.map(inc => (
              <Link key={inc.id} href={`/alerts/incidents/${inc.id}`} className="card-puffy flex flex-wrap items-center gap-3 p-4 transition-shadow hover:shadow-lg">
                <span className={`rounded-full px-2 py-0.5 text-[11px] font-black ${sevColor[inc.severity] || sevColor.warning}`}>
                  {t(`alerts.severity_${inc.severity}`)}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-black text-gray-800 dark:text-white">
                    {inc.server_name || inc.server_id} — {t(`alerts.metric_${inc.metric}`)}
                  </p>
                  <p className="text-xs font-semibold text-gray-400">
                    {t('alerts.fired_at')}: {fmt(inc.fired_at)}
                    {inc.resolved_at && ` / ${t('alerts.resolved_at')}: ${fmt(inc.resolved_at)}`}
                    {inc.fire_value != null && ` / ${t('alerts.value')}: ${inc.fire_value}`}
                  </p>
                </div>
                <span className={`text-xs font-black ${statusColor[inc.status] || ''}`}>
                  {t(`alerts.status_${inc.status}`)}
                </span>
              </Link>
            ))}
          </div>
        )}
      </div>
    </AppLayout>
  )
}
