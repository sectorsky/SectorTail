'use client'

/**
 * EN: Log category filtering popover component for Minecraft server console streams.
 * JA: Minecraft サーバーのコンソールストリームに対するログカテゴリ抽出・絞り込みポップオーバー。
 */
import { useState, useRef, useEffect } from 'react'
import { Filter, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Props for ConsoleFilter component.
 * JA: ConsoleFilter コンポーネントのプロパティ定義。
 */
interface Props {
  serverType: string
  selectedCategories: string[]
  onChange: (categories: string[]) => void
}

const COMMON_CATEGORIES = [
  'DEBUG', 'INFO', 'WARN', 'ERROR', 'FATAL',
  'StartUp', 'Shutdown', 'WorldInit', 'WorldSave',
  'Network', 'Config', 'JavaJVMWarning'
]

const TYPE_CATEGORIES: Record<string, string[]> = {
  bedrock: ['LevelLoad', 'Network', 'Telemetry', 'LogSetting'],
  paper: ['PaperInfo', 'UpdateWarning', 'PluginInit', 'Profiler'],
  fabric: ['FabricLoaderInit', 'FabricDependencyDownload', 'FabricModList', 'FabricModLoad', 'FabricModError', 'FabricConfigError', 'FabricWorldInit'],
  forge: ['ForgeInfo', 'ForgeLoading', 'ForgeModList', 'ForgeModLoad', 'ForgeModError', 'ForgeConfigError', 'ForgeWorldInit', 'ForgeMixin'],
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
      onChange(selectedCategories.filter(c => c !== cat))
    } else {
      onChange([...selectedCategories, cat])
    }
  }

  const clearFilters = () => onChange([])

  const typeCats = TYPE_CATEGORIES[serverType] || []

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setIsOpen(!isOpen)}
        className={`flex items-center gap-2 px-3 py-1.5 rounded-xl border transition-colors ${
          selectedCategories.length > 0
            ? 'bg-pastel-blue/20 border-pastel-blue text-blue-700 dark:text-blue-300'
            : 'bg-white dark:bg-gray-900 border-pastel-blue/30 dark:border-gray-700 text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10'
        }`}
      >
        <Filter size={14} />
        <span className="text-sm font-bold">{t('console.filter')}</span>
        {selectedCategories.length > 0 && (
          <span className="w-5 h-5 rounded-full bg-blue-500 text-white text-xs flex items-center justify-center">
            {selectedCategories.length}
          </span>
        )}
      </button>

      {isOpen && (
        <div className="absolute top-full left-0 mt-2 w-80 bg-white dark:bg-dream-surface rounded-2xl shadow-puffy border border-pastel-blue/30 dark:border-dream-border z-10 p-4">
          <div className="flex items-center justify-between mb-3">
            <h4 className="font-bold text-gray-800 dark:text-white">{t('console.filter_categories')}</h4>
            <div className="flex gap-2">
              {selectedCategories.length > 0 && (
                <button onClick={clearFilters} className="text-xs text-gray-500 hover:text-red-500">{t('common.clear')}</button>
              )}
              <button onClick={() => setIsOpen(false)} className="text-gray-400 hover:text-gray-600"><X size={16} /></button>
            </div>
          </div>

          <div className="space-y-4 max-h-64 overflow-y-auto pr-2">
            <div>
              <p className="text-xs font-bold text-gray-400 mb-2 uppercase">{t('console.filter_common')}</p>
              <div className="flex flex-wrap gap-1.5">
                {COMMON_CATEGORIES.map(cat => (
                  <button
                    key={cat}
                    onClick={() => toggleCategory(cat)}
                    className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-colors ${
                      selectedCategories.includes(cat)
                        ? 'bg-blue-500 text-white'
                        : 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-700'
                    }`}
                  >
                    {t(`console.categories.${cat}`) || cat}
                  </button>
                ))}
              </div>
            </div>

            {typeCats.length > 0 && (
              <div>
                <p className="text-xs font-bold text-gray-400 mb-2 uppercase">{t('console.filter_specific', { type: serverType })}</p>
                <div className="flex flex-wrap gap-1.5">
                  {typeCats.map(cat => (
                    <button
                      key={cat}
                      onClick={() => toggleCategory(cat)}
                      className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-colors ${
                        selectedCategories.includes(cat)
                          ? 'bg-purple-500 text-white'
                          : 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-700'
                      }`}
                    >
                      {t(`console.categories.${cat}`) || cat}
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
