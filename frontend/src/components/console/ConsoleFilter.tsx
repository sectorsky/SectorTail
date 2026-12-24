'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Log severity and event category filtering popover component with AND-combined Level x Category selection.
 * JA: 重要度レベルとイベントカテゴリを AND 結合で絞り込めるコンソールフィルタポップオーバー。
 */

import { useEffect, useRef, useState } from 'react'
import { Filter, X } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { normalizeLogClassifierFamily, SEVERITY_CATEGORIES } from '@/lib/logClassifier'

interface Props {
  serverType: string
  selectedCategories: string[]
  onChange: (categories: string[]) => void
}

const EVENT_CATEGORIES = [
  'StartUp', 'Shutdown', 'WorldInit', 'WorldSave',
  'Network', 'Config', 'JavaJVMWarning',
] as const

const TYPE_CATEGORIES: Record<string, string[]> = {
  bedrock: ['LevelLoad', 'Network', 'Telemetry', 'LogSetting'],
  paper: ['PaperInfo', 'UpdateWarning', 'PluginInit', 'Profiler'],
  fabric: ['FabricLoaderInit', 'FabricDependencyDownload', 'FabricModList', 'FabricModLoad', 'FabricModError', 'FabricConfigError', 'FabricWorldInit'],
  forge: ['ForgeInfo', 'ForgeLoading', 'ForgeModList', 'ForgeModLoad', 'ForgeModError', 'ForgeConfigError', 'ForgeWorldInit', 'ForgeMixin'],
  proxy: ['ProxyInit', 'BackendConnect', 'PluginInit'],
}

export default function ConsoleFilter({ serverType, selectedCategories, onChange }: Props) {
  const { t } = useI18n()
  const [isOpen, setIsOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) {
        setIsOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  const toggleCategory = (cat: string) => {
    if (selectedCategories.includes(cat)) {
      onChange(selectedCategories.filter((c) => c !== cat))
    } else {
      onChange([...selectedCategories, cat])
    }
  }

  const labelFor = (cat: string): string => {
    const key = `console.categories.${cat}`
    const translated = t(key)
    return translated === key ? cat : translated
  }

  const family = normalizeLogClassifierFamily(serverType)
  const typeCats = TYPE_CATEGORIES[family] || []

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        aria-expanded={isOpen}
        aria-label={t('console.filter')}
        className={`flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-2xl border-2 px-3 transition-colors ${
          selectedCategories.length > 0
            ? 'border-blue-400 bg-pastel-blue/20 text-blue-700 dark:border-dream-neon-blue dark:text-blue-200'
            : 'border-pastel-blue/50 bg-white text-gray-700 hover:bg-pastel-blue/10 dark:border-gray-700 dark:bg-gray-900 dark:text-gray-200'
        }`}
      >
        <Filter size={16} aria-hidden="true" />
        <span className="hidden text-sm font-bold sm:inline">{t('console.filter')}</span>
        {selectedCategories.length > 0 && (
          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-blue-500 text-xs text-white">
            {selectedCategories.length}
          </span>
        )}
      </button>

      {isOpen && (
        <div className="absolute left-0 top-full z-20 mt-2 w-80 rounded-2xl border border-pastel-blue/30 bg-white p-4 shadow-puffy dark:border-dream-border dark:bg-dream-surface sm:w-96">
          <div className="mb-2 flex items-center justify-between">
            <h4 className="font-bold text-gray-800 dark:text-white">{t('console.filter_categories')}</h4>
            <div className="flex gap-2">
              {selectedCategories.length > 0 && (
                <button type="button" onClick={() => onChange([])} className="text-xs text-gray-500 hover:text-red-500">
                  {t('common.clear')}
                </button>
              )}
              <button type="button" onClick={() => setIsOpen(false)} aria-label={t('common.close')} className="text-gray-400 hover:text-gray-600">
                <X size={16} />
              </button>
            </div>
          </div>

          <p className="mb-3 text-xs font-medium text-gray-400 dark:text-gray-400">
            {t('console.filter_and_hint')}
          </p>

          <div className="max-h-72 space-y-4 overflow-y-auto pr-2">
            <div>
              <p className="mb-2 text-xs font-bold uppercase text-gray-400">{t('console.filter_levels')}</p>
              <div className="flex flex-wrap gap-1.5">
                {SEVERITY_CATEGORIES.map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => toggleCategory(lvl)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                      selectedCategories.includes(lvl)
                        ? 'bg-pink-500 text-white'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200 dark:bg-gray-800 dark:text-gray-300 dark:hover:bg-gray-700'
                    }`}
                  >
                    {labelFor(lvl)}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <p className="mb-2 text-xs font-bold uppercase text-gray-400">{t('console.filter_common')}</p>
              <div className="flex flex-wrap gap-1.5">
                {EVENT_CATEGORIES.map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => toggleCategory(cat)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                      selectedCategories.includes(cat)
                        ? 'bg-blue-500 text-white'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200 dark:bg-gray-800 dark:text-gray-300 dark:hover:bg-gray-700'
                    }`}
                  >
                    {labelFor(cat)}
                  </button>
                ))}
              </div>
            </div>

            {typeCats.length > 0 && (
              <div>
                <p className="mb-2 text-xs font-bold uppercase text-gray-400">{t('console.filter_specific', { type: serverType })}</p>
                <div className="flex flex-wrap gap-1.5">
                  {typeCats.map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => toggleCategory(cat)}
                      className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                        selectedCategories.includes(cat)
                          ? 'bg-purple-500 text-white'
                          : 'bg-gray-100 text-gray-600 hover:bg-gray-200 dark:bg-gray-800 dark:text-gray-300 dark:hover:bg-gray-700'
                      }`}
                    >
                      {labelFor(cat)}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
