'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Chooses a time zone. An empty value means "same as the shared setting".
 * JA: タイムゾーンを選ぶ。値が空の場合は「全体の設定と同じ」を意味する。
 */
import { useEffect, useMemo, useState } from 'react'
import { ChevronDown, Clock } from 'lucide-react'
import SearchPickerDialog from '@/components/ui/SearchPickerDialog'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { settingsApi } from '@/lib/api'
import { cn } from '@/lib/utils'

export interface TzEntry {
  iana: string
  label: string
  offset_minutes: number
}

interface Props {
  value: string
  onChange: (iana: string) => void
  label?: string
  helperText?: string
  /** EN: Explains which zone applies while the value is empty. JA: 値が空の間、どのタイムゾーンになるかを説明する。 */
  showFollowsGlobalHint?: boolean
  className?: string
  disabled?: boolean
}

// EN: The list never changes while the app is open, so one request serves every picker.
// JA: 一覧はアプリの利用中に変わらないため、1 回の取得を全体で使い回す。
let cachedList: TzEntry[] | null = null

function formatOffset(minutes: number): string {
  const absolute = Math.abs(minutes)
  const rest = absolute % 60
  return `UTC${minutes < 0 ? '-' : '+'}${Math.floor(absolute / 60)}${rest ? `:${String(rest).padStart(2, '0')}` : ''}`
}

export default function TimezonePicker({ value, onChange, label, helperText, showFollowsGlobalHint = true, className, disabled = false }: Props) {
  const { t } = useI18n()
  const { timezone: sharedTimezone } = useAppSettings()
  const [list, setList] = useState<TzEntry[]>(cachedList ?? [])
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (cachedList) return
    let cancelled = false
    settingsApi.timezones().then(({ data }) => {
      const entries: TzEntry[] = (data?.timezones ?? []).map((entry: string | TzEntry) => (typeof entry === 'string' ? { iana: entry, label: entry, offset_minutes: 0 } : entry))
      cachedList = entries
      if (!cancelled) setList(entries)
    }).catch(() => {
      // EN: The dialog then says that nothing matches. JA: 取得できない場合は、ダイアログに「見つかりません」と表示される。
    })
    return () => { cancelled = true }
  }, [])

  const current = value || sharedTimezone || ''
  const entry = useMemo(() => list.find((item) => item.iana === current), [list, current])
  const items = useMemo(() => list.map((item) => ({
    key: item.iana,
    label: item.iana.replace(/^.*\//, '').replace(/_/g, ' '),
    detail: item.iana,
    keywords: item.label,
    leading: <span className="w-20 shrink-0 text-xs font-bold tabular-nums text-gray-600 dark:text-gray-300">{formatOffset(item.offset_minutes)}</span>,
  })), [list])
  const hint = helperText ?? (showFollowsGlobalHint && !value ? t('automation.timezone_inherit_hint', { tz: sharedTimezone || 'UTC' }) : '')
  const choose = (iana: string) => { onChange(iana); setOpen(false) }

  return (
    <div className={className}>
      {label && <p className="mb-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">{label}</p>}
      <button
        type="button"
        disabled={disabled}
        aria-haspopup="dialog"
        aria-label={`${label ?? t('settings.timezone_section')}: ${current}`}
        onClick={() => setOpen(true)}
        className={cn('flex min-h-11 w-full items-center gap-3 rounded-2xl border-2 border-pastel-blue/50 bg-white px-4 py-2 text-left hover:border-blue-400 disabled:cursor-not-allowed disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg/70')}
      >
        <Clock size={18} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
        <span className="min-w-0 flex-1 truncate text-base text-gray-800 dark:text-white">{current || t('automation.timezone_inherit')}</span>
        {entry && <span className="shrink-0 text-xs font-bold tabular-nums text-gray-600 dark:text-gray-300">{formatOffset(entry.offset_minutes)}</span>}
        <ChevronDown size={17} aria-hidden="true" className="shrink-0 text-gray-500 dark:text-gray-300" />
      </button>
      {hint && <p className="mt-1.5 text-sm text-gray-600 dark:text-gray-300">{hint}</p>}
      <SearchPickerDialog
        open={open}
        onClose={() => setOpen(false)}
        title={t('settings.timezone_section')}
        placeholder={t('settings.tz_search_placeholder')}
        hint={t('settings.tz_search_hint')}
        emptyText={t('settings.tz_no_results')}
        items={items}
        selected={current}
        onSelect={choose}
        footer={value && showFollowsGlobalHint ? <button type="button" onClick={() => choose('')} className="btn-plain min-h-11 px-5 text-sm">{t('automation.timezone_use_global')}</button> : undefined}
      />
    </div>
  )
}
