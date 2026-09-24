'use client'
/**
 * [第4回追加: 監査 Phase2 / 改修1, 2, 3, 4, 7] アラートルール作成・編集モーダル。
 *
 * - 指標 / 条件 / 閾値 / 単位 / 重大度 / 対象サーバー / スケジュールを編集する。
 * - 持続時間 (duration_seconds) と復旧閾値 (recover_threshold = ヒステリシス)、
 *   クールダウン / 再通知間隔 / 最大通知数を設定できる。
 * - 通知チャネルは「設定済み (利用可能)」なものだけ選択可能。
 *   未設定のチャネルは disabled で表示する (改修4)。
 * - 自動対応は安全な段階 (警告 / バックアップ提案 / 再起動提案) のみ。
 *   自動再起動のような破壊的な自動実行は選択肢に存在しない (改修7)。
 * - 全てのラベルは i18n キー経由 (ハードコード禁止)。
 */
import { useEffect, useState } from 'react'
import { X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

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
  schedule_config: {
    enabled: boolean
    start_minute: number | null
    end_minute: number | null
    weekdays: number[] | null
  }
  action_config: { action: string }
  is_enabled: boolean
}

const METRICS = [
  'cpu_percent', 'memory_mb', 'tps', 'mspt', 'player_count',
  'disk_free_mb', 'uptime_percent', 'collection_delay_ms', 'missing_rate_percent',
] as const
const OPERATORS = [
  'ge', 'gt', 'le', 'lt', 'eq', 'ne',
  'anomaly_zscore', 'anomaly_spike',
] as const
const SEVERITIES = ['info', 'warning', 'critical'] as const
const CHANNELS = ['web', 'discord', 'email', 'webhook'] as const
const ACTIONS = ['none', 'warning', 'backup_proposal', 'restart_proposal'] as const

const DEFAULT_UNITS: Record<string, string> = {
  cpu_percent: '%', memory_mb: 'MB', tps: '', mspt: 'ms', player_count: '',
  disk_free_mb: 'MB', uptime_percent: '%', collection_delay_ms: 'ms',
  missing_rate_percent: '%',
}

function emptyForm(): AlertRuleFormData {
  return {
    server_id: null, name: '', metric: 'cpu_percent', operator: 'ge',
    threshold: 90, unit: '%', severity: 'warning', duration_seconds: 300,
    recover_threshold: null, cooldown_seconds: 300,
    renotify_interval_seconds: 3600, max_notifications: 10,
    channels: ['web'],
    schedule_config: { enabled: false, start_minute: null, end_minute: null, weekdays: null },
    action_config: { action: 'none' }, is_enabled: true,
  }
}

function minuteToTime(m: number | null): string {
  if (m == null) return ''
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`
}
function timeToMinute(v: string): number | null {
  if (!v) return null
  const [h, m] = v.split(':').map(Number)
  if (Number.isNaN(h) || Number.isNaN(m)) return null
  return (h * 60 + m) % 1440
}

interface Props {
  servers: { id: string; name: string; display_name?: string }[]
  availableChannels: Record<string, boolean>
  initial?: Partial<AlertRuleFormData> & { id?: string }
  onClose: () => void
  onSubmit: (data: AlertRuleFormData) => Promise<void>
  isAdmin: boolean
}

export default function AlertRuleModal({
  servers, availableChannels, initial, onClose, onSubmit, isAdmin,
}: Props) {
  const { t } = useI18n()
  const [form, setForm] = useState<AlertRuleFormData>(emptyForm())
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const base = emptyForm()
    if (initial) {
      setForm({
        ...base, ...initial,
        schedule_config: { ...base.schedule_config, ...(initial.schedule_config || {}) },
        action_config: { ...base.action_config, ...(initial.action_config || {}) },
      })
    }
  }, [initial])

  const set = <K extends keyof AlertRuleFormData>(key: K, value: AlertRuleFormData[K]) =>
    setForm(f => ({ ...f, [key]: value }))

  const submit = async () => {
    setSaving(true)
    try { await onSubmit(form) } finally { setSaving(false) }
  }

  const inputCls = 'w-full rounded-xl border-2 border-pastel-blue/40 px-3 py-2 text-sm font-semibold dark:bg-dream-surface dark:text-white dark:border-dream-border focus:outline-none'
  const labelCls = 'block text-xs font-black text-gray-500 dark:text-gray-300 mb-1'

  return (
    <div className="fixed inset-0 z-[10000] flex items-center justify-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label={t('alerts.rule_editor')}>
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl bg-white p-6 shadow-2xl dark:bg-dream-surface">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-black text-gray-800 dark:text-white">
            {initial?.id ? t('alerts.edit_rule') : t('alerts.create_rule')}
          </h2>
          <button onClick={onClose} className="rounded-xl p-1.5 hover:bg-gray-100 dark:hover:bg-dream-border" aria-label={t('common.cancel')}>
            <X size={18} />
          </button>
        </div>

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
            <label className={labelCls}>{t('alerts.metric')}</label>
            <select
              className={inputCls}
              value={form.metric}
              onChange={e => { const m = e.target.value; setForm(f => ({ ...f, metric: m, unit: DEFAULT_UNITS[m] ?? '' })) }}
            >
              {METRICS.map(m => <option key={m} value={m}>{t(`alerts.metric_${m}`)}</option>)}
            </select>
          </div>
          <div>
            <label className={labelCls}>{t('alerts.operator')}</label>
            <select
              className={inputCls}
              value={form.operator}
              onChange={e => {
                const op = e.target.value
                if (op === 'anomaly_zscore') {
                  setForm(f => ({ ...f, operator: op, unit: 'σ', threshold: 3.0 }))
                } else if (op === 'anomaly_spike') {
                  setForm(f => ({ ...f, operator: op, unit: '%', threshold: 50 }))
                } else {
                  setForm(f => ({ ...f, operator: op, unit: DEFAULT_UNITS[f.metric] ?? '' }))
                }
              }}
            >
              {OPERATORS.map(o => <option key={o} value={o}>{t(`alerts.op_${o}`)}</option>)}
            </select>
          </div>
          <div>
            <label className={labelCls}>{t('alerts.threshold')}{form.unit ? ` (${form.unit})` : ''}</label>
            <input type="number" step="any" className={inputCls} value={form.threshold} onChange={e => set('threshold', Number(e.target.value))} />
          </div>

          {(form.operator === 'anomaly_zscore' || form.operator === 'anomaly_spike') && (
            <div className="sm:col-span-2 rounded-2xl border border-pastel-blue/30 p-3 bg-pastel-blue/5 dark:bg-dream-surface/50 dark:border-dream-border">
              <label className="block text-xs font-black text-gray-600 dark:text-gray-300 mb-1.5">
                {t('alerts.sensitivity')}
              </label>
              <div className="flex flex-wrap gap-2 mb-1.5">
                {(['low', 'medium', 'high'] as const).map(lvl => {
                  const targetVal = form.operator === 'anomaly_zscore'
                    ? (lvl === 'low' ? 3.5 : lvl === 'medium' ? 3.0 : 2.0)
                    : (lvl === 'low' ? 80 : lvl === 'medium' ? 50 : 30)
                  const selected = Math.abs(form.threshold - targetVal) < 0.05
                  return (
                    <button
                      key={lvl}
                      type="button"
                      onClick={() => set('threshold', targetVal)}
                      className={`rounded-xl px-3 py-1.5 text-xs font-bold transition-all ${
                        selected
                          ? 'bg-pastel-blue text-gray-800 shadow-btn dark:bg-dream-neon-blue dark:text-gray-900'
                          : 'bg-white text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300 dark:hover:bg-dream-border'
                      }`}
                    >
                      {t(`alerts.sensitivity_${lvl}`)}
                    </button>
                  )
                })}
              </div>
              <p className="text-[11px] text-gray-400">
                {t('alerts.sensitivity_hint')}
              </p>
            </div>
          )}

          <div>
            <label className={labelCls}>{t('alerts.severity')}</label>
            <select className={inputCls} value={form.severity} onChange={e => set('severity', e.target.value)}>
              {SEVERITIES.map(s => <option key={s} value={s}>{t(`alerts.severity_${s}`)}</option>)}
            </select>
          </div>
          <div>
            <label className={labelCls}>{t('alerts.recover_threshold')}</label>
            <input
              type="number" step="any" className={inputCls}
              value={form.recover_threshold ?? ''}
              placeholder={t('alerts.recover_hint')}
              onChange={e => set('recover_threshold', e.target.value === '' ? null : Number(e.target.value))}
            />
          </div>
          <div>
            <label className={labelCls}>{t('alerts.duration_seconds')}</label>
            <input type="number" min={0} className={inputCls} value={form.duration_seconds} onChange={e => set('duration_seconds', Math.max(0, Number(e.target.value)))} />
            <p className="mt-1 text-[11px] text-gray-400">{t('alerts.duration_hint')}</p>
          </div>
          <div>
            <label className={labelCls}>{t('alerts.cooldown_seconds')}</label>
            <input type="number" min={0} className={inputCls} value={form.cooldown_seconds} onChange={e => set('cooldown_seconds', Math.max(0, Number(e.target.value)))} />
          </div>
          <div>
            <label className={labelCls}>{t('alerts.renotify_interval_seconds')}</label>
            <input type="number" min={0} className={inputCls} value={form.renotify_interval_seconds} onChange={e => set('renotify_interval_seconds', Math.max(0, Number(e.target.value)))} />
          </div>
          <div>
            <label className={labelCls}>{t('alerts.max_notifications')}</label>
            <input type="number" min={0} className={inputCls} value={form.max_notifications} onChange={e => set('max_notifications', Math.max(0, Number(e.target.value)))} />
          </div>

          <div className="sm:col-span-2">
            <label className={labelCls}>{t('alerts.channels')}</label>
            <div className="flex flex-wrap gap-2" role="group" aria-label={t('alerts.channels')}>
              {CHANNELS.map(ch => {
                const available = availableChannels[ch] !== false
                const selected = form.channels.includes(ch)
                return (
                  <button
                    key={ch} type="button" disabled={!available}
                    aria-pressed={selected}
                    title={!available ? t('alerts.channel_unavailable') : undefined}
                    onClick={() => set('channels', selected ? form.channels.filter(c => c !== ch) : [...form.channels, ch])}
                    className={`rounded-full border px-3 py-1.5 text-xs font-bold ${
                      selected ? 'border-transparent bg-pastel-blue text-gray-700' : 'border-gray-300 text-gray-500 dark:border-dream-border'
                    } ${!available ? 'cursor-not-allowed opacity-40' : ''}`}
                  >
                    {t(`alerts.channel_${ch}`)}
                  </button>
                )
              })}
            </div>
          </div>

          <div className="sm:col-span-2 rounded-2xl border border-pastel-blue/30 p-3 dark:border-dream-border">
            <label className="flex items-center gap-2 text-xs font-black text-gray-500 dark:text-gray-300">
              <input
                type="checkbox"
                checked={form.schedule_config.enabled}
                onChange={e => set('schedule_config', { ...form.schedule_config, enabled: e.target.checked })}
              />
              {t('alerts.schedule_enabled')}
            </label>
            {form.schedule_config.enabled && (
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <input
                  type="time" className={inputCls + ' !w-auto'}
                  value={minuteToTime(form.schedule_config.start_minute)}
                  onChange={e => set('schedule_config', { ...form.schedule_config, start_minute: timeToMinute(e.target.value) })}
                  aria-label={t('alerts.schedule_start')}
                />
                <span className="text-xs font-bold text-gray-400">–</span>
                <input
                  type="time" className={inputCls + ' !w-auto'}
                  value={minuteToTime(form.schedule_config.end_minute)}
                  onChange={e => set('schedule_config', { ...form.schedule_config, end_minute: timeToMinute(e.target.value) })}
                  aria-label={t('alerts.schedule_end')}
                />
                <div className="flex gap-1">
                  {[0, 1, 2, 3, 4, 5, 6].map(d => {
                    const active = form.schedule_config.weekdays == null || form.schedule_config.weekdays.includes(d)
                    return (
                      <button
                        key={d} type="button" aria-pressed={active}
                        onClick={() => {
                          const cur = form.schedule_config.weekdays ?? [0, 1, 2, 3, 4, 5, 6]
                          const next = cur.includes(d) ? cur.filter(x => x !== d) : [...cur, d].sort()
                          set('schedule_config', { ...form.schedule_config, weekdays: next.length === 7 ? null : next })
                        }}
                        className={`h-7 w-7 rounded-lg text-[10px] font-black ${active ? 'bg-pastel-blue text-gray-700' : 'bg-gray-100 text-gray-400 dark:bg-dream-border'}`}
                      >
                        {t(`alerts.weekday_${d}`)}
                      </button>
                    )
                  })}
                </div>
                <p className="w-full text-[11px] text-gray-400">{t('alerts.schedule_hint_utc')}</p>
              </div>
            )}
          </div>

          <div className="sm:col-span-2">
            <label className={labelCls}>{t('alerts.action')}</label>
            <select className={inputCls} value={form.action_config.action} onChange={e => set('action_config', { action: e.target.value })}>
              {ACTIONS.map(a => <option key={a} value={a}>{t(`alerts.action_${a}`)}</option>)}
            </select>
            <p className="mt-1 text-[11px] text-gray-400">{t('alerts.action_hint_safe')}</p>
          </div>

          <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300 sm:col-span-2">
            <input type="checkbox" checked={form.is_enabled} onChange={e => set('is_enabled', e.target.checked)} />
            {t('alerts.enabled')}
          </label>
        </div>

        <div className="mt-6 flex justify-end gap-2">
          <button onClick={onClose} className="rounded-xl bg-gray-100 px-4 py-2 text-sm font-bold text-gray-600 dark:bg-dream-border dark:text-gray-300">
            {t('common.cancel')}
          </button>
          <button
            onClick={submit} disabled={saving}
            className="rounded-xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-4 py-2 text-sm font-black text-gray-800 shadow-btn disabled:opacity-50"
          >
            {saving ? t('common.saving') : t('common.save')}
          </button>
        </div>
      </div>
    </div>
  )
}
