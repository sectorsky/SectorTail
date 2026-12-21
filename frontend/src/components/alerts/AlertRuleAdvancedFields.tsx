'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Collapsible advanced configuration fields for AlertRuleModal (operators, sensitivity, hysteresis, schedule, actions).
 * JA: AlertRuleModal 向けの折りたたみ詳細設定フォーム（演算子・感度・ヒステリシス・評価スケジュール・自動対応）。
 */

import type { Dispatch, SetStateAction } from 'react'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { AlertRuleFormData } from './AlertRuleModal'

const OPERATORS = ['ge', 'gt', 'le', 'lt', 'eq', 'ne', 'anomaly_zscore', 'anomaly_spike'] as const
const ACTIONS = ['none', 'warning', 'backup_proposal', 'restart_proposal'] as const

const minuteToTime = (m: number | null) =>
  m == null ? '' : `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`
const timeToMinute = (v: string) => {
  if (!v) return null
  const [h, m] = v.split(':').map(Number)
  return Number.isNaN(h) || Number.isNaN(m) ? null : (h * 60 + m) % 1440
}

export interface AlertNumericDrafts {
  threshold: string
  duration: string
  cooldown: string
  renotify: string
  maxNotif: string
}

interface Props {
  form: AlertRuleFormData
  setForm: Dispatch<SetStateAction<AlertRuleFormData>>
  drafts: AlertNumericDrafts
  setDrafts: Dispatch<SetStateAction<AlertNumericDrafts>>
  resolveUnit: (metric: string, operator: string) => string
  inputCls: string
}

export default function AlertRuleAdvancedFields({
  form, setForm, drafts, setDrafts, resolveUnit, inputCls,
}: Props) {
  const { t } = useI18n()
  const set = <K extends keyof AlertRuleFormData>(k: K, v: AlertRuleFormData[K]) => setForm((f) => ({ ...f, [k]: v }))

  return (
    <div className="grid grid-cols-1 gap-3 border-t border-pastel-blue/20 p-4 sm:grid-cols-2 dark:border-dream-border">
      <div>
        <label className="mb-1 flex items-center gap-1.5 text-xs font-black text-gray-500 dark:text-gray-300">
          <span>{t('alerts.operator')}</span>
          <Tooltip text={t('alerts.tip_operator')} />
        </label>
        <select
          className={inputCls}
          value={form.operator}
          onChange={(e) => {
            const op = e.target.value
            const th = op === 'anomaly_zscore' ? 3.0 : op === 'anomaly_spike' ? 50 : form.threshold
            setForm((f) => ({ ...f, operator: op, unit: resolveUnit(f.metric, op), threshold: th }))
            if (op === 'anomaly_zscore' || op === 'anomaly_spike') setDrafts((d) => ({ ...d, threshold: String(th) }))
          }}
        >
          {OPERATORS.map((o) => <option key={o} value={o}>{t(`alerts.op_${o}`)}</option>)}
        </select>
      </div>
      <div>
        <label className="mb-1 flex items-center gap-1.5 text-xs font-black text-gray-500 dark:text-gray-300">
          <span>{t('alerts.duration_seconds')}</span>
          <Tooltip text={t('alerts.tip_duration_seconds')} />
        </label>
        <input type="number" min={0} className={inputCls} value={drafts.duration} onChange={(e) => setDrafts((d) => ({ ...d, duration: e.target.value }))} />
      </div>
      {(form.operator === 'anomaly_zscore' || form.operator === 'anomaly_spike') && (
        <div className="sm:col-span-2 rounded-xl border border-pastel-blue/30 bg-pastel-blue/5 p-3 dark:border-dream-border dark:bg-dream-bg/50">
          <p className="mb-1.5 text-xs font-black text-gray-600 dark:text-gray-300">{t('alerts.sensitivity')}</p>
          <div className="flex flex-wrap gap-2">
            {(['low', 'medium', 'high'] as const).map((lvl) => {
              const v = form.operator === 'anomaly_zscore' ? (lvl === 'low' ? 3.5 : lvl === 'medium' ? 3.0 : 2.0) : (lvl === 'low' ? 80 : lvl === 'medium' ? 50 : 30)
              const active = Math.abs(Number(drafts.threshold) - v) < 0.05
              return (
                <button
                  key={lvl} type="button"
                  onClick={() => { set('threshold', v); setDrafts((d) => ({ ...d, threshold: String(v) })) }}
                  className={`rounded-xl px-3 py-1 text-xs font-bold ${active ? 'bg-pastel-blue text-gray-800 dark:bg-dream-neon-blue dark:text-gray-900' : 'bg-white text-gray-600 dark:bg-dream-surface dark:text-gray-300'}`}
                >
                  {form.operator === 'anomaly_zscore' ? t(`alerts.sensitivity_${lvl}`) : `${t(`alerts.sensitivity_spike_${lvl}`)} (${v}%)`}
                </button>
              )
            })}
          </div>
          <p className="mt-1.5 text-[11px] text-gray-500 dark:text-gray-400">
            {form.operator === 'anomaly_spike' ? t('alerts.spike_hint') : t('alerts.sensitivity_hint')}
          </p>
        </div>
      )}
      <div>
        <label className="mb-1 flex items-center gap-1.5 text-xs font-black text-gray-500 dark:text-gray-300">
          <span>{t('alerts.recover_threshold')}</span>
          <Tooltip text={t('alerts.tip_recover_threshold')} />
        </label>
        <input type="number" step="any" className={inputCls} value={form.recover_threshold ?? ''} placeholder={t('alerts.recover_hint')} onChange={(e) => set('recover_threshold', e.target.value === '' ? null : Number(e.target.value))} />
      </div>
      <div>
        <label className="mb-1 flex items-center gap-1.5 text-xs font-black text-gray-500 dark:text-gray-300">
          <span>{t('alerts.cooldown_seconds')}</span>
          <Tooltip text={t('alerts.tip_cooldown_seconds')} />
        </label>
        <input type="number" min={0} className={inputCls} value={drafts.cooldown} onChange={(e) => setDrafts((d) => ({ ...d, cooldown: e.target.value }))} />
      </div>
      <div>
        <label className="mb-1 flex items-center gap-1.5 text-xs font-black text-gray-500 dark:text-gray-300">
          <span>{t('alerts.renotify_interval_seconds')}</span>
          <Tooltip text={t('alerts.tip_renotify_interval_seconds')} />
        </label>
        <input type="number" min={0} className={inputCls} value={drafts.renotify} onChange={(e) => setDrafts((d) => ({ ...d, renotify: e.target.value }))} />
      </div>
      <div>
        <label className="mb-1 flex items-center gap-1.5 text-xs font-black text-gray-500 dark:text-gray-300">
          <span>{t('alerts.max_notifications')}</span>
          <Tooltip text={t('alerts.tip_max_notifications')} />
        </label>
        <input type="number" min={0} className={inputCls} value={drafts.maxNotif} onChange={(e) => setDrafts((d) => ({ ...d, maxNotif: e.target.value }))} />
      </div>
      <div className="sm:col-span-2 flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-xs font-black text-gray-600 dark:text-gray-300">
          <input type="checkbox" checked={form.schedule_config.enabled} onChange={(e) => set('schedule_config', { ...form.schedule_config, enabled: e.target.checked })} />
          {t('alerts.schedule_enabled')}
        </label>
        {form.schedule_config.enabled && (
          <div className="flex flex-wrap items-center gap-2">
            <input type="time" className={inputCls + ' !w-auto'} value={minuteToTime(form.schedule_config.start_minute)} onChange={(e) => set('schedule_config', { ...form.schedule_config, start_minute: timeToMinute(e.target.value) })} aria-label={t('alerts.schedule_start')} />
            <span className="text-xs text-gray-400">–</span>
            <input type="time" className={inputCls + ' !w-auto'} value={minuteToTime(form.schedule_config.end_minute)} onChange={(e) => set('schedule_config', { ...form.schedule_config, end_minute: timeToMinute(e.target.value) })} aria-label={t('alerts.schedule_end')} />
          </div>
        )}
      </div>
      <div className="sm:col-span-2">
        <label className="mb-1 flex items-center gap-1.5 text-xs font-black text-gray-500 dark:text-gray-300">
          <span>{t('alerts.action')}</span>
          <Tooltip text={t('alerts.tip_action')} />
        </label>
        <select className={inputCls} value={form.action_config.action} onChange={(e) => set('action_config', { action: e.target.value })}>
          {ACTIONS.map((a) => <option key={a} value={a}>{t(`alerts.action_${a}`)}</option>)}
        </select>
      </div>
      <label className="flex items-center gap-2 text-xs font-bold text-gray-600 dark:text-gray-300 sm:col-span-2">
        <input type="checkbox" checked={form.is_enabled} onChange={(e) => set('is_enabled', e.target.checked)} />
        {t('alerts.enabled')}
      </label>
    </div>
  )
}
