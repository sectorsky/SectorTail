/**
 * useNumberDraft — 数値入力欄で「ユーザーが一時的に空欄にしておく」操作を許容するためのフック。
 *
 * 背景:
 *   時刻タブの interval_seconds / delay_seconds / jitter_seconds は、
 *   旧実装で `value={config.x || 60}` や `Number(e.target.value)` を直接親 state に
 *   流していたため、入力欄を空にした瞬間に初期値 (60 や 0) へ即時巻き戻り、
 *   ユーザーが「一度値を消してから再入力」する自然な操作ができなかった。
 *
 * 解決:
 *   ・UI レイヤーでは「文字列ドラフト」を保持し、空文字を含めて自由に編集できる。
 *   ・親 (config) には「ドラフトが空でなく有限の数値」のときだけ値を反映する。
 *   ・親値が外部から変わった (タブ切替・プロファイル切替・TZ再エンコード等) 場合は、
 *     ドラフトが「外部値に対して等価な数値文字列」でないときだけ同期して上書きする。
 *     こうすることで、ユーザー入力中の空欄ドラフトを上書きしない。
 *   ・保存時の必須チェックはここでは行わず、呼び出し側 (Modal submit) で判断する。
 *
 * 戻り値:
 *   - text:        input value にそのまま流す文字列 (空文字を含む)
 *   - setText:     onChange で受け取った生文字列をドラフトに保存し、
 *                  数値として解釈できれば親へ反映する
 *   - isEmpty:     現在のドラフトが空 (= 未入力扱い)
 *   - commit:      blur / submit 時に「最終的に数値化したい」場合に呼ぶヘルパー。
 *                  空なら fallback を、それ以外は parse 結果を返す。
 */
'use client'
import { useEffect, useRef, useState } from 'react'

export interface UseNumberDraftOptions {
  /** 親 state にある現在値 (number) */
  value: number | undefined | null
  /** 親 state へ反映するコールバック (空入力時は呼ばれない) */
  onChange: (next: number) => void
  /** 最小値 (これ未満の数値は親に反映しないが、ドラフトには残す) */
  min?: number
  /** 整数のみ受け入れる (true なら小数部は無視する) */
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
