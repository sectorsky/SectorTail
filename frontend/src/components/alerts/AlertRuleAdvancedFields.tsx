'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Finer options of a notification rule: how values are compared, when it is active, how often it repeats, and
 *     what happens automatically.
 * JA: 通知ルールの細かい設定。比べ方、知らせる時間帯、繰り返しの間隔、自動で行うことを決める。
 */
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { isAnomalyOperator, localTimeToUtcMinute, utcMinuteToLocalTime, type AlertRuleFormData } from '@/lib/alertRules'
import { utcOffsetMinutes } from '@/lib/datetimeTz'

const OPERATORS = ['ge', 'gt', 'le', 'lt', 'eq', 'ne', 'anomaly_zscore', 'anomaly_spike'] as const
const ACTIONS = ['none', 'warning', 'backup_proposal', 'restart_proposal'] as const
const LEVELS = ['low', 'medium', 'high'] as const
const SENSITIVITY = {
  anomaly_zscore: { low: 3.5, medium: 3, high: 2 },
  anomaly_spike: { low: 80, medium: 50, high: 30 },
} as const

interface Props {
  form: AlertRuleFormData
  onChange: (patch: Partial<AlertRuleFormData>) => void
}

export default function AlertRuleAdvancedFields({ form, onChange }: Props) {
  const { t } = useI18n()
  const { timezone } = useAppSettings()
  const offset = utcOffsetMinutes(timezone)
  const schedule = form.schedule_config
  const levels = isAnomalyOperator(form.operator) ? SENSITIVITY[form.operator as keyof typeof SENSITIVITY] : null
  const level = levels ? LEVELS.find((item) => Math.abs(form.threshold - levels[item]) < 0.05) ?? '' : ''

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('alerts.operator')} hint={t('alerts.tip_operator')} className="sm:col-span-2">
          <select
            value={form.operator}
            onChange={({ target }) => {
              const next = SENSITIVITY[target.value as keyof typeof SENSITIVITY]
              onChange({ operator: target.value, ...(next && { threshold: next.medium }) })
            }}
            className={INPUT_CLASS}
          >
            {OPERATORS.map((operator) => <option key={operator} value={operator}>{t(`alerts.op_${operator}`)}</option>)}
          </select>
        </Field>
        {levels && (
          <div className="space-y-2 sm:col-span-2">
            <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('alerts.sensitivity')}</p>
            <SegmentedTabs
              label={t('alerts.sensitivity')}
              value={level}
              onChange={(next) => onChange({ threshold: levels[next] })}
              options={LEVELS.map((item) => ({ key: item, label: t(`alerts.sensitivity_${item}`) }))}
            />
            <p className="text-sm text-gray-600 dark:text-gray-300">{t(form.operator === 'anomaly_spike' ? 'alerts.spike_hint' : 'alerts.sensitivity_hint')}</p>
          </div>
        )}
        <Field label={t('alerts.recover_threshold')} hint={t('alerts.tip_recover_threshold')}>
          <input
            type="number"
            step="any"
            value={form.recover_threshold ?? ''}
            placeholder={t('alerts.recover_hint')}
            onChange={(event) => onChange({ recover_threshold: event.target.value === '' ? null : Number(event.target.value) })}
            className={INPUT_CLASS}
          />
        </Field>
        <Field label={t('alerts.cooldown_seconds')} hint={t('alerts.tip_cooldown_seconds')}>
          <NumberInput value={form.cooldown_seconds} min={0} onCommit={(cooldown_seconds) => onChange({ cooldown_seconds })} />
        </Field>
        <Field label={t('alerts.renotify_interval_seconds')} hint={t('alerts.tip_renotify_interval_seconds')}>
          <NumberInput value={form.renotify_interval_seconds} min={0} onCommit={(renotify_interval_seconds) => onChange({ renotify_interval_seconds })} />
        </Field>
        <Field label={t('alerts.max_notifications')} hint={t('alerts.tip_max_notifications')}>
          <NumberInput value={form.max_notifications} min={0} onCommit={(max_notifications) => onChange({ max_notifications })} />
        </Field>
        <Field label={t('alerts.action')} hint={t('alerts.tip_action')} className="sm:col-span-2">
          <select value={form.action_config.action} onChange={(event) => onChange({ action_config: { action: event.target.value } })} className={INPUT_CLASS}>
            {ACTIONS.map((action) => <option key={action} value={action}>{t(`alerts.action_${action}`)}</option>)}
          </select>
        </Field>
      </div>

      <Switch checked={schedule.enabled} onChange={(enabled) => onChange({ schedule_config: { ...schedule, enabled } })} label={t('alerts.schedule_enabled')} />
      {schedule.enabled && (
        <div className="grid grid-cols-2 gap-4">
          <Field label={t('alerts.schedule_start')}>
            <input type="time" value={utcMinuteToLocalTime(schedule.start_minute, offset)} onChange={(event) => onChange({ schedule_config: { ...schedule, start_minute: localTimeToUtcMinute(event.target.value, offset) } })} className={INPUT_CLASS} />
          </Field>
          <Field label={t('alerts.schedule_end')}>
            <input type="time" value={utcMinuteToLocalTime(schedule.end_minute, offset)} onChange={(event) => onChange({ schedule_config: { ...schedule, end_minute: localTimeToUtcMinute(event.target.value, offset) } })} className={INPUT_CLASS} />
          </Field>
          <p className="col-span-2 text-sm text-gray-600 dark:text-gray-300">{t('alerts.schedule_hint', { timezone })}</p>
        </div>
      )}
      <Switch checked={form.is_enabled} onChange={(is_enabled) => onChange({ is_enabled })} label={t('alerts.enabled')} />
    </div>
  )
}
