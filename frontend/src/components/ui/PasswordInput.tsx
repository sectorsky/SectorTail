'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Password box that can show what was typed.
 * JA: 入力した内容を表示して確かめられるパスワード欄。
 */
import { useState, type ComponentProps } from 'react'
import { Eye, EyeOff } from 'lucide-react'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

export default function PasswordInput({ className, ...props }: Omit<ComponentProps<'input'>, 'type'>) {
  const { t } = useI18n()
  const [shown, setShown] = useState(false)
  const Icon = shown ? EyeOff : Eye
  return (
    <span className="relative block">
      <input {...props} type={shown ? 'text' : 'password'} className={cn(INPUT_CLASS, 'pr-12', className)} />
      <button
        type="button"
        onClick={() => setShown((value) => !value)}
        aria-label={t(shown ? 'users.password_hide' : 'users.password_show')}
        className="absolute inset-y-0 right-0 flex w-12 items-center justify-center rounded-2xl text-gray-500 hover:text-gray-700 dark:text-gray-300 dark:hover:text-white"
      >
        <Icon size={19} aria-hidden="true" />
      </button>
    </span>
  )
}
