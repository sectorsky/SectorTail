/**
 * Cron GUI ビルダー — 簡単指定モード。
 * 「毎日」「毎週」「毎月」など、プリセット中心で設定する UI。
 * 選んだプリセットの cron 式を上位コンポーネントへ通知する。
 *
 * [今回修正 — 数値欄の値削除許容]
 *  ・「時 / 分 / 日」の数値 input は旧実装
 *      value={hour} onChange={e => setHour(Number(e.target.value))}
 *    のため、空欄編集中に Number('') = 0 が即時 state に反映され、
 *    結果として「初期値 3 を消そうとした瞬間 0 になる」UX バグが
 *    時刻タブ (Cron 簡単指定) でも発生していた。
 *  ・共通 NumberDraftInput に置換し、編集中は空欄を保持できるよう
 *    にする。数値として解釈できたときだけ親 state に反映される。
 *  ・「適用」ボタンを押した時にだけ cron 式を組み立てるため、
 *    数値が空欄の状態で apply* を呼んでも cron に NaN が混ざらない
 *    よう、hour/minute/dayOfMonth が有効数値かどうか build 直前に
 *    確認する (Number.isFinite チェック)。空欄なら toast 等は出さず、
 *    apply* は no-op にとどめる (= 押下しても無反応で済む)。
 */
'use client'
import { useEffect, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import type { CronPresetDef } from '@/lib/scheduler'
import NumberDraftInput from '../NumberDraftInput'

interface Props {
  presets: CronPresetDef[]
  cron: string
  onChange: (cron: string, presetId?: string) => void
  selectedPresetId?: string
}

export default function CronEasyMode({ presets, cron, onChange, selectedPresetId }: Props) {
  const { t } = useI18n()
  const [hour, setHour] = useState<number>(3)
  const [minute, setMinute] = useState<number>(0)
  const [weekdays, setWeekdays] = useState<number[]>([])
  const [dayOfMonth, setDayOfMonth] = useState<number>(1)
  const [bucket, setBucket] = useState<string>(selectedPresetId || 'daily_3am')

  useEffect(() => {
    if (selectedPresetId) setBucket(selectedPresetId)
  }, [selectedPresetId])

  const apply = (presetId: string) => {
    setBucket(presetId)
    const preset = presets.find((p) => p.id === presetId)
    if (preset) onChange(preset.cron, presetId)
  }

  // [今回修正] hour / minute / dayOfMonth がドラフトで空欄のまま apply*
  // が呼ばれても、Number.isFinite チェックで安全に弾く。
  const applyDaily = (h: number, m: number) => {
    if (!Number.isFinite(h) || !Number.isFinite(m)) return
    onChange(`${m} ${h} * * *`, 'custom_daily')
  }

  const applyWeekly = (h: number, m: number, days: number[]) => {
    if (!Number.isFinite(h) || !Number.isFinite(m)) return
    if (!days.length) return
    onChange(`${m} ${h} * * ${days.join(',')}`, 'custom_weekly')
  }

  const applyMonthly = (h: number, m: number, d: number) => {
    if (!Number.isFinite(h) || !Number.isFinite(m) || !Number.isFinite(d)) return
    onChange(`${m} ${h} ${d} * *`, 'custom_monthly')
  }

  const NUM_INPUT_CLS =
    'w-20 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-sm dark:border-dream-border dark:bg-dream-surface dark:text-white'

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2 md:grid-cols-3">
        {presets.map((preset) => (
          <button
            key={preset.id}
            type="button"
            onClick={() => apply(preset.id)}
            className={`rounded-2xl border px-3 py-2 text-xs font-bold transition ${
              bucket === preset.id && cron === preset.cron
                ? 'border-pastel-pink bg-pastel-pink/30 text-gray-800 dark:bg-dream-bg dark:text-white'
                : 'border-pastel-blue/30 bg-white/60 text-gray-600 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'
            }`}
          >
            {t(preset.label_key)}
          </button>
        ))}
      </div>

      <div className="space-y-3 rounded-2xl border border-pastel-blue/30 bg-white/60 p-3 dark:border-dream-border dark:bg-dream-bg/60">
        <div className="text-xs font-bold text-gray-500 dark:text-gray-300">
          {t('scheduler.easy.custom_title')}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs text-gray-500">{t('scheduler.easy.hour')}</label>
          {/* [今回修正] Number 直結 onChange → NumberDraftInput */}
          <NumberDraftInput
            value={hour}
            onChange={(n) => setHour(n)}
            min={0}
            max={23}
            className={NUM_INPUT_CLS}
            ariaLabel={t('scheduler.easy.hour')}
          />
          <label className="text-xs text-gray-500">{t('scheduler.easy.minute')}</label>
          <NumberDraftInput
            value={minute}
            onChange={(n) => setMinute(n)}
            min={0}
            max={59}
            className={NUM_INPUT_CLS}
            ariaLabel={t('scheduler.easy.minute')}
          />
          <button type="button" onClick={() => applyDaily(hour, minute)} className="rounded-2xl bg-pastel-blue/20 px-3 py-1.5 text-xs font-bold text-gray-700 hover:bg-pastel-blue/40 dark:bg-dream-surface dark:text-white">
            {t('scheduler.easy.apply_daily')}
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs text-gray-500">{t('scheduler.easy.weekly')}</label>
          {[1, 2, 3, 4, 5, 6, 0].map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setWeekdays((cur) => (cur.includes(d) ? cur.filter((x) => x !== d) : [...cur, d]))}
              className={`rounded-xl border px-2 py-1 text-xs font-bold transition ${
                weekdays.includes(d)
                  ? 'border-pastel-pink bg-pastel-pink/30 text-gray-800'
                  : 'border-pastel-blue/30 bg-white/70 text-gray-500 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'
              }`}
            >
              {t(`scheduler.weekday.${['sun','mon','tue','wed','thu','fri','sat'][d]}`)}
            </button>
          ))}
          <button type="button" onClick={() => applyWeekly(hour, minute, weekdays)} className="rounded-2xl bg-pastel-blue/20 px-3 py-1.5 text-xs font-bold text-gray-700 hover:bg-pastel-blue/40 dark:bg-dream-surface dark:text-white">
            {t('scheduler.easy.apply_weekly')}
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs text-gray-500">{t('scheduler.easy.monthly')}</label>
          <NumberDraftInput
            value={dayOfMonth}
            onChange={(n) => setDayOfMonth(n)}
            min={1}
            max={31}
            className={NUM_INPUT_CLS}
            ariaLabel={t('scheduler.easy.monthly')}
          />
          <button type="button" onClick={() => applyMonthly(hour, minute, dayOfMonth)} className="rounded-2xl bg-pastel-blue/20 px-3 py-1.5 text-xs font-bold text-gray-700 hover:bg-pastel-blue/40 dark:bg-dream-surface dark:text-white">
            {t('scheduler.easy.apply_monthly')}
          </button>
        </div>
      </div>
    </div>
  )
}
