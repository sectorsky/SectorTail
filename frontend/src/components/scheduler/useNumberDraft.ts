'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing temporary string drafts for number inputs to allow transient empty states.
 * JA: 数値入力欄において編集中の一時的な空欄状態を許容するための文字列ドラフト管理カスタムフック。
 */

import { useEffect, useRef, useState } from 'react'

export interface UseNumberDraftOptions {
  /**
   * EN: Current numerical value in parent state.
   * JA: 親 state に保持されている現在の数値。
   */
  value: number | undefined | null
  /**
   * EN: Callback invoked when draft text represents a valid numerical value.
   * JA: ドラフト文字列が有効な数値を表す場合に呼び出される親 state 更新コールバック。
   */
  onChange: (next: number) => void
  /**
   * EN: Minimum allowed numerical threshold.
   * JA: 親 state に反映可能な最小数値閾値。
   */
  min?: number
  /**
   * EN: Whether to truncate decimals to integer values.
   * JA: 小数部を切り捨てて整数のみを受け入れるかどうか。
   */
  integer?: boolean
}

export function useNumberDraft({
  value,
  onChange,
  min,
  integer = true,
}: UseNumberDraftOptions) {
  const [text, setTextState] = useState<string>(() =>
    value === undefined || value === null ? '' : String(value),
  )
  // 「ユーザーが直近で編集したか」を追跡。編集中は外部値の上書きを抑える。
  const dirtyRef = useRef(false)

  // 親値が外部から変わったときに、ドラフトと不一致なら同期する。
  // ただし「ユーザーが空にしている / 編集中で数値化できない」場合は同期せず、
  // ユーザーの入力意図を守る (= 親値が同じ数値のままなら text は触らない)。
  useEffect(() => {
    const parsed = parseNumber(text, integer)
    const externalNumber =
      value === undefined || value === null ? NaN : Number(value)
    // 親値とドラフトが「数値として等価」なら同期不要
    if (Number.isFinite(parsed) && parsed === externalNumber) return
    // ドラフトが空でユーザー編集中ならそのまま (空欄維持)
    if (text === '' && dirtyRef.current) return
    // それ以外は親値で上書き
    setTextState(
      value === undefined || value === null ? '' : String(value),
    )
    // dirty 状態をリセット (外部由来の更新なので)
    dirtyRef.current = false
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value])

  const setText = (raw: string) => {
    dirtyRef.current = true
    // 全角→半角の最低限の正規化のみ。記号や負号はそのまま残し、parseNumber に任せる。
    const normalized = raw.replace(/[０-９]/g, (ch) =>
      String.fromCharCode(ch.charCodeAt(0) - 0xfee0),
    )
    setTextState(normalized)
    if (normalized === '') {
      // 空欄はドラフトに保存するだけで親には反映しない
      return
    }
    const parsed = parseNumber(normalized, integer)
    if (!Number.isFinite(parsed)) return
    if (min !== undefined && parsed < min) return
    onChange(parsed)
  }

  const isEmpty = text.trim() === ''
  const commit = (fallback: number) => {
    if (isEmpty) return fallback
    const parsed = parseNumber(text, integer)
    return Number.isFinite(parsed) ? parsed : fallback
  }

  return { text, setText, isEmpty, commit }
}

function parseNumber(raw: string, integer: boolean): number {
  if (raw === '' || raw === '-' || raw === '+') return NaN
  const n = Number(raw)
  if (!Number.isFinite(n)) return NaN
  return integer ? Math.trunc(n) : n
}
