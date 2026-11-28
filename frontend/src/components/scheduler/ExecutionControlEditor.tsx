'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Execution control editor separating beginner guards from collapsible advanced concurrency limits.
 * JA: 初心者向け基本ガードと折りたたみ式の上級者向け詳細制御を分離した実行制御エディター。
 */

import { ChevronDown, ChevronRight, SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { ExecutionControl } from '@/lib/scheduler'
import { useExecutionCandidates } from './execution/useExecutionCandidates'
import ExclusiveGroupPicker from './execution/ExclusiveGroupPicker'
import NumberDraftInput from './NumberDraftInput'

interface Props {
  value: ExecutionControl
  servers?: Array<{ id?: string; server_type?: string; status?: string }>
  isAdminMode?: boolean
  onChange: (next: ExecutionControl) => void
}

const INPUT_CLS =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

interface FlagDef {
  key: keyof ExecutionControl
  labelKey: string
  helpKey: string
}

const BASIC_FLAGS: FlagDef[] = [
  { key: 'only_when_empty', labelKey: 'scheduler.exec.only_when_empty', helpKey: 'scheduler.exec.only_when_empty_help' },
  { key: 'only_when_running', labelKey: 'scheduler.exec.only_when_running', helpKey: 'scheduler.exec.only_when_running_help' },
  { key: 'only_when_stopped', labelKey: 'scheduler.exec.only_when_stopped', helpKey: 'scheduler.exec.only_when_stopped_help' },
  { key: 'only_when_maintenance', labelKey: 'scheduler.exec.only_when_maintenance', helpKey: 'scheduler.exec.only_when_maintenance_help' },
  { key: 'require_confirmation', labelKey: 'scheduler.exec.require_confirmation', helpKey: 'scheduler.exec.require_confirmation_help' },
]

const ADVANCED_FLAGS: FlagDef[] = [
  { key: 'only_when_healthy', labelKey: 'scheduler.exec.only_when_healthy', helpKey: 'scheduler.exec.only_when_healthy_help' },
  { key: 'only_when_unhealthy', labelKey: 'scheduler.exec.only_when_unhealthy', helpKey: 'scheduler.exec.only_when_unhealthy_help' },
]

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

export default function ExecutionControlEditor({ value, servers, isAdminMode = true, onChange }: Props) {
  void isAdminMode
  const { t } = useI18n()
  const { exclusiveGroups } = useExecutionCandidates(servers)
  const set = (patch: Partial<ExecutionControl>) => onChange({ ...value, ...patch })

  const [showAdvancedControls, setShowAdvancedControls] = useState<boolean>(() =>
    Boolean(
      value.only_when_healthy ||
      value.only_when_unhealthy ||
      value.exclusive_group ||
      value.max_runs_per_period > 0 ||
      value.period_seconds > 0,
    ),
  )

  // EN: Enforce mutual exclusion on opposing state predicates so contradictory flags cannot be active together.
  // JA: 相反する状態フラグ（起動中のみ⇄停止中のみ、正常時⇄異常時）を排他制御し矛盾した設定を防止する。
  const handleToggleFlag = (key: keyof ExecutionControl, checked: boolean) => {
    const patch: Partial<ExecutionControl> = { [key]: checked }
    if (checked) {
      if (key === 'only_when_running') patch.only_when_stopped = false
      else if (key === 'only_when_stopped') patch.only_when_running = false
      else if (key === 'only_when_healthy') patch.only_when_unhealthy = false
      else if (key === 'only_when_unhealthy') patch.only_when_healthy = false
    }
    set(patch)
  }

  const renderFlagCard = (f: FlagDef) => (
    <label
      key={f.key}
      className="flex min-w-0 cursor-pointer items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
    >
      <input
        type="checkbox"
        checked={!!value[f.key]}
        onChange={(e) => handleToggleFlag(f.key, e.target.checked)}
        className="h-4 w-4 shrink-0 accent-pink-500"
      />
      <span className="min-w-0 break-words">{t(f.labelKey)}</span>
      <span className="ml-auto shrink-0">
        <Tooltip text={t(f.helpKey)} />
      </span>
    </label>
  )

  return (
    <div className="space-y-4">
      {/* Beginner / Basic execution guards */}
      <div className="space-y-2.5">
        <p className="text-xs font-black text-gray-600 dark:text-gray-300">
          {t('scheduler.exec.basic_title')}
        </p>
        <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
          {BASIC_FLAGS.map(renderFlagCard)}
        </div>
        <div className="max-w-sm">
          <FieldLabel
            text={t('scheduler.exec.if_already_running')}
            tip={t('scheduler.exec.if_already_running_help')}
          />
          <select
            value={value.if_already_running}
            onChange={(e) => set({ if_already_running: e.target.value as any })}
            className={INPUT_CLS}
          >
            <option value="skip">{t('scheduler.exec.if_skip')}</option>
            <option value="wait">{t('scheduler.exec.if_wait')}</option>
            <option value="cancel_previous">{t('scheduler.exec.if_cancel_previous')}</option>
          </select>
        </div>
      </div>

      {/* Collapsible Advanced Controls */}
      <div className="overflow-hidden rounded-2xl border border-pastel-blue/30 bg-white/60 dark:border-dream-border dark:bg-dream-surface/40">
        <button
          type="button"
          onClick={() => setShowAdvancedControls((v) => !v)}
          className="flex w-full items-center justify-between px-4 py-2.5 text-xs font-black text-gray-600 transition-colors hover:bg-pastel-blue/10 dark:text-gray-200"
        >
          <span className="flex items-center gap-1.5">
            <SlidersHorizontal size={13} className="text-pastel-blue dark:text-dream-neon-blue" />
            <span>{t('scheduler.exec.advanced_toggle')}</span>
          </span>
          {showAdvancedControls ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
        </button>

        {showAdvancedControls && (
          <div className="space-y-3 border-t border-pastel-blue/20 p-3.5 pt-2.5 dark:border-dream-border">
            <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
              {ADVANCED_FLAGS.map(renderFlagCard)}
            </div>

            <div className="grid gap-2 md:grid-cols-3">
              <div className="min-w-0">
                <FieldLabel
                  text={t('scheduler.exec.exclusive_group')}
                  tip={t('scheduler.exec.exclusive_group_help')}
                />
                <ExclusiveGroupPicker
                  value={value.exclusive_group || ''}
                  candidates={exclusiveGroups}
                  onChange={(next) => set({ exclusive_group: next })}
                  placeholder={t('scheduler.exec.exclusive_group_placeholder')}
                  noneLabel={t('scheduler.exec.exclusive_group_none')}
                  customLabel={t('scheduler.exec.exclusive_group_custom')}
                />
              </div>
              <div className="min-w-0">
                <FieldLabel
                  text={t('scheduler.exec.max_runs_per_period')}
                  tip={t('scheduler.exec.max_runs_per_period_help')}
                />
                <NumberDraftInput
                  value={value.max_runs_per_period}
                  onChange={(n) => set({ max_runs_per_period: n })}
                  min={0}
                  className={INPUT_CLS}
                  placeholder="0"
                  ariaLabel={t('scheduler.exec.max_runs_per_period')}
                />
              </div>
              <div className="min-w-0">
                <FieldLabel
                  text={t('scheduler.exec.period_seconds')}
                  tip={t('scheduler.exec.period_seconds_help')}
                />
                <NumberDraftInput
                  value={value.period_seconds}
                  onChange={(n) => set({ period_seconds: n })}
                  min={0}
                  className={INPUT_CLS}
                  placeholder="0"
                  ariaLabel={t('scheduler.exec.period_seconds')}
                />
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
