'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Chooses the display language. Without onChange the choice applies to the app at once.
 * JA: 表示言語を選ぶ。onChange を渡さない場合は、選んだ言語をすぐにアプリへ反映する。
 */
import { useMemo, useState } from 'react'
import { ChevronDown } from 'lucide-react'
import { CountryFlagIcon } from '@/components/icons/CountryFlagIcon'
import SearchPickerDialog from '@/components/ui/SearchPickerDialog'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

interface LanguageSelectorProps {
  value?: string
  onChange?: (code: string) => void
  fullWidth?: boolean
  disabled?: boolean
}

export default function LanguageSelector({ value, onChange, fullWidth = false, disabled = false }: LanguageSelectorProps) {
  const { t, lang, applyLang, availableLanguages } = useI18n()
  const [open, setOpen] = useState(false)
  const current = value ?? lang
  const label = availableLanguages.find((item) => item.code === current)?.label ?? current
  const items = useMemo(() => availableLanguages.map((item) => ({
    key: item.code,
    label: item.label,
    detail: item.code,
    leading: <CountryFlagIcon code={item.code} size="md" />,
  })), [availableLanguages])

  return (
    <>
      <button
        type="button"
        disabled={disabled}
        aria-haspopup="dialog"
        aria-label={`${t('language.language')}: ${label}`}
        onClick={() => setOpen(true)}
        className={cn('inline-flex min-h-11 items-center gap-2.5 rounded-2xl border-2 border-pastel-blue/50 bg-white px-3.5 py-2 text-left hover:border-blue-400 disabled:cursor-not-allowed disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg/70', fullWidth && 'w-full')}
      >
        <CountryFlagIcon code={current} size="md" />
        <span className="min-w-0 flex-1 truncate text-base font-bold text-gray-800 dark:text-white">{label}</span>
        <ChevronDown size={17} aria-hidden="true" className="shrink-0 text-gray-500 dark:text-gray-300" />
      </button>
      <SearchPickerDialog
        open={open}
        onClose={() => setOpen(false)}
        title={t('language.language')}
        placeholder={t('settings.lang_search_placeholder')}
        emptyText={t('settings.lang_no_results')}
        items={items}
        selected={current}
        onSelect={(code) => {
          setOpen(false)
          if (onChange) onChange(code)
          else applyLang(code)
        }}
      />
    </>
  )
}
