/**
 * Cron の単一フィールド (秒/分/時/日/月/曜日/年) を、
 * 「毎回」「単一値」「複数選択」「範囲指定」「間隔指定」 で編集する UI。
 *
 * 自由入力を最小限にするため、モード選択 + セレクト / チェックボックスを優先する。
 *
 * [今回修正 — 数値欄の値削除許容]
 *  ・step モード (間隔指定) の `start` / `step` は旧実装で
 *      value={spec.start ?? lo}  onChange={e => onChange({ start: Number(e.target.value) })}
 *      value={spec.step ?? 1}    onChange={e => onChange({ step:  Number(e.target.value) })}
 *    のため、空欄編集中に Number('') = 0 が親 spec に流れ込み、
 *    結果として `?? lo` / `?? 1` の側にも巻き戻ったように見えるバグがあった。
 *    時刻タブ全体のスケジュール設定の一部であるため、本ファイルも同タブの
 *    範疇として共通の NumberDraftInput に置換した。
 *  ・他のモード (any / single / list / range) は select でモード選択 or
 *    数値リスト/2 つの数値 select のため、空欄削除問題は発生しない。
 */
'use client'
import { useMemo } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import type { CronFieldSpec } from '@/lib/scheduler'
import NumberDraftInput from '../NumberDraftInput'

interface Props {
  fieldKey: 'second' | 'minute' | 'hour' | 'day' | 'month' | 'weekday' | 'year'
  spec: CronFieldSpec
  onChange: (next: CronFieldSpec) => void
}

const FIELD_RANGE: Record<string, [number, number]> = {
  second: [0, 59],
  minute: [0, 59],
  hour: [0, 23],
  day: [1, 31],
  month: [1, 12],
  weekday: [0, 6],
  year: [2024, 2099],
}

const WEEKDAY_KEYS = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat']
const MONTH_KEYS = [
  'jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec',
]

const INPUT_CLS =
  'rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'
const PILL_CLS =
  'rounded-xl border border-pastel-blue/30 px-3 py-1.5 text-xs font-bold text-gray-600 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:text-gray-300'
const PILL_ACTIVE_CLS =
  'border-pastel-pink bg-pastel-pink/30 text-gray-800 dark:bg-dream-bg dark:text-white'

export default function CronFieldEditor({ fieldKey, spec, onChange }: Props) {
  const { t } = useI18n()
  const [lo, hi] = FIELD_RANGE[fieldKey]
  const items = useMemo(() => Array.from({ length: hi - lo + 1 }, (_, i) => lo + i), [lo, hi])

  const labelOf = (n: number): string => {
    if (fieldKey === 'weekday') return t(`scheduler.weekday.${WEEKDAY_KEYS[n]}`)
    if (fieldKey === 'month') return t(`scheduler.month.${MONTH_KEYS[n - 1]}`)
    return String(n)
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-1.5">
        {(['any', 'single', 'list', 'range', 'step'] as const).map((m) => (
          <button
            key={m}
            type="button"
            onClick={() => onChange(initialFor(m, lo, hi))}
            className={`${PILL_CLS} ${spec.mode === m ? PILL_ACTIVE_CLS : ''}`}
          >
            {t(`scheduler.cron_mode.${m}`)}
          </button>
        ))}
      </div>

      {spec.mode === 'single' && (
        <select
          value={spec.value ?? lo}
          onChange={(e) => onChange({ mode: 'single', value: Number(e.target.value) })}
          className={INPUT_CLS}
        >
          {items.map((n) => (
            <option key={n} value={n}>
              {labelOf(n)}
            </option>
          ))}
        </select>
      )}

      {spec.mode === 'list' && (
        <div className="flex flex-wrap gap-1.5">
          {items.map((n) => {
            const checked = (spec.values ?? []).includes(n)
            return (
              <button
                key={n}
                type="button"
                onClick={() => {
                  const cur = new Set(spec.values ?? [])
                  if (checked) cur.delete(n)
                  else cur.add(n)
                  onChange({ mode: 'list', values: Array.from(cur).sort((a, b) => a - b) })
                }}
                className={`${PILL_CLS} ${checked ? PILL_ACTIVE_CLS : ''}`}
              >
                {labelOf(n)}
              </button>
            )
          })}
        </div>
      )}

      {spec.mode === 'range' && (
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={spec.start ?? lo}
            onChange={(e) => onChange({ ...spec, mode: 'range', start: Number(e.target.value) })}
            className={INPUT_CLS}
          >
            {items.map((n) => (
              <option key={n} value={n}>
                {labelOf(n)}
              </option>
            ))}
          </select>
          <span className="text-xs text-gray-400">{t('scheduler.cron_mode.range_to')}</span>
          <select
            value={spec.end ?? hi}
            onChange={(e) => onChange({ ...spec, mode: 'range', end: Number(e.target.value) })}
            className={INPUT_CLS}
          >
            {items.map((n) => (
              <option key={n} value={n}>
                {labelOf(n)}
              </option>
            ))}
          </select>
        </div>
      )}

      {spec.mode === 'step' && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-gray-500">{t('scheduler.cron_mode.step_from')}</span>
          {/*
            [今回修正] 旧 `value={spec.start ?? lo} onChange={... Number(e.target.value)}`
            から NumberDraftInput に置換し、空欄編集を一時的に許容する。
            数値として解釈できたときだけ親 spec に反映する。
          */}
          <NumberDraftInput
            value={spec.start}
            onChange={(n) => onChange({ ...spec, mode: 'step', start: n })}
            min={lo}
            max={hi}
            className={`${INPUT_CLS} w-20`}
            placeholder={String(lo)}
          />
          <span className="text-xs text-gray-500">{t('scheduler.cron_mode.step_every')}</span>
          <NumberDraftInput
            value={spec.step}
            onChange={(n) => onChange({ ...spec, mode: 'step', step: n })}
            min={1}
            max={hi}
            className={`${INPUT_CLS} w-20`}
            placeholder="1"
          />
        </div>
      )}
    </div>
  )
}

function initialFor(mode: CronFieldSpec['mode'], lo: number, hi: number): CronFieldSpec {
  if (mode === 'any') return { mode: 'any' }
  if (mode === 'single') return { mode: 'single', value: lo }
  if (mode === 'list') return { mode: 'list', values: [lo] }
  if (mode === 'range') return { mode: 'range', start: lo, end: hi }
  if (mode === 'step') return { mode: 'step', start: lo, step: 1 }
  return { mode: 'any' }
}
