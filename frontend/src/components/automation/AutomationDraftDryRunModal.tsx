'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Isolated modal executing a side-effect-free dry-run against unsaved draft automation configuration.
 * JA: 未保存のオートメーションプロファイル下書きに対して完全無副作用のドライラン診断を実行するモーダル。
 */

import { useCallback, useEffect, useState } from 'react'
import { Play } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import AutomationDryRunTracePanel from '@/components/automation/AutomationDryRunTracePanel'
import Dialog from '@/components/ui/Dialog'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { automationApi, type AutomationDryRunResponse } from '@/lib/api'
import type { AutomationPayload } from '@/lib/automation'
import { extractErrorMessage } from '@/lib/utils'

interface AutomationDraftDryRunModalProps {
  serverId?: string
  groupId?: string
  draft: AutomationPayload
  onClose: () => void
}

/**
 * EN: Render side-effect-free draft simulation modal reusing AutomationDryRunTracePanel.
 * JA: AutomationDryRunTracePanel を再利用して未保存ドラフト設定を診断表示するモーダルを描画する。
 */
export default function AutomationDraftDryRunModal({
  serverId,
  groupId,
  draft,
  onClose,
}: AutomationDraftDryRunModalProps) {
  const { t } = useI18n()
  const [bypassConditions, setBypassConditions] = useState(false)
  const [running, setRunning] = useState(false)
  const [trace, setTrace] = useState<AutomationDryRunResponse | null>(null)

  const runSimulation = useCallback(async () => {
    setRunning(true)
    try {
      const { notification_center_mode: _mode, ...definition } = draft
      void _mode
      const res = await automationApi.dryRunDraft({
        ...definition,
        name: draft.name || t('automation.draft_dry_run_default_name'),
        server_id: serverId ?? null,
        group_id: groupId ?? null,
        dry_run: { bypass_conditions: bypassConditions },
      })
      setTrace(res.data)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('automation.test_console.run_error'), t))
    } finally {
      setRunning(false)
    }
  }, [draft, serverId, groupId, bypassConditions, t])

  useEffect(() => {
    void runSimulation()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <Dialog
      open
      onClose={onClose}
      size="lg"
      title={t('automation.draft_dry_run_title')}
      description={t('automation.draft_dry_run_desc')}
      footer={(
        <>
          <button type="button" onClick={onClose} className="btn-plain min-h-12 flex-1 px-5 text-base">{t('common.close')}</button>
          <button type="button" onClick={() => void runSimulation()} disabled={running} className="btn-puffy inline-flex min-h-12 flex-1 items-center justify-center gap-2 px-5 text-base disabled:opacity-50">
            <Play size={18} aria-hidden="true" /> {t('automation.draft_dry_run_rerun')}
          </button>
        </>
      )}
    >
      <div className="space-y-4">
        <Switch checked={bypassConditions} onChange={setBypassConditions} label={t('automation.test_console.bypass_conditions')} />
        {running ? <LoadingSpinner className="py-12" /> : <AutomationDryRunTracePanel trace={trace} />}
      </div>
    </Dialog>
  )
}
