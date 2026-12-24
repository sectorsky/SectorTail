'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Creates or edits a notification rule. The sentence at the top always says what the current input means.
 * JA: 通知ルールの作成と編集。いまの入力がどういう意味になるかを、上部の 1 文に常に表示する。
 */
import { useEffect, useId, useState, type FormEvent } from 'react'
import { FlaskConical } from 'lucide-react'
import AlertRuleAdvancedFields from '@/components/alerts/AlertRuleAdvancedFields'
import AlertRuleDryRunModal from '@/components/alerts/AlertRuleDryRunModal'
import { ALERT_RULE_PRESETS } from '@/components/alerts/alertRulePresets'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { ALERT_METRICS, ALERT_SEVERITIES, describeAlertRule, isAnomalyOperator, resolveAlertUnit, type AlertRuleFormData } from '@/lib/alertRules'
import { cn } from '@/lib/utils'

const CHANNELS = ['web', 'discord', 'email', 'webhook'] as const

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
  const formId = useId()
  const isEdit = Boolean(initial?.id)
  const [form, setForm] = useState<AlertRuleFormData>(emptyForm)
  const [saving, setSaving] = useState(false)
  const [trial, setTrial] = useState<AlertRuleFormData | null>(null)

  useEffect(() => {
    const base = emptyForm()
    setForm(initial
      ? {
          ...base, ...initial,
          schedule_config: { ...base.schedule_config, ...(initial.schedule_config || {}) },
          action_config: { ...base.action_config, ...(initial.action_config || {}) },
        }
      : { ...base, server_id: isAdmin ? null : servers[0]?.id ?? null })
  }, [initial, isAdmin, servers])

  const patch = (next: Partial<AlertRuleFormData>) => setForm((current) => ({ ...current, ...next }))
  const payload = (): AlertRuleFormData => ({
    ...form,
    unit: resolveAlertUnit(form.metric, form.operator),
    duration_seconds: Math.max(0, form.duration_seconds),
    cooldown_seconds: Math.max(0, form.cooldown_seconds),
    renotify_interval_seconds: Math.max(0, form.renotify_interval_seconds),
    max_notifications: Math.max(0, form.max_notifications),
  })

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (event.target !== event.currentTarget) return
    setSaving(true)
    try {
      await onSubmit(payload())
    } finally {
      setSaving(false)
    }
  }

  // EN: An example may fill in or replace its own name, but never one the user typed.
  // JA: 見本が名前を入れるのは、空欄か見本の名前のときだけにし、利用者が付けた名前は残す。
  const presetNames = new Set(['', ...ALERT_RULE_PRESETS.map((preset) => t(preset.labelKey))])
  const unit = resolveAlertUnit(form.metric, form.operator)
  const hasAdvancedValues = isEdit && (
    isAnomalyOperator(form.operator) || form.schedule_config.enabled || form.action_config.action !== 'none' || form.recover_threshold !== null
  )

  return (
    <>
      <Dialog
        open
        size="lg"
        onClose={onClose}
        closeOnBackdrop={false}
        title={isEdit ? t('alerts.edit_rule') : t('alerts.create_rule')}
        footer={
          <>
            <button type="button" onClick={() => setTrial(payload())} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
              <FlaskConical size={17} aria-hidden="true" /> {t('alerts.dry_run_btn')}
            </button>
            <button type="submit" form={formId} disabled={saving} className="btn-puffy ml-auto min-h-11 min-w-32 px-6 text-sm disabled:opacity-50">
              {saving ? t('common.saving') : t('common.save')}
            </button>
          </>
        }
      >
        <form id={formId} onSubmit={submit} className="space-y-5">
          {!isEdit && (
            <div>
              <p className="mb-2 text-sm font-bold text-gray-700 dark:text-gray-100">{t('alerts.presets_title')}</p>
              <div className="flex flex-wrap gap-2">
                {ALERT_RULE_PRESETS.map((preset) => (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => patch({ ...preset.patch, ...(presetNames.has(form.name.trim()) && { name: t(preset.labelKey) }) })}
                    aria-pressed={form.name === t(preset.labelKey)}
                    className={cn('btn-plain min-h-10 px-3.5 text-sm', form.name === t(preset.labelKey) && 'ring-2 ring-blue-400 dark:ring-dream-neon-blue')}
                  >
                    {t(preset.labelKey)}
                  </button>
                ))}
              </div>
            </div>
          )}

          <p role="status" className="rounded-2xl bg-pastel-blue/20 px-4 py-3 text-base font-bold text-gray-800 dark:bg-dream-bg dark:text-white">{describeAlertRule(t, form)}</p>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t('alerts.name')}>
              <input value={form.name} onChange={(event) => patch({ name: event.target.value })} placeholder={t('alerts.name_placeholder')} maxLength={128} className={INPUT_CLASS} />
            </Field>
            <Field label={t('alerts.server')}>
              <select value={form.server_id ?? ''} onChange={(event) => patch({ server_id: event.target.value || null })} className={INPUT_CLASS}>
                {isAdmin && <option value="">{t('alerts.server_all')}</option>}
                {servers.map((server) => <option key={server.id} value={server.id}>{server.display_name || server.name}</option>)}
              </select>
            </Field>
            <Field label={t('alerts.metric')} hint={t(`alerts.metric_tip_${form.metric}`)} className="sm:col-span-2">
              <select value={form.metric} onChange={(event) => patch({ metric: event.target.value })} className={INPUT_CLASS}>
                {ALERT_METRICS.map((metric) => <option key={metric} value={metric}>{t(`alerts.metric_${metric}`)}</option>)}
              </select>
            </Field>
            <Field label={`${t('alerts.threshold')}${unit && ` (${unit})`}`}>
              <NumberInput value={form.threshold} fallback={form.threshold} onCommit={(threshold) => patch({ threshold })} />
            </Field>
            <Field label={t('alerts.duration_seconds')} hint={t('alerts.tip_duration_seconds')}>
              <NumberInput value={form.duration_seconds} min={0} onCommit={(duration_seconds) => patch({ duration_seconds })} />
            </Field>
            <Field label={t('alerts.severity')}>
              <select value={form.severity} onChange={(event) => patch({ severity: event.target.value })} className={INPUT_CLASS}>
                {ALERT_SEVERITIES.map((severity) => <option key={severity} value={severity}>{t(`alerts.severity_${severity}`)}</option>)}
              </select>
            </Field>
          </div>

          <fieldset>
            <legend className="mb-2 text-sm font-bold text-gray-700 dark:text-gray-100">{t('alerts.channels')}</legend>
            <div className="grid gap-2 sm:grid-cols-2">
              {CHANNELS.map((channel) => {
                const available = availableChannels[channel] !== false
                return (
                  <label key={channel} className={cn('flex min-h-12 items-center gap-3 rounded-2xl border-2 border-pastel-blue/40 px-4 py-2 dark:border-dream-border', available ? 'cursor-pointer' : 'cursor-not-allowed opacity-60')}>
                    <input
                      type="checkbox"
                      disabled={!available}
                      checked={form.channels.includes(channel)}
                      onChange={(event) => patch({ channels: event.target.checked ? [...form.channels, channel] : form.channels.filter((item) => item !== channel) })}
                      className="h-5 w-5 shrink-0 accent-blue-500"
                    />
                    <span className="min-w-0">
                      <span className="block text-sm font-bold text-gray-800 dark:text-white">{t(`alerts.channel_${channel}`)}</span>
                      {!available && <span className="block text-xs text-gray-600 dark:text-gray-300">{t('alerts.channel_unavailable')}</span>}
                    </span>
                  </label>
                )
              })}
            </div>
          </fieldset>

          <AdvancedSection forceOpen={hasAdvancedValues} contents={[t('alerts.operator'), t('alerts.schedule_enabled'), t('alerts.renotify_interval_seconds'), t('alerts.action')]}>
            <AlertRuleAdvancedFields form={form} onChange={patch} />
          </AdvancedSection>
        </form>
      </Dialog>
      <AlertRuleDryRunModal open={trial !== null} ruleName={trial?.name} draftPayload={trial} onClose={() => setTrial(null)} />
    </>
  )
}
