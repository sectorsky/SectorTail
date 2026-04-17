'use client'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

interface Props {
  metrics: any[]
  t: (key: string, params?: Record<string, string | number>) => string
}

export default function ServerMetricsPanel({ metrics, t }: Props) {
  return (
    <div className="card-puffy p-6">
      <h3 className="mb-4 font-black text-gray-800 dark:text-white">{t('server_detail.metrics_title')}</h3>
      {metrics.length === 0 ? (
        <div className="py-10 text-center text-sm text-gray-400">{t('server_detail.metrics_empty')}</div>
      ) : (
        <ResponsiveContainer width="100%" height={240}>
          <LineChart data={metrics}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis dataKey="time" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} />
            <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #BDE0FE' }} />
            <Legend />
            <Line type="monotone" dataKey="cpu_percent" name={t('server_detail.metrics_cpu')} stroke="#BDE0FE" strokeWidth={2} dot={false} />
            <Line type="monotone" dataKey="memory_mb" name={t('server_detail.metrics_memory')} stroke="#FFC8DD" strokeWidth={2} dot={false} />
            <Line type="monotone" dataKey="player_count" name={t('server_detail.metrics_players')} stroke="#CDB4DB" strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  )
}
