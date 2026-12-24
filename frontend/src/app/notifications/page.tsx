'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: In-app notification center page unified with NotificationCardItem inline actions and collapsible details.
 * JA: NotificationCardItem と共通インライン承認操作・折りたたみ詳細表示を備えた通知センター一覧ページ。
 */

import { useEffect, useMemo, useState, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { Download, MailOpen, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import AppLayout from '@/components/layout/AppLayout'
import NoticeTabs from '@/components/layout/NoticeTabs'
import ActionMenu from '@/components/ui/ActionMenu'
import EmptyState from '@/components/ui/EmptyState'
import PageIntro from '@/components/ui/PageIntro'
import NotificationFilters, { type NotificationFilterValue } from '@/components/notifications/NotificationFilters'
import NotificationCardItem from '@/components/notifications/NotificationCardItem'
import { parseNotificationDetail, type NotificationItem } from '@/components/notifications/notificationHelpers'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useNotificationActions } from '@/hooks/useNotificationActions'
import { notificationApi, serverApi } from '@/lib/api'
import { clearFinishedNotifications, markAllNotificationsRead, markNotificationRead } from '@/lib/notificationStore'
import { extractErrorMessage, langToBcp47 } from '@/lib/utils'

const DAY_MS = 86_400_000
const DAY_FORMAT: Intl.DateTimeFormatOptions = { year: undefined, month: 'long', day: 'numeric', weekday: 'short', hour: undefined, minute: undefined, second: undefined }
const TIME_FORMAT: Intl.DateTimeFormatOptions = { year: undefined, month: undefined, day: undefined, second: undefined }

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
  const [filters, setFilters] = useState<NotificationFilterValue>({ type: '', status: '', server_id: '', keyword: '' })
  const [confirmClearOpen, setConfirmClearOpen] = useState(false)
  const [clearingFinished, setClearingFinished] = useState(false)
  const [nearDays, setNearDays] = useState<Record<string, string>>({})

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
    const relative = new Intl.RelativeTimeFormat(langToBcp47(lang), { numeric: 'auto' })
    setNearDays(Object.fromEntries([0, 1].map((ago) => [
      formatDateTZ(new Date(Date.now() - ago * DAY_MS).toISOString(), DAY_FORMAT),
      relative.format(-ago, 'day'),
    ])))
  }, [formatDateTZ, lang, notifications])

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

  // EN: Entries arrive newest first, so a heading is needed only where the day changes.
  // JA: 新しい順に並ぶため、日付が変わる位置にだけ見出しを入れる。
  const days = useMemo(() => {
    const groups: { day: string; items: NotificationItem[] }[] = []
    for (const item of notifications) {
      const day = formatDateTZ(item.created_at, DAY_FORMAT)
      const last = groups[groups.length - 1]
      if (last?.day === day) last.items.push(item)
      else groups.push({ day, items: [item] })
    }
    return groups
  }, [formatDateTZ, notifications])
  // EN: "Today" and "yesterday" are read from the clock when the list is loaded.
  // JA: 「今日」「昨日」は、一覧を読み込んだ時点の時計で決める。
  const dayLabel = (day: string) => {
    const label = nearDays[day]
    return label ? `${label} ${day}` : day
  }
  const filtered = Object.values(filters).some(Boolean)

  return (
    <AppLayout requiredPermission="menu.notifications.read" title={t('nav.notifications')} maxWidth="narrow">
      <div className="space-y-4">
        <NoticeTabs active="inbox" />
        <PageIntro
          description={t('notifications.page_description')}
          actions={
            <>
              {unreadCount > 0 && (
                <button type="button" onClick={() => void handleMarkAllRead()} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
                  <MailOpen size={17} aria-hidden="true" /> {t('notifications.mark_all_read')}
                </button>
              )}
              <ActionMenu
                items={[
                  { key: 'export', label: t('notifications.export_csv'), icon: Download, onSelect: () => void handleExport() },
                  { key: 'clear', label: t('notifications.clear_finished'), icon: Trash2, onSelect: () => setConfirmClearOpen(true), danger: true, hidden: clearableCount === 0 },
                ]}
              />
            </>
          }
        />

        <NotificationFilters value={filters} onChange={setFilters} servers={servers} />

        {loading && notifications.length === 0 ? (
          <LoadingSpinner className="py-12" />
        ) : notifications.length === 0 ? (
          filtered
            ? <p className="card-puffy px-6 py-12 text-center text-sm text-gray-600 dark:text-gray-300">{t('notifications.no_match')}</p>
            : <EmptyState pose="wave" title={t('notifications.empty')} description={t('notifications.empty_desc')} />
        ) : (
          days.map(({ day, items }) => (
            <section key={day} className="space-y-2">
              <h2 className="px-1 text-sm font-bold text-gray-600 dark:text-gray-300">{dayLabel(day)}</h2>
              <div className="card-puffy divide-y divide-pastel-blue/25 overflow-hidden dark:divide-dream-border">
                {items.map((notif) => {
                  const { rest: meta } = parseNotificationDetail(notif.detail || '')
                  const confirmationId = typeof meta.confirmation_id === 'string' ? meta.confirmation_id : ''
                  const incidentId = typeof meta.incident_id === 'string' ? meta.incident_id : ''
                  return (
                    <NotificationCardItem
                      key={notif.id}
                      notif={notif}
                      timestampLabel={formatDateTZ(notif.created_at, TIME_FORMAT)}
                      serverLabel={notif.server_id ? serverNameMap[notif.server_id] : undefined}
                      detailExpanded={actions.expandedDetails.has(notif.id)}
                      isCancelling={actions.cancellingIds.has(notif.id)}
                      decidedConfirmation={confirmationId ? actions.decidingConfirmationIds[confirmationId] : undefined}
                      isDecidingConfirmation={actions.decidingBusyIds.has(confirmationId)}
                      decidedProposal={incidentId ? actions.decidedProposalIds[incidentId] : undefined}
                      isDecidingProposal={actions.decidingProposalBusyIds.has(incidentId)}
                      isRetrying={actions.retryingIds.has(notif.id)}
                      canDelete={canDeleteNotif(notif)}
                      isDeleting={actions.deletingIds.has(notif.id)}
                      t={t}
                      onToggleDetail={() => {
                        if (!notif.is_read) handleMarkRead(notif.id)
                        actions.toggleDetail(notif.id)
                      }}
                      onMarkRead={() => handleMarkRead(notif.id)}
                      onCancel={() => void actions.handleCancel(notif)}
                      onConfirmationDecision={(id, approve) => void actions.handleConfirmationDecision(id, approve)}
                      onProposalDecision={(id, decision, action) => void actions.handleProposalDecision(id, decision, action)}
                      onRetry={(rest) => void actions.handleRetry(notif, rest)}
                      onDelete={() => void actions.handleDelete(notif, (removedId) => {
                        setNotifications((prev) => prev.filter((item) => item.id !== removedId))
                      })}
                      onNavigate={(href) => router.push(href)}
                      onClose={() => {}}
                    />
                  )
                })}
              </div>
            </section>
          ))
        )}
        {hasMore && notifications.length > 0 && (
          <button type="button" onClick={() => loadNotifications(true, notifications.length)} disabled={loadingMore} className="btn-plain min-h-11 w-full text-sm disabled:opacity-50">
            {loadingMore ? t('common.loading') : t('notifications.load_more')}
          </button>
        )}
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
