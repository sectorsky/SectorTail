'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Rich language selector modal and dropdown trigger component with national flag emojis.
 * JA: 国旗絵文字と検索モーダルを備えた共通リッチ言語セレクターコンポーネント。
 */
import { useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Globe, Search, X, Check, ChevronDown } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { CountryFlagIcon } from '@/components/icons/CountryFlagIcon'

/**
 * EN: Props for the LanguageSelector component.
 * JA: LanguageSelector コンポーネントのプロパティ定義。
 */
interface LanguageSelectorProps {
  /**
   * EN: Currently selected language code in controlled mode (omitted for active i18n language).
   * JA: 制御モード時の選択中言語コード（省略時は現在の i18n 言語）。
   */
  value?: string
  /**
   * EN: Selection change callback in controlled mode (omitted to apply immediately via applyLang).
   * JA: 制御モード時の選択変更コールバック（省略時は applyLang でアプリ全体へ即時適用）。
   */
  onChange?: (code: string) => void
  /**
   * EN: Whether trigger button expands to fill parent container width.
   * JA: トリガーボタンを横幅いっぱいに広げるかどうか（モーダル内フォーム向け）。
   */
  fullWidth?: boolean
  /**
   * EN: Disable language selection trigger when read-only.
   * JA: 閲覧専用権限などの場合に言語選択ボタンを無効化する。
   */
  disabled?: boolean
}

/**
 * EN: LanguageSelector renders a styled button and searchable modal for switching active locales.
 * JA: アクティブな表示言語を切り替えるスタイル付きボタンおよび検索モーダルを描画します。
 */
export default function LanguageSelector({ value, onChange, fullWidth = false, disabled = false }: LanguageSelectorProps) {
  const { t, lang, applyLang, availableLanguages } = useI18n()
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')

  const currentCode = value ?? lang
  const currentLabel = availableLanguages.find(l => l.code === currentCode)?.label ?? currentCode

  const filtered = useMemo(() => {
    const q = query.toLowerCase()
    if (!q) return availableLanguages
    return availableLanguages.filter(l =>
      l.label.toLowerCase().includes(q) || l.code.toLowerCase().includes(q)
    )
  }, [query, availableLanguages])

  const handleSelect = (code: string) => {
    if (onChange) onChange(code)
    else applyLang(code)
    setOpen(false)
    setQuery('')
  }

  return (
    <>
      {/* EN: Trigger button (flag vector + language name + code). JA: トリガーボタン (ベクター国旗 + 言語名 + コード)。 */}
      <button
        type="button"
        disabled={disabled}
        onClick={() => !disabled && setOpen(true)}
        aria-label={t('language.language')}
        title={t('language.language')}
        className={[
          'flex items-center gap-2.5 px-3.5 py-2.5 rounded-2xl border-2 transition-all shadow-btn group disabled:cursor-not-allowed disabled:opacity-50',
          'border-pastel-pink/50 bg-white hover:border-pastel-pink',
          'dark:bg-dream-surface dark:border-pastel-pink/30 dark:hover:border-pastel-pink',
          fullWidth ? 'w-full' : '',
        ].join(' ')}
      >
        <CountryFlagIcon code={currentCode} size="md" />
        <span className="flex-1 text-left min-w-0">
          <span className="block font-black text-sm text-gray-800 dark:text-white truncate leading-tight">{currentLabel}</span>
          <span className="block text-[10px] font-mono text-gray-400 leading-tight">{currentCode}</span>
        </span>
        <ChevronDown size={15} className="text-gray-400 group-hover:text-pastel-pink transition-colors flex-shrink-0" />
      </button>

      {/* EN: Searchable language selection modal. JA: 検索付き言語選択モーダル。 */}
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className="fixed inset-0 z-[9999] flex items-end sm:items-center justify-center bg-black/40 backdrop-blur-sm p-4"
            onClick={e => e.target === e.currentTarget && setOpen(false)}
          >
            <motion.div
              initial={{ y: 40, scale: 0.97, opacity: 0 }}
              animate={{ y: 0, scale: 1, opacity: 1 }}
              exit={{ y: 40, scale: 0.97, opacity: 0 }}
              transition={{ type: 'spring', damping: 28, stiffness: 320 }}
              className="card-puffy w-full max-w-md flex flex-col max-h-[80vh]"
            >
              <div className="flex items-center justify-between px-5 py-4 border-b border-pastel-blue/20 dark:border-dream-border">
                <div className="flex items-center gap-2">
                  <Globe size={18} className="text-pastel-pink" />
                  <h3 className="font-black text-gray-800 dark:text-white">{t('settings.language_section')}</h3>
                </div>
                <button
                  onClick={() => setOpen(false)}
                  className="p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-400 transition-colors"
                  aria-label={t('common.cancel')}
                >
                  <X size={16} />
                </button>
              </div>

              <div className="px-4 py-3 border-b border-pastel-blue/10 dark:border-dream-border">
                <div className="flex items-center gap-2 px-3 py-2 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
                  <Search size={14} className="text-gray-400 flex-shrink-0" />
                  <input
                    autoFocus value={query} onChange={e => setQuery(e.target.value)}
                    placeholder={t('settings.lang_search_placeholder')}
                    className="flex-1 bg-transparent text-sm font-semibold text-gray-700 dark:text-white placeholder-gray-400 focus:outline-none"
                  />
                  {query && (
                    <button onClick={() => setQuery('')} className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200">
                      <X size={12} />
                    </button>
                  )}
                </div>
              </div>

              <div className="overflow-y-auto flex-1 px-3 py-2">
                {filtered.length === 0 ? (
                  <p className="text-center text-gray-400 text-sm py-8">{t('mods.no_results')}</p>
                ) : (
                  <div className="space-y-1">
                    {filtered.map(l => {
                      const isSelected = l.code === currentCode
                      return (
                        <motion.button
                          key={l.code} type="button"
                          whileHover={{ x: 3 }} whileTap={{ scale: 0.98 }}
                          onClick={() => handleSelect(l.code)}
                          className={[
                            'w-full flex items-center gap-3 px-3 py-3 rounded-2xl text-left transition-all',
                            isSelected
                              ? 'bg-gradient-to-r from-pastel-blue/30 to-pastel-pink/30 border-2 border-pastel-pink/60 dark:border-pastel-pink/40'
                              : 'hover:bg-pastel-blue/10 dark:hover:bg-dream-surface border-2 border-transparent',
                          ].join(' ')}
                        >
                          <CountryFlagIcon code={l.code} size="md" />
                          <span className="flex-1 min-w-0">
                            <span className={`block font-bold text-sm truncate ${isSelected ? 'text-gray-800 dark:text-white' : 'text-gray-600 dark:text-gray-300'}`}>
                              {l.label}
                            </span>
                            <span className="block text-xs font-mono text-gray-400">{l.code}</span>
                          </span>
                          <AnimatePresence>
                            {isSelected && (
                              <motion.span
                                initial={{ scale: 0, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0, opacity: 0 }}
                                className="w-6 h-6 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink flex items-center justify-center shadow-btn flex-shrink-0"
                              >
                                <Check size={11} className="text-white" strokeWidth={3} />
                              </motion.span>
                            )}
                          </AnimatePresence>
                        </motion.button>
                      )
                    })}
                  </div>
                )}
              </div>
              <div className="px-5 py-3 border-t border-pastel-blue/10 dark:border-dream-border">
                <p className="text-xs text-gray-400 text-center">{filtered.length} / {availableLanguages.length} {t('settings.language_count_suffix')}</p>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  )
}
