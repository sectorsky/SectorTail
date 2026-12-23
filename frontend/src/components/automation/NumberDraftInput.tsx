'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Number draft input preserving empty string drafts during user editing to prevent premature resets.
 * JA: 編集中の一時的な空欄ドラフトを保持し、初期値への予期せぬ巻き戻りを防ぐ数値入力コンポーネント。
 */

import { useNumberDraft } from './useNumberDraft'

interface Props {
  /**
   * EN: Current numerical value in parent state.
   * JA: 親 state に保持されている現在の数値。
   */
  value: number | undefined | null
  /**
   * EN: Change callback invoked only when draft parses to a valid number.
   * JA: ドラフトが有効な数値として解釈された場合にのみ呼び出される親 state 更新コールバック。
   */
  onChange: (next: number) => void
  /**
   * EN: Minimum allowed value.
   * JA: 許容される最小値。
   */
  min?: number
  /**
   * EN: Maximum allowed value.
   * JA: 許容される最大値。
   */
  max?: number
  /**
   * EN: Whether to truncate decimals to integers.
   * JA: 小数部を切り捨てて整数のみを受け入れるかどうか。
   */
  integer?: boolean
  /**
   * EN: Placeholder text when input is empty.
   * JA: 入力欄が空の場合のプレースホルダー文字列。
   */
  placeholder?: string
  /**
   * EN: Optional CSS class override.
   * JA: 追加のスタイルクラス指定。
   */
  className?: string
  /**
   * EN: Whether input is disabled.
   * JA: 入力を無効化するかどうか。
   */
  disabled?: boolean
  /**
   * EN: Accessible ARIA label.
   * JA: アクセシビリティ用 ARIA ラベル。
   */
  ariaLabel?: string
  /**
   * EN: Input element ID for label pairing.
   * JA: ラベル要素と関連付けるための input 要素 ID。
   */
  id?: string
  /**
   * EN: Virtual keyboard input mode.
   * JA: 仮想キーボードの入力モード指定。
   */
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
