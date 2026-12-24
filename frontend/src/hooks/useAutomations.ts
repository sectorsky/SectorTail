'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Loads and mutates automations for one server, or global automations when no server is given.
 * JA: 指定サーバー（未指定時は全体）のオートメーションの取得と操作を担うフック。
 */

import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { automationApi, backupApi, serverApi } from '@/lib/api'
import { formatRunOutcomeError, type Automation, type AutomationPayload } from '@/lib/automation'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage, translateKeySafe } from '@/lib/utils'
import type { AutomationConfirmationItem } from '@/types'

const REFRESH_AFTER_RUN_MS = 600

export function useAutomations(serverId?: string) {
  const { t } = useI18n()
  const [automations, setAutomations] = useState<Automation[]>([])
  const [servers, setServers] = useState<any[]>([])
  const [backupProfiles, setBackupProfiles] = useState<any[]>([])
  const [confirmations, setConfirmations] = useState<AutomationConfirmationItem[]>([])
  const [actingConfId, setActingConfId] = useState<string | null>(null)
  const [runningIds, setRunningIds] = useState<ReadonlySet<string>>(new Set())
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    try {
      const [listRes, serverRes, confRes] = await Promise.all([
        automationApi.list(serverId),
        serverApi.list().catch(() => ({ data: [] })),
        automationApi.listConfirmations({ server_id: serverId, status: 'pending' }).catch(() => ({ data: [] })),
      ])
      const serverList = Array.isArray(serverRes.data) ? serverRes.data : []
      setAutomations(listRes.data)
      setServers(serverList)
      setConfirmations(Array.isArray(confRes.data) ? confRes.data : [])
      setLoading(false)
      const targets: string[] = serverId ? [serverId] : serverList.map((server: any) => server.id)
      const backups = await Promise.allSettled(targets.map((id) => backupApi.listProfiles(id)))
      setBackupProfiles(backups.flatMap((r) => (r.status === 'fulfilled' ? r.value.data : [])))
    } catch {
      toast.error(t('automation.load_error'))
    } finally {
      setLoading(false)
    }
  }, [serverId, t])

  useEffect(() => { void load() }, [load])

  /**
   * EN: Run a mutation, report its outcome, refresh the list, and return whether it succeeded.
   * JA: 変更操作を実行して結果を表示し、一覧を更新したうえで成否を返す。
   */
  const mutate = async (action: () => Promise<unknown>, successKey: string, errorKey = 'common.error') => {
    try {
      await action()
      toast.success(t(successKey))
      void load()
      return true
    } catch (e: any) {
      if (!isReauthCancelled(e)) toast.error(extractErrorMessage(e, t(errorKey), t))
      return false
    }
  }

  const save = (data: AutomationPayload, id?: string) =>
    mutate(() => (id ? automationApi.update(id, data) : automationApi.create(data, serverId)), 'common.success')
  const remove = (id: string) => mutate(() => automationApi.remove(id), 'common.success')
  const toggle = (item: Automation) =>
    mutate(() => automationApi.toggle(item.id), item.is_enabled ? 'automation.toggled_off' : 'automation.toggled_on', 'automation.toggle_error')
  const duplicate = (id: string) => mutate(() => automationApi.duplicate(id), 'automation.duplicate_success')

  const exportJson = async (item: Automation) => {
    try {
      const res = await automationApi.exportJson(item.id)
      const url = URL.createObjectURL(new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' }))
      const link = document.createElement('a')
      link.href = url
      link.download = `${(item.name || 'automation').replace(/[^\w.-]+/g, '_')}.json`
      link.click()
      URL.revokeObjectURL(url)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const importJson = (file: File) =>
    mutate(
      async () => automationApi.importJson(JSON.parse(await file.text()), serverId),
      'automation.import_success',
      'automation.import_error',
    )

  const runNow = async (id: string, bypassConditions: boolean) => {
    if (runningIds.has(id)) return
    setRunningIds((cur) => new Set(cur).add(id))
    try {
      const { data } = await automationApi.runNow(id, { run_mode: 'manual', bypass_conditions: bypassConditions })
      if (data?.status === 'awaiting_confirmation') toast.success(t('automation.confirmation_requested'))
      else if (data?.status === 'suppressed') toast(translateKeySafe(t, `automation.suppressed_reason_${data.reason}`, String(data.reason)))
      else if (data?.status === 'failed') toast.error(t('automation.run_now_failed_detail', { detail: formatRunOutcomeError(t, data) }))
      else toast.success(t('automation.run_now_queued'))
      setTimeout(() => { void load() }, REFRESH_AFTER_RUN_MS)
    } catch (e: any) {
      if (!isReauthCancelled(e)) toast.error(extractErrorMessage(e, t('automation.run_now_failed'), t))
    } finally {
      setRunningIds((cur) => {
        const next = new Set(cur)
        next.delete(id)
        return next
      })
    }
  }

  const decideConfirmation = async (confirmationId: string, approve: boolean) => {
    if (actingConfId) return
    setActingConfId(confirmationId)
    await mutate(
      () => (approve ? automationApi.approveConfirmation(confirmationId) : automationApi.rejectConfirmation(confirmationId)),
      approve ? 'automation.confirmation_approved' : 'automation.confirmation_rejected',
      'automation.confirmation_action_failed',
    )
    setActingConfId(null)
  }

  return {
    automations, servers, backupProfiles, confirmations, actingConfId, runningIds, loading,
    save, remove, toggle, duplicate, exportJson, importJson, runNow, decideConfirmation,
  }
}
