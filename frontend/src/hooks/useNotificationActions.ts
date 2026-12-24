'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared inline notification action state hook used by NotificationCenter and /notifications page.
 * JA: 通知センタードロップダウンと通知一覧画面で共有するインライン承認・再試行・キャンセル操作フック。
 */

import { useCallback, useState } from 'react'
import { useRouter } from 'next/navigation'
import toast from 'react-hot-toast'
import api, { alertApi, backupApi, automationApi, serverApi } from '@/lib/api'
import { deleteNotificationItem, refreshNotificationsNow } from '@/lib/notificationStore'
import { isReauthCancelled } from '@/lib/reauth'
import { resolveApiErrorDetail, type NotificationItem } from '@/components/notifications/notificationHelpers'

type TFn = (key: string, params?: Record<string, string | number>) => string

export function useNotificationActions(t: TFn, onAfterNavigate?: () => void) {
  const router = useRouter()
  const [expandedDetails, setExpandedDetails] = useState<Set<string>>(new Set())
  const [cancellingIds, setCancellingIds] = useState<Set<string>>(new Set())
  const [decidingConfirmationIds, setDecidingConfirmationIds] = useState<Record<string, 'approved' | 'rejected'>>({})
  const [decidingBusyIds, setDecidingBusyIds] = useState<Set<string>>(new Set())
  const [decidedProposalIds, setDecidedProposalIds] = useState<Record<string, 'approved' | 'rejected'>>({})
  const [decidingProposalBusyIds, setDecidingProposalBusyIds] = useState<Set<string>>(new Set())
  const [retryingIds, setRetryingIds] = useState<Set<string>>(new Set())
  const [deletingIds, setDeletingIds] = useState<Set<string>>(new Set())

  const toggleDetail = useCallback((id: string) => {
    setExpandedDetails((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }, [])

  const handleCancel = useCallback(async (notif: NotificationItem) => {
    if (notif.type !== 'backup' && notif.type !== 'restore' && notif.type !== 'server') return
    if (!notif.server_id) { toast.error(t('notifications.cancel_failed_no_server')); return }
    if (cancellingIds.has(notif.id)) return
    setCancellingIds((prev) => new Set(prev).add(notif.id))
    try {
      if (notif.type === 'server') {
        await serverApi.cancelDownload(notif.server_id, notif.id)
        await refreshNotificationsNow()
        window.dispatchEvent(new Event('task-started'))
      } else {
        await backupApi.cancelJob(notif.server_id, notif.id)
      }
      toast.success(t('notifications.cancel_requested'))
    } catch (exc: any) {
      toast.error(resolveApiErrorDetail(exc?.response?.data?.detail, 'notifications.cancel_failed', t))
    } finally {
      setCancellingIds((prev) => { const n = new Set(prev); n.delete(notif.id); return n })
    }
  }, [cancellingIds, t])

  const handleConfirmationDecision = useCallback(async (confirmationId: string, approve: boolean) => {
    if (!confirmationId || decidingBusyIds.has(confirmationId)) return
    setDecidingBusyIds((prev) => new Set(prev).add(confirmationId))
    try {
      if (approve) {
        await automationApi.approveConfirmation(confirmationId)
        toast.success(t('automation.confirmation_approved'))
        setDecidingConfirmationIds((prev) => ({ ...prev, [confirmationId]: 'approved' }))
      } else {
        await automationApi.rejectConfirmation(confirmationId)
        toast.success(t('automation.confirmation_rejected'))
        setDecidingConfirmationIds((prev) => ({ ...prev, [confirmationId]: 'rejected' }))
      }
      refreshNotificationsNow()
    } catch (exc: any) {
      if (isReauthCancelled(exc)) return
      toast.error(resolveApiErrorDetail(exc?.response?.data?.detail, 'automation.confirmation_action_failed', t))
    } finally {
      setDecidingBusyIds((prev) => { const n = new Set(prev); n.delete(confirmationId); return n })
    }
  }, [decidingBusyIds, t])

  const handleProposalDecision = useCallback(async (incidentId: string, decision: 'approve' | 'reject', proposalAction?: string) => {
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
      if (isReauthCancelled(exc)) return
      toast.error(resolveApiErrorDetail(exc?.response?.data?.detail, 'alerts.save_error', t))
    } finally {
      setDecidingProposalBusyIds((prev) => { const n = new Set(prev); n.delete(incidentId); return n })
    }
  }, [decidingProposalBusyIds, t])

  const handleRetry = useCallback(async (notif: NotificationItem, rest: Record<string, any>) => {
    if (retryingIds.has(notif.id)) return
    if (typeof rest.retry_endpoint === 'string' && rest.retry_endpoint.startsWith('/')) {
      setRetryingIds((prev) => new Set(prev).add(notif.id))
      try {
        await api.post(rest.retry_endpoint, rest.retry_payload || {})
        toast.success(t('notifications.retry_dispatched'))
        refreshNotificationsNow()
        window.dispatchEvent(new Event('task-started'))
      } catch (exc: any) {
        toast.error(resolveApiErrorDetail(exc?.response?.data?.detail, 'notifications.retry_failed', t))
      } finally {
        setRetryingIds((prev) => { const n = new Set(prev); n.delete(notif.id); return n })
      }
      return
    }
    if ((notif.type === 'backup' || notif.type === 'restore') && notif.server_id) router.push(`/servers/${notif.server_id}/backup`)
    else if (notif.type === 'import') router.push('/servers?openImport=1')
    else if (notif.server_id) router.push(`/servers/${notif.server_id}`)
    else router.push('/notifications')
    onAfterNavigate?.()
  }, [onAfterNavigate, retryingIds, router, t])

  const handleDelete = useCallback(async (notif: NotificationItem, onRemoved?: (id: string) => void) => {
    if (!notif?.id || deletingIds.has(notif.id)) return
    setDeletingIds((prev) => new Set(prev).add(notif.id))
    try {
      await deleteNotificationItem(notif.id)
      toast.success(t('notifications.deleted_toast'))
      onRemoved?.(notif.id)
    } catch (exc: any) {
      toast.error(resolveApiErrorDetail(exc?.response?.data?.detail, 'notifications.delete_failed', t))
    } finally {
      setDeletingIds((prev) => { const n = new Set(prev); n.delete(notif.id); return n })
    }
  }, [deletingIds, t])

  return {
    expandedDetails,
    toggleDetail,
    cancellingIds,
    decidingConfirmationIds,
    decidingBusyIds,
    decidedProposalIds,
    decidingProposalBusyIds,
    retryingIds,
    deletingIds,
    handleCancel,
    handleConfirmationDecision,
    handleProposalDecision,
    handleRetry,
    handleDelete,
  }
}
