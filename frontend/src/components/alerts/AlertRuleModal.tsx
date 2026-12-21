'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Alert rule creation/editing modal with beginner presets and collapsible advanced thresholds.
 * JA: 初心者向けプリセットと折りたたみ可能な詳細設定を備えたアラートルール作成・編集モーダル。
 */

import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ChevronDown, ChevronRight, FlaskConical, SlidersHorizontal, Sparkles, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import AlertRuleDryRunModal from '@/components/alerts/AlertRuleDryRunModal'
import Tooltip from '@/components/Tooltip'
import AlertRuleAdvancedFields, { type AlertNumericDrafts } from './AlertRuleAdvancedFields'
import { ALERT_RULE_PRESETS } from './alertRulePresets'

export interface AlertRuleFormData {
  server_id: string | null
  name: string
  metric: string
  operator: string
  threshold: number
  unit: string
  severity: string
  duration_seconds: number
  recover_threshold: number | null
  cooldown_seconds: number
  renotify_interval_seconds: number
  max_notifications: number
  channels: string[]
  schedule_config: { enabled: boolean; start_minute: number | null; end_minute: number | null; weekdays: number[] | null }
  action_config: { action: string }
  is_enabled: boolean
}

const METRICS = ['cpu_percent', 'memory_mb', 'tps', 'mspt', 'player_count', 'disk_free_mb', 'uptime_percent', 'collection_delay_ms', 'missing_rate_percent'] as const
const SEVERITIES = ['info', 'warning', 'critical'] as const
const CHANNELS = ['web', 'discord', 'email', 'webhook'] as const

const DEFAULT_UNITS: Record<string, string> = {
  cpu_percent: '%', memory_mb: 'MB', tps: '', mspt: 'ms', player_count: '',
  disk_free_mb: 'MB', uptime_percent: '%', collection_delay_ms: 'ms', missing_rate_percent: '%',
}

function resolveUnit(metric: string, operator: string): string {
  if (operator === 'anomaly_zscore') return 'σ'
  if (operator === 'anomaly_spike') return '%'
  return DEFAULT_UNITS[metric] ?? ''
}

function emptyForm(): AlertRuleFormData {
  return {
    server_id: null, name: '', metric: 'cpu_percent', operator: 'ge',
    threshold: 90, unit: '%', severity: 'warning', duration_seconds: 300,
    recover_threshold: null, cooldown_seconds: 300, renotify_interval_seconds: 3600, max_notifications: 10,
    channels: ['web'], schedule_config: { enabled: false, start_minute: null, end_minute: null, weekdays: null },
    action_config: { action: 'none' }, is_enabled: true,
  }
}

interface Props {
  servers: { id: string; name: string; display_name?: string }[]
  availableChannels: Record<string, boolean>
  initial?: Partial<AlertRuleFormData> & { id?: string }
  onClose: () => void
  onSubmit: (data: AlertRuleFormData) => Promise<void>
  isAdmin: boolean
}

export default function AlertRuleModal({ servers, availableChannels, initial, onClose, onSubmit, isAdmin }: Props) {
  const { t } = useI18n()
  const [form, setForm] = useState<AlertRuleFormData>(() => ({
    ...emptyForm(),
    server_id: initial?.server_id ?? (!isAdmin ? (servers[0]?.id ?? null) : null),
  }))
  const [drafts, setDrafts] = useState<AlertNumericDrafts>({ threshold: '90', duration: '300', cooldown: '300', renotify: '3600', maxNotif: '10' })
  const [showAdvanced, setShowAdvanced] = useState<boolean>(
    () => Boolean(
      initial?.id && (
        initial.operator === 'anomaly_zscore' || initial.operator === 'anomaly_spike' ||
        initial.schedule_config?.enabled || (initial.action_config?.action && initial.action_config.action !== 'none') ||
        initial.recover_threshold != null
      ),
    ),
  )
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const base = emptyForm()
    const next = initial ? {
      ...base, ...initial,
      schedule_config: { ...base.schedule_config, ...(initial.schedule_config || {}) },
      action_config: { ...base.action_config, ...(initial.action_config || {}) },
    } : { ...base, server_id: !isAdmin && servers.length > 0 ? (servers[0]?.id ?? null) : null }
    setForm(next)
    setDrafts({
      threshold: String(next.threshold ?? 0),
      duration: String(next.duration_seconds ?? 0),
      cooldown: String(next.cooldown_seconds ?? 0),
      renotify: String(next.renotify_interval_seconds ?? 0),
      maxNotif: String(next.max_notifications ?? 0),
    })
  }, [initial, isAdmin, servers])

  const set = <K extends keyof AlertRuleFormData>(key: K, value: AlertRuleFormData[K]) => setForm(f => ({ ...f, [key]: value }))
  const applyPreset = (patch: Partial<AlertRuleFormData>, labelKey: string) => {
    setForm(f => {
      const next = { ...f, ...patch }
      if (!f.name.trim()) next.name = t(labelKey)
      next.unit = resolveUnit(next.metric, next.operator)
      return next
    })
    if (patch.threshold !== undefined) setDrafts(d => ({ ...d, threshold: String(patch.threshold) }))
    if (patch.duration_seconds !== undefined) setDrafts(d => ({ ...d, duration: String(patch.duration_seconds) }))
  }

  const buildPayload = (): AlertRuleFormData => {
    const parseNonNeg = (raw: string, fallback: number) => {
      const n = Number(raw)
      return raw.trim() === '' || Number.isNaN(n) ? fallback : Math.max(0, n)
    }
    const parsedThreshold = Number(drafts.threshold)
    return {
      ...form,
      unit: resolveUnit(form.metric, form.operator),
      threshold: drafts.threshold.trim() === '' || Number.isNaN(parsedThreshold) ? form.threshold : parsedThreshold,
      duration_seconds: parseNonNeg(drafts.duration, 0),
      cooldown_seconds: parseNonNeg(drafts.cooldown, 0),
      renotify_interval_seconds: parseNonNeg(drafts.renotify, 0),
      max_notifications: parseNonNeg(drafts.maxNotif, 0),
    }
  }

  const [dryRunPayload, setDryRunPayload] = useState<AlertRuleFormData | null>(null)

  const submit = async () => {
    setSaving(true)
    try { await onSubmit(buildPayload()) } finally { setSaving(false) }
  }

  const unitLabel = resolveUnit(form.metric, form.operator)
  const inputCls = 'w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-800 dark:bg-dream-surface dark:text-white dark:border-dream-border focus:border-pastel-blue focus:outline-none'
  const labelCls = 'block text-xs font-black text-gray-500 dark:text-gray-300 mb-1'

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
        className="fixed inset-0 z-[10000] flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
        role="dialog" aria-modal="true" aria-label={t('alerts.rule_editor')}
        onClick={(e) => e.target === e.currentTarget && onClose()}
      >
        <motion.div
          initial={{ scale: 0.9, y: 20, opacity: 0 }} animate={{ scale: 1, y: 0, opacity: 1 }} exit={{ scale: 0.9, y: 20, opacity: 0 }}
          transition={{ type: 'spring', damping: 26, stiffness: 310 }}
          className="card-puffy max-h-[90vh] w-full max-w-2xl overflow-y-auto p-6"
        >
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-lg font-black text-gray-800 dark:text-white">{initial?.id ? t('alerts.edit_rule') : t('alerts.create_rule')}</h2>
            <button type="button" onClick={onClose} className="rounded-xl p-1.5 text-gray-500 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-dream-border" aria-label={t('common.cancel')}><X size={18} /></button>
          </div>

          {!initial?.id && (
            <div className="mb-4 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 p-3 dark:border-dream-border dark:bg-dream-bg/50">
              <p className="mb-2 flex items-center gap-1.5 text-xs font-black text-gray-700 dark:text-gray-200">
                <Sparkles size={13} className="text-pastel-pink" />
                {t('alerts.presets_title')}
              </p>
              <div className="flex flex-wrap gap-1.5">
                {ALERT_RULE_PRESETS.map(p => (
                  <button
                    key={p.id} type="button" onClick={() => applyPreset(p.patch, p.labelKey)}
                    className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-xs font-bold text-gray-700 shadow-sm transition hover:-translate-y-0.5 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-bg"
                  >
                    {t(p.labelKey)}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className={labelCls}>{t('alerts.name')}</label>
              <input className={inputCls} value={form.name} onChange={e => set('name', e.target.value)} placeholder={t('alerts.name_placeholder')} maxLength={128} />
            </div>
            <div>
              <label className={labelCls}>{t('alerts.server')}</label>
              <select className={inputCls} value={form.server_id ?? ''} onChange={e => set('server_id', e.target.value || null)}>
                {isAdmin && <option value="">{t('alerts.server_all')}</option>}
                {servers.map(s => <option key={s.id} value={s.id}>{s.display_name || s.name}</option>)}
              </select>
            </div>
            <div>
              <label className="mb-1 flex items-center gap-1.5 text-xs font-black text-gray-500 dark:text-gray-300">
                <span>{t('alerts.metric')}</span>
                <Tooltip text={t(`alerts.metric_tip_${form.metric}`)} />
              </label>
              <select className={inputCls} value={form.metric} onChange={e => { const m = e.target.value; setForm(f => ({ ...f, metric: m, unit: resolveUnit(m, f.operator) })) }}>
                {METRICS.map(m => <option key={m} value={m}>{t(`alerts.metric_${m}`)}</option>)}
              </select>
              <p className="mt-1 text-[10.5px] leading-snug text-gray-500 dark:text-gray-400">
                {t(`alerts.metric_tip_${form.metric}`)}
              </p>
            </div>
            <div>
              <label className={labelCls}>{t('alerts.threshold')}{unitLabel ? ` (${unitLabel})` : ''}</label>
              <input type="number" step="any" className={inputCls} value={drafts.threshold} onChange={e => setDrafts(d => ({ ...d, threshold: e.target.value }))} />
            </div>
            <div>
              <label className={labelCls}>{t('alerts.severity')}</label>
              <select className={inputCls} value={form.severity} onChange={e => set('severity', e.target.value)}>
                {SEVERITIES.map(s => <option key={s} value={s}>{t(`alerts.severity_${s}`)}</option>)}
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className={labelCls}>{t('alerts.channels')}</label>
              <div className="flex flex-wrap gap-2" role="group" aria-label={t('alerts.channels')}>
                {CHANNELS.map(ch => {
                  const available = availableChannels[ch] !== false
                  const selected = form.channels.includes(ch)
                  return (
                    <button
                      key={ch} type="button" disabled={!available} aria-pressed={selected}
                      title={!available ? t('alerts.channel_unavailable') : undefined}
                      onClick={() => set('channels', selected ? form.channels.filter(c => c !== ch) : [...form.channels, ch])}
                      className={`rounded-full border px-3 py-1.5 text-xs font-bold transition ${
                        selected ? 'border-transparent bg-pastel-blue text-gray-800 dark:bg-dream-neon-blue dark:text-gray-900' : 'border-gray-300 bg-white text-gray-600 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300'
                      } ${!available ? 'cursor-not-allowed opacity-40' : ''}`}
                    >
                      {t(`alerts.channel_${ch}`)}
                    </button>
                  )
                })}
              </div>
            </div>
            <div className="sm:col-span-2 rounded-2xl border border-pastel-blue/30 dark:border-dream-border overflow-hidden">
              <button type="button" onClick={() => setShowAdvanced(v => !v)} className="flex w-full items-center justify-between bg-pastel-blue/5 px-4 py-2.5 text-xs font-black text-gray-700 hover:bg-pastel-blue/15 dark:bg-dream-bg/40 dark:text-gray-200">
                <span className="flex items-center gap-1.5"><SlidersHorizontal size={13} />{t('alerts.advanced_toggle')}</span>
                {showAdvanced ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
              </button>
              {showAdvanced && (
                <AlertRuleAdvancedFields form={form} setForm={setForm} drafts={drafts} setDrafts={setDrafts} resolveUnit={resolveUnit} inputCls={inputCls} />
              )}
            </div>
          </div>

          <div className="mt-6 flex flex-wrap items-center justify-between gap-2">
            <button
              type="button"
              onClick={() => setDryRunPayload(buildPayload())}
              className="inline-flex items-center gap-1.5 rounded-xl border border-violet-300/60 bg-violet-50 px-3.5 py-2 text-xs font-black text-violet-700 hover:bg-violet-100 dark:border-dream-neon-purple/40 dark:bg-dream-neon-purple/15 dark:text-violet-200"
            >
              <FlaskConical size={14} /> {t('alerts.dry_run_btn')}
            </button>
            <div className="flex gap-2">
              <button type="button" onClick={onClose} className="rounded-xl bg-gray-100 px-4 py-2 text-sm font-bold text-gray-600 hover:bg-gray-200 dark:bg-dream-border dark:text-gray-200 dark:hover:bg-dream-bg">{t('common.cancel')}</button>
              <button type="button" onClick={submit} disabled={saving} className="btn-puffy px-5 py-2 text-sm font-black text-gray-800 disabled:opacity-50">
                {saving ? t('common.saving') : t('common.save')}
              </button>
            </div>
          </div>
        </motion.div>
        {dryRunPayload && (
          <AlertRuleDryRunModal
            open={Boolean(dryRunPayload)}
            ruleName={dryRunPayload.name}
            draftPayload={dryRunPayload}
            onClose={() => setDryRunPayload(null)}
          />
        )}
      </motion.div>
    </AnimatePresence>
  )
}
