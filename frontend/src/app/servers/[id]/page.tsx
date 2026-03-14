'use client'
import { useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import { metricsApi } from '@/lib/api'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { format } from 'date-fns'

export default function ServerDetailPage() {
  const params = useParams()
  const serverId = params.id as string
  const [metrics, setMetrics] = useState<any[]>([])

  useEffect(() => {
    metricsApi.get(serverId).then(res => {
      setMetrics(res.data.metrics.map((m: any) => ({
        ...m,
        time: format(new Date(m.timestamp), 'HH:mm'),
      })))
    }).catch(() => {})
  }, [serverId])

  return (
    <AppLayout title="サーバー詳細">
      <div className="space-y-6">
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white mb-4">📊 CPU / メモリ使用率</h2>
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={metrics}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="time" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #BDE0FE' }} />
              <Legend />
              <Line type="monotone" dataKey="cpu_percent" name="CPU%" stroke="#BDE0FE" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="memory_mb" name="メモリ(MB)" stroke="#FFC8DD" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white mb-4">👥 プレイヤー数推移</h2>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={metrics}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="time" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
              <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #BDE0FE' }} />
              <Line type="monotone" dataKey="player_count" name="プレイヤー数" stroke="#CDB4DB" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </AppLayout>
  )
}
