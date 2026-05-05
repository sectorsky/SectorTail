/**
 * スケジューラプロファイル編集モーダルの「スケジュール」タブ。
 * cron / interval / once / manual と、Cron GUI ビルダー / 遅延 / ジッター / TZ を扱う。
 */
'use client'
import { useI18n } from '@/contexts/I18nContext'
import CronBuilder from './cron/CronBuilder'
import type { CronPresetDef, NormalizedProfileConfig } from '@/lib/scheduler'

interface Props {
  config: NormalizedProfileConfig
  presets: CronPresetDef[]
  onChange: (next: Partial<NormalizedProfileConfig>) => void
}

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function SchedulerScheduleTab({ config, presets, onChange }: Props) {
  const { t } = useI18n()
  const setSched = (patch: any) =>
    onChange({ schedule: { ...config.schedule, ...patch } })

  return (
    <div className="space-y-3">
      <div>
        <label className="mb-1 block text-xs font-bold text-gray-500">
          {t('scheduler.schedule_kind')}
        </label>
        <select
          value={config.schedule.kind}
          onChange={(e) => setSched({ kind: e.target.value as any })}
          className={INPUT_CLS}
        >
          <option value="cron">{t('scheduler.kind.cron')}</option>
          <option value="interval">{t('scheduler.kind.interval')}</option>
          <option value="once">{t('scheduler.kind.once')}</option>
          <option value="manual">{t('scheduler.kind.manual')}</option>
        </select>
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
          <label className="mb-1 block text-xs font-bold text-gray-500">
            {t('scheduler.interval_seconds')}
          </label>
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
          <label className="mb-1 block text-xs font-bold text-gray-500">
            {t('scheduler.run_at')}
          </label>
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
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.delay_seconds')}</label>
          <input
            type="number"
            min={0}
            value={config.schedule.delay_seconds}
            onChange={(e) => setSched({ delay_seconds: Number(e.target.value) })}
            className={INPUT_CLS}
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.jitter_seconds')}</label>
          <input
            type="number"
            min={0}
            value={config.schedule.jitter_seconds}
            onChange={(e) => setSched({ jitter_seconds: Number(e.target.value) })}
            className={INPUT_CLS}
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.timezone_label')}</label>
          <input
            value={config.schedule.timezone}
            onChange={(e) => setSched({ timezone: e.target.value })}
            className={INPUT_CLS}
            placeholder="Asia/Tokyo"
          />
        </div>
      </div>
    </div>
  )
}
