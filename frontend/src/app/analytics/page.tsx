'use client'
import { useEffect, useState } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { serverApi, metricsApi } from '@/lib/api'
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer,
} from 'recharts'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'

/**
 * タイムスタンプを指定タイムゾーンでフォーマットする。
 *
 * 【修正: 監査ログと同一ロジック】
 * - new Date(iso) は ISO 8601 末尾に +00:00 が付いていれば UTC として正しく解釈する
 * - Intl.DateTimeFormat の timeZone オプションで変換するため二重変換は起きない
 * - undefined を渡すと "12月" 等が混入するため、表示する項目のみ明示的に指定する
 */
// [改修 i18n] 'ja-JP' ハードコードを廃止し、UI 言語由来のロケールを受け取る。
function formatMetricTime(
  iso: string,
  timezone: string,
  showDate: boolean,
  locale: string,
): string {
  if (!iso) return ''
  try {
    const opts: Intl.DateTimeFormatOptions = showDate
      ? { timeZone: timezone, month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }
      : { timeZone: timezone, hour: '2-digit', minute: '2-digit' }
    return new Intl.DateTimeFormat(locale, opts).format(new Date(iso))
  } catch {
    return iso
  }
}

export default function AnalyticsPage() {
  const { t, lang } = useI18n()
  // 'ja_JP' / 'en_US' 形式を BCP47 ('ja-JP' / 'en-US') に変換
  const locale = lang.replace('_', '-')
  const { timezone } = useAppSettings()
  const [servers, setServers] = useState<any[]>([])
  const [selectedServer, setSelectedServer] = useState<string>('')
  const [metrics, setMetrics] = useState<any[]>([])
  const [hours, setHours] = useState(24)

  useEffect(() => {
    serverApi.list().then(r => {
      setServers(r.data)
      if (r.data.length > 0) setSelectedServer(r.data[0].id)
    }).catch(() => {})
  }, [])

  useEffect(() => {
    if (!selectedServer) return
    const showDate = hours > 24
    metricsApi.get(selectedServer, hours).then(res => {
      setMetrics(res.data.metrics.map((m: any) => ({
        ...m,
        time: formatMetricTime(m.timestamp, timezone, showDate, locale),
      })))
    }).catch(() => {})
  }, [selectedServer, hours, timezone])

  const PERIODS = [
    { label: t('analytics.period_1h'),  value: 1   },
    { label: t('analytics.period_24h'), value: 24  },
    { label: t('analytics.period_7d'),  value: 168 },
    { label: t('analytics.period_30d'), value: 720 },
  ]

  return (
    <AppLayout title={t('analytics.title')}>
      <div className="space-y-6">
        {/* フィルタ行 */}
        <div className="flex items-center gap-4 flex-wrap">
          <select
            value={selectedServer}
            onChange={e => setSelectedServer(e.target.value)}
            className="px-4 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none"
          >
            {servers.map(s => <option key={s.id} value={s.id}>{s.display_name || s.name}</option>)}
          </select>
          <div className="flex gap-2">
            {PERIODS.map(({ label, value }) => (
              <button
                key={value}
                onClick={() => setHours(value)}
                className={`px-3 py-2 rounded-xl text-sm font-bold transition-colors ${
                  hours === value
                    ? 'bg-pastel-blue text-gray-700 shadow-btn'
                    : 'bg-white dark:bg-dream-surface text-gray-500 hover:bg-pastel-blue/20'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
          <span className="text-xs text-gray-400 font-semibold">📍 {timezone}</span>
        </div>

        {/* CPU */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white mb-4">{t('analytics.cpu')}</h2>
          <ResponsiveContainer width="100%" height={250}>
            <AreaChart data={metrics}>
              <defs>
                <linearGradient id="cpuGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%"  stopColor="#BDE0FE" stopOpacity={0.6} />
                  <stop offset="95%" stopColor="#BDE0FE" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="time" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} domain={[0, 100]} label={{ value: t('analytics.yaxis_label'), angle: -90, position: 'insideLeft', fontSize: 11 }} />
              {/*
                [不具合② 修正] ツールチップ系列名をハードコード 'CPU' から i18n キー 'analytics.cpu_label_short' に変更し、
                ツールチップ値が 100% 超えでも 100% にクランプして表示する。
              */}
              <Tooltip
                contentStyle={{ borderRadius: '12px' }}
                formatter={(v: any) => {
                  const n = Number(v)
                  const clamped = !Number.isFinite(n) ? 0 : Math.max(0, Math.min(100, n))
                  return [t('common.cpu_percent_pattern', { value: clamped.toFixed(1) }), t('analytics.cpu_label_short')]
                }}
              />
              <Area type="monotone" dataKey="cpu_percent" stroke="#BDE0FE" fill="url(#cpuGrad)" strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        {/* メモリ */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white mb-4">{t('analytics.memory')}</h2>
          <ResponsiveContainer width="100%" height={250}>
            <AreaChart data={metrics}>
              <defs>
                <linearGradient id="memGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%"  stopColor="#FFC8DD" stopOpacity={0.6} />
                  <stop offset="95%" stopColor="#FFC8DD" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="time" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip contentStyle={{ borderRadius: '12px' }} formatter={(v: any) => [`${Number(v).toFixed(0)}MB`, t('analytics.memory')]} />
              <Area type="monotone" dataKey="memory_mb" stroke="#FFC8DD" fill="url(#memGrad)" strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        {/* プレイヤー */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white mb-4">{t('analytics.players')}</h2>
          <ResponsiveContainer width="100%" height={200}>
            <AreaChart data={metrics}>
              <defs>
                <linearGradient id="playerGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%"  stopColor="#CDB4DB" stopOpacity={0.6} />
                  <stop offset="95%" stopColor="#CDB4DB" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="time" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
              <Tooltip contentStyle={{ borderRadius: '12px' }} />
              <Area type="monotone" dataKey="player_count" name={t('analytics.players')} stroke="#CDB4DB" fill="url(#playerGrad)" strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>
    </AppLayout>
  )
}
