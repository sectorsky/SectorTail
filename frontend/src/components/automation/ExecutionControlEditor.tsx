'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Editor for approval, active period, delay, concurrency, and collapsible rate-limit settings.
 * JA: 承認・有効期間・遅延・同時実行と、折りたたみ式の回数制限を編集する実行制御エディター。
 */

import { ChevronDown, ChevronRight, SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'

import Tooltip from '@/components/Tooltip'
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

const INPUT_CLS =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

/**
 * EN: Renders form field label accompanied by an interactive contextual tooltip.
 * JA: コンテキスト補足ツールチップを備えた入力項目フィールドラベルを描画する。
 */
function FieldLabel({ text, tip }: { text: string; tip?: string }) {
  return (
    <label className="mb-1 flex flex-wrap items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
      <span className="break-words">{text}</span>
      <Tooltip text={tip || ''} />
    </label>
  )
}

export default function ExecutionControlEditor({ value, servers, timezone, onChange }: Props) {
  const { t } = useI18n()
  const { exclusiveGroups } = useExecutionCandidates(servers)
  const set = (patch: Partial<ExecutionControl>) => onChange({ ...value, ...patch })
  const [showAdvancedControls, setShowAdvancedControls] = useState<boolean>(() =>
    Boolean(value.exclusive_group || value.max_runs_per_period > 0 || value.period_seconds > 0),
  )
  const setBound = (key: 'start_at' | 'end_at', local: string) =>
    set({ [key]: local ? datetimeLocalToIso(local, timezone) : '' })

  return (
    <div className="space-y-4">
      <label className="flex min-w-0 cursor-pointer items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
        <input
          type="checkbox"
          checked={value.require_confirmation}
          onChange={(e) => set({ require_confirmation: e.target.checked })}
          className="h-4 w-4 shrink-0 accent-pink-500"
        />
        <span className="min-w-0 break-words">{t('automation.exec.require_confirmation')}</span>
        <span className="ml-auto shrink-0">
          <Tooltip text={t('automation.exec.require_confirmation_help')} />
        </span>
      </label>

      <div className="grid gap-2 sm:grid-cols-2">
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

      <div className="overflow-hidden rounded-2xl border border-pastel-blue/30 bg-white/60 dark:border-dream-border dark:bg-dream-surface/40">
        <button
          type="button"
          onClick={() => setShowAdvancedControls((v) => !v)}
          aria-expanded={showAdvancedControls}
          className="flex w-full items-center justify-between px-4 py-2.5 text-xs font-black text-gray-600 transition-colors hover:bg-pastel-blue/10 dark:text-gray-200"
        >
          <span className="flex items-center gap-1.5">
            <SlidersHorizontal size={13} className="text-pastel-blue dark:text-dream-neon-blue" />
            <span>{t('automation.exec.advanced_toggle')}</span>
          </span>
          {showAdvancedControls ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
        </button>

        {showAdvancedControls && (
          <div className="space-y-3 border-t border-pastel-blue/20 p-3.5 pt-2.5 dark:border-dream-border">
            <div className="grid gap-2 md:grid-cols-3">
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
          </div>
        )}
      </div>
    </div>
  )
}
