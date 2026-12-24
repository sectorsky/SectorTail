'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: On/off switch whose label and explanation are part of the click target.
 * JA: 見出しと説明も押せる範囲に含めたオン・オフのスイッチ。
 */
import { useId, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

interface SwitchProps {
  checked: boolean
  onChange: (checked: boolean) => void
  label: ReactNode
  description?: ReactNode
  disabled?: boolean
}

export default function Switch({ checked, onChange, label, description, disabled = false }: SwitchProps) {
  const descriptionId = useId()
  return (
    <label className={cn('flex w-full items-start justify-between gap-4', disabled ? 'cursor-not-allowed opacity-60' : 'cursor-pointer')}>
      <span className="min-w-0">
        <span className="block text-base font-bold text-gray-800 dark:text-white">{label}</span>
        {description && (
          <span id={descriptionId} className="mt-0.5 block text-sm text-gray-600 dark:text-gray-300">
            {description}
          </span>
        )}
      </span>
      <span className="relative mt-0.5 inline-flex shrink-0">
        <input
          type="checkbox"
          role="switch"
          checked={checked}
          disabled={disabled}
          aria-describedby={description ? descriptionId : undefined}
          onChange={(event) => onChange(event.target.checked)}
          className="peer sr-only"
        />
        <span
          aria-hidden="true"
          className={cn(
            'h-7 w-12 rounded-full transition-colors peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-focus',
            checked ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink' : 'bg-gray-300 dark:bg-dream-border',
          )}
        />
        <span aria-hidden="true" className={cn('absolute top-1 h-5 w-5 rounded-full bg-white shadow transition-[left]', checked ? 'left-6' : 'left-1')} />
      </span>
    </label>
  )
}
