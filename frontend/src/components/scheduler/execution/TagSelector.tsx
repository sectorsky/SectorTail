/**
 * 実在候補からの複数選択タグ UI。
 *
 * - 候補があるときはチェックボックスのチップ群で選択。
 * - 候補が空のときはプレースホルダ表示 + 自由入力フォールバック (1 行カンマ区切り)。
 * - レスポンシブ: モバイルでチップが折り返し、入力欄は w-full。
 */
'use client'
import { useMemo, useState } from 'react'

interface Props {
  value: string[]
  candidates: string[]
  placeholder?: string
  onChange: (next: string[]) => void
  emptyHint?: string
}

const CHIP_BASE =
  'rounded-xl border px-2 py-1 text-xs font-bold transition select-none cursor-pointer'
const CHIP_ON =
  'border-pastel-pink bg-pastel-pink/30 text-gray-800 dark:bg-pastel-pink/40'
const CHIP_OFF =
  'border-pastel-blue/30 bg-white/70 text-gray-500 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function TagSelector({
  value,
  candidates,
  placeholder,
  emptyHint,
  onChange,
}: Props) {
  const [draft, setDraft] = useState<string>(value.join(', '))

  const selected = useMemo(() => new Set(value || []), [value])

  const toggle = (tag: string) => {
    const cur = new Set(selected)
    if (cur.has(tag)) cur.delete(tag)
    else cur.add(tag)
    const next = Array.from(cur)
    onChange(next)
    setDraft(next.join(', '))
  }

  const commitFreeInput = (raw: string) => {
    const list = raw
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
    onChange(Array.from(new Set(list)))
  }

  if (!candidates || candidates.length === 0) {
    return (
      <div className="space-y-1">
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={(e) => commitFreeInput(e.target.value)}
          className={INPUT_CLS}
          placeholder={placeholder || ''}
        />
        {emptyHint && (
          <p className="text-[11px] text-gray-400 break-words">{emptyHint}</p>
        )}
      </div>
    )
  }

  return (
    <div className="flex max-w-full flex-wrap gap-1.5">
      {candidates.map((tag) => {
        const on = selected.has(tag)
        return (
          <button
            key={tag}
            type="button"
            onClick={() => toggle(tag)}
            className={`${CHIP_BASE} ${on ? CHIP_ON : CHIP_OFF}`}
          >
            {tag}
          </button>
        )
      })}
    </div>
  )
}
