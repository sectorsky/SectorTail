/**
 * 単一条件 (ConditionLeaf) の編集行 UI。
 * カテゴリ → 条件種別 → 演算子 → 値 → 時間修飾 → 反転 を 1 行で扱う。
 *
 * [Fix ⑥] value_type に応じて値入力を切り替える:
 *           - "event"            : 値入力欄を非表示。operator は "occurred" に固定。
 *           - "bool"             : true / false の select。
 *           - "enum"             : value_choices の select。
 *           - "percent"/"number" : 数値入力 + 単位表示。
 *           - "string" / その他    : 旧来通りの文字列入力。
 * [Fix ⑧] カテゴリ / 条件種別の隣に i アイコンを表示し、title 属性に
 *           description_key の翻訳文を入れて簡易ツールチップ化。
 *           実装未対応 (implemented=false) の条件種別はラベルに ⚠️ を付与し、
 *           operator / value 入力を disable する (UI 上で選択不能化)。
 * [Fix ⑦] カテゴリの並び順は definitions.categories の配列順をそのまま採用する。
 */
'use client'
import { Trash2, ChevronDown, ChevronRight, Info } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import type {
  ConditionKindDef,
  ConditionLeaf,
  OperatorDef,
  SchedulerDefinitions,
} from '@/lib/scheduler'

interface Props {
  leaf: ConditionLeaf
  defs: SchedulerDefinitions
  onChange: (next: ConditionLeaf) => void
  onRemove: () => void
}

const INPUT_CLS =
  'rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white disabled:opacity-50 disabled:cursor-not-allowed'

/** i アイコン (title 属性ツールチップ) */
function InfoIcon({ tip }: { tip: string }) {
  if (!tip) return null
  return (
    <span title={tip} className="cursor-help text-gray-400 hover:text-pastel-blue">
      <Info size={12} />
    </span>
  )
}

export default function ConditionRow({ leaf, defs, onChange, onRemove }: Props) {
  const { t } = useI18n()
  const [showAdv, setShowAdv] = useState(false)

  const categoryKinds = useMemo<ConditionKindDef[]>(
    () => defs.condition_kinds.filter((k) => k.category === leaf.category),
    [defs, leaf.category],
  )

  const operators = useMemo<OperatorDef[]>(() => defs.operators, [defs])

  const currentKindDef = useMemo<ConditionKindDef | undefined>(
    () => defs.condition_kinds.find((k) => k.category === leaf.category && k.id === leaf.kind),
    [defs, leaf.category, leaf.kind],
  )
  const currentCatDef = useMemo(
    () => defs.categories.find((c) => c.id === leaf.category),
    [defs, leaf.category],
  )

  const valueType = (currentKindDef?.value_type as string) || 'string'
  const isEvent = valueType === 'event'
  const isBool = valueType === 'bool'
  const isEnum = valueType === 'enum'
  const isNumeric = valueType === 'number' || valueType === 'percent'
  const unit = currentKindDef?.unit || (valueType === 'percent' ? '%' : '')
  const choices = currentKindDef?.value_choices ?? []
  const implemented = currentKindDef?.implemented !== false
  const disabled = !implemented

  const update = (patch: Partial<ConditionLeaf>) => onChange({ ...leaf, ...patch })

  // event 型に切り替わった場合、operator を "occurred" に補正する。
  // 数値以外で eq/ge/le 等を維持していると意味が壊れるため。
  const onKindChange = (newKindId: string) => {
    const k = categoryKinds.find((x) => x.id === newKindId)
    if (!k) {
      update({ kind: newKindId })
      return
    }
    const vt = (k.value_type as string) || 'string'
    let nextOp = k.default_op || leaf.operator
    if (vt === 'event') nextOp = 'occurred'
    let nextValue: any = leaf.value
    if (vt === 'event') {
      nextValue = ''
    } else if (vt === 'enum') {
      nextValue = (k.value_choices && k.value_choices[0]) || ''
    } else if (vt === 'bool') {
      nextValue = 'true'
    }
    update({ kind: newKindId, operator: nextOp, value: nextValue, value2: '' })
  }

  // operator のうち、value_type と矛盾するものを UI から弾く
  const filteredOperators = useMemo<OperatorDef[]>(() => {
    if (isEvent) return operators.filter((o) => o.id === 'occurred')
    if (isBool || isEnum)
      return operators.filter((o) => ['eq', 'ne', 'one_of', 'none_of'].includes(o.id))
    if (isNumeric)
      return operators.filter((o) =>
        ['eq', 'ne', 'ge', 'le', 'gt', 'lt', 'between', 'not_between'].includes(o.id),
      )
    // string / その他
    return operators.filter((o) => o.id !== 'occurred')
  }, [operators, isEvent, isBool, isEnum, isNumeric])

  const kindLabel = currentKindDef ? t(currentKindDef.label_key) : leaf.kind
  const kindTip = currentKindDef?.description_key ? t(currentKindDef.description_key) : ''
  const catTip = currentCatDef?.description_key ? t(currentCatDef.description_key) : ''

  return (
    <div className="rounded-2xl border border-pastel-blue/30 bg-white/70 p-3 dark:border-dream-border dark:bg-dream-bg/60">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center gap-1">
          <select
            value={leaf.category}
            onChange={(e) => {
              const newCat = e.target.value
              const firstKind = defs.condition_kinds.find((k) => k.category === newCat)
              const vt = (firstKind?.value_type as string) || 'string'
              let nextOp = firstKind?.default_op || 'eq'
              if (vt === 'event') nextOp = 'occurred'
              let nextValue: any = ''
              if (vt === 'enum') nextValue = (firstKind?.value_choices && firstKind.value_choices[0]) || ''
              if (vt === 'bool') nextValue = 'true'
              update({
                category: newCat,
                kind: firstKind?.id || '',
                operator: nextOp,
                value: nextValue,
                value2: '',
              })
            }}
            className={INPUT_CLS}
          >
            {defs.categories.map((c) => (
              <option key={c.id} value={c.id}>
                {t(c.label_key)}
              </option>
            ))}
          </select>
          <InfoIcon tip={catTip} />
        </div>

        <div className="flex items-center gap-1">
          <select
            value={leaf.kind}
            onChange={(e) => onKindChange(e.target.value)}
            className={INPUT_CLS}
          >
            {categoryKinds.map((k) => (
              <option key={k.id} value={k.id}>
                {t(k.label_key)}
                {k.implemented === false ? ' ⚠' : ''}
              </option>
            ))}
          </select>
          <InfoIcon
            tip={
              implemented
                ? kindTip || kindLabel
                : `${kindTip || kindLabel} — ${t('scheduler.cond_unimplemented_hint')}`
            }
          />
        </div>

        {!isEvent && (
          <select
            value={leaf.operator}
            onChange={(e) => update({ operator: e.target.value })}
            className={INPUT_CLS}
            disabled={disabled}
          >
            {filteredOperators.map((o) => (
              <option key={o.id} value={o.id}>
                {t(o.label_key)}
              </option>
            ))}
          </select>
        )}

        {/* 値入力 — value_type ごとに切替 */}
        {!isEvent && (
          <div className="flex items-center gap-1 min-w-[140px] flex-1">
            {isBool && (
              <select
                value={String(leaf.value ?? 'true')}
                onChange={(e) => update({ value: e.target.value })}
                className={`${INPUT_CLS} flex-1`}
                disabled={disabled}
              >
                <option value="true">{t('scheduler.value.bool_true')}</option>
                <option value="false">{t('scheduler.value.bool_false')}</option>
              </select>
            )}
            {isEnum && (
              <select
                value={String(leaf.value ?? '')}
                onChange={(e) => update({ value: e.target.value })}
                className={`${INPUT_CLS} flex-1`}
                disabled={disabled}
              >
                {choices.map((c) => (
                  <option key={c} value={c}>
                    {t(`scheduler.value.${leaf.category}.${leaf.kind}.${c}`)}
                  </option>
                ))}
              </select>
            )}
            {isNumeric && (
              <>
                <input
                  type="number"
                  value={leaf.value ?? ''}
                  onChange={(e) => update({ value: e.target.value })}
                  placeholder={t('scheduler.value_placeholder')}
                  className={`${INPUT_CLS} flex-1`}
                  disabled={disabled}
                />
                {unit && (
                  <span className="text-xs font-bold text-gray-400">{unit}</span>
                )}
              </>
            )}
            {!isBool && !isEnum && !isNumeric && (
              <input
                value={leaf.value ?? ''}
                onChange={(e) => update({ value: e.target.value })}
                placeholder={t('scheduler.value_placeholder')}
                className={`${INPUT_CLS} flex-1`}
                disabled={disabled}
              />
            )}
            {(leaf.operator === 'between' || leaf.operator === 'not_between') && isNumeric && (
              <input
                type="number"
                value={leaf.value2 ?? ''}
                onChange={(e) => update({ value2: e.target.value })}
                placeholder={t('scheduler.value2_placeholder')}
                className={`${INPUT_CLS} w-24`}
                disabled={disabled}
              />
            )}
          </div>
        )}

        {isEvent && (
          <span className="text-xs text-gray-400">{t('scheduler.value_event_hint')}</span>
        )}

        <label className="flex items-center gap-1 text-xs text-gray-500 dark:text-gray-300">
          <input
            type="checkbox"
            checked={!!leaf.negate}
            onChange={(e) => update({ negate: e.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          {t('scheduler.negate')}
        </label>

        <button
          type="button"
          onClick={() => setShowAdv((v) => !v)}
          className="rounded-xl bg-pastel-blue/15 px-2 py-1 text-xs font-bold text-gray-600 hover:bg-pastel-blue/30 dark:bg-dream-surface dark:text-gray-300"
        >
          {showAdv ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          {t('scheduler.modifier_toggle')}
        </button>
        <button
          type="button"
          onClick={onRemove}
          className="rounded-xl px-2 py-1 text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10"
          title={t('common.delete')}
        >
          <Trash2 size={14} />
        </button>
      </div>

      {!implemented && (
        <p className="mt-2 rounded-xl bg-amber-50 px-3 py-1.5 text-xs text-amber-600 dark:bg-amber-500/10 dark:text-amber-300">
          ⚠ {t('scheduler.cond_unimplemented_hint')}
        </p>
      )}

      {showAdv && (
        <div className="mt-2 grid gap-2 rounded-2xl bg-pastel-blue/10 p-2 text-xs dark:bg-dream-bg/40 md:grid-cols-3">
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.duration_seconds')}</span>
            <InfoIcon tip={t('scheduler.duration_seconds_help')} />
            <input
              type="number"
              min={0}
              value={leaf.duration_seconds || 0}
              onChange={(e) => update({ duration_seconds: Number(e.target.value) })}
              className={`${INPUT_CLS} w-20`}
            />
          </label>
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.within_seconds')}</span>
            <InfoIcon tip={t('scheduler.within_seconds_help')} />
            <input
              type="number"
              min={0}
              value={leaf.within_seconds || 0}
              onChange={(e) => update({ within_seconds: Number(e.target.value) })}
              className={`${INPUT_CLS} w-20`}
            />
          </label>
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.cooldown_seconds')}</span>
            <InfoIcon tip={t('scheduler.cooldown_seconds_help')} />
            <input
              type="number"
              min={0}
              value={leaf.cooldown_seconds || 0}
              onChange={(e) => update({ cooldown_seconds: Number(e.target.value) })}
              className={`${INPUT_CLS} w-20`}
            />
          </label>
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.occurrences')}</span>
            <InfoIcon tip={t('scheduler.occurrences_help')} />
            <input
              type="number"
              min={0}
              value={leaf.occurrences || 0}
              onChange={(e) => update({ occurrences: Number(e.target.value) })}
              className={`${INPUT_CLS} w-20`}
            />
          </label>
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.occurrences_window')}</span>
            <InfoIcon tip={t('scheduler.occurrences_window_help')} />
            <input
              type="number"
              min={0}
              value={leaf.occurrences_window_seconds || 0}
              onChange={(e) => update({ occurrences_window_seconds: Number(e.target.value) })}
              className={`${INPUT_CLS} w-20`}
            />
          </label>
          <label className="flex items-center gap-1">
            <span className="text-gray-500">{t('scheduler.edge_label')}</span>
            <InfoIcon tip={t('scheduler.edge_help')} />
            <select
              value={leaf.edge || ''}
              onChange={(e) => update({ edge: e.target.value })}
              className={INPUT_CLS}
            >
              {defs.edges.map((e) => (
                <option key={e.id} value={e.id}>
                  {t(e.label_key)}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
    </div>
  )
}
