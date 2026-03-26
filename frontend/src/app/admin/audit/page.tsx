'use client'
import { useEffect, useState } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { auditApi } from '@/lib/api'
import { ClipboardList, RefreshCw } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'

export default function AuditPage() {
  const { t } = useI18n()
  const { formatDateTZ, timezone } = useAppSettings()
  const [logs, setLogs]       = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const res = await auditApi.list(200)
      setLogs(res.data)
    } catch {} finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  // 監査アクションラベルをi18nから取得
  const getActionLabel = (action: string): string => {
    const key = `audit.actions.${action}`
    const val = t(key)
    // t() がキーをそのまま返した場合はアクション名をそのまま使う
    return val === key ? action : val
  }

  return (
    <AppLayout title={t('audit.title')}>
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <p className="text-sm text-gray-500 font-semibold">{logs.length} {t('audit.log_count')}</p>
            <span className="text-xs text-gray-400 font-semibold bg-gray-100 dark:bg-dream-surface px-2 py-0.5 rounded-full">
              📍 {timezone}
            </span>
          </div>
          <button
            onClick={load}
            className="p-2.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/30 shadow-sm"
            title={t('common.refresh')}
          >
            <RefreshCw size={16} className={`text-gray-500 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>

        <div className="card-puffy p-4">
          {loading ? (
            <div className="text-center py-10 text-gray-400">{t('common.loading')}</div>
          ) : logs.length === 0 ? (
            <div className="text-center py-10">
              <ClipboardList size={40} className="mx-auto mb-2 text-gray-300" />
              <p className="text-gray-400">{t('audit.no_logs')}</p>
            </div>
          ) : (
            <div className="space-y-1 overflow-y-auto max-h-[600px]">
              {logs.map(log => (
                <div
                  key={log.id}
                  className="flex items-start gap-3 px-4 py-3 hover:bg-pastel-blue/5 dark:hover:bg-dream-surface rounded-xl transition-colors"
                >
                  <div className="text-sm font-bold text-gray-700 dark:text-white min-w-[160px] flex-shrink-0">
                    {getActionLabel(log.action)}
                  </div>
                  <div className="flex-1 text-sm text-gray-500 dark:text-gray-400 min-w-0">
                    {log.target && (
                      <span className="font-semibold text-gray-600 dark:text-gray-300">{log.target}</span>
                    )}
                    {log.detail && (
                      <span className="ml-2 text-xs truncate">{log.detail}</span>
                    )}
                  </div>
                  <div className="text-xs text-gray-400 text-right flex-shrink-0">
                    <div>{log.ip_address}</div>
                    {/* タイムゾーン設定に従い表示 */}
                    <div className="font-semibold">{formatDateTZ(log.timestamp)}</div>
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
