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
 * [Fix ⑧] カテゴリ / 条件種別の隣に i アイコンを表示し、Tooltip コンポーネント
 *           を介してホバー / タップ / フォーカスのいずれでも説明文が見える。
 *           実装未対応 (implemented=false) の条件種別はラベルに ⚠ を付与し、
 *           operator / value 入力を disable する (UI 上で選択不能化)。
 *           実装困難 (implementable=false) の場合は別文言で警告。
 * [Fix ⑦] カテゴリの並び順は definitions.categories の配列順をそのまま採用する。
 *
 * [追加修正]
 *  - 値入力欄の親に min-w-0 を入れ、幅指定を w-full に変えてレスポンシブ崩れ対応。
 *  - 各選択肢 (カテゴリ / トリガー / 比較条件) ごとに Tooltip を表示し、
 *    各カテゴリ・トリガー・比較条件すべてに翻訳キー化された説明を出す。
 *  - webhook など string 型の値には placeholder と例 (example) を付ける。
 *  - log.match_string / match_regex の operator 制限を整理し、value 横に
 *    操作ヒント (matchMode 説明) を出す。
 *  - 数値入力欄は max-w-full と min-w-0 + flex-1 で、画面幅にぴったり収まるよう
 *    にする (絶対値 min-width は付けない)。
 */
'use client'
import { Trash2, ChevronDown, ChevronRight } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import Tooltip from '@/components/Tooltip'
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
  'rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white disabled:opacity-50 disabled:cursor-not-allowed min-w-0 max-w-full'

/**
 * 翻訳キーをそのまま返してきた場合 (= 翻訳が無い) は空文字に倒す小さなヘルパー。
 * Tooltip / placeholder のフォールバック用。
 */
function tOrEmpty(t: (k: string) => string, key?: string): string {
  if (!key) return ''
  const v = t(key)
  return v && v !== key ? v : ''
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
  const isTaskRefList = valueType === 'task_ref_list'
  const unit = currentKindDef?.unit || (valueType === 'percent' ? '%' : '')
  const choices = currentKindDef?.value_choices ?? []
  const implemented = currentKindDef?.implemented !== false
  const implementable = currentKindDef?.implementable !== false
  // 実装困難: バックエンドが OS 仕様で安定実装できないもの
  // 未実装    : 単に未着手 (implementable=true だが implemented=false)
  const disabled = !implemented

  const update = (patch: Partial<ConditionLeaf>) => onChange({ ...leaf, ...patch })

  // event 型に切り替わった場合、operator を "occurred" に補正する。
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
    if (valueType === 'task_ref' || valueType === 'task_ref_list') {
      return operators.filter((o) => ['eq', 'ne', 'one_of', 'none_of'].includes(o.id))
    }
    // string / その他
    return operators.filter((o) => o.id !== 'occurred')
  }, [operators, isEvent, isBool, isEnum, isNumeric, valueType])

  const kindLabel = currentKindDef ? t(currentKindDef.label_key) : leaf.kind
  const kindTip = tOrEmpty(t, currentKindDef?.description_key) || kindLabel
  const kindExample = tOrEmpty(t, currentKindDef?.example_key)
  const kindPlaceholder =
    tOrEmpty(t, currentKindDef?.placeholder_key) || t('scheduler.value_placeholder')
  const catTip = tOrEmpty(t, currentCatDef?.description_key)

  // 警告メッセージ (実装困難 / 未実装)
  const warnMsg = !implementable
    ? t('scheduler.cond_unimplementable_hint')
    : !implemented
      ? t('scheduler.cond_unimplemented_hint')
      : ''

  return (
    <div className="rounded-2xl border border-pastel-blue/30 bg-white/70 p-3 dark:border-dream-border dark:bg-dream-bg/60">
      {/*
        値枠が画面外にはみ出すのを防ぐため:
          ・親に flex-wrap + min-w-0 を入れる
          ・各セルに min-w-0 を入れて wrap 時に必ず縮められるようにする
          ・モバイル時は w-full で 1 行 1 セルに自動でなる
      */}
      <div className="flex flex-wrap items-center gap-2">
        {/* カテゴリ */}
        <div className="flex min-w-0 items-center gap-1">
          <select
            value={leaf.category}
            onChange={(e) => {
              const newCat = e.target.value
              const firstKind = defs.condition_kinds.find((k) => k.category === newCat)
              const vt = (firstKind?.value_type as string) || 'string'
              let nextOp = firstKind?.default_op || 'eq'
              if (vt === 'event') nextOp = 'occurred'
              let nextValue: any = ''
              if (vt === 'enum')
                nextValue = (firstKind?.value_choices && firstKind.value_choices[0]) || ''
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
          <Tooltip
            text={catTip}
            ariaLabel={t('scheduler.tooltip_aria_category')}
          />
        </div>

        {/* トリガー (条件種別) */}
        <div className="flex min-w-0 items-center gap-1">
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
          <Tooltip
            text={
              warnMsg
                ? `${kindTip}\n— ${warnMsg}`
                : kindTip
            }
            example={kindExample}
            variant={warnMsg ? 'warning' : 'default'}
            ariaLabel={t('scheduler.tooltip_aria_trigger')}
          />
        </div>

        {/* 比較条件 */}
        {!isEvent && (
          <div className="flex min-w-0 items-center gap-1">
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
            <Tooltip
              text={
                tOrEmpty(t, `scheduler.op_desc.${leaf.operator}`) ||
                t(`scheduler.op.${leaf.operator}`)
              }
              ariaLabel={t('scheduler.tooltip_aria_operator')}
            />
          </div>
        )}

        {/* 値入力 — value_type ごとに切替。flex-1 + min-w-0 でモバイルでも崩れない */}
        {!isEvent && (
          <div className="flex min-w-0 flex-1 basis-32 items-center gap-1">
            {isBool && (
              <select
                value={String(leaf.value ?? 'true')}
                onChange={(e) => update({ value: e.target.value })}
                className={`${INPUT_CLS} w-full flex-1`}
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
                className={`${INPUT_CLS} w-full flex-1`}
                disabled={disabled}
              >
                {choices.map((c) => (
                  <option key={c} value={c}>
                    {tOrEmpty(t, `scheduler.value.${leaf.category}.${leaf.kind}.${c}`) || c}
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
                  placeholder={kindPlaceholder}
                  className={`${INPUT_CLS} w-full flex-1`}
                  disabled={disabled}
                />
                {unit && (
                  <span className="shrink-0 text-xs font-bold text-gray-400">
                    {unit}
                  </span>
                )}
              </>
            )}
            {valueType === 'task_ref' && (
              <input
                value={leaf.value ?? ''}
                onChange={(e) => update({ value: e.target.value })}
                placeholder={
                  tOrEmpty(t, currentKindDef?.placeholder_key) ||
                  t('scheduler.task_ref_placeholder')
                }
                className={`${INPUT_CLS} w-full flex-1`}
                disabled={disabled}
              />
            )}
            {isTaskRefList && (
              <input
                value={leaf.value ?? ''}
                onChange={(e) => update({ value: e.target.value })}
                placeholder={
                  tOrEmpty(t, currentKindDef?.placeholder_key) ||
                  t('scheduler.task_ref_list_placeholder')
                }
                className={`${INPUT_CLS} w-full flex-1`}
                disabled={disabled}
              />
            )}
            {!isBool &&
              !isEnum &&
              !isNumeric &&
              valueType !== 'task_ref' &&
              !isTaskRefList && (
                <input
                  value={leaf.value ?? ''}
                  onChange={(e) => update({ value: e.target.value })}
                  placeholder={kindPlaceholder}
                  className={`${INPUT_CLS} w-full flex-1`}
                  disabled={disabled}
                />
              )}
            {(leaf.operator === 'between' || leaf.operator === 'not_between') && isNumeric && (
              <input
                type="number"
                value={leaf.value2 ?? ''}
                onChange={(e) => update({ value2: e.target.value })}
                placeholder={t('scheduler.value2_placeholder')}
                className={`${INPUT_CLS} w-20 shrink-0`}
                disabled={disabled}
              />
            )}
            {kindExample && (
              <Tooltip
                text={kindExample}
                ariaLabel={t('scheduler.tooltip_aria_value')}
              />
            )}
          </div>
        )}

        {isEvent && (
          <span className="text-xs text-gray-400">{t('scheduler.value_event_hint')}</span>
        )}

        {/* 反転 */}
        <label className="flex items-center gap-1 text-xs text-gray-500 dark:text-gray-300">
          <input
            type="checkbox"
            checked={!!leaf.negate}
            onChange={(e) => update({ negate: e.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          {t('scheduler.negate')}
          <Tooltip
            text={t('scheduler.negate_help')}
            ariaLabel={t('scheduler.tooltip_aria_negate')}
          />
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
          aria-label={t('common.delete')}
        >
          <Trash2 size={14} />
        </button>
      </div>

      {warnMsg && (
        <p
          className={`mt-2 rounded-xl px-3 py-1.5 text-xs ${
            implementable
              ? 'bg-amber-50 text-amber-600 dark:bg-amber-500/10 dark:text-amber-300'
              : 'bg-rose-50 text-rose-600 dark:bg-rose-500/10 dark:text-rose-300'
          }`}
        >
          ⚠ {warnMsg}
        </p>
      )}

      {showAdv && (
        <div className="mt-2 grid gap-2 rounded-2xl bg-pastel-blue/10 p-2 text-xs dark:bg-dream-bg/40 sm:grid-cols-2 md:grid-cols-3">
          <label className="flex min-w-0 items-center gap-1">
            <span className="text-gray-500">{t('scheduler.duration_seconds')}</span>
            <Tooltip text={t('scheduler.duration_seconds_help')} />
            <input
              type="number"
              min={0}
              value={leaf.duration_seconds || 0}
              onChange={(e) => update({ duration_seconds: Number(e.target.value) })}
              className={`${INPUT_CLS} ml-auto w-20`}
            />
          </label>
          <label className="flex min-w-0 items-center gap-1">
            <span className="text-gray-500">{t('scheduler.within_seconds')}</span>
            <Tooltip text={t('scheduler.within_seconds_help')} />
            <input
              type="number"
              min={0}
              value={leaf.within_seconds || 0}
              onChange={(e) => update({ within_seconds: Number(e.target.value) })}
              className={`${INPUT_CLS} ml-auto w-20`}
            />
          </label>
          <label className="flex min-w-0 items-center gap-1">
            <span className="text-gray-500">{t('scheduler.cooldown_seconds')}</span>
            <Tooltip text={t('scheduler.cooldown_seconds_help')} />
            <input
              type="number"
              min={0}
              value={leaf.cooldown_seconds || 0}
              onChange={(e) => update({ cooldown_seconds: Number(e.target.value) })}
              className={`${INPUT_CLS} ml-auto w-20`}
            />
          </label>
          <label className="flex min-w-0 items-center gap-1">
            <span className="text-gray-500">{t('scheduler.occurrences')}</span>
            <Tooltip text={t('scheduler.occurrences_help')} />
            <input
              type="number"
              min={0}
              value={leaf.occurrences || 0}
              onChange={(e) => update({ occurrences: Number(e.target.value) })}
              className={`${INPUT_CLS} ml-auto w-20`}
            />
          </label>
          <label className="flex min-w-0 items-center gap-1">
            <span className="text-gray-500">{t('scheduler.occurrences_window')}</span>
            <Tooltip text={t('scheduler.occurrences_window_help')} />
            <input
              type="number"
              min={0}
              value={leaf.occurrences_window_seconds || 0}
              onChange={(e) =>
                update({ occurrences_window_seconds: Number(e.target.value) })
              }
              className={`${INPUT_CLS} ml-auto w-20`}
            />
          </label>
          <label className="flex min-w-0 items-center gap-1">
            <span className="text-gray-500">{t('scheduler.edge_label')}</span>
            <Tooltip text={t('scheduler.edge_help')} />
            <select
              value={leaf.edge || ''}
              onChange={(e) => update({ edge: e.target.value })}
              className={`${INPUT_CLS} ml-auto`}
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
