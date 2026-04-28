'use client'
import { useEffect, useState, useCallback } from 'react'
import { Download, Search, Bell, CheckCircle2, AlertCircle, Loader2 } from 'lucide-react'
import { motion } from 'framer-motion'
import toast from 'react-hot-toast'

import AppLayout from '@/components/layout/AppLayout'
import { NotificationItem } from '@/components/NotificationCenter'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { notificationApi, serverApi } from '@/lib/api'

// 修正 (不具合 ②⑨):
//   通知一覧でも `i18n:<key>?<params>` 形式を翻訳し、
//   `__other__` 等のプロファイル内部キーを「その他」へ展開する。
const NOTIFICATION_LEGACY_OTHER = new Set(['その他', 'Other', 'Otros', '其他', '기타'])
function useTranslateNotifText() {
  const { t } = useI18n()
  return (raw: string): string => {
    if (!raw) return ''
    if (!raw.startsWith('i18n:')) return raw
    const body = raw.slice('i18n:'.length)
    const qIndex = body.indexOf('?')
    const key = qIndex >= 0 ? body.slice(0, qIndex) : body
    const params: Record<string, string | number> = {}
    if (qIndex >= 0) {
      try {
        const sp = new URLSearchParams(body.slice(qIndex + 1))
        sp.forEach((value, name) => { params[name] = value })
      } catch {}
    }
    const isOther = (v: any) => v === '__other__' || NOTIFICATION_LEGACY_OTHER.has(String(v ?? ''))
    if (isOther(params.profile_key) || isOther(params.profile)) {
      params.profile = t('backup.other_profile')
    }
    return t(key, params) || key
  }
}

export default function NotificationsPage() {
  const { t } = useI18n()
  const translateNotifText = useTranslateNotifText()
  const { formatDateTZ } = useAppSettings()
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [servers, setServers] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(true)
  const [filters, setFilters] = useState({ type: '', status: '', server_id: '', keyword: '' })

  const loadServers = useCallback(async () => {
    try {
      const res = await serverApi.list()
      setServers(res.data)
    } catch {}
  }, [])

  const loadNotifications = useCallback(async (isLoadMore = false, offsetOverride = 0) => {
    if (isLoadMore) setLoadingMore(true)
    else setLoading(true)

    try {
      const res = await notificationApi.list({ ...filters, limit: 50, offset: isLoadMore ? offsetOverride : 0 })
      if (isLoadMore) setNotifications((prev) => [...prev, ...res.data])
      else setNotifications(res.data)
      setHasMore(res.data.length === 50)
    } catch {
      toast.error(t('common.error'))
    } finally {
      setLoading(false)
      setLoadingMore(false)
    }
  }, [filters, t])

  useEffect(() => {
    loadServers()
  }, [loadServers])

  useEffect(() => {
    loadNotifications(false)
  }, [loadNotifications])

  const handleExport = async () => {
    try {
      const res = await notificationApi.export(filters)
      const url = window.URL.createObjectURL(new Blob([res.data]))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', 'notifications.csv')
      document.body.appendChild(link)
      link.click()
      link.remove()
    } catch {
      toast.error(t('common.error'))
    }
  }

  const getIcon = (status: string) => {
    switch (status) {
      case 'running': return <Loader2 size={16} className="animate-spin text-blue-400" />
      case 'success': return <CheckCircle2 size={16} className="text-green-500" />
      case 'failed': return <AlertCircle size={16} className="text-red-500" />
      default: return <Bell size={16} className="text-gray-400" />
    }
  }

  return (
    <AppLayout title={t('nav.notifications')}>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Bell size={20} className="text-pastel-pink" />
            <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('nav.notifications')}</h2>
          </div>
          <button onClick={handleExport} className="btn-puffy flex items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700">
            <Download size={16} /> {t('common.export')} CSV
          </button>
        </div>

        <div className="card-puffy flex flex-wrap gap-3 p-4">
          <div className="relative min-w-[200px] flex-1">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              value={filters.keyword}
              onChange={(e) => setFilters((f) => ({ ...f, keyword: e.target.value }))}
              placeholder={t('common.search')}
              className="w-full rounded-xl border-2 border-pastel-blue/40 py-2.5 pl-9 pr-4 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
            />
          </div>
          <select value={filters.type} onChange={(e) => setFilters((f) => ({ ...f, type: e.target.value }))} className="rounded-xl border-2 border-pastel-blue/40 px-4 py-2.5 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white">
            <option value="">{t('notifications.filter_all_types')}</option>
            <option value="backup">Backup</option>
            <option value="restore">Restore</option>
            <option value="schedule">Schedule</option>
            <option value="server">Server</option>
          </select>
          <select value={filters.status} onChange={(e) => setFilters((f) => ({ ...f, status: e.target.value }))} className="rounded-xl border-2 border-pastel-blue/40 px-4 py-2.5 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white">
            <option value="">{t('notifications.filter_all_status')}</option>
            <option value="running">Running</option>
            <option value="success">Success</option>
            <option value="failed">Failed</option>
          </select>
          <select value={filters.server_id} onChange={(e) => setFilters((f) => ({ ...f, server_id: e.target.value }))} className="rounded-xl border-2 border-pastel-blue/40 px-4 py-2.5 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white">
            <option value="">{t('notifications.filter_all_servers')}</option>
            {servers.map((server) => <option key={server.id} value={server.id}>{server.display_name || server.name}</option>)}
          </select>
        </div>

        <div className="card-puffy p-4">
          {loading ? (
            <div className="py-10 text-center text-gray-400">{t('common.loading')}</div>
          ) : notifications.length === 0 ? (
            <div className="py-10 text-center text-gray-400">
              <Bell size={40} className="mx-auto mb-2 opacity-30" />
              <p>{t('notifications.empty')}</p>
            </div>
          ) : (
            <div className="space-y-2">
              {notifications.map((notification) => (
                <motion.div key={notification.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex items-start gap-3 rounded-2xl bg-pastel-blue/10 p-4 dark:bg-dream-surface">
                  <div className="mt-1">{getIcon(notification.status)}</div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="truncate font-bold text-gray-800 dark:text-white">{translateNotifText(notification.title)}</h4>
                      <span className="whitespace-nowrap text-xs text-gray-400">{formatDateTZ(notification.created_at)}</span>
                    </div>
                    <p className="mt-1 break-all text-sm text-gray-600 dark:text-gray-300">{translateNotifText(notification.message)}</p>
                    {notification.detail && notification.detail !== '{}' && (
                      <div className="mt-2 rounded-xl bg-white/50 p-2 text-xs font-mono text-gray-500 break-all whitespace-pre-wrap dark:bg-black/20">
                        {notification.detail}
                      </div>
                    )}
                  </div>
                </motion.div>
              ))}
              {hasMore && (
                <button onClick={() => loadNotifications(true, notifications.length)} disabled={loadingMore} className="mt-4 w-full rounded-xl border-2 border-pastel-blue/30 py-3 font-bold text-gray-500 transition-colors hover:bg-pastel-blue/10">
                  {loadingMore ? t('common.loading') : t('notifications.load_more')}
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
