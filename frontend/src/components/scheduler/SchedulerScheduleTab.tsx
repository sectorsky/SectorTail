'use client'

/**
 * EN: Schedule tab configuring cron expressions, recurring intervals, one-time triggers, and timezones.
 * JA: Cron 式、繰り返し間隔、1回のみ実行、およびタイムゾーンを設定するスケジュールタブ。
 */

import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import CronBuilder from './cron/CronBuilder'
import TimezonePicker from '@/components/TimezonePicker'
import Tooltip from '@/components/Tooltip'
import { useNumberDraft } from './useNumberDraft'
import {
  datetimeLocalToIso,
  isoToDatetimeLocal,
  reencodeIsoForTimezone,
  resolveEffectiveTimezone,
  type CronPresetDef,
  type NormalizedProfileConfig,
  type ScheduleKindDef,
} from '@/lib/scheduler'

interface Props {
  config: NormalizedProfileConfig
  presets: CronPresetDef[]
  scheduleKinds?: ScheduleKindDef[]
  onChange: (next: Partial<NormalizedProfileConfig>) => void
}

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

/**
 * EN: Renders field label paired with an accessible tooltip.
 * JA: アクセシブルなツールチップを備えた項目ラベルを描画する。
 */
function FieldLabel({ text, tip }: { text: string; tip?: string }) {
  return (
    <label className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500">
      <span>{text}</span>
      <Tooltip text={tip || ''} />
    </label>
  )
}

const DEFAULT_KINDS: ScheduleKindDef[] = [
  { id: 'cron', label_key: 'scheduler.kind.cron', description_key: 'scheduler.kind_desc.cron' },
  { id: 'interval', label_key: 'scheduler.kind.interval', description_key: 'scheduler.kind_desc.interval' },
  { id: 'once', label_key: 'scheduler.kind.once', description_key: 'scheduler.kind_desc.once' },
  { id: 'manual', label_key: 'scheduler.kind.manual', description_key: 'scheduler.kind_desc.manual' },
]

export default function SchedulerScheduleTab({ config, presets, scheduleKinds, onChange }: Props) {
  const { t } = useI18n()
  const { timezone: globalTz } = useAppSettings()
  const kinds = scheduleKinds && scheduleKinds.length ? scheduleKinds : DEFAULT_KINDS
  const setSched = (patch: any) =>
    onChange({ schedule: { ...config.schedule, ...patch } })

  const currentKindDef = kinds.find((k) => k.id === config.schedule.kind)
  const kindHelp = currentKindDef?.description_key ? t(currentKindDef.description_key) : ''

  // 1回のみ実行日時の解釈に使う実効タイムゾーン
  // (schedule.timezone が空ならグローバル TZ にフォールバック)
  const effectiveTz = resolveEffectiveTimezone(config.schedule.timezone, globalTz)

  /**
   * EN: Formatted datetime-local value in the effective target timezone.
   * JA: 対象タイムゾーンにおける datetime-local 形式の表示日時文字列。
   */
  const runAtLocal = isoToDatetimeLocal(config.schedule.run_at, effectiveTz)
  const startAtLocal = isoToDatetimeLocal(config.schedule.start_at, effectiveTz)
  const endAtLocal = isoToDatetimeLocal(config.schedule.end_at, effectiveTz)

  /**
   * EN: Change handler for datetime-local input converting local wall-clock to offset ISO string.
   * JA: datetime-local 入力を対象タイムゾーンのオフセット付き ISO 文字列へ変換する変更ハンドラー。
   */
  const handleRunAtChange = (value: string) => {
    setSched({ run_at: value ? datetimeLocalToIso(value, effectiveTz) : '' })
  }

  const handleStartAtChange = (value: string) => {
    setSched({ start_at: value ? datetimeLocalToIso(value, effectiveTz) : '' })
  }

  const handleEndAtChange = (value: string) => {
    setSched({ end_at: value ? datetimeLocalToIso(value, effectiveTz) : '' })
  }

  /**
   * EN: Timezone change handler re-encoding date triggers and bounds to preserve local wall-clock time.
   * JA: タイムゾーン変更時に壁時計時刻を維持するよう1回実行日時および有効期間境界を再エンコードするハンドラー。
   */
  const handleTimezoneChange = (newTz: string) => {
    const oldEffective = effectiveTz
    const newEffective = resolveEffectiveTimezone(newTz, globalTz)
    const patch: any = { timezone: newTz }
    if (oldEffective !== newEffective) {
      if (config.schedule.kind === 'once' && config.schedule.run_at) {
        patch.run_at = reencodeIsoForTimezone(config.schedule.run_at, oldEffective, newEffective)
      }
      if (config.schedule.start_at) {
        patch.start_at = reencodeIsoForTimezone(config.schedule.start_at, oldEffective, newEffective)
      }
      if (config.schedule.end_at) {
        patch.end_at = reencodeIsoForTimezone(config.schedule.end_at, oldEffective, newEffective)
      }
    }
    setSched(patch)
  }

  // --- 修正1: 数値欄を「文字列ドラフト」で扱う ---------------------------
  // interval_seconds は kind === 'interval' のときだけ表示するが、
  // フックはレンダリングに依存せず常時呼ぶ (React Hooks ルール)。
  const intervalDraft = useNumberDraft({
    value: config.schedule.interval_seconds,
    onChange: (n) => setSched({ interval_seconds: n }),
    min: 1,
  })
  const delayDraft = useNumberDraft({
    value: config.schedule.delay_seconds,
    onChange: (n) => setSched({ delay_seconds: n }),
    min: 0,
  })
  const jitterDraft = useNumberDraft({
    value: config.schedule.jitter_seconds,
    onChange: (n) => setSched({ jitter_seconds: n }),
    min: 0,
  })

  return (
    <div className="space-y-3">
      <div>
        <FieldLabel
          text={t('scheduler.schedule_kind')}
          tip={t('scheduler.schedule_kind_help')}
        />
        <select
          value={config.schedule.kind}
          onChange={(e) => setSched({ kind: e.target.value as any })}
          className={INPUT_CLS}
        >
          {kinds.map((k) => (
            <option key={k.id} value={k.id}>
              {t(k.label_key)}
            </option>
          ))}
        </select>
        {kindHelp && (
          <p className="mt-1 text-xs text-gray-400">{kindHelp}</p>
        )}
      </div>

      {config.schedule.kind === 'cron' && (
        <CronBuilder
          cron={config.schedule.cron}
          seconds={config.schedule.seconds}
          year={config.schedule.year}
          timezone={config.schedule.timezone}
          fields={config.schedule.builder_state?.fields}
          mode={config.schedule.builder_state?.mode || 'easy'}
          presetId={config.schedule.builder_state?.preset}
          presets={presets}
          onChange={(next) =>
            setSched({
              cron: next.cron,
              seconds: next.seconds,
              year: next.year,
              timezone: next.timezone,
              builder_state: { fields: next.fields, mode: next.mode, preset: next.presetId },
            })
          }
        />
      )}

      {config.schedule.kind === 'interval' && (
        <div>
          <FieldLabel
            text={t('scheduler.interval_seconds')}
            tip={t('scheduler.interval_seconds_help')}
          />
          <input
            type="number"
            inputMode="numeric"
            min={1}
            value={intervalDraft.text}
            onChange={(e) => intervalDraft.setText(e.target.value)}
            className={INPUT_CLS}
            placeholder="60"
          />
          {intervalDraft.isEmpty && (
            <p className="mt-1 text-xs text-amber-500">
              {t('scheduler.interval_seconds_required_hint')}
            </p>
          )}
        </div>
      )}

      {config.schedule.kind === 'once' && (
        <div>
          <FieldLabel
            text={t('scheduler.run_at')}
            tip={t('scheduler.run_at_help')}
          />
          <input
            type="datetime-local"
            value={runAtLocal}
            onChange={(e) => handleRunAtChange(e.target.value)}
            className={INPUT_CLS}
          />
          <p className="mt-1 text-xs text-gray-400">
            {t('scheduler.run_at_tz_hint', { tz: effectiveTz })}
          </p>
        </div>
      )}

      <div className="grid gap-2 md:grid-cols-3">
        <div>
          <FieldLabel
            text={t('scheduler.delay_seconds')}
            tip={t('scheduler.delay_seconds_help')}
          />
          <input
            type="number"
            inputMode="numeric"
            min={0}
            value={delayDraft.text}
            onChange={(e) => delayDraft.setText(e.target.value)}
            className={INPUT_CLS}
            placeholder="0"
          />
          <p className="mt-1 text-xs text-gray-400">{t('scheduler.delay_seconds_help_short')}</p>
        </div>
        <div>
          <FieldLabel
            text={t('scheduler.jitter_seconds')}
            tip={t('scheduler.jitter_seconds_help')}
          />
          <input
            type="number"
            inputMode="numeric"
            min={0}
            value={jitterDraft.text}
            onChange={(e) => jitterDraft.setText(e.target.value)}
            className={INPUT_CLS}
            placeholder="0"
          />
          <p className="mt-1 text-xs text-gray-400">{t('scheduler.jitter_seconds_help_short')}</p>
        </div>
        <div>
          <TimezonePicker
            value={config.schedule.timezone}
            onChange={handleTimezoneChange}
            label={t('scheduler.timezone_label')}
            helperText={t('scheduler.timezone_help')}
          />
        </div>
      </div>

      {/* EN: Optional execution date bounds and daily active time window controls.
          JA: スケジュールの有効期間（開始/終了日時）および日次実行可能時間帯ウィンドウの設定。 */}
      <div className="grid gap-2 md:grid-cols-2">
        <div>
          <FieldLabel
            text={t('scheduler.start_at')}
            tip={t('scheduler.start_at_help')}
          />
          <input
            type="datetime-local"
            value={startAtLocal}
            onChange={(e) => handleStartAtChange(e.target.value)}
            className={INPUT_CLS}
          />
        </div>
        <div>
          <FieldLabel
            text={t('scheduler.end_at')}
            tip={t('scheduler.end_at_help')}
          />
          <input
            type="datetime-local"
            value={endAtLocal}
            onChange={(e) => handleEndAtChange(e.target.value)}
            className={INPUT_CLS}
          />
        </div>
        <div>
          <FieldLabel
            text={t('scheduler.time_window_start')}
            tip={t('scheduler.time_window_help')}
          />
          <input
            type="time"
            value={config.schedule.time_window_start || ''}
            onChange={(e) => setSched({ time_window_start: e.target.value })}
            className={INPUT_CLS}
          />
        </div>
        <div>
          <FieldLabel
            text={t('scheduler.time_window_end')}
            tip={t('scheduler.time_window_help')}
          />
          <input
            type="time"
            value={config.schedule.time_window_end || ''}
            onChange={(e) => setSched({ time_window_end: e.target.value })}
            className={INPUT_CLS}
          />
        </div>
      </div>
    </div>
  )
}
