'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: In-app notification center page unified with NotificationCardItem inline actions and collapsible details.
 * JA: NotificationCardItem と共通インライン承認操作・折りたたみ詳細表示を備えた通知センター一覧ページ。
 */

import { useEffect, useMemo, useState, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { Download, Search, Bell, CheckCircle2, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import AppLayout from '@/components/layout/AppLayout'
import NotificationCardItem from '@/components/notifications/NotificationCardItem'
import { parseNotificationDetail, type NotificationItem } from '@/components/notifications/notificationHelpers'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useNotificationActions } from '@/hooks/useNotificationActions'
import { notificationApi, serverApi } from '@/lib/api'
import { clearFinishedNotifications, markAllNotificationsRead, markNotificationRead } from '@/lib/notificationStore'
import { extractErrorMessage, translateKeySafe } from '@/lib/utils'

const NOTIFICATION_TYPES = [
  'backup', 'restore', 'automation', 'automation_confirmation', 'automation_skipped',
  'server', 'server_auto_start', 'server_crash', 'world_reset', 'file', 'alert', 'import',
] as const
const NOTIFICATION_STATUSES = ['running', 'cancelling', 'success', 'failed', 'cancelled'] as const

export default function NotificationsPage() {
  const { t, lang } = useI18n()
  const { user } = useAuth()
  const router = useRouter()
  const { formatDateTZ } = useAppSettings()
  const actions = useNotificationActions(t)
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [servers, setServers] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(true)
  const [filters, setFilters] = useState({ type: '', status: '', server_id: '', keyword: '' })
  const [confirmClearOpen, setConfirmClearOpen] = useState(false)
  const [clearingFinished, setClearingFinished] = useState(false)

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

  useEffect(() => { loadServers() }, [loadServers])
  useEffect(() => { loadNotifications(false) }, [loadNotifications])

  const handleExport = async () => {
    let url = ''
    try {
      const res = await notificationApi.export({ ...filters, lang })
      url = window.URL.createObjectURL(new Blob([res.data]))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', 'notifications.csv')
      document.body.appendChild(link)
      link.click()
      link.remove()
    } catch {
      toast.error(t('common.error'))
    } finally {
      if (url) window.URL.revokeObjectURL(url)
    }
  }

  const unreadCount = useMemo(() => notifications.filter((n) => !n.is_read).length, [notifications])
  const canDeleteNotif = useCallback((n: NotificationItem) => (
    (n.status === 'success' || n.status === 'failed' || n.status === 'cancelled')
    && (user?.role === 'admin' || (Boolean(n.user_id) && n.user_id === user?.id))
  ), [user?.id, user?.role])
  const clearableCount = useMemo(() => notifications.filter(canDeleteNotif).length, [notifications, canDeleteNotif])

  const handleMarkRead = (id: string) => {
    setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)))
    void markNotificationRead(id)
  }

  const handleMarkAllRead = async () => {
    await markAllNotificationsRead()
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })))
  }

  const handleClearFinished = async () => {
    setClearingFinished(true)
    try {
      const params: Record<string, string> = {}
      if (filters.type) params.type = filters.type
      if (filters.status) params.status = filters.status
      if (filters.server_id) params.server_id = filters.server_id
      if (filters.keyword) params.keyword = filters.keyword
      const deleted = await clearFinishedNotifications(params)
      toast.success(t('notifications.cleared_count_toast', { count: deleted }))
      setConfirmClearOpen(false)
      await loadNotifications(false)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('notifications.delete_failed'), t))
    } finally {
      setClearingFinished(false)
    }
  }

  return (
    <AppLayout requiredPermission="menu.notifications.read" title={t('nav.notifications')} maxWidth="narrow">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Bell size={20} className="text-pastel-pink" />
            <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('nav.notifications')}</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={() => void handleMarkAllRead()}
                className="btn-puffy flex items-center gap-1.5 px-4 py-2 text-sm font-bold text-pastel-blue dark:text-dream-neon-blue"
              >
                <CheckCircle2 size={16} /> {t('notifications.mark_all_read')}
              </button>
            )}
            {clearableCount > 0 && (
              <button
                type="button"
                onClick={() => setConfirmClearOpen(true)}
                className="btn-puffy flex items-center gap-1.5 px-4 py-2 text-sm font-bold text-red-600 dark:text-red-300"
              >
                <Trash2 size={16} /> {t('notifications.clear_finished')}
              </button>
            )}
            <button onClick={handleExport} className="btn-puffy flex items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700 dark:text-white">
              <Download size={16} /> {t('common.export')} CSV
            </button>
          </div>
        </div>

        <div className="card-puffy grid grid-cols-1 gap-2.5 p-4 sm:grid-cols-2 lg:grid-cols-12">
          <div className="relative sm:col-span-2 lg:col-span-4">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              value={filters.keyword}
              onChange={(e) => setFilters((f) => ({ ...f, keyword: e.target.value }))}
              placeholder={t('common.search')}
              className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white/90 py-2.5 pl-9 pr-4 text-sm focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
            />
          </div>
          <select value={filters.type} onChange={(e) => setFilters((f) => ({ ...f, type: e.target.value }))} className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white/90 px-3.5 py-2.5 text-sm focus:border-pastel-blue focus:outline-none lg:col-span-3 dark:border-dream-border dark:bg-dream-surface dark:text-white">
            <option value="">{t('notifications.filter_all_types')}</option>
            {NOTIFICATION_TYPES.map((tp) => <option key={tp} value={tp}>{translateKeySafe(t, `notifications.type_${tp}`, tp)}</option>)}
          </select>
          <select value={filters.status} onChange={(e) => setFilters((f) => ({ ...f, status: e.target.value }))} className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white/90 px-3.5 py-2.5 text-sm focus:border-pastel-blue focus:outline-none lg:col-span-2 dark:border-dream-border dark:bg-dream-surface dark:text-white">
            <option value="">{t('notifications.filter_all_status')}</option>
            {NOTIFICATION_STATUSES.map((st) => <option key={st} value={st}>{t(`notifications.status_${st}`)}</option>)}
          </select>
          <select value={filters.server_id} onChange={(e) => setFilters((f) => ({ ...f, server_id: e.target.value }))} className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white/90 px-3.5 py-2.5 text-sm focus:border-pastel-blue focus:outline-none lg:col-span-3 dark:border-dream-border dark:bg-dream-surface dark:text-white">
            <option value="">{t('notifications.filter_all_servers')}</option>
            {servers.map((server) => <option key={server.id} value={server.id}>{server.display_name || server.name}</option>)}
          </select>
        </div>

        <div className="card-puffy p-4">
          {loading ? (
            <LoadingSpinner className="py-10" />
          ) : notifications.length === 0 ? (
            <div className="py-10 text-center text-gray-400">
              <Bell size={40} className="mx-auto mb-2 opacity-30" />
              <p>{t('notifications.empty')}</p>
            </div>
          ) : (
            <div className="space-y-3">
              {notifications.map((notif) => {
                const { rest: meta } = parseNotificationDetail(notif.detail || '')
                const cid = typeof meta.confirmation_id === 'string' ? meta.confirmation_id : ''
                const incId = typeof meta.incident_id === 'string' ? meta.incident_id : ''
                const detailOpen = actions.expandedDetails.has(notif.id)
                return (
                  <NotificationCardItem
                    key={notif.id}
                    notif={notif}
                    layout="page"
                    timestampLabel={formatDateTZ(notif.created_at)}
                    serverLabel={notif.server_id ? serverNameMap[notif.server_id] : undefined}
                    detailExpanded={detailOpen}
                    isCancelling={actions.cancellingIds.has(notif.id)}
                    decidedConfirmation={cid ? actions.decidingConfirmationIds[cid] : undefined}
                    isDecidingConfirmation={cid ? actions.decidingBusyIds.has(cid) : false}
                    decidedProposal={incId ? actions.decidedProposalIds[incId] : undefined}
                    isDecidingProposal={incId ? actions.decidingProposalBusyIds.has(incId) : false}
                    isRetrying={actions.retryingIds.has(notif.id)}
                    canDelete={canDeleteNotif(notif)}
                    isDeleting={actions.deletingIds.has(notif.id)}
                    t={t}
                    onToggleDetail={() => actions.toggleDetail(notif.id)}
                    onMarkRead={() => handleMarkRead(notif.id)}
                    onCancel={() => void actions.handleCancel(notif)}
                    onConfirmationDecision={(c, ok) => void actions.handleConfirmationDecision(c, ok)}
                    onProposalDecision={(i, d, a) => void actions.handleProposalDecision(i, d, a)}
                    onRetry={(rest) => void actions.handleRetry(notif, rest)}
                    onDelete={() => void actions.handleDelete(notif, (removedId) => {
                      setNotifications((prev) => prev.filter((item) => item.id !== removedId))
                    })}
                    onNavigate={(href) => router.push(href)}
                    onClose={() => {}}
                  />
                )
              })}
              {hasMore && (
                <button
                  onClick={() => loadNotifications(true, notifications.length)}
                  disabled={loadingMore}
                  className="mt-4 w-full rounded-xl border-2 border-pastel-blue/30 py-3 font-bold text-gray-500 transition-colors hover:bg-pastel-blue/10 disabled:opacity-50 disabled:cursor-not-allowed dark:border-dream-border dark:text-gray-300"
                >
                  {loadingMore ? t('common.loading') : t('notifications.load_more')}
                </button>
              )}
            </div>
          )}
        </div>
      </div>
      <ConfirmActionModal
        open={confirmClearOpen}
        tone="danger"
        title={t('notifications.clear_finished_confirm_title')}
        description={t('notifications.clear_finished_confirm_desc')}
        confirmLabel={t('notifications.clear_finished')}
        loading={clearingFinished}
        onCancel={() => setConfirmClearOpen(false)}
        onConfirm={handleClearFinished}
      />
    </AppLayout>
  )
}
