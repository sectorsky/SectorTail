'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Localized diagnostic trace panel displaying virtual automation dry-run evaluations and step previews.
 * JA: オートメーション・ドライランの条件評価・仮想遷移・各タスクステップ結果をローカライズ表示するトレースパネル。
 */

import { useState } from 'react'
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Code2,
  FlaskConical,
  Power,
  ShieldCheck,
  XCircle,
} from 'lucide-react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import type { AutomationDryRunResponse } from '@/lib/api'
import { translateKeySafe } from '@/lib/utils'
import {
  formatConditionLeafKind,
  formatConditionReason,
  formatOsPowerState,
  formatServerStatus,
  formatStepMessage,
  formatStepStatus,
  formatTaskTypeLabel,
} from './dryRunFormatters'

/**
 * EN: Props accepted by AutomationDryRunTracePanel component.
 * JA: AutomationDryRunTracePanel コンポーネントのプロパティ定義。
 */
export interface AutomationDryRunTracePanelProps {
  trace: AutomationDryRunResponse | null
}

function StatusBadge({ ok, bypass, passLabel, failLabel, bypassLabel }: {
  ok: boolean
  bypass?: boolean
  passLabel: string
  failLabel: string
  bypassLabel?: string
}) {
  if (bypass && bypassLabel) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-violet-100 px-2.5 py-0.5 text-xs font-black text-violet-700 dark:bg-violet-500/20 dark:text-violet-200">
        {bypassLabel}
      </span>
    )
  }
  return ok ? (
    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-black text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-200">
      <CheckCircle2 size={12} />
      {passLabel}
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-black text-rose-700 dark:bg-rose-500/20 dark:text-rose-200">
      <XCircle size={12} />
      {failLabel}
    </span>
  )
}

function CheckCard({ title, ok, bypassed, children }: { title: string; ok: boolean; bypassed: boolean; children: React.ReactNode }) {
  const { t } = useI18n()
  return (
    <section className="space-y-1.5 rounded-2xl border border-pastel-blue/25 bg-white/70 p-3 dark:border-dream-border dark:bg-dream-bg/50">
      <div className="flex items-center justify-between gap-2">
        <h4 className="text-xs font-black text-gray-700 dark:text-gray-200">{title}</h4>
        <StatusBadge
          ok={ok}
          bypass={bypassed && !ok}
          passLabel={t('automation.test_console.status_pass')}
          failLabel={t('automation.test_console.status_fail')}
          bypassLabel={t('automation.test_console.status_bypassed')}
        />
      </div>
      {children}
    </section>
  )
}

export default function AutomationDryRunTracePanel({ trace }: AutomationDryRunTracePanelProps) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const [expandedJsonKeys, setExpandedJsonKeys] = useState<Record<string, boolean>>({})

  const toggleJson = (key: string) =>
    setExpandedJsonKeys((prev) => ({ ...prev, [key]: !prev[key] }))

  if (!trace) {
    return (
      <div className="card-puffy flex min-h-[320px] flex-col items-center justify-center p-8 text-center xl:min-h-[480px]">
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-pastel-blue/20 text-pastel-blue dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue">
          <FlaskConical size={22} />
        </div>
        <h3 className="text-sm font-black text-gray-800 dark:text-white">{t('automation.test_console.empty_trace_title')}</h3>
        <p className="mt-1.5 max-w-md text-xs text-gray-500 dark:text-gray-400">{t('automation.test_console.empty_trace_desc')}</p>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="card-puffy p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-sm font-black text-gray-800 dark:text-white">{trace.profile_name}</p>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              {t('automation.test_console.effective_now_label')}: {formatDateTZ(trace.effective_now)}
            </p>
          </div>
          {trace.side_effects_guaranteed_zero && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 text-xs font-black text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-200">
              <ShieldCheck size={13} />
              {t('automation.test_console.zero_side_effects_badge')}
              <Tooltip text={t('automation.test_console.zero_side_effects_tip')} />
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <CheckCard title={t('automation.tab_trigger')} ok={trace.trigger_check.passed} bypassed={trace.bypass_conditions}>
            {trace.trigger_check.type === 'schedule' ? (
              <p className="text-xs text-gray-600 dark:text-gray-300">
                {t('automation.test_console.schedule_assumed')} ({trace.trigger_check.timezone})
              </p>
            ) : (
              <ul className="space-y-1">
                {trace.trigger_check.events.map((event) => (
                  <li key={event.id} className="flex items-start gap-1.5 text-xs text-gray-600 dark:text-gray-300">
                    {event.matched ? <CheckCircle2 size={13} className="mt-0.5 shrink-0 text-emerald-500" /> : <XCircle size={13} className="mt-0.5 shrink-0 text-rose-400" />}
                    <span>
                      {t(`automation.event.${event.kind}`)}
                      {event.reasons.length > 0 && ` — ${event.reasons.map((r) => formatConditionReason(r, t)).join(', ')}`}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </CheckCard>

          <CheckCard title={t('automation.test_console.control_check_title')} ok={trace.control_check.passed} bypassed={trace.bypass_conditions}>
            <p className="text-xs text-gray-600 dark:text-gray-300">
              {trace.control_check.reasons.length === 0
                ? t('automation.test_console.controls_clear')
                : trace.control_check.reasons.map((r) => translateKeySafe(t, `automation.suppressed_reason_${r}`, r)).join(' / ')}
            </p>
            {trace.control_check.max_runs_per_period > 0 && (
              <p className="text-[11px] text-gray-400">{t('automation.test_console.runs_counter')}: {trace.control_check.runs_in_period}/{trace.control_check.max_runs_per_period}</p>
            )}
            {trace.control_check.require_confirmation && (
              <p className="text-[11px] font-bold text-amber-600 dark:text-amber-300">{t('automation.test_console.confirm_simulated_note')}</p>
            )}
          </CheckCard>
        </div>
      </div>

      <div className="card-puffy p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-black text-gray-800 dark:text-white">
                {trace.server_name || t('automation.scope_global')}
              </span>
              <StatusBadge
                ok={trace.would_execute}
                passLabel={t('automation.test_console.would_execute_yes')}
                failLabel={t('automation.test_console.would_execute_no')}
              />
            </div>
            {trace.os_power_state !== 'online' && (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-black text-amber-700 dark:bg-amber-500/20 dark:text-amber-200">
                <Power size={12} />
                {formatOsPowerState(trace.os_power_state, t)}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 rounded-xl bg-pastel-blue/10 px-3 py-2 text-xs dark:bg-dream-bg/60">
            <span className="font-bold text-gray-600 dark:text-gray-300">{t('automation.test_console.virtual_state_transition')}</span>
            <Tooltip text={t('automation.test_console.virtual_state_tip')} />
            <span className="rounded-lg bg-white px-2 py-0.5 font-bold text-gray-700 dark:bg-dream-surface dark:text-gray-200">
              {formatServerStatus(trace.initial_server_status, t)}
            </span>
            <ArrowRight size={13} className="text-pastel-blue dark:text-dream-neon-blue" />
            <span className="rounded-lg bg-white px-2 py-0.5 font-bold text-gray-700 dark:bg-dream-surface dark:text-gray-200">
              {formatServerStatus(trace.final_virtual_server_status, t)}
            </span>
          </div>

          <div className="space-y-1.5">
            <p className="text-xs font-black text-gray-700 dark:text-gray-200">{t('automation.test_console.conditions_title')}</p>
            {trace.condition_check.leaf_traces.length === 0 ? (
              <p className="text-xs text-gray-500 dark:text-gray-400">{t('automation.test_console.no_conditions')}</p>
            ) : (
              <div className="space-y-1.5">
                {trace.condition_check.leaf_traces.map((leaf) => (
                  <div key={leaf.index} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-pastel-blue/25 bg-white/70 px-3 py-2 text-xs dark:border-dream-border dark:bg-dream-bg/50">
                    <div className="space-y-0.5">
                      <span className="font-bold text-gray-700 dark:text-gray-200">{formatConditionLeafKind(leaf.category, leaf.kind, t)}</span>
                      <p className="text-[11px] text-gray-500 dark:text-gray-400">
                        {t('automation.test_console.observed_value')}: {leaf.observed == null ? '-' : String(leaf.observed)}
                        {leaf.reasons.length > 0 ? ` — ${leaf.reasons.map((r) => formatConditionReason(r, t)).join(', ')}` : ''}
                      </p>
                    </div>
                    <StatusBadge ok={leaf.passed} passLabel={t('automation.test_console.status_pass')} failLabel={t('automation.test_console.status_fail')} />
                  </div>
                ))}
              </div>
            )}
          </div>

          {trace.task_steps.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-black text-gray-700 dark:text-gray-200">{t('automation.test_console.task_steps_title')}</p>
              {trace.task_steps.map((step, sIdx) => {
                const jsonKey = `step-${sIdx}`
                const isJsonOpen = Boolean(expandedJsonKeys[jsonKey])
                const hasPreview = step.preview && Object.keys(step.preview).length > 0
                return (
                  <div key={jsonKey} className="rounded-2xl border border-pastel-blue/25 bg-white/80 p-3 dark:border-dream-border dark:bg-dream-bg/50 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-pastel-blue/20 text-xs font-black text-gray-700 dark:bg-dream-neon-blue/20 dark:text-white">
                          {sIdx + 1}
                        </span>
                        <span className="text-xs font-black text-gray-800 dark:text-white">
                          {step.label || formatTaskTypeLabel(step.task_type, t)}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        {step.os_power_simulated && (
                          <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-bold text-amber-800 dark:bg-amber-500/20 dark:text-amber-200">
                            {t('automation.test_console.os_power_intercepted')}
                          </span>
                        )}
                        <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-black ${
                          step.status === 'failed'
                            ? 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-200'
                            : step.skipped
                              ? 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-200'
                              : 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-200'
                        }`}>
                          {formatStepStatus(step.status, t)}
                        </span>
                      </div>
                    </div>
                    <p className="text-xs text-gray-600 dark:text-gray-300">{formatStepMessage(step.message, t)}</p>
                    <div className="flex flex-wrap items-center gap-3 text-[11px] text-gray-400 dark:text-gray-400">
                      <span>{formatServerStatus(step.status_before, t)} → {formatServerStatus(step.status_after, t)}</span>
                      <span className="inline-flex items-center gap-1">
                        <Clock size={11} />
                        {t('automation.test_console.virtual_clock')}: {formatDateTZ(step.clock_before)} → {formatDateTZ(step.clock_after)}
                      </span>
                    </div>
                    {hasPreview && (
                      <div>
                        <button
                          type="button"
                          onClick={() => toggleJson(jsonKey)}
                          className="inline-flex items-center gap-1 text-[11px] font-bold text-pastel-blue hover:underline dark:text-dream-neon-blue"
                        >
                          <Code2 size={12} />
                          <span>{t('automation.test_console.toggle_raw_preview')}</span>
                          {isJsonOpen ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                        </button>
                        {isJsonOpen && (
                          <pre className="mt-1.5 max-h-48 overflow-auto rounded-xl bg-gray-900/90 p-2.5 text-[11px] text-gray-100">
                            {JSON.stringify(step.preview, null, 2)}
                          </pre>
                        )}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>
    </div>
  )
}
