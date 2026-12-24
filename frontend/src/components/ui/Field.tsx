'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Labelled form fields. The label, its explanation, and errors sit in the same places on every screen.
 * JA: 見出し付きの入力欄。見出し、説明、エラーの位置を、どの画面でもそろえる。
 */
import { useEffect, useState, type ReactNode } from 'react'
import Tooltip from '@/components/Tooltip'
import { cn } from '@/lib/utils'

export const INPUT_CLASS =
  'min-h-11 w-full rounded-2xl border-2 border-pastel-blue/50 bg-white px-4 py-2 text-base text-gray-800 outline-none transition-colors placeholder:text-gray-400 focus:border-blue-400 disabled:cursor-not-allowed disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg/70 dark:text-white dark:focus:border-dream-neon-blue'

interface FieldProps {
  label: ReactNode
  hint?: ReactNode
  tooltip?: string
  tooltipVariant?: 'default' | 'warning'
  error?: ReactNode
  className?: string
  children: ReactNode
}

export default function Field({ label, hint, tooltip, tooltipVariant = 'default', error, className, children }: FieldProps) {
  return (
    <label className={cn('block', className)}>
      <span className="mb-1.5 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">
        {label}
        {tooltip && <Tooltip variant={tooltipVariant} text={tooltip} />}
      </span>
      {children}
      {hint && <span className="mt-1.5 block text-sm text-gray-600 dark:text-gray-300">{hint}</span>}
      {error && <span role="alert" className="mt-1.5 block text-sm font-bold text-red-600 dark:text-red-300">{error}</span>}
    </label>
  )
}

interface NumberInputProps {
  value: number
  onCommit: (next: number) => void
  /** EN: Used when the field is left empty. JA: 空のまま入力を終えたときに使う値。 */
  fallback?: number
  min?: number
  max?: number
  className?: string
  disabled?: boolean
}

/** EN: Number input that can be cleared while typing. JA: 入力の途中で空にできる数値欄。 */
export function NumberInput({ value, onCommit, fallback = 0, min, max, className = INPUT_CLASS, disabled }: NumberInputProps) {
  const [text, setText] = useState(String(value))
  useEffect(() => { setText(String(value)) }, [value])

  const finish = () => {
    const parsed = Number(text)
    let next = text.trim() === '' || Number.isNaN(parsed) ? fallback : parsed
    if (min !== undefined) next = Math.max(min, next)
    if (max !== undefined) next = Math.min(max, next)
    setText(String(next))
    onCommit(next)
  }

  return (
    <input
      type="text"
      inputMode="numeric"
      value={text}
      disabled={disabled}
      onChange={({ target }) => {
        if (target.value !== '' && !/^-?\d*\.?\d*$/.test(target.value)) return
        setText(target.value)
        const parsed = Number(target.value)
        if (target.value !== '' && !Number.isNaN(parsed)) onCommit(parsed)
      }}
      onBlur={finish}
      className={className}
    />
  )
}
