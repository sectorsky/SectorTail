'use client';

/**
 * EN: In-app notification center page listing alerts, announcements, and task completion notices.
 * JA: アラート、システムアナウンス、およびタスク完了通知を一覧表示する通知センターページ。
 */

import { useEffect, useMemo, useState, useCallback } from 'react'
import { Download, Search, Bell, CheckCircle2, AlertCircle, Ban, Loader2 } from 'lucide-react'
import { motion } from 'framer-motion'
import toast from 'react-hot-toast'

import AppLayout from '@/components/layout/AppLayout'
import {
  formatNotificationEta,
  parseNotificationDetail,
  resolveNotificationText,
  type NotificationItem,
} from '@/components/notifications/notificationHelpers'
import { NotificationServerBadge, NotificationTypeIcon } from '@/components/notifications/NotificationMetaBadges'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { notificationApi, serverApi } from '@/lib/api'

export default function NotificationsPage() {
  const { t } = useI18n()
  const translateNotifText = (raw: string) => resolveNotificationText(raw, t)
  const { formatDateTZ } = useAppSettings()
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [servers, setServers] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(true)
  const [filters, setFilters] = useState({ type: '', status: '', server_id: '', keyword: '' })

  const serverNameMap = useMemo(() => {
    const map: Record<string, string> = {}
    for (const s of servers) {
      if (s?.id) map[String(s.id)] = String(s.display_name || s.name || '')
    }
    return map
  }, [servers])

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
      case 'cancelling': return <Loader2 size={16} className="animate-spin text-amber-500" />
      case 'success': return <CheckCircle2 size={16} className="text-green-500" />
      case 'failed': return <AlertCircle size={16} className="text-red-500" />
      case 'cancelled': return <Ban size={16} className="text-gray-400" />
      default: return <Bell size={16} className="text-gray-400" />
    }
  }

  return (
    <AppLayout requiredPermission="menu.notifications.read" title={t('nav.notifications')}>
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
            <option value="backup">{t('notifications.type_backup')}</option>
            <option value="restore">{t('notifications.type_restore')}</option>
            <option value="schedule">{t('notifications.type_schedule')}</option>
            <option value="schedule_confirmation">{t('notifications.type_schedule_confirmation')}</option>
            <option value="schedule_suppressed">{t('notifications.type_schedule_suppressed')}</option>
            <option value="server">{t('notifications.type_server')}</option>
            <option value="server_auto_start">{t('notifications.type_server_auto_start')}</option>
            <option value="server_crash">{t('notifications.type_server_crash')}</option>
            <option value="file">{t('notifications.type_file')}</option>
            <option value="alert">{t('notifications.type_alert')}</option>
            <option value="import">{t('notifications.type_import')}</option>
          </select>
          <select value={filters.status} onChange={(e) => setFilters((f) => ({ ...f, status: e.target.value }))} className="rounded-xl border-2 border-pastel-blue/40 px-4 py-2.5 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white">
            <option value="">{t('notifications.filter_all_status')}</option>
            <option value="running">{t('notifications.status_running')}</option>
            <option value="cancelling">{t('notifications.status_cancelling')}</option>
            <option value="success">{t('notifications.status_success')}</option>
            <option value="failed">{t('notifications.status_failed')}</option>
            <option value="cancelled">{t('notifications.status_cancelled')}</option>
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
              {notifications.map((notification) => {
                const { sub, rest } = parseNotificationDetail(notification.detail || '')
                const showSub =
                  (notification.status === 'running' || notification.status === 'cancelling')
                  && typeof sub.sub_progress === 'number'
                const subLabelText = sub.sub_label_key
                  ? (t(sub.sub_label_key, sub.sub_label_params || {}) || sub.sub_label_key)
                  : ''
                const taskN = sub.task_index
                const taskM = sub.task_total
                const showTaskCount = typeof taskN === 'number' && typeof taskM === 'number' && taskM > 0
                const etaText = (notification.status === 'running' && typeof sub.sub_eta_seconds === 'number')
                  ? formatNotificationEta(sub.sub_eta_seconds, t)
                  : ''
                const resolvedServerName =
                  (notification.server_id && serverNameMap[notification.server_id])
                  || (typeof rest.server_name === 'string' ? rest.server_name : '')
                return (
                  <motion.div key={notification.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex items-start gap-3 rounded-2xl bg-pastel-blue/10 p-4 dark:bg-dream-surface">
                    <div className="mt-1 flex items-center gap-1.5">
                      <NotificationTypeIcon type={notification.type} />
                      {getIcon(notification.status)}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex min-w-0 flex-wrap items-center gap-2">
                          <h4 className="truncate font-bold text-gray-800 dark:text-white">{translateNotifText(notification.title)}</h4>
                          <NotificationServerBadge
                            serverId={notification.server_id}
                            serverName={resolvedServerName}
                            surfaceTone="nested"
                          />
                        </div>
                        <div className="flex shrink-0 items-center gap-2">
                          <span className="rounded-full bg-white/80 px-2 py-0.5 text-[10px] font-black uppercase text-gray-500 dark:bg-dream-bg dark:text-gray-300">
                            {t(`notifications.status_${notification.status}`)}
                          </span>
                          <span className="whitespace-nowrap text-xs text-gray-400">{formatDateTZ(notification.created_at)}</span>
                        </div>
                      </div>
                      <p className="mt-1 break-all text-sm text-gray-600 dark:text-gray-300">{translateNotifText(notification.message)}</p>

                      {/* 問題: メイン進捗 (全体) + サブ進捗 (現在タスク内部) */}
                      {(notification.status === 'running' || showSub) && (
                        <div className="mt-2 space-y-2">
                          <div className="space-y-1">
                            <div className="flex items-center justify-between text-[10px] font-bold text-gray-500 dark:text-gray-300">
                              <span>
                                {t('notifications.overall_progress')}
                                {showTaskCount && (
                                  <> · {t('notifications.task_count', { current: taskN, total: taskM })}</>
                                )}
                              </span>
                              <span>{notification.progress}%</span>
                            </div>
                            <div className="relative h-2 w-full overflow-hidden rounded-full bg-gray-100 dark:bg-dream-bg">
                              <div
                                className="h-full rounded-full bg-gradient-to-r from-pastel-blue to-pastel-pink transition-all"
                                style={{ width: `${Math.max(0, Math.min(100, notification.progress))}%` }}
                              />
                            </div>
                          </div>
                          {showSub && (
                            <div className="space-y-1">
                              <div className="flex items-center justify-between text-[10px] font-bold text-pink-500/80 dark:text-pink-300/80">
                                <span className="truncate">{subLabelText || t('notifications.current_task')}</span>
                                <span className="shrink-0 ml-2 flex items-center gap-2">
                                  {etaText && <span className="text-gray-400">{t('notifications.eta_label')}: {etaText}</span>}
                                  <span>{Math.max(0, Math.min(100, sub.sub_progress || 0))}%</span>
                                </span>
                              </div>
                              <div className="relative h-1.5 w-full overflow-hidden rounded-full bg-gray-100 dark:bg-dream-bg">
                                <div
                                  className="h-full rounded-full bg-gradient-to-r from-pastel-pink to-pastel-blue transition-all"
                                  style={{ width: `${Math.max(0, Math.min(100, sub.sub_progress || 0))}%` }}
                                />
                              </div>
                            </div>
                          )}
                        </div>
                      )}

                      {rest && Object.keys(rest).length > 0 && (
                        <div className="mt-2 rounded-xl bg-white/50 p-2 text-xs font-mono text-gray-500 break-all whitespace-pre-wrap dark:bg-black/20">
                          {JSON.stringify(rest, null, 2)}
                        </div>
                      )}
                    </div>
                  </motion.div>
                )
              })}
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
