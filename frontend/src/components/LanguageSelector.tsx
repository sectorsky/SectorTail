'use client'
/**
 * LanguageSelector — 国旗付きリッチ言語セレクター (共通コンポーネント)
 *
 * [改修②] ログイン画面 / MFA 認証画面 / ユーザー設定モーダルの
 *   素の <select> による言語切替を、全体設定画面 (admin/settings) の
 *   リッチなデザイン (国旗 + 言語名 + コード + 検索付きモーダル) に統一するため
 *   新設した共通コンポーネント。
 *
 * 設計:
 *   - トリガーボタン: 国旗絵文字 + 言語ラベル + 言語コード + ChevronDown。
 *     ライト/ダーク両モードでコントラストが取れるよう、
 *     light: 白背景 + pastel-pink ボーダー / dark: dream-surface + dream-border。
 *   - モーダル: 検索ボックス付き言語一覧 (admin/settings の LangSearchModal と
 *     同等の UI)。選択済み言語にはグラデーションのチェックバッジを表示。
 *   - 非制御 (props なし): クリック即時に applyLang() でアプリ全体へ適用
 *     (ログイン画面など保存を伴わない場面向け)。
 *   - 制御 (value / onChange 指定): 値の選択のみを通知し、保存は呼び出し側に
 *     委ねる (ユーザー設定モーダルのように「保存」ボタンで確定する場面向け)。
 *
 * i18n:
 *   表示文字列はすべて既存の辞書キー (settings.language_section /
 *   settings.lang_search_placeholder / settings.language_count_suffix /
 *   mods.no_results / language.language) を参照し、ハードコードしない。
 */
import { useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Globe, Search, X, Check, ChevronDown } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

/**
 * 言語コード → 国旗絵文字。
 * admin/settings/page.tsx にあった langToFlag を共通化したもの。
 * 任意の言語コード (例: fr_FR, en_US, ja) から国旗絵文字を生成する。
 */
export function langToFlag(code: string): string {
  try {
    const match = code.match(/_([a-zA-Z]{2})$/)
    let country = match ? match[1].toUpperCase() : code.substring(0, 2).toUpperCase()

    // 特殊なマッピング (言語コードと国コードが一致しない場合等)
    if (country === 'EN') country = 'US'
    if (country === 'JA') country = 'JP'

    if (country.length !== 2) return '🌐'

    const offset = 0x1F1E6 - 65
    return String.fromCodePoint(
      offset + country.charCodeAt(0),
      offset + country.charCodeAt(1)
    )
  } catch {
    return '🌐'
  }
}

interface LanguageSelectorProps {
  /** 制御モード: 現在選択中の言語コード (省略時は i18n の現在言語) */
  value?: string
  /** 制御モード: 選択時コールバック (省略時は applyLang で即時適用) */
  onChange?: (code: string) => void
  /** トリガーボタンを横幅いっぱいに広げる (モーダル内フォーム向け) */
  fullWidth?: boolean
}

export default function LanguageSelector({ value, onChange, fullWidth = false }: LanguageSelectorProps) {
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
      {/* トリガーボタン (国旗 + 言語名 + コード) */}
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={t('language.language')}
        title={t('language.language')}
        className={[
          'flex items-center gap-2.5 px-3.5 py-2.5 rounded-2xl border-2 transition-all shadow-btn group',
          'border-pastel-pink/50 bg-white hover:border-pastel-pink',
          'dark:bg-dream-surface dark:border-pastel-pink/30 dark:hover:border-pastel-pink',
          fullWidth ? 'w-full' : '',
        ].join(' ')}
      >
        <span className="text-xl select-none flex-shrink-0">{langToFlag(currentCode)}</span>
        <span className="flex-1 text-left min-w-0">
          <span className="block font-black text-sm text-gray-800 dark:text-white truncate leading-tight">{currentLabel}</span>
          <span className="block text-[10px] font-mono text-gray-400 leading-tight">{currentCode}</span>
        </span>
        <ChevronDown size={15} className="text-gray-400 group-hover:text-pastel-pink transition-colors flex-shrink-0" />
      </button>

      {/* 検索付き言語選択モーダル (全体設定の LangSearchModal と同デザイン) */}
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
                          <span className="text-xl select-none flex-shrink-0">{langToFlag(l.code)}</span>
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
