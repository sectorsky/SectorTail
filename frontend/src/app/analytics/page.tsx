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

export default function AnalyticsPage() {
  const { t } = useI18n()
  const { formatDateTZ, timezone } = useAppSettings()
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
    metricsApi.get(selectedServer, hours).then(res => {
      const showDate = hours > 24
      setMetrics(res.data.metrics.map((m: any) => ({
        ...m,
        // 監査ログと同一の formatDateTZ を使用（タイムゾーン二重変換を防止）
        time: formatDateTZ(m.timestamp, {
          timeZone: timezone,
          month:  '2-digit',
          day:    '2-digit',
          hour:   '2-digit',
          minute: '2-digit',
          ...(showDate ? {} : { month: undefined, day: undefined }),
        }),
      })))
    }).catch(() => {})
  }, [selectedServer, hours, timezone, formatDateTZ])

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
              <YAxis tick={{ fontSize: 11 }} domain={[0, 100]} />
              <Tooltip contentStyle={{ borderRadius: '12px' }} formatter={(v: any) => [`${Number(v).toFixed(1)}%`, 'CPU']} />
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
