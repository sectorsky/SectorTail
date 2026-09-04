/**
 * Cron GUI ビルダー — 直接入力モード。
 * Cron 式 + 秒 + 年 をテキストで直接編集できる。
 *
 * [今回修正 — 修正2: timezone 二重表示の解消]
 *  ・以前はこのカード内にも timezone のテキスト入力欄があり、
 *    `SchedulerScheduleTab` 下部の共通 TimezonePicker (プルダウン) と
 *    重複していた。混乱を招くだけでなく、片方を編集してもう片方は
 *    旧値のまま見える、という見た目の不整合も起きていた。
 *  ・今回、CronDirectInput からは timezone UI を完全に撤去し、
 *    TZ は時刻タブ下部の共通 TimezonePicker に一本化した。
 *  ・onChange の payload 形状 (timezone を含む) は後方互換のため維持し、
 *    値は親から受け取った現在値をそのまま転送する。
 *  ・タイムゾーンが TimezonePicker 側で管理されている旨を helper 文で案内する。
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
      <div className="grid gap-3 md:grid-cols-2">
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
      </div>
      {/*
        [修正2] タイムゾーンは時刻タブ下部の共通 TimezonePicker に一本化したため、
                ここでは「どこで設定するか」を案内するヒントだけを表示する。
      */}
      <p className="text-xs text-gray-400">
        {t('scheduler.cron_timezone_moved_hint')}
      </p>
    </div>
  )
}
