'use client'
import { useEffect, useState } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { auditApi } from '@/lib/api'
import { formatDate } from '@/lib/utils'
import { ClipboardList, RefreshCw } from 'lucide-react'

const ACTION_LABELS: Record<string, string> = {
  login: '🔐 ログイン', server_create: '➕ サーバー作成', server_delete: '🗑️ サーバー削除',
  server_start: '▶️ 起動', server_stop: '⏹️ 停止', server_restart: '🔄 再起動',
  server_force_kill: '💀 強制終了', server_update: '✏️ 設定更新',
  backup_create: '💾 バックアップ作成', backup_restore: '♻️ リストア',
}

export default function AuditPage() {
  const [logs, setLogs] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const res = await auditApi.list(200)
      setLogs(res.data)
    } catch {} finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  return (
    <AppLayout title="監査ログ">
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <p className="text-sm text-gray-500 font-semibold">{logs.length} 件のログ</p>
          <button onClick={load} className="p-2.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/30 shadow-sm">
            <RefreshCw size={16} className="text-gray-500" />
          </button>
        </div>

        <div className="card-puffy p-4">
          {loading ? (
            <div className="text-center py-10 text-gray-400">読み込み中...</div>
          ) : logs.length === 0 ? (
            <div className="text-center py-10">
              <ClipboardList size={40} className="mx-auto mb-2 text-gray-300" />
              <p className="text-gray-400">ログがありません</p>
            </div>
          ) : (
            <div className="space-y-1 overflow-y-auto max-h-[600px]">
              {logs.map(log => (
                <div key={log.id} className="flex items-start gap-4 px-4 py-3 hover:bg-pastel-blue/5 dark:hover:bg-dream-surface rounded-xl transition-colors">
                  <div className="text-sm font-bold text-gray-700 dark:text-white min-w-[160px]">
                    {ACTION_LABELS[log.action] || log.action}
                  </div>
                  <div className="flex-1 text-sm text-gray-500 dark:text-gray-400">
                    {log.target && <span className="font-semibold text-gray-600 dark:text-gray-300">{log.target}</span>}
                    {log.detail && <span className="ml-2 text-xs">{log.detail}</span>}
                  </div>
                  <div className="text-xs text-gray-400 text-right">
                    <div>{log.ip_address}</div>
                    <div>{formatDate(log.timestamp)}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
