/**
 * ConditionLeaf の時間修飾子 (継続秒 / 以内秒 / クールダウン秒 /
 * 発生回数 / 集計窓 / 状態変化エッジ) のパネル UI。
 *
 * ConditionRow の「修飾子」ボタンを開くと表示される。
 *
 * [今回修正 — 数値欄の値削除許容]
 *  ・旧実装は
 *      value={leaf.duration_seconds || 0}
 *      onChange={e => onChange({ duration_seconds: Number(e.target.value) })}
 *    のため、空欄に編集した瞬間に Number('') = 0 が親 (ConditionLeaf) に
 *    伝わり、`|| 0` で 0 が即時表示される (= 初期値が即再入力されたように
 *    見える) UX バグがあった。
 *  ・共通の NumberDraftInput に置換し、編集中は空欄を保持しつつ、数値として
 *    解釈できたときだけ親 leaf に反映する方式へ変更。
 *  ・保存時の必須チェックは ConditionLeaf 単位での厳密な必須項目はないため
 *    そのまま (空 = 既存値維持、0 のままなら 0 のまま)。
 */
'use client'
import Tooltip from '@/components/Tooltip'
import type { ConditionLeaf, SchedulerDefinitions } from '@/lib/scheduler'
import NumberDraftInput from '../NumberDraftInput'

interface Props {
  leaf: ConditionLeaf
  defs: SchedulerDefinitions
  onChange: (patch: Partial<ConditionLeaf>) => void
  t: (key: string) => string
  inputCls: string
}

export default function ConditionModifierPanel({ leaf, defs, onChange, t, inputCls }: Props) {
  return (
    <div className="mt-2 grid gap-2 rounded-2xl bg-pastel-blue/10 p-2 text-xs dark:bg-dream-bg/40 sm:grid-cols-2 md:grid-cols-3">
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.duration_seconds')}</span>
        <Tooltip text={t('scheduler.duration_seconds_help')} />
        <NumberDraftInput
          value={leaf.duration_seconds}
          onChange={(n) => onChange({ duration_seconds: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('scheduler.duration_seconds')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.within_seconds')}</span>
        <Tooltip text={t('scheduler.within_seconds_help')} />
        <NumberDraftInput
          value={leaf.within_seconds}
          onChange={(n) => onChange({ within_seconds: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('scheduler.within_seconds')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.cooldown_seconds')}</span>
        <Tooltip text={t('scheduler.cooldown_seconds_help')} />
        <NumberDraftInput
          value={leaf.cooldown_seconds}
          onChange={(n) => onChange({ cooldown_seconds: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('scheduler.cooldown_seconds')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.occurrences')}</span>
        <Tooltip text={t('scheduler.occurrences_help')} />
        <NumberDraftInput
          value={leaf.occurrences}
          onChange={(n) => onChange({ occurrences: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('scheduler.occurrences')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.occurrences_window')}</span>
        <Tooltip text={t('scheduler.occurrences_window_help')} />
        <NumberDraftInput
          value={leaf.occurrences_window_seconds}
          onChange={(n) => onChange({ occurrences_window_seconds: n })}
          min={0}
          className={`${inputCls} ml-auto w-20`}
          ariaLabel={t('scheduler.occurrences_window')}
        />
      </label>
      <label className="flex min-w-0 items-center gap-1">
        <span className="text-gray-500">{t('scheduler.edge_label')}</span>
        <Tooltip text={t('scheduler.edge_help')} />
        <select
          value={leaf.edge || ''}
          onChange={(e) => onChange({ edge: e.target.value })}
          className={`${inputCls} ml-auto`}
        >
          {defs.edges.map((e) => (
            <option key={e.id} value={e.id}>
              {t(e.label_key)}
            </option>
          ))}
        </select>
      </label>
    </div>
  )
}
