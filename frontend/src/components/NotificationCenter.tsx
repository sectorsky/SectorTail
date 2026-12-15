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
import { Bell, CheckCircle2, ChevronDown, ChevronUp, ExternalLink, Trash2, X } from 'lucide-react'
import Link from 'next/link'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useAuth } from '@/contexts/AuthContext'
import { serverApi } from '@/lib/api'
import {
  clearFinishedNotifications, EMPTY_NOTIFICATIONS, getNotificationsSnapshot, markAllNotificationsRead,
  markNotificationRead, startNotificationPolling, subscribeNotifications,
} from '@/lib/notificationStore'
import { extractErrorMessage } from '@/lib/utils'
import { useI18n } from '@/contexts/I18nContext'
import { useNotificationActions } from '@/hooks/useNotificationActions'
import NotificationCardItem from './notifications/NotificationCardItem'
import { parseNotificationDetail, resolveNotificationText, type NotificationItem } from './notifications/notificationHelpers'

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

interface Props {
  open: boolean
  onClose: () => void
  notifications: NotificationItem[]
}

export function NotificationCenter({ open, onClose, notifications }: Props) {
  const { t } = useI18n()
  const { user } = useAuth()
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
            <div className="flex items-center justify-between border-b border-pastel-blue/20 px-5 py-4 dark:border-dream-border">
              <div className="flex items-center gap-2">
                <Bell size={17} className={running > 0 ? 'animate-pulse text-blue-400' : 'text-gray-400'} />
                <h3 className="font-black text-gray-800 dark:text-white">{t('notifications.title')}</h3>
                {running > 0 && <span className="rounded-full bg-blue-100 px-2 py-0.5 text-xs font-black text-blue-600 dark:bg-blue-500/20 dark:text-blue-300">{running}</span>}
              </div>
              <div className="flex items-center gap-1">
                {unreadCount > 0 && (
                  <button
                    type="button"
                    onClick={() => void markAllNotificationsRead()}
                    className="rounded-xl px-2.5 py-1 text-[11px] font-bold text-pastel-blue hover:bg-pastel-blue/10 dark:hover:bg-dream-bg"
                  >
                    {t('notifications.mark_all_read')}
                  </button>
                )}
                {clearableCount > 0 && (
                  <button
                    type="button"
                    onClick={() => setConfirmClearOpen(true)}
                    className="inline-flex items-center gap-1 rounded-xl px-2.5 py-1 text-[11px] font-bold text-red-500 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-950/40"
                  >
                    <Trash2 size={12} /> {t('notifications.clear_finished')}
                  </button>
                )}
                <button type="button" onClick={() => setCollapsed((v) => !v)} className="rounded-xl p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg">
                  {collapsed ? <ChevronDown size={15} /> : <ChevronUp size={15} />}
                </button>
                <button type="button" onClick={onClose} className="rounded-xl p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg">
                  <X size={15} />
                </button>
              </div>
            </div>

            <AnimatePresence initial={false}>
              {!collapsed && (
                <motion.div key="body" initial={{ height: 0 }} animate={{ height: 'auto' }} exit={{ height: 0 }} className="flex flex-1 flex-col overflow-hidden">
                  <div className="flex-1 space-y-3 overflow-y-auto px-4 py-3">
                    {Object.keys(grouped).length === 0 ? (
                      <div className="py-8 text-center text-gray-400">
                        <CheckCircle2 size={28} className="mx-auto mb-2 opacity-30" />
                        <p className="text-sm font-semibold">{t('notifications.empty')}</p>
                      </div>
                    ) : Object.entries(grouped).map(([groupId, items]) => {
                      const isGroup = items.length > 1
                      const isExpanded = expandedGroups.has(groupId)
                      const displayItems = isGroup && !isExpanded ? [items[0]] : items
                      return (
                        <div key={groupId} className="space-y-2">
                          {isGroup && (
                            <div className="flex cursor-pointer items-center justify-between rounded-lg px-2 py-1 hover:bg-gray-50 dark:hover:bg-dream-bg" onClick={() => toggleGroup(groupId)}>
                              <span className="text-xs font-bold text-gray-500 dark:text-gray-300">{resolveNotificationText(items[0].title, t)} ({items.length})</span>
                              {isExpanded ? <ChevronUp size={14} className="text-gray-400" /> : <ChevronDown size={14} className="text-gray-400" />}
                            </div>
                          )}
                          {displayItems.map((notif) => {
                            const { rest: meta } = parseNotificationDetail(notif.detail || '')
                            const cid = typeof meta.confirmation_id === 'string' ? meta.confirmation_id : ''
                            const incId = typeof meta.incident_id === 'string' ? meta.incident_id : ''
                            return (
                              <NotificationCardItem
                                key={notif.id}
                                notif={notif}
                                serverLabel={notif.server_id ? serverNames[notif.server_id] : undefined}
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
                                onToggleDetail={() => actions.toggleDetail(notif.id)}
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
                        </div>
                      )
                    })}
                  </div>
                  <div className="border-t border-pastel-blue/20 bg-gray-50 p-3 dark:border-dream-border dark:bg-dream-bg">
                    <Link href="/notifications" onClick={onClose} className="btn-puffy flex w-full items-center justify-center gap-2 py-2.5 text-sm font-bold text-gray-700">
                      <ExternalLink size={16} /> {t('notifications.view_all')}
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
