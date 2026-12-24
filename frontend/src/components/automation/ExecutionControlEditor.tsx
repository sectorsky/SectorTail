'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Editor for approval, active period, delay, concurrency, and collapsible rate-limit settings.
 * JA: 承認・有効期間・遅延・同時実行と、折りたたみ式の回数制限を編集する実行制御エディター。
 */

import Tooltip from '@/components/Tooltip'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { INPUT_CLASS as INPUT_CLS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { datetimeLocalToIso, isoToDatetimeLocal, type ExecutionControl } from '@/lib/automation'
import { useExecutionCandidates } from './execution/useExecutionCandidates'
import ExclusiveGroupPicker from './execution/ExclusiveGroupPicker'
import NumberDraftInput from './NumberDraftInput'

interface Props {
  value: ExecutionControl
  servers?: Array<{ id?: string; server_type?: string; status?: string }>
  /** EN: Timezone used to show and enter the active period. / JA: 有効期間の表示・入力に使うタイムゾーン。 */
  timezone: string
  onChange: (next: ExecutionControl) => void
}


/**
 * EN: Renders form field label accompanied by an interactive contextual tooltip.
 * JA: コンテキスト補足ツールチップを備えた入力項目フィールドラベルを描画する。
 */
function FieldLabel({ text, tip }: { text: string; tip?: string }) {
  return (
    <label className="mb-1 flex flex-wrap items-center gap-1 text-sm font-bold text-gray-700 dark:text-gray-100">
      <span className="break-words">{text}</span>
      <Tooltip text={tip || ''} />
    </label>
  )
}

export default function ExecutionControlEditor({ value, servers, timezone, onChange }: Props) {
  const { t } = useI18n()
  const { exclusiveGroups } = useExecutionCandidates(servers)
  const set = (patch: Partial<ExecutionControl>) => onChange({ ...value, ...patch })
  const setBound = (key: 'start_at' | 'end_at', local: string) =>
    set({ [key]: local ? datetimeLocalToIso(local, timezone) : '' })

  return (
    <div className="space-y-5">
      <Switch checked={value.require_confirmation} onChange={(require_confirmation) => set({ require_confirmation })} label={t('automation.exec.require_confirmation')} description={t('automation.exec.require_confirmation_help')} />
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <FieldLabel text={t('automation.start_at')} tip={t('automation.start_at_help')} />
          <input type="datetime-local" value={isoToDatetimeLocal(value.start_at, timezone)} onChange={(e) => setBound('start_at', e.target.value)} aria-label={t('automation.start_at')} className={INPUT_CLS} />
        </div>
        <div>
          <FieldLabel text={t('automation.end_at')} tip={t('automation.end_at_help')} />
          <input type="datetime-local" value={isoToDatetimeLocal(value.end_at, timezone)} onChange={(e) => setBound('end_at', e.target.value)} aria-label={t('automation.end_at')} className={INPUT_CLS} />
        </div>
        <div>
          <FieldLabel text={t('automation.delay_seconds')} tip={t('automation.delay_seconds_help')} />
          <NumberDraftInput value={value.delay_seconds} onChange={(n) => set({ delay_seconds: n })} min={0} className={INPUT_CLS} placeholder="0" ariaLabel={t('automation.delay_seconds')} />
        </div>
        <div>
          <FieldLabel text={t('automation.exec.if_already_running')} tip={t('automation.exec.if_already_running_help')} />
          <select
            value={value.if_already_running}
            onChange={(e) => set({ if_already_running: e.target.value as ExecutionControl['if_already_running'] })}
            aria-label={t('automation.exec.if_already_running')}
            className={INPUT_CLS}
          >
            <option value="skip">{t('automation.exec.if_skip')}</option>
            <option value="wait">{t('automation.exec.if_wait')}</option>
            <option value="cancel_previous">{t('automation.exec.if_cancel_previous')}</option>
          </select>
        </div>
      </div>

      <AdvancedSection
        contents={[t('automation.exec.exclusive_group'), t('automation.exec.max_runs_per_period')]}
        forceOpen={Boolean(value.exclusive_group || value.max_runs_per_period > 0 || value.period_seconds > 0)}
      >
            <div className="grid gap-2 md:grid-cols-3 md:gap-4">
              <div className="min-w-0">
                <FieldLabel
                  text={t('automation.exec.exclusive_group')}
                  tip={t('automation.exec.exclusive_group_help')}
                />
                <ExclusiveGroupPicker
                  value={value.exclusive_group || ''}
                  candidates={exclusiveGroups}
                  onChange={(next) => set({ exclusive_group: next })}
                  placeholder={t('automation.exec.exclusive_group_placeholder')}
                  noneLabel={t('automation.exec.exclusive_group_none')}
                  customLabel={t('automation.exec.exclusive_group_custom')}
                />
              </div>
              <div className="min-w-0">
                <FieldLabel
                  text={t('automation.exec.max_runs_per_period')}
                  tip={t('automation.exec.max_runs_per_period_help')}
                />
                <NumberDraftInput
                  value={value.max_runs_per_period}
                  onChange={(n) => set({ max_runs_per_period: n })}
                  min={0}
                  className={INPUT_CLS}
                  placeholder="0"
                  ariaLabel={t('automation.exec.max_runs_per_period')}
                />
              </div>
              <div className="min-w-0">
                <FieldLabel
                  text={t('automation.exec.period_seconds')}
                  tip={t('automation.exec.period_seconds_help')}
                />
                <NumberDraftInput
                  value={value.period_seconds}
                  onChange={(n) => set({ period_seconds: n })}
                  min={0}
                  className={INPUT_CLS}
                  placeholder="0"
                  ariaLabel={t('automation.exec.period_seconds')}
                />
              </div>
            </div>
      </AdvancedSection>
    </div>
  )
}
