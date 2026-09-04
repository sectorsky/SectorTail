/**
 * NumberDraftInput — スケジューラー全タブ共通の「数値ドラフト入力」部品。
 *
 * 背景:
 *   スケジューラのプロファイル編集 (時刻 / 条件 / 実行制御 / タスク タブ) では
 *   多数の数値 input が存在するが、旧実装は次のいずれかのアンチパターンで
 *   組まれており、「値を削除した瞬間に初期値が即再入力される」UX バグが
 *   全タブに散在していた:
 *
 *     1) `value={x || 0}`            — x が 0 / undefined / NaN のとき 0 に巻き戻る
 *     2) `onChange={e => set(Number(e.target.value))}`
 *                                   — 空欄入力時 Number('') = 0 で 0 に即時更新
 *     3) `onChange={e => set(Math.max(0, Number(e.target.value) || 0))}`
 *                                   — 空欄 → 0、削除した瞬間 0 にリセット
 *
 *   結果として「いったん空にしてから別の値を入れる」自然な操作ができない。
 *
 * 解決:
 *   既存の useNumberDraft フックをラップした共通入力部品を用意し、
 *   時刻 / 条件 / 実行制御 / タスク の各タブで同じ部品を使う。
 *   ・編集中は文字列ドラフトを保持し、空欄を許容する (= 親 state を上書きしない)
 *   ・数値として解釈できたときだけ親 state に number として反映する
 *   ・親値が外部から変わったらドラフトを同期する (ただしユーザーが
 *     空欄編集中なら上書きしない)
 *   ・保存時の必須チェックは呼び出し側 (SchedulerProfileModal) で行う方針を維持
 *
 * 設計上のポイント:
 *   ・既存の useNumberDraft をそのまま再利用するため、挙動は時刻タブで
 *     検証済みのものと同一になる。
 *   ・親側は今までどおり `value: number / onChange: (n: number) => void` の
 *     I/F で扱える。空欄状態は親には伝播せず、ドラフトに留まる。
 *   ・min / max は HTML5 属性として渡し、ブラウザ側のスピナーや矢印キー
 *     ステップにも反映する。useNumberDraft 自体は min 未満を親へ送らない
 *     ので、過小値は親 state に書き戻らない。
 *   ・className を上書き可能にしておき、各タブの既存スタイルを崩さない。
 */
'use client'
import { useNumberDraft } from './useNumberDraft'

interface Props {
  /** 親 state にある現在値 (number)。空欄編集中は外部からの上書きを抑制する */
  value: number | undefined | null
  /** 親 state へ反映するコールバック (空入力時は呼ばれない) */
  onChange: (next: number) => void
  /** 最小値 (これ未満は親に反映しない) */
  min?: number
  /** 最大値 (HTML5 max 属性として渡す。ドラフトはそのまま許容する) */
  max?: number
  /** 整数のみ受け入れる (true なら小数部は無視する)。デフォルト true */
  integer?: boolean
  /** placeholder (空欄ヒント) */
  placeholder?: string
  /** クラス上書き */
  className?: string
  /** disabled */
  disabled?: boolean
  /** aria-label */
  ariaLabel?: string
  /** id (label との関連付けに使う) */
  id?: string
  /** inputMode (デフォルト 'numeric') */
  inputMode?: 'numeric' | 'decimal'
}

export default function NumberDraftInput({
  value,
  onChange,
  min,
  max,
  integer = true,
  placeholder,
  className,
  disabled,
  ariaLabel,
  id,
  inputMode = 'numeric',
}: Props) {
  const draft = useNumberDraft({ value, onChange, min, integer })
  return (
    <input
      id={id}
      type="number"
      inputMode={inputMode}
      min={min}
      max={max}
      step={integer ? 1 : 'any'}
      value={draft.text}
      onChange={(e) => draft.setText(e.target.value)}
      placeholder={placeholder}
      className={className}
      disabled={disabled}
      aria-label={ariaLabel}
    />
  )
}
