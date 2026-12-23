'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Touch-friendly, searchable dynamic Discord placeholder picker showing bilingual labels, descriptions, samples, and URL filtering.
 * JA: 日英の名称・説明・サンプル値・検索・URL 絞り込みを備えたタッチ対応 Discord 動的プレースホルダーピッカー。
 */

import { useEffect, useMemo, useState } from 'react'
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  HelpCircle,
  Link2,
  MinusCircle,
  Search,
  Sparkles,
} from 'lucide-react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { usePlaceholderStatus } from '@/contexts/PlaceholderAvailabilityContext'
import { discordTemplatesApi } from '@/lib/api'
import { FALLBACK_DISCORD_PLACEHOLDERS } from '@/lib/discordHelpers'
import type { DiscordPlaceholderContext, DiscordPlaceholderDef } from '@/types'

type CategoryFilter = 'all' | DiscordPlaceholderDef['category']

const CATEGORY_ORDER: readonly CategoryFilter[] = [
  'all',
  'player',
  'server',
  'metrics',
  'context',
  'time',
]

// EN: Process-level cache avoids redundant placeholder metadata fetches across forms.
// JA: フォーム間での重複通信を避けるためプレースホルダー定義をモジュール単位でキャッシュする。
let cachedCatalog: DiscordPlaceholderDef[] | null = null

interface Props {
  context: DiscordPlaceholderContext
  onInsert: (token: string) => void
  placeholders?: DiscordPlaceholderDef[]
  defaultUrlOnly?: boolean
  showCategoryTabs?: boolean
  compact?: boolean
  disabled?: boolean
}

export default function DiscordPlaceholderPicker({
  context,
  onInsert,
  placeholders,
  defaultUrlOnly = false,
  showCategoryTabs = true,
  compact = false,
  disabled = false,
}: Props) {
  const { t } = useI18n()
  const statusOf = usePlaceholderStatus(context)
  const [catalog, setCatalog] = useState<DiscordPlaceholderDef[]>(
    () => placeholders ?? cachedCatalog ?? FALLBACK_DISCORD_PLACEHOLDERS,
  )
  const [category, setCategory] = useState<CategoryFilter>('all')
  const [query, setQuery] = useState('')
  const [urlOnly, setUrlOnly] = useState<boolean>(defaultUrlOnly)
  const [showUrlGuide, setShowUrlGuide] = useState(false)

  useEffect(() => {
    setUrlOnly(defaultUrlOnly)
  }, [defaultUrlOnly])

  useEffect(() => {
    if (placeholders) {
      setCatalog(placeholders)
      return
    }
    if (cachedCatalog) {
      setCatalog(cachedCatalog)
      return
    }
    let alive = true
    discordTemplatesApi
      .listPlaceholders()
      .then((res) => {
        if (!alive || !Array.isArray(res.data) || res.data.length === 0) return
        cachedCatalog = res.data as DiscordPlaceholderDef[]
        setCatalog(cachedCatalog)
      })
      .catch(() => {
        // EN: Keep bundled fallback catalog when API metadata is unavailable.
        // JA: API 取得失敗時は内蔵フォールバック定義を継続利用する。
      })
    return () => {
      alive = false
    }
  }, [placeholders])

  const hasUrlPlaceholders = useMemo(() => catalog.some((item) => item.is_url), [catalog])

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    const list = catalog.filter((item) => {
      if (urlOnly && !item.is_url) return false
      if (showCategoryTabs && !urlOnly && category !== 'all' && item.category !== category) {
        return false
      }
      if (!q) return true
      const label = t(item.label_key).toLowerCase()
      const desc = t(item.description_key).toLowerCase()
      return (
        item.token.toLowerCase().includes(q) ||
        item.key.toLowerCase().includes(q) ||
        label.includes(q) ||
        desc.includes(q) ||
        (item.sample_value || '').toLowerCase().includes(q)
      )
    })
    return [...list].sort((a, b) => {
      const aUrl = defaultUrlOnly && a.is_url ? 0 : 1
      const bUrl = defaultUrlOnly && b.is_url ? 0 : 1
      if (aUrl !== bUrl) return aUrl - bUrl
      const aAvail = a.available_in.includes(context) ? 0 : 1
      const bAvail = b.available_in.includes(context) ? 0 : 1
      return aAvail - bAvail
    })
  }, [catalog, category, context, defaultUrlOnly, query, showCategoryTabs, t, urlOnly])

  return (
    <div
      className={`rounded-2xl border border-pastel-blue/35 bg-pastel-blue/5 dark:border-dream-border dark:bg-dream-bg/40 ${
        compact ? 'space-y-2 p-2' : 'space-y-2.5 p-3'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-1.5">
        <div className="flex items-center gap-1.5 text-xs font-black text-gray-700 dark:text-gray-200">
          <Sparkles size={13} className="text-pastel-pink dark:text-dream-neon-pink" />
          <span>{t('discord_ui.ph_picker_title')}</span>
          <Tooltip text={t('discord_ui.ph_picker_tip')} />
        </div>
        {hasUrlPlaceholders && (
          <button
            type="button"
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => setUrlOnly((v) => !v)}
            className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10.5px] font-bold transition ${
              urlOnly
                ? 'border-pastel-pink bg-pastel-pink/30 text-gray-800 dark:border-dream-neon-pink dark:bg-dream-neon-pink/20 dark:text-white'
                : 'border-pastel-blue/35 bg-white/80 text-gray-600 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
            }`}
          >
            <Link2 size={10} />
            <span>
              {urlOnly ? t('discord_ui.ph_show_all_vars') : t('discord_ui.ph_url_only_active')}
            </span>
          </button>
        )}
      </div>

      <div className="relative">
        <Search
          size={13}
          className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-gray-400"
        />
        <input
          type="text"
          value={query}
          disabled={disabled}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t('discord_ui.ph_search_ph')}
          aria-label={t('discord_ui.ph_search_ph')}
          className="w-full min-w-0 rounded-xl border border-pastel-blue/40 bg-white py-1.5 pl-8 pr-2.5 text-xs text-gray-800 outline-none focus:border-pastel-blue disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white"
        />
      </div>

      {showCategoryTabs && !urlOnly && (
        <div className="flex flex-wrap gap-1">
          {CATEGORY_ORDER.map((cat) => {
            const active = category === cat
            return (
              <button
                key={cat}
                type="button"
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => setCategory(cat)}
                className={`rounded-xl border px-2 py-0.5 text-[10.5px] font-bold transition ${
                  active
                    ? 'border-pastel-blue bg-pastel-blue/40 text-gray-800 dark:border-dream-neon-blue dark:bg-dream-neon-blue/25 dark:text-white'
                    : 'border-pastel-blue/25 bg-white/70 text-gray-500 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
                }`}
              >
                {t(`discord_ui.ph_cat_${cat}`)}
              </button>
            )
          })}
        </div>
      )}

      <div
        className={`space-y-1.5 overflow-y-auto pr-0.5 custom-scrollbar ${
          compact ? 'max-h-[48vh] sm:max-h-72' : 'max-h-80'
        }`}
      >
        {filtered.length === 0 ? (
          <p className="rounded-xl bg-white/60 px-3 py-4 text-center text-xs text-gray-400 dark:bg-dream-surface/40">
            {t('discord_ui.ph_no_matches')}
          </p>
        ) : (
          filtered.map((item) => {
            const status = statusOf(item)
            const available = status === 'available' || status === 'sometimes'
            const label = t(item.label_key)
            const desc = t(item.description_key)
            return (
              <button
                key={item.key}
                type="button"
                disabled={disabled || status === 'blocked'}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => onInsert(item.token)}
                className={`flex w-full min-w-0 flex-col gap-0.5 rounded-xl border p-2 text-left transition disabled:cursor-not-allowed disabled:opacity-45 ${
                  available
                    ? 'border-pastel-blue/45 bg-white hover:border-pastel-blue hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:hover:border-dream-neon-blue/60 dark:hover:bg-dream-neon-blue/10'
                    : 'border-dashed border-gray-300 bg-white/50 text-gray-500 hover:bg-white/80 dark:border-dream-border/70 dark:bg-dream-bg/60 dark:text-gray-400'
                }`}
              >
                <div className="flex flex-wrap items-center gap-1.5">
                  <code className="rounded-lg bg-pastel-blue/20 px-1.5 py-0.5 font-mono text-[10.5px] font-bold text-gray-800 dark:bg-dream-neon-blue/15 dark:text-dream-neon-blue">
                    {item.token}
                  </code>
                  <span className="text-[11px] font-black text-gray-800 dark:text-gray-100">
                    {label}
                  </span>
                  {item.is_url && (
                    <span className="rounded-full bg-pastel-pink/40 px-1.5 py-0.5 text-[9px] font-extrabold text-gray-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink">
                      URL
                    </span>
                  )}
                  <span className="ml-auto inline-flex shrink-0 items-center gap-0.5 text-[10px] font-bold text-gray-500 dark:text-gray-400">
                    {available ? (
                      <>
                        <CheckCircle2 size={10} className="text-emerald-500 dark:text-dream-neon-green" />
                        <span className="sr-only sm:not-sr-only">
                          {t(status === 'sometimes' ? 'discord_ui.ph_sometimes_badge' : 'discord_ui.ph_available_badge')}
                        </span>
                      </>
                    ) : (
                      <>
                        <MinusCircle size={10} className="text-gray-400" />
                        <span className="sr-only sm:not-sr-only">
                          {t(status === 'blocked' ? 'discord_ui.ph_blocked_badge' : 'discord_ui.ph_empty_in_context')}
                        </span>
                      </>
                    )}
                  </span>
                </div>
                <p className="min-w-0 break-words text-[10.5px] leading-snug text-gray-600 dark:text-gray-300">
                  {desc}
                </p>
                {item.sample_value && (
                  <p className="min-w-0 break-all font-mono text-[10px] text-gray-400 dark:text-gray-400">
                    {t('discord_ui.ph_sample_prefix')}: {item.sample_value}
                  </p>
                )}
              </button>
            )
          })
        )}
      </div>

      {showCategoryTabs && (
        <div className="rounded-xl border border-pastel-pink/30 bg-white/50 dark:border-dream-border dark:bg-dream-surface/50">
          <button
            type="button"
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => setShowUrlGuide((v) => !v)}
            className="flex w-full items-center justify-between px-2.5 py-1.5 text-[10.5px] font-bold text-gray-600 hover:bg-pastel-pink/10 dark:text-gray-300"
          >
            <span className="flex items-center gap-1.5">
              <HelpCircle size={12} className="text-pastel-pink dark:text-dream-neon-pink" />
              <span>{t('discord_ui.url_guide_toggle')}</span>
            </span>
            {showUrlGuide ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
          </button>
          {showUrlGuide && (
            <div className="space-y-1 border-t border-pastel-pink/20 px-2.5 py-2 text-[10.5px] leading-relaxed text-gray-600 dark:border-dream-border dark:text-gray-300">
              <p>{t('discord_ui.url_guide_server_icon')}</p>
              <p>{t('discord_ui.url_guide_avatar_2d_3d')}</p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
