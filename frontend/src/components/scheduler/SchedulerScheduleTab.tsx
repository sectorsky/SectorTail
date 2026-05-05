/**
 * スケジューラプロファイル編集モーダルの「スケジュール」タブ。
 * cron / interval / once / manual と、Cron GUI ビルダー / 遅延 / ジッター / TZ を扱う。
 *
 * [Fix ①] スケジュール種別 manual のラベルを i18n 経由で「条件 / 手動実行のみ」に整合。
 * [Fix ②] delay_seconds / jitter_seconds に、それぞれ意味を明示するヘルプ文と
 *         i アイコン (title 属性ツールチップ) を付与する。
 * [Fix ⑤] timezone を全体設定 UI と同じ TimezonePicker に統合し、初期値を全体設定から継承。
 */
'use client'
import { Info } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import CronBuilder from './cron/CronBuilder'
import TimezonePicker from '@/components/TimezonePicker'
import type { CronPresetDef, NormalizedProfileConfig, ScheduleKindDef } from '@/lib/scheduler'

interface Props {
  config: NormalizedProfileConfig
  presets: CronPresetDef[]
  scheduleKinds?: ScheduleKindDef[]
  onChange: (next: Partial<NormalizedProfileConfig>) => void
}

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

/** ラベル + i アイコン (title 属性ツールチップ) */
function FieldLabel({ text, tip }: { text: string; tip?: string }) {
  return (
    <label className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500">
      <span>{text}</span>
      {tip && (
        <span title={tip} className="cursor-help text-gray-400 hover:text-pastel-blue">
          <Info size={12} />
        </span>
      )}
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
  const kinds = scheduleKinds && scheduleKinds.length ? scheduleKinds : DEFAULT_KINDS
  const setSched = (patch: any) =>
    onChange({ schedule: { ...config.schedule, ...patch } })

  const currentKindDef = kinds.find((k) => k.id === config.schedule.kind)
  const kindHelp = currentKindDef?.description_key ? t(currentKindDef.description_key) : ''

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
            min={1}
            value={config.schedule.interval_seconds || 60}
            onChange={(e) => setSched({ interval_seconds: Number(e.target.value) })}
            className={INPUT_CLS}
          />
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
            value={config.schedule.run_at?.slice(0, 16) || ''}
            onChange={(e) =>
              setSched({ run_at: e.target.value ? new Date(e.target.value).toISOString() : '' })
            }
            className={INPUT_CLS}
          />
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
            min={0}
            value={config.schedule.delay_seconds}
            onChange={(e) => setSched({ delay_seconds: Number(e.target.value) })}
            className={INPUT_CLS}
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
            min={0}
            value={config.schedule.jitter_seconds}
            onChange={(e) => setSched({ jitter_seconds: Number(e.target.value) })}
            className={INPUT_CLS}
          />
          <p className="mt-1 text-xs text-gray-400">{t('scheduler.jitter_seconds_help_short')}</p>
        </div>
        <div>
          <TimezonePicker
            value={config.schedule.timezone}
            onChange={(tz) => setSched({ timezone: tz })}
            label={t('scheduler.timezone_label')}
            helperText={t('scheduler.timezone_help')}
          />
        </div>
      </div>
    </div>
  )
}
