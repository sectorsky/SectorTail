/**
 * Cron GUI ビルダー — 直接入力モード。
 * Cron 式 + 秒 + 年 + タイムゾーン をテキストで直接編集できる。
 */
'use client'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  cron: string
  seconds: string
  year: string
  timezone: string
  onChange: (next: { cron: string; seconds: string; year: string; timezone: string }) => void
}

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function CronDirectInput({ cron, seconds, year, timezone, onChange }: Props) {
  const { t } = useI18n()
  return (
    <div className="space-y-3">
      <div>
        <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.cron_label')}</label>
        <input
          value={cron}
          onChange={(e) => onChange({ cron: e.target.value, seconds, year, timezone })}
          className={`${INPUT_CLS} font-mono`}
          placeholder="0 3 * * *"
        />
        <p className="mt-1 text-xs text-gray-400">{t('scheduler.cron_help')}</p>
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.cron_field.second')}</label>
          <input
            value={seconds}
            onChange={(e) => onChange({ cron, seconds: e.target.value, year, timezone })}
            className={`${INPUT_CLS} font-mono`}
            placeholder="0"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.cron_field.year')}</label>
          <input
            value={year}
            onChange={(e) => onChange({ cron, seconds, year: e.target.value, timezone })}
            className={`${INPUT_CLS} font-mono`}
            placeholder="*"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.timezone_label')}</label>
          <input
            value={timezone}
            onChange={(e) => onChange({ cron, seconds, year, timezone: e.target.value })}
            className={INPUT_CLS}
            placeholder="Asia/Tokyo"
          />
        </div>
      </div>
    </div>
  )
}
