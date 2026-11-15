'use client'

/**
 * EN: Diagnostic trace visualization panel for Scheduler Dry-Run simulation results, state transitions, and OS command interceptions.
 * JA: スケジューラー・ドライラン診断結果、仮想サーバー状態遷移、および OS 再起動抑止トレースを表示する診断パネル。
 */

import { AlertTriangle, ArrowRight, CheckCircle2, Clock, FlaskConical, ShieldCheck, XCircle } from 'lucide-react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { SchedulerDryRunResponse } from '@/lib/api'
import { formatDate, langToBcp47 } from '@/lib/utils'

const BADGE_OK = 'inline-flex items-center gap-1 rounded-xl bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200'
const BADGE_FAIL = 'inline-flex items-center gap-1 rounded-xl bg-rose-100 px-2.5 py-0.5 text-[11px] font-bold text-rose-800 dark:bg-rose-900/40 dark:text-rose-200'
const BADGE_WARN = 'inline-flex items-center gap-1 rounded-xl bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-900 dark:bg-amber-900/40 dark:text-amber-200'
const BADGE_INFO = 'inline-flex items-center gap-1 rounded-xl bg-pastel-blue/25 px-2.5 py-0.5 text-[11px] font-bold text-gray-800 dark:bg-dream-bg dark:text-gray-200'

/**
 * EN: Props accepted by SchedulerDryRunTracePanel component.
 * JA: SchedulerDryRunTracePanel コンポーネントのプロパティ定義。
 */
export interface SchedulerDryRunTracePanelProps {
  trace: SchedulerDryRunResponse | null
}

function stepBadgeClass(status: string): string {
  if (status === 'simulated') return BADGE_OK
  if (status === 'failed' || status === 'invalid') return BADGE_FAIL
  if (status === 'blocked_by_conditions' || status === 'skipped') return BADGE_WARN
  return BADGE_INFO
}

/**
 * EN: Renders comprehensive trigger diagnostics and step-by-step virtual execution traces.
 * JA: トリガー評価の詳細結果と逐次タスクチェーンの仮想状態遷移トレースを描画します。
 */
export default function SchedulerDryRunTracePanel({ trace }: SchedulerDryRunTracePanelProps) {
  const { t, lang } = useI18n()
  const locale = langToBcp47(lang)

  if (!trace) {
    return (
      <div className="card-puffy flex flex-col items-center justify-center gap-2 p-10 text-center text-gray-500 dark:text-gray-300">
        <FlaskConical size={32} className="text-violet-400" />
        <p className="text-sm font-bold text-gray-700 dark:text-white">{t('scheduler.test_console.empty_trace_title')}</p>
        <p className="max-w-lg text-xs">{t('scheduler.test_console.empty_trace_desc')}</p>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="card-puffy border-emerald-300/60 bg-emerald-50/60 p-4 dark:border-emerald-700/40 dark:bg-emerald-950/20">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldCheck size={18} className="text-emerald-600 dark:text-emerald-300" />
            <span className="text-sm font-black text-gray-900 dark:text-white">{trace.profile_name}</span>
            <span className={BADGE_OK}>{t('scheduler.test_console.zero_side_effects_badge')}</span>
            <Tooltip text={t('scheduler.test_console.zero_side_effects_tip')} ariaLabel={t('scheduler.test_console.zero_side_effects_badge')} />
          </div>
          <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-600 dark:text-gray-300">
            <Clock size={14} />
            <span>{t('scheduler.test_console.effective_now_label')}: {formatDate(trace.effective_now, trace.schedule_check.timezone || 'UTC', locale)}</span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="card-puffy space-y-2 p-4 text-xs">
          <div className="flex items-center justify-between">
            <span className="font-black text-gray-800 dark:text-white">{t('scheduler.test_console.schedule_check_title')}</span>
            <span className={trace.schedule_check.would_proceed ? BADGE_OK : BADGE_FAIL}>
              {trace.schedule_check.within_window ? t('scheduler.test_console.status_pass') : (trace.bypass_conditions ? t('scheduler.test_console.status_bypassed') : t('scheduler.test_console.status_fail'))}
            </span>
          </div>
          <p className="text-gray-600 dark:text-gray-300">
            {trace.schedule_check.kind} / {trace.schedule_check.timezone}
            {trace.schedule_check.reason ? ` (${trace.schedule_check.reason})` : ''}
          </p>
          {trace.schedule_check.next_runs.length > 0 && (
            <div className="space-y-1 pt-1 text-[11px] text-gray-500 dark:text-gray-400">
              <p className="font-bold">{t('scheduler.next_runs')}:</p>
              {trace.schedule_check.next_runs.map((dt) => (
                <p key={dt} className="font-mono">{formatDate(dt, trace.schedule_check.timezone || 'UTC', locale)}</p>
              ))}
            </div>
          )}
        </div>

        <div className="card-puffy space-y-2 p-4 text-xs">
          <div className="flex items-center justify-between">
            <span className="font-black text-gray-800 dark:text-white">{t('scheduler.test_console.global_check_title')}</span>
            <span className={trace.global_control_check.would_proceed ? BADGE_OK : BADGE_FAIL}>
              {trace.global_control_check.passed ? t('scheduler.test_console.status_pass') : (trace.bypass_conditions ? t('scheduler.test_console.status_bypassed') : t('scheduler.test_console.status_fail'))}
            </span>
          </div>
          <div className="flex flex-wrap gap-1.5 text-[11px]">
            {trace.global_control_check.require_confirmation && <span className={BADGE_WARN}>{t('scheduler.test_console.confirm_simulated_note')}</span>}
            {trace.global_control_check.exclusive_group && (
              <span className={BADGE_INFO}>{t('scheduler.test_console.exclusive_group')}: {trace.global_control_check.exclusive_group}</span>
            )}
            {trace.global_control_check.max_runs_per_period > 0 && (
              <span className={BADGE_INFO}>
                {t('scheduler.test_console.runs_counter')}: {trace.global_control_check.runs_in_period}/{trace.global_control_check.max_runs_per_period}
              </span>
            )}
          </div>
          {trace.global_control_check.reason && (
            <p className="font-semibold text-rose-600 dark:text-rose-300">{trace.global_control_check.reason}</p>
          )}
        </div>
      </div>

      {trace.server_traces.map((srv, srvIdx) => (
        <div key={srv.server_id || `global-${srvIdx}`} className="card-puffy space-y-4 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-black text-gray-900 dark:text-white">
                {srv.server_name || t('scheduler.scope_global')}
              </h3>
              <span className={srv.would_execute ? BADGE_OK : BADGE_WARN}>
                {srv.would_execute ? <CheckCircle2 size={12} /> : <XCircle size={12} />}
                {srv.would_execute ? t('scheduler.test_console.would_execute_yes') : t('scheduler.test_console.would_execute_no')}
              </span>
              <span className={BADGE_INFO}>
                {t('scheduler.test_console.virtual_state_transition')}: {srv.initial_server_status} <ArrowRight size={11} /> {srv.final_virtual_server_status}
              </span>
              {srv.os_power_state !== 'online' && (
                <span className={BADGE_WARN}>
                  <AlertTriangle size={12} />
                  {t('scheduler.test_console.os_power_badge')} ({srv.os_power_state})
                </span>
              )}
            </div>
            <Tooltip text={t('scheduler.test_console.virtual_state_tip')} ariaLabel={t('scheduler.test_console.virtual_state_transition')} />
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <div className="rounded-2xl border border-pastel-blue/30 bg-white/70 p-3 text-xs dark:border-dream-border dark:bg-dream-surface/50">
              <div className="mb-2 flex items-center justify-between">
                <span className="font-bold text-gray-700 dark:text-gray-200">{t('scheduler.test_console.conditions_title')}</span>
                <span className={srv.condition_check.passed ? BADGE_OK : BADGE_FAIL}>
                  {srv.condition_check.passed ? t('scheduler.test_console.status_pass') : t('scheduler.test_console.status_fail')}
                </span>
              </div>
              {srv.condition_check.leaf_traces.length === 0 ? (
                <p className="text-[11px] text-gray-500 dark:text-gray-400">{t('scheduler.test_console.no_conditions')}</p>
              ) : (
                <ul className="space-y-1.5">
                  {srv.condition_check.leaf_traces.map((leaf) => (
                    <li key={leaf.index} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-pastel-blue/10 px-2.5 py-1.5 text-[11px] dark:bg-dream-bg">
                      <span className="font-mono font-semibold text-gray-800 dark:text-gray-200">
                        {leaf.negate ? 'NOT ' : ''}{leaf.category}.{leaf.kind} ({leaf.operator} {String(leaf.expected ?? '')})
                      </span>
                      <span className={leaf.passed ? BADGE_OK : BADGE_FAIL}>
                        {t('scheduler.test_console.observed_value')}: {leaf.observed === null || leaf.observed === undefined ? 'N/A' : String(leaf.observed)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-2xl border border-pastel-blue/30 bg-white/70 p-3 text-xs dark:border-dream-border dark:bg-dream-surface/50">
              <div className="mb-2 flex items-center justify-between">
                <span className="font-bold text-gray-700 dark:text-gray-200">{t('scheduler.test_console.guards_title')}</span>
                <span className={srv.guard_check.passed ? BADGE_OK : BADGE_FAIL}>
                  {srv.guard_check.passed ? t('scheduler.test_console.status_pass') : t('scheduler.test_console.status_fail')}
                </span>
              </div>
              {srv.guard_check.reasons.length === 0 ? (
                <p className="text-[11px] text-gray-500 dark:text-gray-400">{t('scheduler.test_console.guards_clear')}</p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {srv.guard_check.reasons.map((r, i) => (
                    <span key={`${r}-${i}`} className={BADGE_FAIL}>{r}</span>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="space-y-2">
            <p className="text-xs font-black text-gray-800 dark:text-white">{t('scheduler.test_console.task_steps_title')}</p>
            {srv.task_steps.map((step, idx) => (
              <div key={`${step.task_type}-${idx}`} className="rounded-2xl border border-pastel-blue/30 bg-white/80 p-3 text-xs dark:border-dream-border dark:bg-dream-surface/60">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-black text-violet-600 dark:text-violet-300">#{idx + 1}</span>
                    <span className="font-bold text-gray-900 dark:text-white">{step.task_type}</span>
                    {step.label && <span className="text-gray-500 dark:text-gray-400">({step.label})</span>}
                    <span className={stepBadgeClass(step.status)}>{step.status}</span>
                    {step.status_before !== step.status_after && (
                      <span className={BADGE_INFO}>{step.status_before} <ArrowRight size={10} /> {step.status_after}</span>
                    )}
                    {step.os_power_simulated && (
                      <span className={BADGE_WARN}>
                        <AlertTriangle size={12} /> {t('scheduler.test_console.os_power_intercepted')}: {step.os_power_simulated}
                      </span>
                    )}
                  </div>
                  <span className="font-mono text-[11px] text-gray-500 dark:text-gray-400">{step.message}</span>
                </div>
                {step.task_type === 'wait' && step.clock_before !== step.clock_after && (
                  <p className="mt-1.5 font-mono text-[11px] text-gray-600 dark:text-gray-300">
                    {t('scheduler.test_console.virtual_clock')}: {formatDate(step.clock_before, trace.schedule_check.timezone || 'UTC', locale)} <ArrowRight size={10} className="inline" /> {formatDate(step.clock_after, trace.schedule_check.timezone || 'UTC', locale)}
                  </p>
                )}
                {step.preview && Object.keys(step.preview).length > 0 && (
                  <pre className="mt-2 overflow-x-auto rounded-xl bg-pastel-blue/10 p-2 font-mono text-[11px] text-gray-700 dark:bg-dream-bg dark:text-gray-300">
                    {JSON.stringify(step.preview, null, 2)}
                  </pre>
                )}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}
