'use client'

/**
 * EN: Notification center dropdown and background task progress indicator.
 * JA: 通知センターのドロップダウンおよびバックグラウンドタスク進捗表示コンポーネント。
 */

import { useEffect, useMemo, useState, useSyncExternalStore } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useRouter } from 'next/navigation'
import { Bell, CheckCircle2, ChevronDown, ChevronUp, ExternalLink, X } from 'lucide-react'
import Link from 'next/link'
import toast from 'react-hot-toast'
import api, { alertApi, backupApi, schedulerApi, serverApi } from '@/lib/api'
import {
  EMPTY_NOTIFICATIONS, getNotificationsSnapshot, refreshNotificationsNow,
  startNotificationPolling, subscribeNotifications,
} from '@/lib/notificationStore'
import { useI18n } from '@/contexts/I18nContext'
import NotificationCardItem from './notifications/NotificationCardItem'
import {
  resolveApiErrorDetail, resolveNotificationText, type NotificationItem,
} from './notifications/notificationHelpers'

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
    runningCount: notifications.filter(
      (n) => n.status === 'running' || n.status === 'cancelling',
    ).length,
  }
}

interface Props {
  open: boolean
  onClose: () => void
  notifications: NotificationItem[]
}

export function NotificationCenter({ open, onClose, notifications }: Props) {
  const { t } = useI18n()
  const router = useRouter()
  const [collapsed, setCollapsed] = useState(false)
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set())
  const [expandedDetails, setExpandedDetails] = useState<Set<string>>(new Set())
  const [cancellingIds, setCancellingIds] = useState<Set<string>>(new Set())
  const [decidingConfirmationIds, setDecidingConfirmationIds] = useState<Record<string, 'approved' | 'rejected'>>({})
  const [decidingBusyIds, setDecidingBusyIds] = useState<Set<string>>(new Set())
  const [decidedProposalIds, setDecidedProposalIds] = useState<Record<string, 'approved' | 'rejected'>>({})
  const [decidingProposalBusyIds, setDecidingProposalBusyIds] = useState<Set<string>>(new Set())
  const [retryingIds, setRetryingIds] = useState<Set<string>>(new Set())
  const [serverNames, setServerNames] = useState<Record<string, string>>({})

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

  const grouped = notifications.reduce((acc, notif) => {
    const key = notif.group_id || notif.id
    if (!acc[key]) acc[key] = []
    acc[key].push(notif)
    return acc
  }, {} as Record<string, NotificationItem[]>)

  const toggleGroup = (groupId: string) => {
    setExpandedGroups((prev) => {
      const next = new Set(prev)
      if (next.has(groupId)) next.delete(groupId)
      else next.add(groupId)
      return next
    })
  }

  const toggleDetail = (id: string) => {
    setExpandedDetails((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const handleCancel = async (notif: NotificationItem) => {
    if (notif.type !== 'backup' && notif.type !== 'restore') return
    if (!notif.server_id) { toast.error(t('notifications.cancel_failed_no_server')); return }
    if (cancellingIds.has(notif.id)) return
    setCancellingIds((prev) => new Set(prev).add(notif.id))
    try {
      await backupApi.cancelJob(notif.server_id, notif.id)
      toast.success(t('notifications.cancel_requested'))
    } catch (exc: any) {
      toast.error(resolveApiErrorDetail(exc?.response?.data?.detail, 'notifications.cancel_failed', t))
    } finally {
      setCancellingIds((prev) => { const n = new Set(prev); n.delete(notif.id); return n })
    }
  }

  const handleConfirmationDecision = async (confirmationId: string, approve: boolean) => {
    if (!confirmationId || decidingBusyIds.has(confirmationId)) return
    setDecidingBusyIds((prev) => new Set(prev).add(confirmationId))
    try {
      if (approve) {
        await schedulerApi.approveConfirmation(confirmationId)
        toast.success(t('scheduler.confirmation_approved'))
        setDecidingConfirmationIds((prev) => ({ ...prev, [confirmationId]: 'approved' }))
      } else {
        await schedulerApi.rejectConfirmation(confirmationId)
        toast.success(t('scheduler.confirmation_rejected'))
        setDecidingConfirmationIds((prev) => ({ ...prev, [confirmationId]: 'rejected' }))
      }
      refreshNotificationsNow()
    } catch (exc: any) {
      toast.error(resolveApiErrorDetail(exc?.response?.data?.detail, 'scheduler.confirmation_action_failed', t))
    } finally {
      setDecidingBusyIds((prev) => { const n = new Set(prev); n.delete(confirmationId); return n })
    }
  }

  const handleProposalDecision = async (incidentId: string, decision: 'approve' | 'reject', proposalAction?: string) => {
    if (!incidentId || decidingProposalBusyIds.has(incidentId)) return
    setDecidingProposalBusyIds((prev) => new Set(prev).add(incidentId))
    try {
      const action = proposalAction ? proposalAction.replace('_proposal', '') : undefined
      const res = await alertApi.approveAction(incidentId, { decision, action })
      if (decision === 'reject') {
        toast.success(t('alerts.proposal_rejected'))
        setDecidedProposalIds((prev) => ({ ...prev, [incidentId]: 'rejected' }))
      } else if (res.data?.result?.result === 'ok') {
        toast.success(t('alerts.proposal_approved'))
        setDecidedProposalIds((prev) => ({ ...prev, [incidentId]: 'approved' }))
      } else {
        toast.error(t('alerts.execute_failed', { reason: res.data?.result?.reason || '' }))
      }
      refreshNotificationsNow()
    } catch (exc: any) {
      toast.error(resolveApiErrorDetail(exc?.response?.data?.detail, 'alerts.save_error', t))
    } finally {
      setDecidingProposalBusyIds((prev) => { const n = new Set(prev); n.delete(incidentId); return n })
    }
  }

  const handleRetry = async (notif: NotificationItem, rest: Record<string, any>) => {
    if (retryingIds.has(notif.id)) return
    if (typeof rest.retry_endpoint === 'string' && rest.retry_endpoint.startsWith('/')) {
      setRetryingIds((prev) => new Set(prev).add(notif.id))
      try {
        await api.post(rest.retry_endpoint, rest.retry_payload || {})
        toast.success(t('notifications.retry_dispatched'))
        refreshNotificationsNow()
      } catch (exc: any) {
        toast.error(resolveApiErrorDetail(exc?.response?.data?.detail, 'notifications.retry_failed', t))
      } finally {
        setRetryingIds((prev) => { const n = new Set(prev); n.delete(notif.id); return n })
      }
      return
    }
    if ((notif.type === 'backup' || notif.type === 'restore') && notif.server_id) {
      router.push(`/servers/${notif.server_id}/backups`)
      onClose()
    } else if (notif.type === 'import') {
      router.push('/servers?openImport=1')
      onClose()
    } else if (notif.server_id) {
      router.push(`/servers/${notif.server_id}`)
      onClose()
    } else {
      router.push('/notifications')
      onClose()
    }
  }

  return (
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
                {running > 0 && <span className="rounded-full bg-blue-100 px-2 py-0.5 text-xs font-black text-blue-600">{running}</span>}
              </div>
              <div className="flex items-center gap-1">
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
                              <span className="text-xs font-bold text-gray-500">{resolveNotificationText(items[0].title, t)} ({items.length})</span>
                              {isExpanded ? <ChevronUp size={14} className="text-gray-400" /> : <ChevronDown size={14} className="text-gray-400" />}
                            </div>
                          )}
                          {displayItems.map((notif) => (
                            <NotificationCardItem
                              key={notif.id}
                              notif={notif}
                              serverLabel={notif.server_id ? serverNames[notif.server_id] : undefined}
                              detailExpanded={expandedDetails.has(notif.id)}
                              isCancelling={cancellingIds.has(notif.id)}
                              decidedConfirmation={typeof (notif.detail && JSON.parse) === 'function' ? (() => { try { const d = JSON.parse(notif.detail || '{}'); return decidingConfirmationIds[d.confirmation_id] } catch { return undefined } })() : undefined}
                              isDecidingConfirmation={(() => { try { const d = JSON.parse(notif.detail || '{}'); return decidingBusyIds.has(d.confirmation_id) } catch { return false } })()}
                              decidedProposal={(() => { try { const d = JSON.parse(notif.detail || '{}'); return decidedProposalIds[d.incident_id] } catch { return undefined } })()}
                              isDecidingProposal={(() => { try { const d = JSON.parse(notif.detail || '{}'); return decidingProposalBusyIds.has(d.incident_id) } catch { return false } })()}
                              isRetrying={retryingIds.has(notif.id)}
                              t={t}
                              onToggleDetail={() => toggleDetail(notif.id)}
                              onCancel={() => void handleCancel(notif)}
                              onConfirmationDecision={(cid, ok) => void handleConfirmationDecision(cid, ok)}
                              onProposalDecision={(incId, dec, act) => void handleProposalDecision(incId, dec, act)}
                              onRetry={(rest) => void handleRetry(notif, rest)}
                              onNavigate={(href) => { router.push(href); onClose() }}
                              onClose={onClose}
                            />
                          ))}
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
  )
}
