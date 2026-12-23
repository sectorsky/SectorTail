'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Reusable timezone selection trigger button and searchable modal component.
 * JA: 検索可能モーダルと選択トリガーボタンを備えた共通タイムゾーン選択 UI コンポーネント。
 */
import { useEffect, useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Clock, Search, X, Check, ChevronDown } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { settingsApi } from '@/lib/api'

/**
 * EN: Timezone entry with IANA name and UTC offset in minutes.
 * JA: IANA 名および分単位の UTC オフセットを持つタイムゾーンエントリ。
 */
export interface TzEntry {
  iana: string
  label: string
  offset_minutes: number
}

/**
 * EN: Props for TimezonePicker component.
 * JA: TimezonePicker コンポーネントのプロパティ定義。
 */
interface Props {
  /**
   * EN: Current selected IANA timezone (falls back to global timezone if empty).
   * JA: 現在選択中の IANA タイムゾーン（空文字時は全体設定のタイムゾーンへフォールバック）。
   */
  value: string
  /**
   * EN: Callback invoked when a timezone is selected.
   * JA: タイムゾーンが選択された際に呼び出されるコールバック。
   */
  onChange: (iana: string) => void
  /**
   * EN: Optional label rendered above the selection button.
   * JA: ボタン上部に表示する任意のラベル。
   */
  label?: string
  /**
   * EN: Optional helper text rendered below the selection button.
   * JA: ボタン下部に表示する任意の補足説明文。
   */
  helperText?: string
  /**
   * EN: Whether to indicate that an empty selection follows the global timezone.
   * JA: 未指定時に全体設定へ従う旨のヒントを表示するかどうか。
   */
  showFollowsGlobalHint?: boolean
  /**
   * EN: Optional wrapper CSS classes.
   * JA: 任意のラッパー CSS クラス。
   */
  className?: string
  /**
   * EN: Compact mode for inline layout and narrow cards.
   * JA: 省スペース配置用の縮小表示モード。
   */
  compact?: boolean
  /**
   * EN: Disable timezone picker trigger when read-only.
   * JA: 閲覧専用権限などの場合にタイムゾーン選択ボタンを無効化する。
   */
  disabled?: boolean
}

// EN: Module-scoped cache to avoid redundant network requests.
// JA: 重複フェッチを防止するためのモジュールスコープ簡易キャッシュ。
let _cachedTzList: TzEntry[] | null = null

export default function TimezonePicker({
  value,
  onChange,
  label,
  helperText,
  showFollowsGlobalHint = true,
  className = '',
  compact = false,
  disabled = false,
}: Props) {
  const { t } = useI18n()
  const { timezone: globalTz } = useAppSettings()

  const [tzList, setTzList] = useState<TzEntry[]>(_cachedTzList ?? [])
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (_cachedTzList) return
    let cancelled = false
    ;(async () => {
      try {
        const res = await settingsApi.timezones()
        const raw = res.data?.timezones ?? []
        const normalized: TzEntry[] = (raw as any[]).map((entry) =>
          typeof entry === 'string'
            ? { iana: entry, label: entry, offset_minutes: 0 }
            : (entry as TzEntry),
        )
        _cachedTzList = normalized
        if (!cancelled) setTzList(normalized)
      } catch {
        // 取得失敗時は空のままで OK (検索モーダルが「該当なし」と表示する)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [])

  // value が空 → 全体設定 TZ を表示用に採用 (保存値は空のままでもよい)
  const effectiveTz = value || globalTz || ''
  const currentEntry = useMemo(
    () => tzList.find((tz) => tz.iana === effectiveTz),
    [tzList, effectiveTz],
  )
  const offsetBadge = currentEntry
    ? formatOffsetBadge(currentEntry.offset_minutes)
    : ''

  return (
    <div className={className}>
      {label && (
        <label className="mb-1 block text-xs font-bold text-gray-500">{label}</label>
      )}
      <button
        type="button"
        disabled={disabled}
        onClick={() => !disabled && setOpen(true)}
        className={[
          'group flex w-full items-center gap-3 rounded-2xl border-2 border-pastel-blue/40 bg-white text-left transition hover:border-pastel-blue disabled:cursor-not-allowed disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface',
          compact ? 'px-3 py-2' : 'px-4 py-2.5',
        ].join(' ')}
      >
        <Clock size={compact ? 14 : 16} className="flex-shrink-0 text-pastel-blue" />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-bold text-gray-700 dark:text-white">
            {effectiveTz || t('automation.timezone_inherit')}
          </p>
          {!compact && currentEntry && currentEntry.label !== effectiveTz && (
            <p className="truncate text-xs text-gray-400">
              {currentEntry.label.replace(currentEntry.iana, '').trim()}
            </p>
          )}
        </div>
        {currentEntry && (
          <span
            className={[
              'flex-shrink-0 rounded-lg px-2 py-0.5 text-xs font-black font-mono',
              currentEntry.offset_minutes > 0
                ? 'bg-blue-100 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300'
                : currentEntry.offset_minutes < 0
                ? 'bg-orange-100 text-orange-600 dark:bg-orange-900/30 dark:text-orange-300'
                : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400',
            ].join(' ')}
          >
            {offsetBadge}
          </span>
        )}
        <ChevronDown
          size={14}
          className="flex-shrink-0 text-gray-400 transition group-hover:text-pastel-blue"
        />
      </button>
      {helperText && (
        <p className="mt-1 text-xs text-gray-400">{helperText}</p>
      )}
      {showFollowsGlobalHint && !value && (
        <p className="mt-1 text-xs text-gray-400">
          {t('automation.timezone_inherit_hint', { tz: globalTz || 'UTC' })}
        </p>
      )}

      <AnimatePresence>
        {open && (
          <TzSearchModal
            tzList={tzList}
            currentIana={effectiveTz}
            allowClear={Boolean(value)}
            onSelect={(iana) => {
              onChange(iana)
              setOpen(false)
            }}
            onClear={() => {
              onChange('')
              setOpen(false)
            }}
            onClose={() => setOpen(false)}
            t={t}
          />
        )}
      </AnimatePresence>
    </div>
  )
}

/**
 * EN: Formats UTC offset minutes into '+HH:MM' badge notation.
 * JA: 分単位の UTC オフセット値を '+HH:MM' 表記のバッジ文字列に整形します。
 */
function formatOffsetBadge(offsetMinutes: number): string {
  const sign = offsetMinutes >= 0 ? '+' : '-'
  const abs = Math.abs(offsetMinutes)
  const h = Math.floor(abs / 60)
  const m = abs % 60
  return m === 0 ? `${sign}${h}` : `${sign}${h}:${m.toString().padStart(2, '0')}`
}

/**
 * EN: Searchable modal dialog listing all available IANA timezones.
 * JA: 利用可能な全 IANA タイムゾーンを一覧表示・検索できるモーダルダイアログ。
 */
function TzSearchModal({
  tzList,
  currentIana,
  allowClear,
  onSelect,
  onClear,
  onClose,
  t,
}: {
  tzList: TzEntry[]
  currentIana: string
  allowClear: boolean
  onSelect: (iana: string) => void
  onClear: () => void
  onClose: () => void
  t: (key: string, params?: Record<string, string | number>) => string
}) {
  const [query, setQuery] = useState('')
  const filtered = useMemo(() => {
    const q = query.toLowerCase().trim()
    if (!q) return tzList
    return tzList.filter(
      (tz) => tz.iana.toLowerCase().includes(q) || tz.label.toLowerCase().includes(q),
    )
  }, [query, tzList])

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-4 backdrop-blur-sm sm:items-center"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ y: 40, scale: 0.97, opacity: 0 }}
        animate={{ y: 0, scale: 1, opacity: 1 }}
        exit={{ y: 40, scale: 0.97, opacity: 0 }}
        transition={{ type: 'spring', damping: 28, stiffness: 320 }}
        className="card-puffy flex max-h-[85vh] w-full max-w-lg flex-col"
      >
        <div className="flex items-center justify-between border-b border-pastel-blue/20 px-5 py-4 dark:border-dream-border">
          <div className="flex items-center gap-2">
            <Clock size={18} className="text-pastel-blue" />
            <h3 className="font-black text-gray-800 dark:text-white">
              {t('settings.timezone_section')}
            </h3>
          </div>
          <button
            onClick={onClose}
            className="rounded-xl p-1.5 text-gray-400 transition-colors hover:bg-gray-100 dark:hover:bg-dream-surface"
          >
            <X size={16} />
          </button>
        </div>

        <div className="border-b border-pastel-blue/10 px-4 py-3 dark:border-dream-border">
          <div className="flex items-center gap-2 rounded-2xl bg-pastel-blue/10 px-3 py-2.5 dark:bg-dream-surface">
            <Search size={15} className="flex-shrink-0 text-gray-400" />
            <input
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t('settings.tz_search_placeholder')}
              className="flex-1 bg-transparent text-sm font-semibold text-gray-700 placeholder-gray-400 focus:outline-none dark:text-white"
            />
            {query && (
              <button
                onClick={() => setQuery('')}
                className="text-gray-400 hover:text-gray-600"
              >
                <X size={13} />
              </button>
            )}
          </div>
          <p className="mt-1.5 pl-1 text-xs text-gray-400">
            {t('settings.tz_search_hint')}
          </p>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-2">
          {filtered.length === 0 ? (
            <div className="py-10 text-center text-gray-400">
              <Clock size={32} className="mx-auto mb-2 opacity-30" />
              <p className="text-sm">{t('settings.tz_no_results')}</p>
            </div>
          ) : (
            <div className="space-y-0.5">
              {filtered.map((tz) => {
                const isSelected = tz.iana === currentIana
                const sign = tz.offset_minutes >= 0 ? '+' : '-'
                const absH = Math.floor(Math.abs(tz.offset_minutes) / 60)
                const absM = Math.abs(tz.offset_minutes) % 60
                const offsetBadge =
                  absM === 0 ? `${sign}${absH}` : `${sign}${absH}:${absM.toString().padStart(2, '0')}`
                return (
                  <motion.button
                    key={tz.iana}
                    type="button"
                    whileHover={{ x: 2 }}
                    whileTap={{ scale: 0.98 }}
                    onClick={() => onSelect(tz.iana)}
                    className={[
                      'flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-all',
                      isSelected
                        ? 'border-2 border-pastel-blue/60 bg-gradient-to-r from-pastel-blue/30 to-pastel-pink/20 dark:border-pastel-blue/40'
                        : 'border-2 border-transparent hover:bg-pastel-blue/10 dark:hover:bg-dream-surface',
                    ].join(' ')}
                  >
                    <span
                      className={[
                        'flex-shrink-0 min-w-[56px] rounded-lg px-2.5 py-1 text-center text-xs font-black font-mono',
                        tz.offset_minutes > 0
                          ? 'bg-blue-100 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300'
                          : tz.offset_minutes < 0
                          ? 'bg-orange-100 text-orange-600 dark:bg-orange-900/30 dark:text-orange-300'
                          : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400',
                      ].join(' ')}
                    >
                      {offsetBadge}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p
                        className={`truncate text-sm font-bold ${
                          isSelected
                            ? 'text-gray-800 dark:text-white'
                            : 'text-gray-700 dark:text-gray-200'
                        }`}
                      >
                        {tz.iana}
                      </p>
                      <p className="truncate text-xs text-gray-400">
                        {tz.iana.replace(/^.*\//, '').replace(/_/g, ' ')}
                      </p>
                    </div>
                    {isSelected && (
                      <span className="flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink shadow-btn">
                        <Check size={11} className="text-white" strokeWidth={3} />
                      </span>
                    )}
                  </motion.button>
                )
              })}
            </div>
          )}
        </div>

        <div className="flex items-center justify-between border-t border-pastel-blue/10 px-5 py-3 dark:border-dream-border">
          <p className="text-xs text-gray-400">
            {filtered.length} / {tzList.length} {t('settings.tz_count_suffix')}
          </p>
          {allowClear && (
            <button
              type="button"
              onClick={onClear}
              className="rounded-xl bg-pastel-pink/15 px-3 py-1.5 text-xs font-bold text-gray-600 transition hover:bg-pastel-pink/30 dark:text-gray-300"
            >
              {t('automation.timezone_use_global')}
            </button>
          )}
        </div>
      </motion.div>
    </motion.div>
  )
}
