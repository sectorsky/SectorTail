'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirms running an automation right away, with a choice to ignore its conditions.
 * JA: オートメーションをすぐに実行する前の確認。条件がある場合は、条件を無視するかも選べる。
 */
import { useState } from 'react'
import { Play } from 'lucide-react'
import Dialog from '@/components/ui/Dialog'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { collectConditionLeaves, type Automation } from '@/lib/automation'

interface AutomationRunNowModalProps {
  profile: Automation
  loading: boolean
  onConfirm: (options: { bypassConditions: boolean }) => void | Promise<void>
  onCancel: () => void
}

export default function AutomationRunNowModal({ profile, loading, onConfirm, onCancel }: AutomationRunNowModalProps) {
  const { t } = useI18n()
  const hasConditions = collectConditionLeaves(profile.conditions).length > 0
  // EN: On by default: someone pressing "run now" expects it to run, even if the event has not happened yet.
  // JA: 既定はオン。「今すぐ実行」を押した人は、イベントがまだ起きていなくても動くことを期待しているため。
  const [bypassConditions, setBypassConditions] = useState(true)

  return (
    <Dialog
      open
      onClose={() => { if (!loading) onCancel() }}
      size="sm"
      title={t('automation.run_now_title')}
      description={t('automation.run_now_confirm', { name: profile.name })}
      footer={(
        <>
          <button type="button" onClick={onCancel} disabled={loading} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="button" onClick={() => void onConfirm({ bypassConditions: hasConditions && bypassConditions })} disabled={loading} className="btn-puffy inline-flex min-h-12 flex-1 items-center justify-center gap-2 px-5 text-base disabled:opacity-50">
            <Play size={18} aria-hidden="true" /> {t(loading ? 'automation.run_now_running' : 'automation.run_now')}
          </button>
        </>
      )}
    >
      {hasConditions && <Switch checked={bypassConditions} onChange={setBypassConditions} disabled={loading} label={t('automation.run_now_bypass_label')} description={t('automation.run_now_bypass_hint')} />}
    </Dialog>
  )
}
