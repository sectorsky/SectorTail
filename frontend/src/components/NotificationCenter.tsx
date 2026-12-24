'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Notification center dropdown and background task progress indicator.
 * JA: 通知センターのドロップダウンおよびバックグラウンドタスク進捗表示コンポーネント。
 */

import { useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useRouter } from 'next/navigation'
import { ChevronDown, ChevronUp, MailOpen, Trash2, X } from 'lucide-react'
import Link from 'next/link'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import ActionMenu from '@/components/ui/ActionMenu'
import { useAuth } from '@/contexts/AuthContext'
import { serverApi } from '@/lib/api'
import {
  clearFinishedNotifications, EMPTY_NOTIFICATIONS, getNotificationsSnapshot, markAllNotificationsRead,
  markNotificationRead, startNotificationPolling, subscribeNotifications,
} from '@/lib/notificationStore'
import { extractErrorMessage } from '@/lib/utils'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useNotificationActions } from '@/hooks/useNotificationActions'
import NotificationCardItem from './notifications/NotificationCardItem'
import { parseNotificationDetail, type NotificationItem } from './notifications/notificationHelpers'

export type { NotificationItem }

/**
 * EN: Poller hook backed by the shared notification store singleton with adaptive polling intervals.
 * JA: アダプティブな間隔調整を行う共有通知ストアシングルトン購読フック。
 */
export function useNotificationPoller() {
  const notifications = useSyncExternalStore(
    subscribeNotifications,
    getNotificationsSnapshot,
    () => EMPTY_NOTIFICATIONS,
  )
  useEffect(() => { startNotificationPolling() }, [])
  return {
    notifications,
    runningCount: notifications.filter((n) => n.status === 'running' || n.status === 'cancelling').length,
    unreadCount: notifications.filter((n) => !n.is_read).length,
  }
}

const TIME_FORMAT: Intl.DateTimeFormatOptions = { year: undefined, second: undefined }

interface Props {
  open: boolean
  onClose: () => void
  notifications: NotificationItem[]
}

export function NotificationCenter({ open, onClose, notifications }: Props) {
  const { t } = useI18n()
  const { user } = useAuth()
  const { formatDateTZ } = useAppSettings()
  const router = useRouter()
  const actions = useNotificationActions(t, onClose)
  const [collapsed, setCollapsed] = useState(false)
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set())
  const [serverNames, setServerNames] = useState<Record<string, string>>({})
  const [confirmClearOpen, setConfirmClearOpen] = useState(false)
  const [clearingFinished, setClearingFinished] = useState(false)

  useEffect(() => {
    if (!open) return
    let active = true
    serverApi.list().then((res) => {
      if (!active || !Array.isArray(res.data)) return
      const map: Record<string, string> = {}
      for (const s of res.data) {
        if (s?.id) map[String(s.id)] = String(s.display_name || s.name || '')
      }
      setServerNames(map)
    }).catch(() => {})
    return () => { active = false }
  }, [open])

  const running = useMemo(
    () => notifications.filter((n) => n.status === 'running' || n.status === 'cancelling').length,
    [notifications],
  )
  const unreadCount = useMemo(() => notifications.filter((n) => !n.is_read).length, [notifications])
  const canDeleteNotif = useCallback((n: NotificationItem) => (
    (n.status === 'success' || n.status === 'failed' || n.status === 'cancelled')
    && (user?.role === 'admin' || (Boolean(n.user_id) && n.user_id === user?.id))
  ), [user?.id, user?.role])
  const clearableCount = useMemo(() => notifications.filter(canDeleteNotif).length, [notifications, canDeleteNotif])

  const handleClearFinished = async () => {
    setClearingFinished(true)
    try {
      const deleted = await clearFinishedNotifications()
      toast.success(t('notifications.cleared_count_toast', { count: deleted }))
      setConfirmClearOpen(false)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('notifications.delete_failed'), t))
    } finally {
      setClearingFinished(false)
    }
  }

  const grouped = notifications.reduce((acc, notif) => {
    const key = notif.group_id || notif.id
    if (!acc[key]) acc[key] = []
    acc[key].push(notif)
    return acc
  }, {} as Record<string, NotificationItem[]>)

  const toggleGroup = (id: string) => {
    setExpandedGroups((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  return (
    <>
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-start justify-end bg-black/30 p-4 pt-[64px] backdrop-blur-sm"
          onClick={(e) => e.target === e.currentTarget && onClose()}
        >
          <motion.div
            initial={{ y: -20, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: -20, opacity: 0 }}
            transition={{ type: 'spring', damping: 28, stiffness: 320 }}
            className="card-puffy flex max-h-[85vh] w-full max-w-md flex-col overflow-hidden"
          >
            <header className="flex items-center gap-2 px-5 pb-3 pt-4">
              <h2 className="flex min-w-0 flex-1 items-center gap-2.5 text-lg font-extrabold text-gray-800 dark:text-white">
                {t('notifications.title')}
                {running > 0 && (
                  <span className="rounded-full bg-pastel-blue/40 px-2.5 py-0.5 text-xs font-bold text-blue-700 dark:bg-blue-900/40 dark:text-dream-neon-blue">
                    {t('notifications.running_count', { count: running })}
                  </span>
                )}
              </h2>
              <ActionMenu
                items={[
                  { key: 'read', label: t('notifications.mark_all_read'), icon: MailOpen, onSelect: () => void markAllNotificationsRead(), hidden: unreadCount === 0 },
                  { key: 'collapse', label: t(collapsed ? 'notifications.expand_list' : 'notifications.collapse_list'), icon: collapsed ? ChevronDown : ChevronUp, onSelect: () => setCollapsed((value) => !value) },
                  { key: 'clear', label: t('notifications.clear_finished'), icon: Trash2, onSelect: () => setConfirmClearOpen(true), danger: true, hidden: clearableCount === 0 },
                ]}
              />
              <button type="button" onClick={onClose} aria-label={t('common.close')} className="-mr-2 inline-flex min-h-11 min-w-11 items-center justify-center rounded-2xl text-gray-500 hover:bg-pastel-blue/20 dark:text-gray-300 dark:hover:bg-dream-border/50">
                <X size={20} aria-hidden="true" />
              </button>
            </header>

            <AnimatePresence initial={false}>
              {!collapsed && (
                <motion.div key="body" initial={{ height: 0 }} animate={{ height: 'auto' }} exit={{ height: 0 }} className="flex flex-1 flex-col overflow-hidden">
                  <div className="custom-scrollbar flex-1 divide-y divide-pastel-blue/25 overflow-y-auto border-t border-pastel-blue/25 dark:divide-dream-border dark:border-dream-border">
                    {Object.keys(grouped).length === 0 ? (
                      <p className="px-5 py-12 text-center text-sm text-gray-600 dark:text-gray-300">{t('notifications.empty')}</p>
                    ) : Object.entries(grouped).map(([groupId, items]) => {
                      const isGroup = items.length > 1
                      const isExpanded = expandedGroups.has(groupId)
                      const displayItems = isGroup && !isExpanded ? [items[0]] : items
                      return (
                        <div key={groupId} className="divide-y divide-pastel-blue/15 dark:divide-dream-border/60">
                          {displayItems.map((notif) => {
                            const { rest: meta } = parseNotificationDetail(notif.detail || '')
                            const cid = typeof meta.confirmation_id === 'string' ? meta.confirmation_id : ''
                            const incId = typeof meta.incident_id === 'string' ? meta.incident_id : ''
                            return (
                              <NotificationCardItem
                                key={notif.id}
                                notif={notif}
                                serverLabel={notif.server_id ? serverNames[notif.server_id] : undefined}
                                timestampLabel={formatDateTZ(notif.created_at, TIME_FORMAT)}
                                detailExpanded={actions.expandedDetails.has(notif.id)}
                                isCancelling={actions.cancellingIds.has(notif.id)}
                                decidedConfirmation={cid ? actions.decidingConfirmationIds[cid] : undefined}
                                isDecidingConfirmation={cid ? actions.decidingBusyIds.has(cid) : false}
                                decidedProposal={incId ? actions.decidedProposalIds[incId] : undefined}
                                isDecidingProposal={incId ? actions.decidingProposalBusyIds.has(incId) : false}
                                isRetrying={actions.retryingIds.has(notif.id)}
                                canDelete={canDeleteNotif(notif)}
                                isDeleting={actions.deletingIds.has(notif.id)}
                                t={t}
                                onToggleDetail={() => {
                                  if (!notif.is_read) void markNotificationRead(notif.id)
                                  actions.toggleDetail(notif.id)
                                }}
                                onMarkRead={() => void markNotificationRead(notif.id)}
                                onCancel={() => void actions.handleCancel(notif)}
                                onConfirmationDecision={(c, ok) => void actions.handleConfirmationDecision(c, ok)}
                                onProposalDecision={(i, d, a) => void actions.handleProposalDecision(i, d, a)}
                                onRetry={(rest) => void actions.handleRetry(notif, rest)}
                                onDelete={() => void actions.handleDelete(notif)}
                                onNavigate={(href) => { router.push(href); onClose() }}
                                onClose={onClose}
                              />
                            )
                          })}
                          {isGroup && (
                            <button type="button" aria-expanded={isExpanded} onClick={() => toggleGroup(groupId)} className="flex min-h-10 w-full items-center justify-center gap-1.5 text-sm font-bold text-blue-700 hover:bg-pastel-blue/10 dark:text-dream-neon-blue dark:hover:bg-dream-bg">
                              {isExpanded ? <ChevronUp size={16} aria-hidden="true" /> : <ChevronDown size={16} aria-hidden="true" />}
                              {isExpanded ? t('notifications.group_less') : t('notifications.group_more', { count: items.length - 1 })}
                            </button>
                          )}
                        </div>
                      )
                    })}
                  </div>
                  <div className="border-t border-pastel-blue/25 p-3 dark:border-dream-border">
                    <Link href="/notifications" onClick={onClose} className="btn-plain flex min-h-11 w-full items-center justify-center text-sm">
                      {t('notifications.view_all')}
                    </Link>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
    <ConfirmActionModal
      open={confirmClearOpen}
      tone="danger"
      zIndexClass="z-[60]"
      title={t('notifications.clear_finished_confirm_title')}
      description={t('notifications.clear_finished_confirm_desc')}
      confirmLabel={t('notifications.clear_finished')}
      loading={clearingFinished}
      onCancel={() => setConfirmClearOpen(false)}
      onConfirm={handleClearFinished}
    />
    </>
  )
}
